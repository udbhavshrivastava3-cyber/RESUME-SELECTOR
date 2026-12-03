"""Authentication flow tests."""
import uuid


def _register(client, **overrides):
    email = overrides.pop("email", f"auth-{uuid.uuid4().hex[:8]}@testmail.dev")
    payload = {
        "name": "Auth Tester",
        "email": email,
        "company": "Acme",
        "password": "password1",
        **overrides,
    }
    return client.post("/api/auth/register", json=payload), payload


def test_register_success(client):
    resp, payload = _register(client)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["token"]
    user = body["data"]["user"]
    assert user["email"] == payload["email"].lower()
    assert user["name"] == "Auth Tester"
    assert user["company"] == "Acme"
    assert user["initials"] == "AT"


def test_register_duplicate_email(client):
    resp, payload = _register(client)
    dup = client.post("/api/auth/register", json=payload)
    assert dup.status_code == 409


def test_register_validation(client):
    # Missing company + short password
    resp = client.post("/api/auth/register", json={
        "name": "X", "email": "bad-email", "company": "", "password": "123",
    })
    assert resp.status_code == 422


def test_login_success_json(client):
    resp, payload = _register(client)
    login = client.post("/api/auth/login", json={
        "email": payload["email"], "password": payload["password"], "rememberMe": True,
    })
    assert login.status_code == 200
    data = login.json()["data"]
    assert data["token"] and data["user"]["email"] == payload["email"].lower()


def test_login_wrong_password(client):
    resp, payload = _register(client)
    login = client.post("/api/auth/login", json={
        "email": payload["email"], "password": "totally-wrong",
    })
    assert login.status_code == 401
    assert login.json()["success"] is False


def test_login_oauth2_form(client):
    """Swagger 'Authorize' uses an OAuth2 form POST."""
    resp, payload = _register(client)
    login = client.post(
        "/api/auth/login",
        data={"username": payload["email"], "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["data"]["token"]


def test_me_requires_auth(anon_client):
    assert anon_client.get("/api/auth/me").status_code == 401


def test_me_returns_user(client, auth_headers):
    resp = client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["user"]["name"] == "Test Recruiter"


def test_update_profile(client, auth_headers):
    resp = client.put("/api/users/me", headers=auth_headers, json={"name": "Renamed Recruiter"})
    assert resp.status_code == 200
    assert resp.json()["data"]["user"]["name"] == "Renamed Recruiter"


def test_forgot_and_reset_password(client):
    resp, payload = _register(client)
    forgot = client.post("/api/auth/forgot-password", json={"email": payload["email"]})
    assert forgot.status_code == 200
    token = forgot.json()["data"].get("reset_token")
    assert token  # dev mode returns the token (no mailer)

    reset = client.post("/api/auth/reset-password", json={
        "token": token, "new_password": "NewPassword123",
    })
    assert reset.status_code == 200

    # Old password no longer works; new one does.
    assert client.post("/api/auth/login", json={
        "email": payload["email"], "password": payload["password"],
    }).status_code == 401
    assert client.post("/api/auth/login", json={
        "email": payload["email"], "password": "NewPassword123",
    }).status_code == 200


def test_logout(client, auth_headers):
    resp = client.post("/api/auth/logout")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
