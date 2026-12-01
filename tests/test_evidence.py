import io
from PIL import Image
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def get_auth_token(email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_valid_evidence_upload():
    token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token}"}

    image = io.BytesIO()
    Image.new("RGB", (32, 32), color=(200, 30, 30)).save(image, format="JPEG")
    image_content = image.getvalue()

    response = client.post(
        "/api/v1/returns/1/evidence",
        files={"file": ("damaged_earcup.jpg", image_content, "text/plain")},
        headers=headers,
    )
    assert response.status_code == 201
    evidence = response.json()
    assert evidence["return_request_id"] == 1
    assert evidence["file_name"] == "damaged_earcup.jpg"
    assert evidence["file_path"] == f"/api/v1/evidence/{evidence['id']}/file"
    assert evidence["mime_type"] == "image/jpeg"

    image_response = client.get(evidence["file_path"], headers=headers)
    assert image_response.status_code == 200
    assert image_response.content == image_content
    assert image_response.headers["content-type"] == "image/jpeg"
    assert image_response.headers["cache-control"] == "private, no-store"
    assert client.get(evidence["file_path"]).status_code in {401, 403}

    unrelated_token = get_auth_token("customer2@returnshield.com", "Customer123!")
    assert client.get(
        evidence["file_path"],
        headers={"Authorization": f"Bearer {unrelated_token}"},
    ).status_code == 403

    merchant_token = get_auth_token("merchant@returnshield.com", "Merchant123!")
    assert client.get(
        evidence["file_path"],
        headers={"Authorization": f"Bearer {merchant_token}"},
    ).status_code == 200

    # Verify return request details now includes this evidence file
    get_res = client.get("/api/v1/returns/1", headers=headers)
    assert get_res.status_code == 200
    assert len(get_res.json()["evidence_files"]) >= 1


def test_invalid_file_type_rejected():
    token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token}"}

    # Simulate disallowed file (.txt)
    fake_txt_content = b"This is a text file, not an image."
    file = io.BytesIO(fake_txt_content)

    response = client.post(
        "/api/v1/returns/1/evidence",
        files={"file": ("receipt.txt", file, "text/plain")},
        headers=headers,
    )
    assert response.status_code == 400
    assert "Invalid file type" in response.json()["detail"]


def test_invalid_image_content_rejected():
    token = get_auth_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/api/v1/returns/1/evidence",
        files={"file": ("not-an-image.jpg", b"not an image", "image/jpeg")},
        headers=headers,
    )
    assert response.status_code == 400
    assert "valid, readable JPEG or PNG" in response.json()["detail"]
