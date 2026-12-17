"""Live end-to-end smoke test against a running DocuMind backend.

Usage: python scripts/smoke_e2e.py [api_base_url]
Default base: http://127.0.0.1:8000/api

Exercises the acceptance path over real HTTP (not TestClient): registration,
login, PDF upload with background processing, permission-aware retrieval with
citations, tenant isolation and admin audit access.
"""

import sys
import time
import uuid

import fitz
import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/api"
client = httpx.Client(base_url=BASE, timeout=60.0)
MARKER = "ZephyrQuasar confidential launch timeline"


def check(label, condition, extra=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}{(' — ' + str(extra)) if extra and not condition else ''}")
    if not condition:
        raise SystemExit(1)


def uniq(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def register(payload):
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    body["token"] = body["access_token"]
    return body


def hdr(token):
    return {"Authorization": f"Bearer {token}"}


def ask(token, question):
    response = client.post("/chat/ask", headers=hdr(token), json={"question": question})
    assert response.status_code == 200, f"ask failed: {response.status_code} {response.text[:300]}"
    return response.json()


def make_pdf(text):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def upload(token, filename, text):
    files = {"file": (filename, make_pdf(text), "application/pdf")}
    response = client.post("/documents/upload", headers=hdr(token), files=files)
    assert response.status_code == 201, response.text
    return response.json()


def wait_completed(token, document_id):
    for _ in range(120):
        body = client.get(f"/documents/{document_id}", headers=hdr(token)).json()
        if body.get("status") in ("COMPLETED", "FAILED"):
            return body
        time.sleep(0.25)
    return {"status": "TIMEOUT"}


def main():
    health = client.get("/health").json()
    check("health endpoint reports database ok", health["database"] is True)

    admin_a = register(
        {
            "email": f"{uniq('admin.a')}@example.com",
            "password": "Password123!",
            "full_name": "Org A Admin",
            "organization_name": uniq("SmokeOrgA"),
        }
    )
    login = client.post(
        "/auth/login",
        json={"email": admin_a["user"]["email"], "password": "Password123!"},
    )
    check("login issues token", login.status_code == 200)
    me = client.get("/auth/me", headers=hdr(admin_a["token"])).json()
    check("creator role is ADMIN", me["role"] == "ADMIN", me)

    doc = upload(
        admin_a["token"],
        "smoke-policy.pdf",
        f"Vacation policy grants 30 days of paid leave per year. Internal marker: {MARKER}.",
    )
    detail = wait_completed(admin_a["token"], doc["id"])
    check(
        "upload pipeline reaches COMPLETED",
        detail["status"] == "COMPLETED",
        detail.get("error_message"),
    )
    check("chunk count recorded", detail["chunk_count"] >= 1, detail.get("chunk_count"))

    perms = client.put(
        f"/documents/{doc['id']}/permissions",
        headers=hdr(admin_a["token"]),
        json={"permissions": [{"level": "org"}]},
    )
    check("permissions replaceable by admin", perms.status_code == 200)

    org = client.get("/organizations/current", headers=hdr(admin_a["token"])).json()
    invite = org["invite_code"]

    employee = register(
        {
            "email": f"{uniq('employee')}@example.com",
            "password": "Password123!",
            "full_name": "Org A Employee",
            "invite_code": invite,
        }
    )
    check("invite code joins org as EMPLOYEE", employee["user"]["role"] == "EMPLOYEE")

    upload_blocked = client.post(
        "/documents/upload",
        headers=hdr(employee["token"]),
        files={"file": ("x.pdf", b"%PDF-1.4 junk", "application/pdf")},
    )
    check("employee upload forbidden", upload_blocked.status_code == 403)

    ask_employee = ask(
        employee["token"],
        "How many days of paid vacation do employees get per year?",
    )
    cited_ids = {c["document_id"] for c in ask_employee["citations"]}
    check("RAG answer cites the permitted document", doc["id"] in cited_ids, cited_ids)
    check("answer states AI provider status honestly", ask_employee["ai_configured"] in (True, False))
    if ask_employee["ai_configured"]:
        lowered = ask_employee["answer"].lower()
        check(
            "generated answer comes from the live provider",
            "not configured" not in lowered
            and "provider failed" not in lowered
            and "provider error" not in lowered
            and len(ask_employee["answer"]) > 40,
            ask_employee["answer"][:120],
        )

    admin_b = register(
        {
            "email": f"{uniq('admin.b')}@example.com",
            "password": "Password123!",
            "full_name": "Org B Admin",
            "organization_name": uniq("SmokeOrgB"),
        }
    )
    doc_b = upload(
        admin_b["token"],
        "tenant-b-secret.pdf",
        f"Tenant B only marker: {MARKER} plus salary bands.",
    )
    wait_completed(admin_b["token"], doc_b["id"])

    foreign = client.get(f"/documents/{doc['id']}", headers=hdr(admin_b["token"]))
    check("cross-tenant document read is 404", foreign.status_code == 404)

    ask_b = ask(admin_b["token"], f"What is the {MARKER}?")
    leaked = any(c["document_id"] == doc["id"] for c in ask_b["citations"])
    check("cross-tenant retrieval returns no org-A citations", not leaked)

    org_c_admin = register(
        {
            "email": f"{uniq('admin.c')}@example.com",
            "password": "Password123!",
            "full_name": "Org C Admin",
            "organization_name": uniq("SmokeOrgC"),
        }
    )
    ask_c = ask(org_c_admin["token"], f"What is the {MARKER}?")
    check("empty tenant gets citations-free response", ask_c["citations"] == [])
    check(
        "answer for empty tenant is the explicit no-context message",
        "couldn't find sufficient information" in ask_c["answer"],
        ask_c["answer"][:80],
    )
    own = ask(admin_b["token"], f"What is the {MARKER}?")
    own_ids = {c["document_id"] for c in own["citations"]}
    check("owning tenant still retrieves its own document", doc_b["id"] in own_ids)

    convo = ask_employee["conversation_id"]
    detail_emp = client.get(f"/chat/conversations/{convo}", headers=hdr(employee["token"]))
    check("conversation owner can reopen history", detail_emp.status_code == 200)
    detail_b = client.get(f"/chat/conversations/{convo}", headers=hdr(admin_b["token"]))
    check("foreign conversation access is 404", detail_b.status_code == 404)

    audit_admin = client.get("/audit-logs", headers=hdr(admin_a["token"]))
    audit_emp = client.get("/audit-logs", headers=hdr(employee["token"]))
    check("audit logs admin-only", audit_admin.status_code == 200 and audit_emp.status_code == 403)
    events = {row["event_type"] for row in audit_admin.json()}
    check("audit records upload/login/question events",
          {"document.upload", "user.login", "chat.question"} <= events, events)

    stats = client.get("/documents/stats", headers=hdr(admin_a["token"])).json()
    check("dashboard stats endpoint returns counters", stats["total_documents"] >= 1, stats)

    print("\nSample generated answer (employee question):\n" + ask_employee["answer"][:600])
    print("\nE2E SMOKE RESULT: ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
