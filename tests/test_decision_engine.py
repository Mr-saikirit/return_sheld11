import io
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app
from backend.app.decision_engine.constants import (
    ACTION_AUTO_APPROVE_RECOMMENDED,
    ACTION_STANDARD_REVIEW,
    ACTION_ADDITIONAL_REVIEW,
    ACTION_MANUAL_REVIEW,
    STATE_PENDING,
    STATE_UNDER_REVIEW,
    STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    STATE_APPROVED,
    STATE_REJECTED,
    STATE_ESCALATED,
)
from backend.app.decision_engine.recommendation import get_recommended_action
from backend.app.decision_engine.rules import (
    validate_state_transition,
    get_customer_safe_rejection_message,
)

client = TestClient(app)


def get_token(email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


# ---------------------------------------------------------------------------
# 1. Recommendation Logic Unit Tests
# ---------------------------------------------------------------------------

def test_recommendation_mapping_logic():
    # 0-15 -> AUTO_APPROVE_RECOMMENDED
    act, reason = get_recommended_action(risk_score=10, risk_level="LOW")
    assert act == ACTION_AUTO_APPROVE_RECOMMENDED
    assert "approval" in reason.lower()

    # 16-29 -> STANDARD_REVIEW
    act, reason = get_recommended_action(risk_score=22, risk_level="LOW")
    assert act == ACTION_STANDARD_REVIEW
    assert "standard" in reason.lower()

    # 30-69 -> ADDITIONAL_REVIEW
    act, reason = get_recommended_action(risk_score=45, risk_level="MEDIUM")
    assert act == ACTION_ADDITIONAL_REVIEW
    assert "additional" in reason.lower()

    # 70-100 -> MANUAL_REVIEW
    act, reason = get_recommended_action(risk_score=85, risk_level="HIGH")
    assert act == ACTION_MANUAL_REVIEW
    assert "manual review" in reason.lower()

    # High severity signal overrides low score
    act, reason = get_recommended_action(
        risk_score=12,
        risk_level="LOW",
        signals=[{"name": "Image Similarity Reuse", "severity": "HIGH"}],
    )
    assert act == ACTION_ADDITIONAL_REVIEW
    assert "adverse signals" in reason.lower()


# ---------------------------------------------------------------------------
# 2. State Machine Validation Unit Tests
# ---------------------------------------------------------------------------

def test_state_machine_transition_validation():
    # Valid transitions
    valid, _ = validate_state_transition(STATE_PENDING, STATE_UNDER_REVIEW)
    assert valid is True

    valid, _ = validate_state_transition(STATE_PENDING, STATE_APPROVED)
    assert valid is True

    valid, _ = validate_state_transition(STATE_UNDER_REVIEW, STATE_ADDITIONAL_EVIDENCE_REQUIRED)
    assert valid is True

    valid, _ = validate_state_transition(STATE_ADDITIONAL_EVIDENCE_REQUIRED, STATE_UNDER_REVIEW)
    assert valid is True

    valid, _ = validate_state_transition(STATE_ESCALATED, STATE_APPROVED)
    assert valid is True

    # Forbidden transitions from terminal states
    valid, err = validate_state_transition(STATE_APPROVED, STATE_REJECTED)
    assert valid is False
    assert "illegal state transition" in err.lower()

    valid, err = validate_state_transition(STATE_REJECTED, STATE_APPROVED)
    assert valid is False
    assert "terminal state" in err.lower()

    # Directly approving while awaiting evidence is disallowed
    valid, err = validate_state_transition(STATE_ADDITIONAL_EVIDENCE_REQUIRED, STATE_APPROVED)
    assert valid is False
    assert "illegal state transition" in err.lower()


def test_customer_safe_rejection_messages():
    # Standard preset message
    msg = get_customer_safe_rejection_message("RETURN_WINDOW_EXPIRED")
    assert "outside" in msg.lower()

    # Custom override preserves merchant's polite message
    custom = "The product serial tag was missing upon review."
    msg2 = get_customer_safe_rejection_message("PRODUCT_NON_RETURNABLE", custom)
    assert msg2 == custom


# ---------------------------------------------------------------------------
# 3. Helper to create a fresh return for API testing
# ---------------------------------------------------------------------------

def create_fresh_return() -> int:
    cust_token = get_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {cust_token}"}

    order_res = client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": 3, "quantity": 1}]},
        headers=headers,
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    ret_res = client.post(
        "/api/v1/returns",
        json={
            "order_id": order_id,
            "product_id": 3,
            "reason": "Damaged product",
            "reason_details": "Box was crushed during transit.",
        },
        headers=headers,
    )
    assert ret_res.status_code == 201
    return ret_res.json()["id"]


# ---------------------------------------------------------------------------
# 4. Merchant Operational Decision API Tests
# ---------------------------------------------------------------------------

def test_merchant_approve_return_flow():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    approve_res = client.post(
        f"/api/v1/returns/{ret_id}/approve",
        json={"merchant_note": "Customer claim verified by merchant."},
        headers=headers,
    )
    assert approve_res.status_code == 200
    data = approve_res.json()
    assert data["status"] == STATE_APPROVED
    assert data["refund_status"] == STATE_APPROVED
    assert data["merchant_decision"] is not None
    assert data["merchant_decision"]["decision"] == "APPROVED"
    assert data["merchant_decision"]["new_status"] == STATE_APPROVED

    # Re-approving or rejecting an already approved return raises HTTP 400
    reject_attempt = client.post(
        f"/api/v1/returns/{ret_id}/reject",
        json={"reason": "OTHER"},
        headers=headers,
    )
    assert reject_attempt.status_code == 400
    assert "illegal state transition" in reject_attempt.json()["detail"].lower()


def test_merchant_reject_return_flow():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    reject_res = client.post(
        f"/api/v1/returns/{ret_id}/reject",
        json={
            "reason": "POLICY_VIOLATION",
            "customer_message": "Item damage is inconsistent with transit handling.",
            "internal_note": "Packaging intact, internal damage appears user-inflicted.",
        },
        headers=headers,
    )
    assert reject_res.status_code == 200
    data = reject_res.json()
    assert data["status"] == STATE_REJECTED
    assert data["refund_status"] == STATE_REJECTED
    assert data["customer_message"] == "Item damage is inconsistent with transit handling."
    assert data["merchant_decision"]["decision"] == "REJECTED"


def test_merchant_request_evidence_flow():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    req_res = client.post(
        f"/api/v1/returns/{ret_id}/request-evidence",
        json={
            "instructions": "Please provide a clear photo of the serial number barcode and the damaged port.",
            "internal_note": "Image provided was too blurry to verify model number.",
        },
        headers=headers,
    )
    assert req_res.status_code == 200
    data = req_res.json()
    assert data["status"] == STATE_ADDITIONAL_EVIDENCE_REQUIRED
    assert "serial number barcode" in data["customer_message"]


def test_merchant_escalate_return_flow():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    esc_res = client.post(
        f"/api/v1/returns/{ret_id}/escalate",
        json={
            "reason": "HIGH_RISK_PATTERN",
            "internal_note": "Customer has 3 returns in last 7 days across high value items.",
        },
        headers=headers,
    )
    assert esc_res.status_code == 200
    data = esc_res.json()
    assert data["status"] == STATE_ESCALATED


def test_merchant_internal_notes_and_history():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    # Add confidential note
    note_res = client.post(
        f"/api/v1/returns/{ret_id}/notes",
        json={"note": "Investigated tracking number; delivery was signed by recipient."},
        headers=headers,
    )
    assert note_res.status_code == 201
    note_data = note_res.json()
    assert note_data["note"] == "Investigated tracking number; delivery was signed by recipient."

    # Fetch decision history
    hist_res = client.get(f"/api/v1/returns/{ret_id}/decision-history", headers=headers)
    assert hist_res.status_code == 200
    events = hist_res.json()
    assert len(events) >= 2  # RETURN_CREATED + NOTE_ADDED
    actions = [e["action"] for e in events]
    assert "RETURN_CREATED" in actions
    assert "NOTE_ADDED" in actions


# ---------------------------------------------------------------------------
# 5. Customer Isolation & Confidentiality Security Tests
# ---------------------------------------------------------------------------

def test_customer_isolation_and_security():
    ret_id = create_fresh_return()
    cust_token = get_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {cust_token}"}

    # Customer CANNOT approve
    res_approve = client.post(f"/api/v1/returns/{ret_id}/approve", json={}, headers=headers)
    assert res_approve.status_code == 403

    # Customer CANNOT reject
    res_reject = client.post(f"/api/v1/returns/{ret_id}/reject", json={"reason": "OTHER"}, headers=headers)
    assert res_reject.status_code == 403

    # Customer CANNOT request evidence
    res_req = client.post(
        f"/api/v1/returns/{ret_id}/request-evidence",
        json={"instructions": "Please provide proof."},
        headers=headers,
    )
    assert res_req.status_code == 403

    # Customer CANNOT escalate
    res_esc = client.post(
        f"/api/v1/returns/{ret_id}/escalate",
        json={"reason": "OTHER"},
        headers=headers,
    )
    assert res_esc.status_code == 403

    # Customer CANNOT add internal note
    res_note = client.post(
        f"/api/v1/returns/{ret_id}/notes",
        json={"note": "Trying to write internal note"},
        headers=headers,
    )
    assert res_note.status_code == 403

    # Customer CANNOT view decision audit history
    res_hist = client.get(f"/api/v1/returns/{ret_id}/decision-history", headers=headers)
    assert res_hist.status_code == 403

    # Customer GET /returns/{id} hides internal notes and audit trail
    # First, let merchant add a note and request evidence
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    merch_headers = {"Authorization": f"Bearer {merch_token}"}
    client.post(
        f"/api/v1/returns/{ret_id}/notes",
        json={"note": "Confidential internal fraud observation."},
        headers=merch_headers,
    )
    client.post(
        f"/api/v1/returns/{ret_id}/request-evidence",
        json={"instructions": "Please photograph the product power plug."},
        headers=merch_headers,
    )

    # Fetch return as customer
    cust_view = client.get(f"/api/v1/returns/{ret_id}", headers=headers)
    assert cust_view.status_code == 200
    data = cust_view.json()
    assert data["customer_message"] == "Please photograph the product power plug."
    # Confidential fields MUST be null/None for customers
    assert data.get("internal_notes") is None
    assert data.get("audit_trail") is None
    assert data.get("risk_assessment") is None


def test_evidence_reupload_advances_under_review():
    ret_id = create_fresh_return()
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    merch_headers = {"Authorization": f"Bearer {merch_token}"}

    # Merchant puts return in ADDITIONAL_EVIDENCE_REQUIRED
    client.post(
        f"/api/v1/returns/{ret_id}/request-evidence",
        json={"instructions": "Upload clear photo of defect."},
        headers=merch_headers,
    )

    # Customer uploads new evidence photo
    cust_token = get_token("customer@returnshield.com", "Customer123!")
    cust_headers = {"Authorization": f"Bearer {cust_token}"}
    image = io.BytesIO()
    Image.new("RGB", (32, 32), color=(200, 30, 30)).save(image, format="JPEG")
    file_payload = {"file": ("new_evidence.jpg", image.getvalue(), "image/jpeg")}
    upload_res = client.post(
        f"/api/v1/returns/{ret_id}/evidence",
        files=file_payload,
        headers=cust_headers,
    )
    assert upload_res.status_code == 201

    # Check that return status automatically advanced to UNDER_REVIEW
    get_res = client.get(f"/api/v1/returns/{ret_id}", headers=cust_headers)
    assert get_res.status_code == 200
    assert get_res.json()["status"] == STATE_UNDER_REVIEW
