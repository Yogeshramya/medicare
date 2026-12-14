"""Authentication, security, and database failure handling tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure

from database import get_db
from main import create_app
from tests.conftest import register_and_get_headers


def test_register_login_and_bcrypt_hashing(client: TestClient, db) -> None:
    headers, auth_data = register_and_get_headers(client, email="alice@example.com")
    assert auth_data["user"]["email"] == "alice@example.com"
    assert auth_data["default_patient_id"]

    # Password must never be stored in plaintext
    user_doc = db.users.find_one({"email": "alice@example.com"})
    assert user_doc is not None
    assert user_doc["password_hash"] != "SecurePass1"
    assert user_doc["password_hash"].startswith("$2")

    # Login with valid credentials
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "ALICE@example.com", "password": "SecurePass1"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["access_token"]

    # Me endpoint works
    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["full_name"] == "Test User"


def test_duplicate_email_prevented(client: TestClient) -> None:
    register_and_get_headers(client, email="dup@example.com")
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Another Person",
            "email": "DUP@example.com",
            "phone": "+919999999999",
            "password": "SecurePass1",
            "confirm_password": "SecurePass1",
        },
    )
    assert resp.status_code == 409
    assert "already exists" in resp.json()["detail"].lower()


def test_invalid_registration_and_login_inputs(client: TestClient) -> None:
    # Mismatched passwords
    bad_pw = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User",
            "email": "bad@example.com",
            "phone": "+919876543210",
            "password": "SecurePass1",
            "confirm_password": "DifferentPass1",
        },
    )
    assert bad_pw.status_code == 422

    # Weak password
    weak_pw = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User",
            "email": "weak@example.com",
            "phone": "+919876543210",
            "password": "onlyletters",
            "confirm_password": "onlyletters",
        },
    )
    assert weak_pw.status_code == 422

    # Wrong login password
    register_and_get_headers(client, email="real@example.com")
    wrong_login = client.post(
        "/api/v1/auth/login",
        json={"email": "real@example.com", "password": "WrongPassword1"},
    )
    assert wrong_login.status_code == 401


def test_change_password_and_delete_account(client: TestClient, db) -> None:
    headers, _ = register_and_get_headers(client, email="delete_me@example.com")

    cp_resp = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "SecurePass1",
            "new_password": "NewSecurePass2",
            "confirm_new_password": "NewSecurePass2",
        },
    )
    assert cp_resp.status_code == 200

    # Old password fails, new works
    assert client.post("/api/v1/auth/login", json={"email": "delete_me@example.com", "password": "SecurePass1"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "delete_me@example.com", "password": "NewSecurePass2"}).status_code == 200

    # Delete account permanently
    del_resp = client.post(
        "/api/v1/auth/delete-account",
        headers=headers,
        json={"password": "NewSecurePass2", "confirmation_text": "DELETE"},
    )
    assert del_resp.status_code == 200
    assert db.users.count_documents({"email": "delete_me@example.com"}) == 0
    assert db.patients.count_documents({}) == 0


def test_database_disconnection_graceful_503() -> None:
    app = create_app(use_lifespan=False)

    def broken_db():
        raise ConnectionFailure("Simulated MongoDB outage")

    app.dependency_overrides[get_db] = broken_db
    with TestClient(app, raise_server_exceptions=False) as tc:
        resp = tc.post("/api/v1/auth/login", json={"email": "a@b.com", "password": "Password1"})
        assert resp.status_code == 503
        assert "unavailable" in resp.json()["detail"].lower()
    app.dependency_overrides.clear()
