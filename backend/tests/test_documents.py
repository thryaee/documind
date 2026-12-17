import time

from tests.helpers import (
    ask,
    auth,
    get_invite_code,
    register_org,
    register_user_with_invite,
    set_member_role,
    set_permissions,
    upload_pdf,
    wait_for_document,
)


def _setup_org_with_roles(client, label):
    admin = register_org(client, label)
    invite = get_invite_code(client, admin["token"])
    employee = register_user_with_invite(client, invite, "Employee One")
    manager = register_user_with_invite(client, invite, "Manager One")
    set_member_role(client, admin["token"], manager["user"]["email"], "MANAGER")
    return admin, manager, employee


def test_employee_cannot_upload(client):
    admin, manager, employee = _setup_org_with_roles(client, "UploadRolesOrg")
    response = client.post(
        "/api/documents/upload",
        headers=auth(employee["token"]),
        files={"file": ("a.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert response.status_code == 403


def test_manager_and_admin_can_upload_and_pipeline_completes(client):
    admin, manager, _ = _setup_org_with_roles(client, "PipelineOrg")
    doc = upload_pdf(
        client,
        manager["token"],
        "policy-handbook.pdf",
        ["Vacation policy: every employee is granted 30 days of paid vacation per year."],
    )
    detail = wait_for_document(client, manager["token"], doc["id"])
    assert detail["status"] == "COMPLETED"
    assert detail["page_count"] == 1
    assert detail["chunk_count"] >= 1
    assert detail["owner_email"] == manager["user"]["email"]

    admin_docs = client.get("/api/documents", headers=auth(admin["token"])).json()
    assert any(d["id"] == doc["id"] for d in admin_docs)


def test_invalid_file_content_rejected(client):
    admin = register_org(client, "BadFileOrg")
    response = client.post(
        "/api/documents/upload",
        headers=auth(admin["token"]),
        files={"file": ("evil.pdf", b"this is not a pdf at all", "application/pdf")},
    )
    assert response.status_code == 400


def test_failed_document_is_not_marked_completed(client):
    admin = register_org(client, "BrokenPdfOrg")
    # Broken PDF body: header passes validation, extraction must record FAILED.
    payload = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + (b"\x00garbage-trailer-content" * 3)
    response = client.post(
        "/api/documents/upload",
        headers=auth(admin["token"]),
        files={"file": ("stub.pdf", payload, "application/pdf")},
    )
    assert response.status_code == 201
    doc_id = response.json()["id"]
    detail = {"status": None}
    for _ in range(60):
        detail = client.get(f"/api/documents/{doc_id}", headers=auth(admin["token"])).json()
        if detail["status"] in ("COMPLETED", "FAILED"):
            break
        time.sleep(0.1)
    assert detail["status"] == "FAILED"
    assert detail["error_message"]


def test_deleted_document_chunks_not_retrievable(client):
    admin, manager, employee = _setup_org_with_roles(client, "DeleteChunkOrg")
    doc = upload_pdf(
        client,
        admin["token"],
        "hr-benefits.pdf",
        ["Benefits: dental insurance covers two cleanings per year."],
    )
    wait_for_document(client, admin["token"], doc["id"])
    set_permissions(client, admin["token"], doc["id"], [{"level": "org"}])
    first = ask(client, employee["token"], "What does dental insurance cover per year?")
    assert any(c["document_id"] == doc["id"] for c in first["citations"])

    deleted = client.delete(f"/api/documents/{doc['id']}", headers=auth(admin["token"]))
    assert deleted.status_code == 200
    assert client.get(f"/api/documents/{doc['id']}", headers=auth(admin["token"])).status_code == 404

    second = ask(client, employee["token"], "What does dental insurance cover per year?")
    assert second["citations"] == []
    assert "couldn't find sufficient information" in second["answer"]
