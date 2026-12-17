from tests.helpers import (
    ask,
    auth,
    register_org,
    set_permissions,
    upload_pdf,
    wait_for_document,
)


def test_cross_tenant_document_access_returns_404(client):
    org_a = register_org(client, "TenantA")
    org_b = register_org(client, "TenantB")
    doc = upload_pdf(
        client,
        org_a["token"],
        "tenant-a-secret.pdf",
        ["Tenant A confidential roadmap mentions project Phoenix."],
    )
    wait_for_document(client, org_a["token"], doc["id"])

    assert client.get(f"/api/documents/{doc['id']}", headers=auth(org_b["token"])).status_code == 404
    assert (
        client.delete(f"/api/documents/{doc['id']}", headers=auth(org_b["token"])).status_code == 404
    )
    assert (
        client.get(f"/api/documents/{doc['id']}/chunks", headers=auth(org_b["token"])).status_code
        == 404
    )
    response = client.put(
        f"/api/documents/{doc['id']}/permissions",
        headers=auth(org_b["token"]),
        json={"permissions": [{"level": "org"}]},
    )
    assert response.status_code == 404


def test_retrieval_never_returns_other_tenant_chunks(client):
    org_a = register_org(client, "RagTenantA")
    org_b = register_org(client, "RagTenantB")
    secret_marker = "ZephyrUltra confidential token beta release schedule"
    doc_b = upload_pdf(
        client,
        org_b["token"],
        "tenant-b-secrets.pdf",
        [f"Internal only: {secret_marker}. Launch happens in March."],
    )
    wait_for_document(client, org_b["token"], doc_b["id"])
    set_permissions(client, org_b["token"], doc_b["id"], [{"level": "org"}])

    response = ask(client, org_a["token"], f"Tell me about {secret_marker} and the March launch.")
    assert response["citations"] == []
    assert "couldn't find sufficient information" in response["answer"]

    # The owning tenant still retrieves its own content.
    own = ask(client, org_b["token"], f"Tell me about {secret_marker} and the March launch.")
    assert any(c["document_id"] == doc_b["id"] for c in own["citations"])


def test_conversations_are_tenant_and_user_scoped(client):
    org_a = register_org(client, "ChatTenantA")
    org_b = register_org(client, "ChatTenantB")
    answer = ask(client, org_a["token"], "What is the onboarding checklist?")
    conversation_id = answer["conversation_id"]

    assert (
        client.get(
            f"/api/chat/conversations/{conversation_id}", headers=auth(org_b["token"])
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/chat/conversations/{conversation_id}", headers=auth(org_b["token"])
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/chat/conversations", headers=auth(org_b["token"])).json()
        == []
    )


def test_document_listing_is_tenant_scoped(client):
    org_a = register_org(client, "ListTenantA")
    org_b = register_org(client, "ListTenantB")
    doc = upload_pdf(
        client,
        org_a["token"],
        "only-org-a.pdf",
        ["Document visible only to organization A members."],
    )
    wait_for_document(client, org_a["token"], doc["id"])

    listed_b = client.get("/api/documents", headers=auth(org_b["token"])).json()
    assert all(d["id"] != doc["id"] for d in listed_b)
    listed_a = client.get("/api/documents", headers=auth(org_a["token"])).json()
    assert any(d["id"] == doc["id"] for d in listed_a)
