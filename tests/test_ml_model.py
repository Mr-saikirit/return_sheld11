"""
Test Suite: Phase 4 Machine Learning Risk Prediction.

Validates:
1. Model loads successfully
2. Model returns probability between 0 and 1
3. Deterministic predictions for identical inputs
4. Feature schema consistency with training schema
5. Combined score is bounded between 0 and 100
6. Rule score remains available alongside ML score
7. ML probability remains available in assessment
8. Final risk level and recommended action are generated correctly
9. Graceful fallback to rule-based scoring when ML is unavailable
10. API integration verification for /api/v1/returns/{return_id}/analyze-risk
"""

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.ml.feature_engineering import (
    FEATURE_COLUMNS,
    prepare_features_for_ml,
    sanitize_feature_dict,
)
from backend.app.ml.model_service import MLModelService, model_service
from backend.app.fraud_engine.risk_scoring import (
    calculate_combined_risk,
    calculate_risk_score,
    RULE_WEIGHT,
    ML_WEIGHT,
)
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


# Sample baseline features
SAMPLE_NORMAL_FEATURES = {
    "total_orders": 12,
    "total_returns": 1,
    "return_ratio": 0.083,
    "returns_last_7d": 0,
    "returns_last_30d": 0,
    "total_refunds": 0,
    "refund_ratio": 0.0,
    "repeated_reason_count": 0,
    "days_since_delivery": 6,
    "is_returnable": True,
    "evidence_count": 2,
    "previous_approved_returns": 1,
    "previous_rejected_returns": 0,
    "previous_refunds": 0,
}

SAMPLE_SUSPICIOUS_FEATURES = {
    "total_orders": 5,
    "total_returns": 4,
    "return_ratio": 0.80,
    "returns_last_7d": 3,
    "returns_last_30d": 4,
    "total_refunds": 3,
    "refund_ratio": 0.60,
    "repeated_reason_count": 3,
    "days_since_delivery": 0,
    "is_returnable": True,
    "evidence_count": 0,
    "previous_approved_returns": 1,
    "previous_rejected_returns": 2,
    "previous_refunds": 3,
}


def test_1_model_loads_successfully():
    """Test 1: Model artifact exists and loads successfully into memory."""
    assert model_service.load_model(force_reload=True) is True
    assert model_service.is_available() is True
    assert model_service._model is not None


def test_2_model_returns_probability_between_0_and_1():
    """Test 2: Model returns a float probability between 0.0 and 1.0."""
    prob_normal = model_service.predict_probability(SAMPLE_NORMAL_FEATURES)
    prob_suspicious = model_service.predict_probability(SAMPLE_SUSPICIOUS_FEATURES)

    assert prob_normal is not None
    assert isinstance(prob_normal, float)
    assert 0.0 <= prob_normal <= 1.0

    assert prob_suspicious is not None
    assert isinstance(prob_suspicious, float)
    assert 0.0 <= prob_suspicious <= 1.0

    # Suspicious pattern should yield significantly higher probability than normal
    assert prob_suspicious > prob_normal


def test_3_deterministic_predictions():
    """Test 3: Same input features produce deterministic prediction across multiple calls."""
    initial_prob = model_service.predict_probability(SAMPLE_SUSPICIOUS_FEATURES)
    for _ in range(25):
        repeat_prob = model_service.predict_probability(SAMPLE_SUSPICIOUS_FEATURES)
        assert repeat_prob == initial_prob


def test_4_feature_schema_matches_training_schema():
    """Test 4: Live feature schema matches saved training metadata and FEATURE_COLUMNS order."""
    metadata_path = Path("models/model_metadata.json")
    assert metadata_path.exists(), "models/model_metadata.json must exist"

    with open(metadata_path, "r") as f:
        meta = json.load(f)

    saved_features = meta.get("features", [])
    assert saved_features == FEATURE_COLUMNS, "Training features must match FEATURE_COLUMNS exactly"

    # Verify DataFrame generated for ML maintains column order
    df = prepare_features_for_ml(SAMPLE_NORMAL_FEATURES)
    assert list(df.columns) == FEATURE_COLUMNS


def test_5_combined_score_is_bounded_between_0_and_100():
    """Test 5: Combined score formula respects 0–100 clamping across extreme ranges."""
    test_cases = [
        (0, 0.0),
        (0, 1.0),
        (100, 0.0),
        (100, 1.0),
        (50, 0.50),
        (72, 0.84),
        (20, 0.12),
    ]
    for rule_score, ml_prob in test_cases:
        final_score, ml_score, ml_avail, level, action = calculate_combined_risk(
            rule_score=rule_score,
            ml_probability=ml_prob,
        )
        assert 0 <= final_score <= 100
        assert ml_avail is True
        if ml_prob is not None:
            expected = max(0, min(100, int(round((rule_score * RULE_WEIGHT) + (int(round(ml_prob * 100)) * ML_WEIGHT)))))
            assert final_score == expected


def test_6_rule_score_remains_available():
    """Test 6: Rule score is preserved and distinct from final combined score."""
    rule_score = 70
    ml_prob = 0.20
    final_score, ml_score, ml_avail, level, action = calculate_combined_risk(
        rule_score=rule_score,
        ml_probability=ml_prob,
    )
    # 70 * 0.7 + 20 * 0.3 = 49 + 6 = 55
    assert rule_score == 70
    assert ml_score == 20
    assert final_score == 55


def test_7_ml_probability_remains_available():
    """Test 7: ML probability is preserved in calculation outputs."""
    ml_prob = 0.8421
    final_score, ml_score, ml_avail, level, action = calculate_combined_risk(
        rule_score=50,
        ml_probability=ml_prob,
    )
    assert ml_score == 84
    assert ml_avail is True


def test_8_final_risk_level_generated_correctly():
    """Test 8: Final risk level boundaries (LOW <= 29, MEDIUM 30-69, HIGH >= 70)."""
    # Score 20 -> LOW
    _, _, _, level_low, act_low = calculate_combined_risk(rule_score=20, ml_probability=0.20)
    assert level_low == "LOW"

    # Score 55 -> MEDIUM
    _, _, _, level_med, act_med = calculate_combined_risk(rule_score=70, ml_probability=0.20)
    assert level_med == "MEDIUM"
    assert act_med == "ADDITIONAL_REVIEW"

    # Score 82 -> HIGH
    _, _, _, level_high, act_high = calculate_combined_risk(rule_score=80, ml_probability=0.86)
    assert level_high == "HIGH"
    assert act_high == "MANUAL_REVIEW"


def test_9_ml_model_unavailable_fallback():
    """Test 9: Graceful fallback to rule-based engine when ML model is unavailable."""
    # When ml_probability is None (e.g. model offline or failed)
    rule_score = 65
    final_score, ml_score, ml_avail, level, action = calculate_combined_risk(
        rule_score=rule_score,
        ml_probability=None,
    )

    assert ml_avail is False
    assert ml_score is None
    assert final_score == rule_score
    assert level == "MEDIUM"

    # Check fallback explanation
    reasons = generate_explanations(signals=[], ml_probability=None, ml_available=False)
    assert any("unavailable" in r.lower() for r in reasons)


def test_10_api_integration_risk_assessment_response():
    """Test 10: API endpoint returns enriched combined risk assessment with ML & rule scores."""
    token = get_merchant_token()
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch existing returns
    returns_res = client.get("/api/v1/returns", headers=headers)
    assert returns_res.status_code == 200
    returns = returns_res.json()
    assert len(returns) > 0
    target_return_id = returns[0]["id"]

    # Trigger analyze-risk endpoint
    res = client.post(f"/api/v1/returns/{target_return_id}/analyze-risk", headers=headers)
    assert res.status_code == 200
    data = res.json()

    # Verify all Phase 4 fields are present
    assert data["return_id"] == target_return_id
    assert "rule_score" in data
    assert "ml_probability" in data
    assert "ml_score" in data
    assert "final_risk_score" in data
    assert "risk_score" in data
    assert data["risk_score"] == data["final_risk_score"]
    assert "ml_available" in data
    assert data["risk_level"] in ["LOW", "MEDIUM", "HIGH"]
    assert isinstance(data["reasons"], list)
    assert len(data["reasons"]) > 0

    # If ML was available, verify ML reason narrative is included
    if data["ml_available"] and data["ml_probability"] is not None:
        assert any("machine-learning" in r.lower() for r in data["reasons"])
