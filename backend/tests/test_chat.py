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


def test_ask_flow_persists_messages_and_citations(client):
    admin = register_org(client, "ChatFlowOrg")
    invite = get_invite_code(client, admin["token"])
    employee = register_user_with_invite(client, invite, "Chat Employee")
    doc = upload_pdf(
        client,
        admin["token"],
        "leave-policy.pdf",
        ["Leave policy: employees receive 24 days of annual leave plus 10 sick days."],
    )
    wait_for_document(client, admin["token"], doc["id"])
    set_permissions(client, admin["token"], doc["id"], [{"level": "org"}])

    first = ask(client, employee["token"], "How many annual leave days do employees receive?")
    assert first["conversation_id"]
    assert any(c["document_id"] == doc["id"] for c in first["citations"])
    assert first["ai_configured"] is False
    assert "not configured" in first["answer"]

    second = ask(
        client,
        employee["token"],
        "And how many sick days?",
        conversation_id=first["conversation_id"],
    )
    assert second["conversation_id"] == first["conversation_id"]
    assert any(c["document_id"] == doc["id"] for c in second["citations"])

    detail = client.get(
        f"/api/chat/conversations/{first['conversation_id']}",
        headers=auth(employee["token"]),
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["message_count"] == 4
    roles = [m["role"] for m in body["messages"]]
    assert roles == ["user", "assistant", "user", "assistant"]
    assert body["messages"][1]["citations"]

    listed = client.get("/api/chat/conversations", headers=auth(employee["token"])).json()
    assert any(c["id"] == first["conversation_id"] for c in listed)


def test_conversation_privacy_within_organization(client):
    admin = register_org(client, "ChatPrivacyOrg")
    invite = get_invite_code(client, admin["token"])
    employee = register_user_with_invite(client, invite, "Private Employee")
    manager = register_user_with_invite(client, invite, "Private Manager")
    set_member_role(client, admin["token"], manager["user"]["email"], "MANAGER")

    result = ask(client, employee["token"], "What is the expense reimbursement window?")
    conversation_id = result["conversation_id"]

    # Another non-admin member cannot open someone else's conversation...
    assert (
        client.get(
            f"/api/chat/conversations/{conversation_id}", headers=auth(manager["token"])
        ).status_code
        == 404
    )
    # ...while the organization admin can (documented admin visibility).
    assert (
        client.get(
            f"/api/chat/conversations/{conversation_id}", headers=auth(admin["token"])
        ).status_code
        == 200
    )

    deleted = client.delete(
        f"/api/chat/conversations/{conversation_id}", headers=auth(employee["token"])
    )
    assert deleted.status_code == 200
    assert (
        client.get(
            f"/api/chat/conversations/{conversation_id}", headers=auth(employee["token"])
        ).status_code
        == 404
    )


def test_audit_log_requires_admin_and_records_events(client):
    admin = register_org(client, "AuditOrg")
    invite = get_invite_code(client, admin["token"])
    employee = register_user_with_invite(client, invite, "Audit Employee")
    manager = register_user_with_invite(client, invite, "Audit Manager")
    set_member_role(client, admin["token"], manager["user"]["email"], "MANAGER")

    assert client.get("/api/audit-logs", headers=auth(employee["token"])).status_code == 403
    assert client.get("/api/audit-logs", headers=auth(manager["token"])).status_code == 403

    login = client.post(
        "/api/auth/login",
        json={"email": admin["user"]["email"], "password": "Password123!"},
    )
    assert login.status_code == 200

    upload_pdf(client, admin["token"], "audited.pdf", ["Audited document body text."])
    ask(client, admin["token"], "What does the audited document contain?")

    logs = client.get("/api/audit-logs", headers=auth(admin["token"])).json()
    events = {entry["event_type"] for entry in logs}
    assert "user.login" in events
    assert "user.register" in events
    assert "document.upload" in events
    assert "chat.question" in events
    assert "member.role_changed" in events
    for entry in logs:
        assert "password" not in (entry["detail"] or "").lower()
