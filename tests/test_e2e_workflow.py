import io
from fastapi.testclient import TestClient
from PIL import Image
from backend.app.main import app

client = TestClient(app)


def test_complete_phase2_flow():
    """
    End-to-end verification of Phase 2 workflow:
    Customer logs in -> Views products -> Places order -> Views orders ->
    Requests return for eligible item -> Uploads evidence ->
    Merchant logs in -> Views return queue -> Opens details -> Updates status.
    """
    # 1. Customer logs in
    cust_res = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@returnshield.com", "password": "Customer123!"},
    )
    assert cust_res.status_code == 200
    cust_token = cust_res.json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_token}"}

    # 2. Customer views catalog
    prods_res = client.get("/api/v1/products")
    assert prods_res.status_code == 200
    products = prods_res.json()
    assert len(products) >= 8

    # 3. Customer places an order for a returnable item (Product 2: Headphones)
    order_res = client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": 2, "quantity": 1}]},
        headers=cust_headers,
    )
    assert order_res.status_code == 201
    order = order_res.json()
    order_id = order["id"]

    # 4. Customer verifies order in their history
    orders_res = client.get("/api/v1/orders", headers=cust_headers)
    assert orders_res.status_code == 200
    assert any(o["id"] == order_id for o in orders_res.json())

    # 5. Customer initiates return request for the product
    ret_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": order_id,
            "product_id": 2,
            "reason": "Defective product",
            "reason_details": "Left headphone stopped working after 30 minutes.",
        },
        headers=cust_headers,
    )
    assert ret_res.status_code == 201
    claim = ret_res.json()
    claim_id = claim["id"]
    return_ref = claim["return_reference"]
    assert return_ref.startswith("RET-")

    # 6. Customer uploads photo evidence
    fake_jpeg = io.BytesIO()
    Image.new("RGB", (32, 32), color=(200, 30, 30)).save(fake_jpeg, format="JPEG")
    fake_jpeg.seek(0)
    ev_res = client.post(
        f"/api/v1/returns/{claim_id}/evidence",
        files={"file": ("unboxing_proof.jpg", fake_jpeg, "image/jpeg")},
        headers=cust_headers,
    )
    assert ev_res.status_code == 201
    assert ev_res.json()["return_request_id"] == claim_id

    # 7. Merchant logs in
    merch_res = client.post(
        "/api/v1/auth/login",
        json={"email": "merchant@returnshield.com", "password": "Merchant123!"},
    )
    assert merch_res.status_code == 200
    merch_token = merch_res.json()["access_token"]
    merch_headers = {"Authorization": f"Bearer {merch_token}"}

    # 8. Merchant sees the return request in the incoming claims queue
    queue_res = client.get("/api/v1/returns", headers=merch_headers)
    assert queue_res.status_code == 200
    all_claims = queue_res.json()
    matching_claim = next((r for r in all_claims if r["id"] == claim_id), None)
    assert matching_claim is not None
    assert matching_claim["return_reference"] == return_ref

    # 9. Merchant inspects return details and verifies attached evidence
    detail_res = client.get(f"/api/v1/returns/{claim_id}", headers=merch_headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["evidence_files"]) == 1
    assert detail["evidence_files"][0]["file_name"] == "unboxing_proof.jpg"

    # 10. Merchant updates return claim status to APPROVED
    patch_res = client.patch(
        f"/api/v1/returns/{claim_id}/status",
        json={"status": "APPROVED", "refund_status": "APPROVED"},
        headers=merch_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "APPROVED"

    # 11. Customer views their returns and observes the approved state
    cust_returns_res = client.get("/api/v1/returns", headers=cust_headers)
    assert cust_returns_res.status_code == 200
    customer_view = next(r for r in cust_returns_res.json() if r["id"] == claim_id)
    assert customer_view["status"] == "APPROVED"
