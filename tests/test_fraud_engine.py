import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.fraud_engine.rules import evaluate_rules
from backend.app.fraud_engine.risk_scoring import calculate_risk_score
from backend.app.fraud_engine.explainability import generate_explanations
from backend.app.schemas.risk import RiskSignalDetail

client = TestClient(app)


def get_merchant_token() -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "merchant@returnshield.com", "password": "Merchant123!"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def get_customer_token() -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@returnshield.com", "password": "Customer123!"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


# ==============================================================================
# Unit Tests: Scenarios 1 - 6
# ==============================================================================

def test_scenario_1_clean_customer_low_risk():
    """Scenario 1: Normal customer with low return frequency, good history, valid evidence."""
    features = {
        "customer_id": 101,
        "total_orders": 10,
        "total_returns": 1,
        "return_ratio": 0.10,
        "returns_last_7d": 0,
        "returns_last_30d": 0,
        "refund_count": 0,
        "refund_ratio": 0.0,
        "is_returnable": True,
        "days_since_delivery": 5,
        "repeated_reason_count": 0,
        "current_reason": "Defective item",
        "evidence_count": 2,
    }
    signals = evaluate_rules(features)
    score, level, action = calculate_risk_score(signals)
    reasons = generate_explanations(signals, features)

    assert score == 0
    assert level == "LOW"
    assert action == "AUTO_APPROVE"
    assert len(signals) == 0
    assert "Clean customer profile" in reasons[0]


def test_scenario_2_velocity_spike_alone_does_not_trigger_high():
    """Scenario 2: Recent return velocity spike alone caps at 20 points, remaining in LOW tier."""
    features = {
        "customer_id": 102,
        "total_orders": 10,
        "total_returns": 3,
        "return_ratio": 0.15,  # Below ratio trigger
        "returns_last_7d": 3,  # Velocity spike! (+20)
        "returns_last_30d": 3,
        "refund_count": 0,
        "refund_ratio": 0.0,
        "is_returnable": True,
        "days_since_delivery": 4,
        "repeated_reason_count": 0,
        "current_reason": "Fit issue",
        "evidence_count": 1,
    }
    signals = evaluate_rules(features)
    score, level, action = calculate_risk_score(signals)

    assert score == 20
    assert level == "LOW"  # 20 <= 29 is LOW tier!
    assert action in ["STANDARD_REVIEW", "AUTO_APPROVE"]
    assert any(s.name == "RECENT_RETURN_VELOCITY" for s in signals)


def test_scenario_3_high_return_ratio_alone_does_not_trigger_high():
    """Scenario 3: High return ratio alone caps at 25 points, strictly in LOW tier (<30)."""
    features = {
        "customer_id": 103,
        "total_orders": 4,
        "total_returns": 2,
        "return_ratio": 0.50,  # Max return ratio trigger (+25)
        "returns_last_7d": 0,
        "returns_last_30d": 0,
        "refund_count": 0,
        "refund_ratio": 0.0,
        "is_returnable": True,
        "days_since_delivery": 7,
        "repeated_reason_count": 0,
        "current_reason": "Changed mind",
        "evidence_count": 1,
    }
    signals = evaluate_rules(features)
    score, level, action = calculate_risk_score(signals)

    assert score == 25
    assert level == "LOW"  # Single signal cannot exceed LOW (< 30)
    assert action == "STANDARD_REVIEW"


def test_scenario_4_compound_multi_signals_trigger_high_risk():
    """Scenario 4: Multiple compounding risk factors combine to trigger HIGH risk (>= 70)."""
    features = {
        "customer_id": 104,
        "total_orders": 6,
        "total_returns": 4,
        "return_ratio": 0.67,  # +25
        "returns_last_7d": 3,  # +20
        "returns_last_30d": 4,
        "refund_count": 3,
        "refund_ratio": 0.50,  # +18
        "repeated_reason_count": 3,  # +15
        "current_reason": "Item missing parts",
        "days_since_delivery": 0,  # +8
        "is_returnable": False,  # +10
        "evidence_count": 0,  # +5
    }
    signals = evaluate_rules(features)
    score, level, action = calculate_risk_score(signals)
    reasons = generate_explanations(signals, features)

    # 25 + 20 + 18 + 15 + 8 + 10 + 5 = 101 -> clamped to 100
    assert score == 100
    assert level == "HIGH"
    assert action == "MANUAL_REVIEW"
    assert len(signals) >= 5
    assert len(reasons) >= 5
    # Reasons must be ordered by contribution descending
    assert "return ratio" in reasons[0].lower() or "velocity" in reasons[0].lower()


def test_scenario_5_single_signal_guard_constraint():
    """
    CRITICAL CONSTRAINT TEST:
    Verify that EVERY single signal evaluated in total isolation produces a score < 30 (LOW tier).
    No single factor can unilaterally convict a customer as MEDIUM or HIGH risk.
    """
    signal_test_cases = [
        # 1. Max Return Ratio signal in isolation
        {"total_orders": 10, "return_ratio": 0.90, "is_returnable": True, "evidence_count": 1},
        # 2. Max Return Velocity in isolation
        {"returns_last_7d": 5, "is_returnable": True, "evidence_count": 1},
        # 3. Max Refund Frequency in isolation
        {"refund_count": 5, "refund_ratio": 0.80, "is_returnable": True, "evidence_count": 1},
        # 4. Max Repeated Reason in isolation
        {"repeated_reason_count": 6, "current_reason": "Damaged", "is_returnable": True, "evidence_count": 1},
        # 5. Immediate return timing in isolation
        {"days_since_delivery": 0, "is_returnable": True, "evidence_count": 1},
        # 6. Non-returnable product in isolation
        {"is_returnable": False, "evidence_count": 1},
        # 7. Zero evidence in isolation
        {"evidence_count": 0, "is_returnable": True},
    ]

    for idx, test_case in enumerate(signal_test_cases):
        signals = evaluate_rules(test_case)
        score, level, action = calculate_risk_score(signals)
        assert score < 30, f"Signal case {idx} scored {score} >= 30! Single signals must not exceed LOW tier."
        assert level == "LOW", f"Signal case {idx} produced level {level} instead of LOW."
        assert action in ["AUTO_APPROVE", "STANDARD_REVIEW"]


def test_scenario_6_deterministic_scoring():
    """Scenario 6: Determinism check — 100 repeated runs yield byte-for-byte identical results."""
    features = {
        "total_orders": 5,
        "total_returns": 2,
        "return_ratio": 0.40,  # +15
        "returns_last_7d": 1,
        "returns_last_30d": 2,  # +6
        "refund_count": 2,  # +10
        "refund_ratio": 0.40,
        "is_returnable": True,
        "days_since_delivery": 2,
        "repeated_reason_count": 2,  # +8
        "current_reason": "Wrong size",
        "evidence_count": 0,  # +5
    }
    # Expected sum: 15 + 6 + 10 + 8 + 5 = 44 (MEDIUM tier, ADDITIONAL_REVIEW)
    baseline_signals = evaluate_rules(features)
    baseline_score, baseline_level, baseline_action = calculate_risk_score(baseline_signals)
    baseline_reasons = generate_explanations(baseline_signals, features)

    assert baseline_score == 44
    assert baseline_level == "MEDIUM"
    assert baseline_action == "ADDITIONAL_REVIEW"

    for _ in range(100):
        signals = evaluate_rules(features)
        score, level, action = calculate_risk_score(signals)
        reasons = generate_explanations(signals, features)

        assert score == baseline_score
        assert level == baseline_level
        assert action == baseline_action
        assert reasons == baseline_reasons
        assert len(signals) == len(baseline_signals)


# ==============================================================================
# API Integration Tests
# ==============================================================================

def test_analyze_risk_endpoint():
    """Tests the POST /api/v1/returns/{return_id}/analyze-risk API endpoint."""
    merchant_token = get_merchant_token()
    headers = {"Authorization": f"Bearer {merchant_token}"}

    # Fetch return list to get an existing return ID
    list_res = client.get("/api/v1/returns", headers=headers)
    assert list_res.status_code == 200
    returns = list_res.json()
    assert len(returns) > 0
    target_return = returns[0]
    return_id = target_return["id"]

    # Call analyze-risk
    res = client.post(f"/api/v1/returns/{return_id}/analyze-risk", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["return_id"] == return_id
    assert "risk_score" in data
    assert 0 <= data["risk_score"] <= 100
    assert data["risk_level"] in ["LOW", "MEDIUM", "HIGH"]
    assert data["recommended_action"] in ["AUTO_APPROVE", "STANDARD_REVIEW", "ADDITIONAL_REVIEW", "MANUAL_REVIEW"]
    assert isinstance(data["reasons"], list)
    assert len(data["reasons"]) > 0
    assert isinstance(data["signals"], list)

    # Verify that subsequent GET /returns/{return_id} contains the populated risk assessment
    get_res = client.get(f"/api/v1/returns/{return_id}", headers=headers)
    assert get_res.status_code == 200
    fetched_data = get_res.json()
    assert fetched_data["risk_assessment"] is not None
    assert fetched_data["risk_assessment"]["risk_score"] == data["risk_score"]
    assert fetched_data["risk_assessment"]["risk_level"] == data["risk_level"]
