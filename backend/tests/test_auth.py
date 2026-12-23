from fastapi.testclient import TestClient


def register(client: TestClient, email: str = "jane@example.com", password: str = "supersecret123") -> dict:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": password, "full_name": "Jane Doe"},
    )
    return response


def test_register_creates_user(client: TestClient) -> None:
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "jane@example.com"
    assert body["full_name"] == "Jane Doe"
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_email_rejected(client: TestClient) -> None:
    register(client)
    response = register(client)
    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "short@example.com", "password": "123"},
    )
    assert response.status_code == 422


def test_login_with_correct_credentials_returns_token(client: TestClient) -> None:
    register(client)
    response = client.post(
        "/auth/login",
        data={"username": "jane@example.com", "password": "supersecret123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_with_wrong_password_returns_401(client: TestClient) -> None:
    register(client)
    response = client.post(
        "/auth/login",
        data={"username": "jane@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_me_requires_valid_token(client: TestClient) -> None:
    register(client)
    login_response = client.post(
        "/auth/login",
        data={"username": "jane@example.com", "password": "supersecret123"},
    )
    token = login_response.json()["access_token"]

    authorized = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert authorized.status_code == 200
    assert authorized.json()["email"] == "jane@example.com"

    unauthorized = client.get("/auth/me")
    assert unauthorized.status_code == 401

    bad_token = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert bad_token.status_code == 401
