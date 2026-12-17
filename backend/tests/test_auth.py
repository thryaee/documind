from tests.helpers import auth, register_org, uniq


def test_register_creates_org_and_admin(client):
    account = register_org(client, "AuthOrg")
    assert account["user"]["role"] == "ADMIN"
    assert account["user"]["organization_name"].startswith("AuthOrg")


def test_login_and_me(client):
    account = register_org(client, "LoginOrg")
    email = account["user"]["email"]
    response = client.post(
        "/api/auth/login", json={"email": email, "password": "Password123!"}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]

    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["role"] == "ADMIN"


def test_login_wrong_password_rejected(client):
    account = register_org(client, "BadLoginOrg")
    response = client.post(
        "/api/auth/login",
        json={"email": account["user"]["email"], "password": "WrongPassword1!"},
    )
    assert response.status_code == 401


def test_duplicate_email_rejected(client):
    account = register_org(client, "DupOrg")
    response = client.post(
        "/api/auth/register",
        json={
            "email": account["user"]["email"],
            "password": "Password123!",
            "full_name": "Copycat",
            "organization_name": uniq("Other"),
        },
    )
    assert response.status_code == 409


def test_register_requires_org_or_invite(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{uniq('x')}@example.com",
            "password": "Password123!",
            "full_name": "No Org",
        },
    )
    assert response.status_code == 400


def test_invalid_invite_code(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{uniq('x')}@example.com",
            "password": "Password123!",
            "full_name": "No Invite",
            "invite_code": "does-not-exist",
        },
    )
    assert response.status_code == 404


def test_protected_endpoints_require_auth(client):
    for path in ("/api/auth/me", "/api/documents", "/api/chat/conversations", "/api/audit-logs"):
        assert client.get(path).status_code == 401
    response = client.post("/api/chat/ask", json={"question": "hello there"})
    assert response.status_code == 401


def test_short_password_rejected(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{uniq('x')}@example.com",
            "password": "short",
            "full_name": "Short Pw",
            "organization_name": uniq("ShortPwOrg"),
        },
    )
    assert response.status_code == 422
