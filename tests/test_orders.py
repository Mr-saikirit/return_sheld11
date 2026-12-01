from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def get_auth_token(email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()["access_token"]


def test_customer_can_create_order():
    token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "items": [
            {"product_id": 2, "quantity": 2},
            {"product_id": 3, "quantity": 1},
        ]
    }
    response = client.post("/api/v1/orders", json=payload, headers=headers)
    assert response.status_code == 201
    order = response.json()
    assert order["order_number"].startswith("ORD-")
    assert len(order["items"]) == 2
    assert order["status"] == "DELIVERED"
    # total = 4999 * 2 + 2499 * 1 = 12497
    assert order["total_amount"] == 12497.0


def test_customer_view_own_orders():
    token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/v1/orders", headers=headers)
    assert response.status_code == 200
    orders = response.json()
    assert len(orders) >= 1
    for o in orders:
        assert "order_number" in o
        assert "items" in o


def test_customer_cannot_access_other_customer_order():
    # Customer 1 token
    token_1 = get_auth_token("customer@returnshield.com", "Customer123!")
    # Customer 2 token
    token_2 = get_auth_token("customer2@returnshield.com", "Customer123!")

    # Customer 2 creates an order
    res = client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": 1, "quantity": 1}]},
        headers={"Authorization": f"Bearer {token_2}"},
    )
    assert res.status_code == 201
    c2_order_id = res.json()["id"]

    # Customer 1 attempts to view Customer 2's order
    forbidden_res = client.get(
        f"/api/v1/orders/{c2_order_id}",
        headers={"Authorization": f"Bearer {token_1}"},
    )
    assert forbidden_res.status_code == 403


def test_unauthenticated_order_request_rejected():
    res = client.get("/api/v1/orders")
    assert res.status_code == 401
