"""
Analytics API Endpoints — Phase 7 Merchant Analytics & Operational Intelligence.

Strictly restricted to merchant and admin roles. Customers receive 403 Forbidden.
"""

from datetime import datetime
from typing import Optional, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.core.security import get_current_token_payload
from backend.app.services import analytics_service
from backend.app.schemas.analytics import (
    AnalyticsOverviewResponse,
    ReturnTrendResponse,
    RiskDistributionResponse,
    ReturnReasonResponse,
    ProductRiskResponse,
    CustomerRiskResponse,
    EvidenceIntelligenceSummary,
    DecisionAnalyticsResponse,
    RiskVsDecisionMatrix,
    FinancialMetricsResponse,
    AttentionAlertsResponse,
)

router = APIRouter()


def _require_merchant_role(token_payload: dict) -> None:
    """Guarantees that only users with merchant or admin role access analytics."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Merchant or administrator credentials required to access store analytics.",
        )


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    time_range: str = Query("30d", description="Preset range: 7d, 30d, 90d, year, all"),
    start_date: Optional[datetime] = Query(None, description="Custom range start (ISO 8601)"),
    end_date: Optional[datetime] = Query(None, description="Custom range end (ISO 8601)"),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve top-level executive KPIs with delta comparisons against preceding period."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, prev_start, prev_end = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_overview(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
        prev_start=prev_start,
        prev_end=prev_end,
        time_range=time_range,
    )


@router.get("/returns-trend", response_model=ReturnTrendResponse)
def get_returns_trend(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve daily return volume and suspicious claim trend points."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_trends(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/risk-distribution", response_model=RiskDistributionResponse)
def get_risk_distribution(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve distribution of return claims across LOW, MEDIUM, and HIGH risk tiers."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_risk_distribution(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/return-reasons", response_model=ReturnReasonResponse)
def get_return_reasons(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Analyze claim volume and suspicious concentration percentage per customer return reason."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_return_reasons(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/products", response_model=ProductRiskResponse)
def get_product_risk_insights(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Inspect product-level return activity, return rates, and high-risk claim volume."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_product_insights(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/customers", response_model=CustomerRiskResponse)
def get_customer_risk_patterns(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    sort_by: str = Query("returns", description="Sorting field: returns, return_ratio, high_risk, refund_value"),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Inspect customer return frequency, order-to-return ratios, and high-risk flags."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_customer_patterns(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
        sort_by=sort_by,
    )


@router.get("/evidence", response_model=EvidenceIntelligenceSummary)
def get_evidence_intelligence_insights(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve aggregated computer-vision evidence quality, reuse match, and consistency stats."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_evidence_insights(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/decisions", response_model=DecisionAnalyticsResponse)
def get_decision_analytics(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Analyze merchant decision outcomes, approval rates, and rejection rates."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_decision_analytics(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/risk-vs-decision", response_model=RiskVsDecisionMatrix)
def get_risk_vs_decision_matrix(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Cross-tabulation comparing automated risk tiers with actual human merchant outcomes."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_risk_vs_decision_matrix(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/financial", response_model=FinancialMetricsResponse)
def get_financial_metrics(
    time_range: str = Query("30d"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Calculate refund capital requested, approved, avoided, and suspicious risk exposure."""
    _require_merchant_role(token_payload)
    curr_start, curr_end, _, _ = analytics_service.parse_date_bounds(
        time_range=time_range,
        start_date=start_date,
        end_date=end_date,
    )
    return analytics_service.compute_financial_metrics(
        db=db,
        curr_start=curr_start,
        curr_end=curr_end,
    )


@router.get("/alerts", response_model=AttentionAlertsResponse)
def get_attention_alerts(
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Generate threshold-based operational attention alerts from live database state."""
    _require_merchant_role(token_payload)
    return analytics_service.generate_attention_alerts(db=db)


@router.get("/customers/{customer_id}")
def get_customer_detail(
    customer_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """
    Retrieve complete customer profile with full order history and return claim history.
    Restricted to merchant and admin roles. Returns all orders and returns ever placed
    by the specified customer, including risk assessments for each return.
    """
    _require_merchant_role(token_payload)
    detail = analytics_service.get_customer_detail_history(db=db, customer_id=customer_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {customer_id} not found.",
        )
    return detail
