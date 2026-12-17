import uuid

import fitz


def make_pdf(pages_texts):
    """Build a real PDF (PyMuPDF) containing the given page texts."""
    doc = fitz.open()
    for text in pages_texts:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def uniq(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def register_org(client, org_label="Acme"):
    """Register a brand new organization; the creator becomes its ADMIN."""
    email = f"{uniq('admin')}@example.com"
    payload = {
        "email": email,
        "password": "Password123!",
        "full_name": f"Admin {org_label}",
        "organization_name": uniq(org_label),
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "user": body["user"]}


def register_user_with_invite(client, invite_code, name="Member"):
    email = f"{uniq('user')}@example.com"
    payload = {
        "email": email,
        "password": "Password123!",
        "full_name": name,
        "invite_code": invite_code,
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "user": body["user"]}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def get_invite_code(client, admin_token):
    response = client.get("/api/organizations/current", headers=auth(admin_token))
    assert response.status_code == 200, response.text
    return response.json()["invite_code"]


def set_member_role(client, admin_token, member_email, role):
    response = client.get("/api/organizations/members", headers=auth(admin_token))
    assert response.status_code == 200, response.text
    target = next(m for m in response.json() if m["email"] == member_email)
    response = client.patch(
        f"/api/organizations/members/{target['membership_id']}",
        headers=auth(admin_token),
        json={"role": role},
    )
    assert response.status_code == 200, response.text
    return response.json()


def upload_pdf(client, token, filename, pages_texts, expected_status=201):
    data = make_pdf(pages_texts)
    response = client.post(
        "/api/documents/upload",
        headers=auth(token),
        files={"file": (filename, data, "application/pdf")},
    )
    assert response.status_code == expected_status, response.text
    return response.json()


def set_permissions(client, token, document_id, permissions, expected_status=200):
    response = client.put(
        f"/api/documents/{document_id}/permissions",
        headers=auth(token),
        json={"permissions": permissions},
    )
    assert response.status_code == expected_status, response.text
    return response.json() if expected_status == 200 else None


def ask(client, token, question, conversation_id=None):
    payload = {"question": question}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    response = client.post("/api/chat/ask", headers=auth(token), json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def wait_for_document(client, token, document_id, status="COMPLETED", attempts=50):
    import time

    for _ in range(attempts):
        response = client.get(f"/api/documents/{document_id}", headers=auth(token))
        assert response.status_code == 200, response.text
        if response.json()["status"] == status:
            return response.json()
        time.sleep(0.1)
    raise AssertionError(f"Document never reached status {status}")
