"""
Pydantic Schemas for Phase 7 Merchant Analytics, Fraud Insights & Operational Intelligence.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class MetricComparison(BaseModel):
    """Represents a metric for the selected period compared against the preceding equivalent period."""
    current: float = 0.0
    previous: float = 0.0
    change: float = 0.0
    change_pct: Optional[float] = None  # None if previous was 0 and change cannot be represented as %


class AnalyticsOverviewResponse(BaseModel):
    """Top-level executive KPIs with period-over-period delta comparisons."""
    total_returns: MetricComparison
    suspicious_returns: MetricComparison  # Returns with risk_level MEDIUM or HIGH
    high_risk_returns: MetricComparison   # Returns with risk_level HIGH
    return_rate_pct: MetricComparison     # Returns / Delivered Orders * 100
    pending_review_count: int = 0
    approved_count: int = 0
    rejected_count: int = 0
    escalated_count: int = 0
    evidence_requested_count: int = 0
    suspicious_refund_value: MetricComparison  # Refund sum for MEDIUM/HIGH claims
    total_requested_refund_value: float = 0.0
    total_approved_refund_value: float = 0.0
    total_rejected_refund_value: float = 0.0
    time_range: str
    start_date: datetime
    end_date: datetime


class ReturnTrendPoint(BaseModel):
    """Daily/periodic time-series data point."""
    date: str  # YYYY-MM-DD
    total_returns: int = 0
    suspicious_returns: int = 0  # MEDIUM or HIGH
    high_risk_returns: int = 0    # HIGH
    refund_amount: float = 0.0


class ReturnTrendResponse(BaseModel):
    points: List[ReturnTrendPoint]
    total_points: int
    start_date: datetime
    end_date: datetime


class RiskDistributionTier(BaseModel):
    tier: str  # LOW, MEDIUM, HIGH
    count: int = 0
    percentage: float = 0.0


class RiskDistributionResponse(BaseModel):
    tiers: List[RiskDistributionTier]
    total_evaluated: int = 0


class ReturnReasonInsight(BaseModel):
    reason: str
    claims_count: int = 0
    percentage_of_total: float = 0.0
    suspicious_count: int = 0
    suspicious_concentration_pct: float = 0.0
    total_refund_amount: float = 0.0


class ReturnReasonResponse(BaseModel):
    reasons: List[ReturnReasonInsight]
    total_claims: int = 0


class ProductRiskInsight(BaseModel):
    product_id: int
    product_name: str
    sku: str
    category: str
    price: float
    orders_count: int = 0
    returns_count: int = 0
    return_rate_pct: float = 0.0
    high_risk_returns: int = 0
    suspicious_return_rate_pct: float = 0.0
    total_refund_value: float = 0.0
    attention_flag: bool = False


class ProductRiskResponse(BaseModel):
    products: List[ProductRiskInsight]
    total_products: int = 0


class CustomerRiskInsight(BaseModel):
    user_id: int
    customer_name: str
    customer_email: str
    total_orders: int = 0
    total_returns: int = 0
    return_ratio_pct: float = 0.0
    recent_returns_30d: int = 0
    high_risk_returns: int = 0
    approved_returns: int = 0
    rejected_returns: int = 0
    total_refund_value: float = 0.0
    trust_score: float = 100.0


class CustomerRiskResponse(BaseModel):
    customers: List[CustomerRiskInsight]
    total_customers: int = 0


class EvidenceIntelligenceSummary(BaseModel):
    total_evidence_analyzed: int = 0
    poor_quality_count: int = 0
    poor_quality_pct: float = 0.0
    duplicate_match_count: int = 0
    duplicate_match_pct: float = 0.0
    low_similarity_count: int = 0
    low_similarity_pct: float = 0.0
    possible_damage_count: int = 0
    avg_consistency_score: float = 0.0


class DecisionAnalyticsResponse(BaseModel):
    total_returns: int = 0
    decided_returns: int = 0
    approved: int = 0
    rejected: int = 0
    escalated: int = 0
    evidence_requested: int = 0
    pending_review: int = 0
    approval_rate_pct: float = 0.0       # approved / decided * 100
    rejection_rate_pct: float = 0.0      # rejected / decided * 100
    escalation_rate_pct: float = 0.0     # escalated / total * 100
    evidence_request_rate_pct: float = 0.0  # evidence_requested / total * 100


class RiskVsDecisionRow(BaseModel):
    risk_level: str  # LOW, MEDIUM, HIGH
    total: int = 0
    approved: int = 0
    rejected: int = 0
    escalated: int = 0
    pending_or_review: int = 0


class RiskVsDecisionMatrix(BaseModel):
    rows: List[RiskVsDecisionRow]


class FinancialMetricsResponse(BaseModel):
    total_requested_refund: float = 0.0
    total_approved_refund: float = 0.0
    total_rejected_refund: float = 0.0
    suspicious_refund_value: float = 0.0  # Associated with MEDIUM/HIGH claims
    avoided_refund_value: float = 0.0     # Value of REJECTED claims
    avg_refund_amount: float = 0.0
    avg_high_risk_refund_amount: float = 0.0


class AttentionAlertItem(BaseModel):
    severity: str  # CRITICAL, WARNING, INFO
    title: str
    message: str
    metric_value: Optional[str] = None
    action_target: Optional[str] = None  # e.g., "/returns?filter=high_risk"


class AttentionAlertsResponse(BaseModel):
    alerts: List[AttentionAlertItem]
    critical_count: int = 0
    warning_count: int = 0
    info_count: int = 0
