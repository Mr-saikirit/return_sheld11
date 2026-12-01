from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def get_auth_token(email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_valid_return_creation():
    token_1 = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token_1}"}

    # Order a fresh returnable product
    order_res = client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": 3, "quantity": 1}]},  # Backpack (returnable, 30 days)
        headers=headers,
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    # Submit return
    return_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": order_id,
            "product_id": 3,
            "reason": "Changed mind",
            "reason_details": "Color is different than expected.",
        },
        headers=headers,
    )
    assert return_res.status_code == 201
    data = return_res.json()
    assert data["return_reference"].startswith("RET-")
    assert data["status"] == "PENDING"
    assert data["refund_status"] == "PENDING"
    assert data["refund_amount"] == 2499.0


def test_non_returnable_product_rejected():
    token_1 = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token_1}"}

    # Order a non-returnable product (Product 5: Custom Monogram Leather Wallet)
    order_res = client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": 5, "quantity": 1}]},
        headers=headers,
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    # Attempt to request return on non-returnable item
    return_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": order_id,
            "product_id": 5,
            "reason": "Changed mind",
            "reason_details": "Don't want it anymore.",
        },
        headers=headers,
    )
    assert return_res.status_code == 400
    assert "NON-RETURNABLE" in return_res.json()["detail"]


def test_expired_return_window_rejected():
    token_1 = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token_1}"}

    # Order 3 was seeded with delivered_at = 45 days ago (Product 4 has a 15-day return window)
    return_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": 3,
            "product_id": 4,
            "reason": "Size/fit issue",
            "reason_details": "Shoes are too tight.",
        },
        headers=headers,
    )
    assert return_res.status_code == 400
    assert "expired" in return_res.json()["detail"].lower()


def test_wrong_customer_rejected():
    token_2 = get_auth_token("customer2@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token_2}"}

    # Customer 2 attempts to return item from Order 1 (which belongs to Customer 1)
    return_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": 1,
            "product_id": 2,
            "reason": "Defective product",
            "reason_details": "Doesn't work",
        },
        headers=headers,
    )
    assert return_res.status_code == 403


def test_duplicate_return_rejected():
    token_1 = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token_1}"}

    # Order 1, Product 2 already has RET-2026-0001 submitted during seeding
    return_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": 1,
            "product_id": 2,
            "reason": "Defective product",
            "reason_details": "Duplicate submission attempt",
        },
        headers=headers,
    )
    assert return_res.status_code == 400
    assert "already been submitted" in return_res.json()["detail"]


def test_merchant_can_list_and_update_status():
    merchant_token = get_auth_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merchant_token}"}

    # Merchant lists all returns
    list_res = client.get("/api/v1/returns", headers=headers)
    assert list_res.status_code == 200
    returns = list_res.json()
    assert len(returns) >= 2

    # Merchant updates status of return 1
    patch_res = client.patch(
        "/api/v1/returns/1/status",
        json={"status": "APPROVED", "refund_status": "APPROVED"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["status"] == "APPROVED"
    assert updated["refund_status"] == "APPROVED"


def test_customer_cannot_update_return_status():
    customer_token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {customer_token}"}

    patch_res = client.patch(
        "/api/v1/returns/1/status",
        json={"status": "APPROVED"},
        headers=headers,
    )
    assert patch_res.status_code == 403
