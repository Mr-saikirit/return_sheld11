from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token, get_password_hash
from backend.app.main import app
from backend.app.database.session import SessionLocal
from backend.app.models.user import MerchantProfile, User


client = TestClient(app)


def _create_user(role):
    db = SessionLocal()
    user = User(
        email=f"{role}-{uuid4().hex}@example.com",
        hashed_password=get_password_hash("test-only-password"),
        full_name=f"Test {role.title()}",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id, create_access_token(subject=str(user_id))


def test_merchant_accounts_require_admin_and_create_a_merchant_profile():
    admin_id, admin_token = _create_user("admin")
    customer_id, customer_token = _create_user("customer")
    merchant_id = None
    payload = {
        "email": f"new-merchant-{uuid4().hex}@example.com",
        "password": "a-strong-merchant-password",
        "full_name": "New Merchant",
        "store_name": "New Merchant Store",
    }

    try:
        unauthenticated = client.post("/api/v1/auth/merchants", json=payload)
        non_admin = client.post(
            "/api/v1/auth/merchants",
            json=payload,
            headers={"Authorization": f"Bearer {customer_token}"},
        )
        created = client.post(
            "/api/v1/auth/merchants",
            json=payload,
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert unauthenticated.status_code == 401
        assert non_admin.status_code == 403
        assert created.status_code == 201
        assert created.json()["role"] == "merchant"
        merchant_id = created.json()["id"]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": payload["email"], "password": payload["password"]},
        )
        assert login.status_code == 200

        db = SessionLocal()
        profile = (
            db.query(MerchantProfile)
            .filter(MerchantProfile.user_id == merchant_id)
            .first()
        )
        assert profile is not None
        assert profile.store_name == "New Merchant Store"
        db.close()
    finally:
        db = SessionLocal()
        user_ids = [admin_id, customer_id]
        if merchant_id is not None:
            user_ids.append(merchant_id)
        db.query(MerchantProfile).filter(
            MerchantProfile.user_id.in_(user_ids)
        ).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()
