def test_register_login_me_logout(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "A@Example.com", "password": "Password123", "full_name": "Ann"},
    )
    assert r.status_code == 201
    assert r.json()["email"] == "a@example.com"
    assert "password" not in r.text

    r = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "Password123"})
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    # token is revoked after logout
    r = client.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_duplicate_email_conflict(client):
    body = {"email": "dup@example.com", "password": "Password123", "full_name": "Dup"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    assert client.post("/api/v1/auth/register", json=body).status_code == 409


def test_weak_password_rejected(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "w@example.com", "password": "onlyletters", "full_name": "W"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "b@example.com", "password": "Password123", "full_name": "B"},
    )
    r = client.post("/api/v1/auth/login", json={"email": "b@example.com", "password": "nope12345"})
    assert r.status_code == 401


def test_protected_routes_require_token(client):
    assert client.get("/api/v1/projects").status_code == 401
    r = client.get("/api/v1/projects", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401
