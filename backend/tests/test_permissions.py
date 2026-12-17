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


def _org_with_roles(client, label):
    admin = register_org(client, label)
    invite = get_invite_code(client, admin["token"])
    employee = register_user_with_invite(client, invite, "Employee A")
    manager = register_user_with_invite(client, invite, "Manager A")
    set_member_role(client, admin["token"], manager["user"]["email"], "MANAGER")
    return admin, manager, employee


def test_role_restricted_document_hidden_from_employee(client):
    admin, manager, employee = _org_with_roles(client, "RolePermOrg")
    doc = upload_pdf(
        client,
        admin["token"],
        "finance-salaries.pdf",
        ["Salary bands for managers are confidential and reviewed yearly."],
    )
    wait_for_document(client, admin["token"], doc["id"])
    set_permissions(client, admin["token"], doc["id"], [{"level": "role", "role": "MANAGER"}])

    listed = client.get("/api/documents", headers=auth(employee["token"])).json()
    assert all(d["id"] != doc["id"] for d in listed)
    assert client.get(f"/api/documents/{doc['id']}", headers=auth(employee["token"])).status_code == 403
    assert (
        client.get(f"/api/documents/{doc['id']}/chunks", headers=auth(employee["token"])).status_code
        == 403
    )
    response = ask(client, employee["token"], "What are the manager salary bands?")
    assert all(c["document_id"] != doc["id"] for c in response["citations"])
    assert "couldn't find sufficient information" in response["answer"]

    # Managers are covered by the role permission.
    manager_detail = client.get(f"/api/documents/{doc['id']}", headers=auth(manager["token"]))
    assert manager_detail.status_code == 200
    manager_answer = ask(client, manager["token"], "What are the manager salary bands?")
    assert any(c["document_id"] == doc["id"] for c in manager_answer["citations"])


def test_org_wide_permission_grants_employee_access(client):
    admin, manager, employee = _org_with_roles(client, "OrgPermOrg")
    doc = upload_pdf(
        client,
        manager["token"],
        "company-handbook.pdf",
        ["Remote work policy allows up to two remote days per week."],
    )
    wait_for_document(client, admin["token"], doc["id"])
    set_permissions(client, admin["token"], doc["id"], [{"level": "org"}])

    listed = client.get("/api/documents", headers=auth(employee["token"])).json()
    assert any(d["id"] == doc["id"] for d in listed)
    response = ask(client, employee["token"], "How many remote days are allowed per week?")
    assert any(c["document_id"] == doc["id"] for c in response["citations"])


def test_user_specific_permission_scoped_to_target_user(client):
    admin, manager, employee = _org_with_roles(client, "UserPermOrg")
    other = register_user_with_invite(client, get_invite_code(client, admin["token"]), "Employee B")
    doc = upload_pdf(
        client,
        admin["token"],
        "payroll-keys.pdf",
        ["The payroll signing key rotates each quarter on the first Monday."],
    )
    wait_for_document(client, admin["token"], doc["id"])
    set_permissions(
        client,
        admin["token"],
        doc["id"],
        [{"level": "user", "user_id": employee["user"]["id"]}],
    )

    assert (
        client.get(f"/api/documents/{doc['id']}", headers=auth(employee["token"])).status_code == 200
    )
    assert client.get(f"/api/documents/{doc['id']}", headers=auth(other["token"])).status_code == 403
    assert client.get(f"/api/documents/{doc['id']}", headers=auth(manager["token"])).status_code == 403
    response = ask(client, other["token"], "When does the payroll signing key rotate?")
    assert all(c["document_id"] != doc["id"] for c in response["citations"])


def test_non_admin_cannot_change_permissions(client):
    admin, manager, employee = _org_with_roles(client, "PermChangeOrg")
    doc = upload_pdf(
        client,
        admin["token"],
        "shared-notes.pdf",
        ["Meeting notes mention quarterly planning topics."],
    )
    wait_for_document(client, admin["token"], doc["id"])

    for actor in (manager, employee):
        response = client.put(
            f"/api/documents/{doc['id']}/permissions",
            headers=auth(actor["token"]),
            json={"permissions": [{"level": "org"}]},
        )
        assert response.status_code == 403


def test_permission_validation_rejects_bad_payloads(client):
    admin = register_org(client, "PermValidationOrg")
    doc = upload_pdf(
        client,
        admin["token"],
        "rules.pdf",
        ["Validation content for permission payload tests."],
    )
    wait_for_document(client, admin["token"], doc["id"])

    response = client.put(
        f"/api/documents/{doc['id']}/permissions",
        headers=auth(admin["token"]),
        json={"permissions": [{"level": "role", "role": "SUPERUSER"}]},
    )
    assert response.status_code == 422

    response = client.put(
        f"/api/documents/{doc['id']}/permissions",
        headers=auth(admin["token"]),
        json={"permissions": [{"level": "user", "user_id": None}]},
    )
    assert response.status_code == 422
