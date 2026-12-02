from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app import main as main_module
from backend.app.main import app

client = TestClient(app)


def test_home_page_serves_built_customer_app(tmp_path, monkeypatch):
    index_file = tmp_path / "index.html"
    index_file.write_text("<html>Customer storefront</html>", encoding="utf-8")
    monkeypatch.setattr(main_module, "CUSTOMER_INDEX_FILE", index_file)

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Customer storefront" in response.text


def test_home_page_fallback_without_built_frontend(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, "CUSTOMER_INDEX_FILE", tmp_path / "missing-index.html")

    response = client.get("/")

    assert response.status_code == 200
    assert "Return Shield API is online" in response.text


def test_frontend_static_files_support_spa_routes(tmp_path):
    customer_dir = tmp_path / "customer"
    merchant_dir = tmp_path / "merchant"
    (customer_dir / "assets").mkdir(parents=True)
    (merchant_dir / "assets").mkdir(parents=True)
    (customer_dir / "index.html").write_text("<html>Customer app</html>", encoding="utf-8")
    (merchant_dir / "index.html").write_text("<html>Merchant app</html>", encoding="utf-8")
    (customer_dir / "assets" / "app.js").write_text("window.portal = 'customer';", encoding="utf-8")
    (merchant_dir / "assets" / "app.js").write_text("window.portal = 'merchant';", encoding="utf-8")

    frontend_app = FastAPI()
    frontend_app.mount(
        "/merchant",
        main_module.FrontendStaticFiles(directory=merchant_dir, html=True),
        name="merchant",
    )
    frontend_app.mount(
        "/",
        main_module.FrontendStaticFiles(directory=customer_dir, html=True),
        name="customer",
    )
    frontend_client = TestClient(frontend_app)

    customer_route = frontend_client.get("/products/42")
    customer_asset = frontend_client.get("/assets/app.js")
    merchant_route = frontend_client.get("/merchant/returns/42")
    merchant_asset = frontend_client.get("/merchant/assets/app.js")
    missing_asset = frontend_client.get("/assets/missing.js")
    missing_api_response = frontend_client.get("/api/v1/missing")

    assert customer_route.status_code == 200
    assert "Customer app" in customer_route.text
    assert customer_asset.text == "window.portal = 'customer';"
    assert merchant_route.status_code == 200
    assert "Merchant app" in merchant_route.text
    assert merchant_asset.text == "window.portal = 'merchant';"
    assert missing_asset.status_code == 404
    assert missing_api_response.status_code == 404


def test_root_health():
    """Verify that GET /health matches exact Phase 1 specification."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data == {
        "status": "ok",
        "service": "Return Shield API",
    }


def test_v1_health():
    """Verify that GET /api/v1/health responds with operational metadata."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "Return Shield API"
    assert data["version"] == "v1"


def test_readiness_reports_required_dependencies():
    response = client.get("/ready")
    data = response.json()

    assert response.status_code == 200
    assert data["status"] == "ready"
    assert data["checks"] == {
        "database": "available",
        "fraud_model": "available",
        "evidence_storage": "available",
    }
