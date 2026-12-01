import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def get_token(email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


# ---------------------------------------------------------------------------
# 1. Executive KPI Overview Tests
# ---------------------------------------------------------------------------

def test_analytics_overview_metrics():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/overview?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "total_returns" in data
    assert "current" in data["total_returns"]
    assert "suspicious_returns" in data
    assert "high_risk_returns" in data
    assert "return_rate_pct" in data
    assert "pending_review_count" in data
    assert "approved_count" in data
    assert "rejected_count" in data
    assert "suspicious_refund_value" in data
    assert "total_requested_refund_value" in data
    assert "total_approved_refund_value" in data

    # Verify metric values are numeric and >= 0
    assert data["total_returns"]["current"] >= 0
    assert data["pending_review_count"] >= 0


# ---------------------------------------------------------------------------
# 2. Return Trends Time-Series Tests
# ---------------------------------------------------------------------------

def test_analytics_returns_trend():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/returns-trend?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "points" in data
    assert "total_points" in data
    assert isinstance(data["points"], list)

    if len(data["points"]) > 0:
        point = data["points"][0]
        assert "date" in point
        assert "total_returns" in point
        assert "suspicious_returns" in point
        assert "high_risk_returns" in point


# ---------------------------------------------------------------------------
# 3. Risk Distribution Tests
# ---------------------------------------------------------------------------

def test_analytics_risk_distribution():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/risk-distribution?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "tiers" in data
    assert len(data["tiers"]) == 3
    tiers_map = {t["tier"]: t for t in data["tiers"]}
    assert "LOW" in tiers_map
    assert "MEDIUM" in tiers_map
    assert "HIGH" in tiers_map

    # If evaluated returns exist, percentages should sum to approximately 100%
    if data["total_evaluated"] > 0:
        pct_sum = sum(t["percentage"] for t in data["tiers"])
        assert 99.0 <= pct_sum <= 101.0


# ---------------------------------------------------------------------------
# 4. Return Reasons Analysis Tests
# ---------------------------------------------------------------------------

def test_analytics_return_reasons():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/return-reasons?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "reasons" in data
    assert "total_claims" in data
    if len(data["reasons"]) > 0:
        first = data["reasons"][0]
        assert "reason" in first
        assert "claims_count" in first
        assert "percentage_of_total" in first
        assert "suspicious_count" in first
        assert "suspicious_concentration_pct" in first


# ---------------------------------------------------------------------------
# 5. Product Risk Insights Tests
# ---------------------------------------------------------------------------

def test_analytics_product_insights():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/products?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "products" in data
    assert data["total_products"] > 0
    p = data["products"][0]
    assert "product_id" in p
    assert "product_name" in p
    assert "sku" in p
    assert "orders_count" in p
    assert "returns_count" in p
    assert "return_rate_pct" in p
    assert "high_risk_returns" in p
    assert "attention_flag" in p


# ---------------------------------------------------------------------------
# 6. Customer Risk Patterns Tests (Merchant Only)
# ---------------------------------------------------------------------------

def test_analytics_customer_patterns():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    # Sort by returns
    res = client.get("/api/v1/analytics/customers?time_range=all&sort_by=returns", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "customers" in data
    assert data["total_customers"] > 0
    cust = data["customers"][0]
    assert "user_id" in cust
    assert "customer_name" in cust
    assert "customer_email" in cust
    assert "total_orders" in cust
    assert "total_returns" in cust
    assert "return_ratio_pct" in cust
    assert "trust_score" in cust

    # Sort by return_ratio
    res_ratio = client.get("/api/v1/analytics/customers?time_range=all&sort_by=return_ratio", headers=headers)
    assert res_ratio.status_code == 200

    # Sort by refund_value
    res_val = client.get("/api/v1/analytics/customers?time_range=all&sort_by=refund_value", headers=headers)
    assert res_val.status_code == 200


# ---------------------------------------------------------------------------
# 7. Evidence Intelligence Heuristics Tests
# ---------------------------------------------------------------------------

def test_analytics_evidence_insights():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/evidence?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "total_evidence_analyzed" in data
    assert "poor_quality_count" in data
    assert "poor_quality_pct" in data
    assert "duplicate_match_count" in data
    assert "duplicate_match_pct" in data
    assert "low_similarity_count" in data
    assert "possible_damage_count" in data
    assert "avg_consistency_score" in data


# ---------------------------------------------------------------------------
# 8. Decision Analytics & Risk-vs-Decision Matrix Tests
# ---------------------------------------------------------------------------

def test_analytics_decision_outcomes():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/decisions?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "total_returns" in data
    assert "decided_returns" in data
    assert "approved" in data
    assert "rejected" in data
    assert "escalated" in data
    assert "approval_rate_pct" in data
    assert "rejection_rate_pct" in data


def test_analytics_risk_vs_decision_matrix():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/risk-vs-decision?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "rows" in data
    assert len(data["rows"]) == 3
    matrix_map = {r["risk_level"]: r for r in data["rows"]}
    assert "LOW" in matrix_map
    assert "MEDIUM" in matrix_map
    assert "HIGH" in matrix_map
    for row in data["rows"]:
        assert "approved" in row
        assert "rejected" in row
        assert "escalated" in row
        assert "pending_or_review" in row


# ---------------------------------------------------------------------------
# 9. Financial Metrics Tests
# ---------------------------------------------------------------------------

def test_analytics_financial_metrics():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/financial?time_range=all", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "total_requested_refund" in data
    assert "total_approved_refund" in data
    assert "total_rejected_refund" in data
    assert "suspicious_refund_value" in data
    assert "avoided_refund_value" in data
    assert "avg_refund_amount" in data
    assert "avg_high_risk_refund_amount" in data


# ---------------------------------------------------------------------------
# 10. Needs Attention Alerts Tests
# ---------------------------------------------------------------------------

def test_analytics_attention_alerts():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    res = client.get("/api/v1/analytics/alerts", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "alerts" in data
    assert "critical_count" in data
    assert "warning_count" in data
    assert "info_count" in data
    for a in data["alerts"]:
        assert a["severity"] in ["CRITICAL", "WARNING", "INFO"]
        assert "title" in a
        assert "message" in a


# ---------------------------------------------------------------------------
# 11. Security & Customer Isolation Tests
# ---------------------------------------------------------------------------

def test_customer_forbidden_from_all_analytics():
    cust_token = get_token("customer@returnshield.com", "Customer123!")
    headers = {"Authorization": f"Bearer {cust_token}"}

    endpoints = [
        "/api/v1/analytics/overview",
        "/api/v1/analytics/returns-trend",
        "/api/v1/analytics/risk-distribution",
        "/api/v1/analytics/return-reasons",
        "/api/v1/analytics/products",
        "/api/v1/analytics/customers",
        "/api/v1/analytics/evidence",
        "/api/v1/analytics/decisions",
        "/api/v1/analytics/risk-vs-decision",
        "/api/v1/analytics/financial",
        "/api/v1/analytics/alerts",
    ]

    for ep in endpoints:
        res = client.get(ep, headers=headers)
        assert res.status_code == 403
        assert "forbidden" in res.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 12. Empty Date Range Resilience Tests
# ---------------------------------------------------------------------------

def test_analytics_empty_date_range_resilience():
    merch_token = get_token("merchant@returnshield.com", "Merchant123!")
    headers = {"Authorization": f"Bearer {merch_token}"}

    # Far future date range with zero records
    future_start = "2099-01-01T00:00:00"
    future_end = "2099-01-02T00:00:00"
    params = f"start_date={future_start}&end_date={future_end}"

    # Overview
    res = client.get(f"/api/v1/analytics/overview?{params}", headers=headers)
    assert res.status_code == 200
    assert res.json()["total_returns"]["current"] == 0

    # Trends
    res_t = client.get(f"/api/v1/analytics/returns-trend?{params}", headers=headers)
    assert res_t.status_code == 200
    assert len(res_t.json()["points"]) == 0

    # Risk Distribution
    res_r = client.get(f"/api/v1/analytics/risk-distribution?{params}", headers=headers)
    assert res_r.status_code == 200
    assert res_r.json()["total_evaluated"] == 0

    # Reasons
    res_re = client.get(f"/api/v1/analytics/return-reasons?{params}", headers=headers)
    assert res_re.status_code == 200
    assert res_re.json()["total_claims"] == 0

    # Decisions
    res_d = client.get(f"/api/v1/analytics/decisions?{params}", headers=headers)
    assert res_d.status_code == 200
    assert res_d.json()["approval_rate_pct"] == 0.0

    # Financial
    res_f = client.get(f"/api/v1/analytics/financial?{params}", headers=headers)
    assert res_f.status_code == 200
    assert res_f.json()["total_requested_refund"] == 0.0
