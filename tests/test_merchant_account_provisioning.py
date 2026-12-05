from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import create_access_token, get_password_hash, verify_password
from backend.app import main as main_module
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


def test_bootstrap_admin_is_created_once(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    User.__table__.create(engine)
    test_session = sessionmaker(bind=engine)
    email = f"bootstrap-admin-{uuid4().hex}@example.com"
    password = "temporary-admin-password-123"
    monkeypatch.setattr(main_module, "SessionLocal", test_session)
    monkeypatch.setattr(main_module.settings, "BOOTSTRAP_ADMIN_EMAIL", email)
    monkeypatch.setattr(main_module.settings, "BOOTSTRAP_ADMIN_PASSWORD", password)

    try:
        main_module._provision_bootstrap_admin()
        main_module._provision_bootstrap_admin()

        db = test_session()
        admins = db.query(User).filter(User.role == "admin").all()
        assert len(admins) == 1
        assert admins[0].email == email
        assert verify_password(password, admins[0].hashed_password)
        db.close()
    finally:
        engine.dispose()
