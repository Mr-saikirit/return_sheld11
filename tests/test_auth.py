from uuid import uuid4
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    decode_access_token,
)
from backend.app.core.config import settings

client = TestClient(app)


def test_password_hashing():
    raw = "supersecret123"
    hashed = get_password_hash(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("wrongpassword", hashed) is False


def test_jwt_token_cycle():
    subject = "user_42"
    token = create_access_token(subject=subject, claims={"email": "test@example.com", "role": "customer"})
    payload = decode_access_token(token)
    assert payload["sub"] == subject
    assert payload["email"] == "test@example.com"
    assert payload["role"] == "customer"


def test_register_and_login_flow():
    email = "phase1_test_user@example.com"
    password = "securePassword123"

    # Register
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Test Customer",
        "role": "customer",
    })
    # If already exists from previous run, it's 400, else 201
    assert reg_res.status_code in [201, 400]

    # Login
    login_res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password,
    })
    assert login_res.status_code == 200
    data = login_res.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

    # Access /me
    token = data["access_token"]
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == email
    assert me_data["role"] == "customer"


def test_public_registration_cannot_create_admin():
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"admin-{uuid4().hex}@example.com",
            "password": "securePassword123",
            "full_name": "Unprovisioned Admin",
            "role": "admin",
        },
    )

    assert response.status_code == 403


def test_public_merchant_registration_remains_disabled(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MERCHANT_REGISTRATION", False)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"merchant-{uuid4().hex}@example.com",
            "password": "securePassword123",
            "full_name": "Unprovisioned Merchant",
            "role": "merchant",
        },
    )

    assert response.status_code == 403
