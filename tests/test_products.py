from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_list_products():
    """Verify products list contains returnable and non-returnable items with policies."""
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 8

    # Verify returnable flags exist
    returnable = [p for p in products if p["is_returnable"] is True]
    non_returnable = [p for p in products if p["is_returnable"] is False]
    assert len(returnable) >= 4
    assert len(non_returnable) >= 4

    # Verify attributes
    for p in products:
        assert "id" in p
        assert "name" in p
        assert "price" in p
        assert "category" in p
        assert "return_window_days" in p
        assert "is_returnable" in p


def test_get_product_details():
    """Verify single product details retrieval."""
    response = client.get("/api/v1/products/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["name"] == "NeoTech Pro 5G Flagship"
    assert data["is_returnable"] is True


def test_get_invalid_product_id():
    """Verify 404 on non-existent product."""
    response = client.get("/api/v1/products/99999")
    assert response.status_code == 404
