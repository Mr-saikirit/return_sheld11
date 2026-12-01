"""
Analytics Service — Phase 7 Merchant Analytics & Operational Intelligence.

Performs efficient SQL aggregations and metric calculations across returns,
orders, risk assessments, evidence analyses, and merchant decisions.
Zero hardcoded fake metrics. Safe handling of empty datasets and zero denominators.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, List, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, case, or_

from backend.app.models.order import Order, OrderItem
from backend.app.models.return_request import ReturnRequest
from backend.app.models.risk_assessment import RiskAssessment
from backend.app.models.evidence import EvidenceFile
from backend.app.models.evidence_analysis import EvidenceAnalysis
from backend.app.models.decision import MerchantDecision, ReturnDecisionEvent
from backend.app.models.product import Product
from backend.app.models.user import User, CustomerProfile
from backend.app.decision_engine.constants import (
    STATE_APPROVED,
    STATE_REJECTED,
    STATE_ESCALATED,
    STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    STATE_UNDER_REVIEW,
    STATE_PENDING,
)
from backend.app.schemas.analytics import (
    MetricComparison,
    AnalyticsOverviewResponse,
    ReturnTrendPoint,
    ReturnTrendResponse,
    RiskDistributionTier,
    RiskDistributionResponse,
    ReturnReasonInsight,
    ReturnReasonResponse,
    ProductRiskInsight,
    ProductRiskResponse,
    CustomerRiskInsight,
    CustomerRiskResponse,
    EvidenceIntelligenceSummary,
    DecisionAnalyticsResponse,
    RiskVsDecisionRow,
    RiskVsDecisionMatrix,
    FinancialMetricsResponse,
    AttentionAlertItem,
    AttentionAlertsResponse,
)


def _safe_pct_change(current: float, previous: float) -> Optional[float]:
    """Calculates percentage change safely; returns None if previous was zero."""
    if previous == 0.0:
        return None
    return round(((current - previous) / previous) * 100.0, 1)


def parse_date_bounds(
    time_range: str = "30d",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Tuple[datetime, datetime, datetime, datetime]:
    """
    Parses date boundaries for current and preceding comparison periods.

    Returns:
        (curr_start, curr_end, prev_start, prev_end)
    """
    now = datetime.now(timezone.utc)

    if start_date and end_date:
        # Custom date range
        curr_start = start_date if start_date.tzinfo else start_date.replace(tzinfo=timezone.utc)
        curr_end = end_date if end_date.tzinfo else end_date.replace(tzinfo=timezone.utc)
        duration = curr_end - curr_start
        prev_end = curr_start
        prev_start = curr_start - duration
        return curr_start, curr_end, prev_start, prev_end

    tr = (time_range or "30d").lower()

    if tr == "7d":
        curr_start = now - timedelta(days=7)
        curr_end = now
        prev_start = now - timedelta(days=14)
        prev_end = curr_start
    elif tr == "90d":
        curr_start = now - timedelta(days=90)
        curr_end = now
        prev_start = now - timedelta(days=180)
        prev_end = curr_start
    elif tr in ("year", "ytd"):
        curr_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        curr_end = now
        duration = curr_end - curr_start
        prev_end = curr_start
        prev_start = curr_start - duration
    elif tr == "all":
        curr_start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        curr_end = now
        prev_start = datetime(2010, 1, 1, tzinfo=timezone.utc)
        prev_end = curr_start
    else:  # Default "30d"
        curr_start = now - timedelta(days=30)
        curr_end = now
        prev_start = now - timedelta(days=60)
        prev_end = curr_start

    return curr_start, curr_end, prev_start, prev_end


def compute_overview(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
    prev_start: datetime,
    prev_end: datetime,
    time_range: str,
) -> AnalyticsOverviewResponse:
    """Computes top-level executive KPI metrics with period comparisons."""

    def _get_period_counts(s_date: datetime, e_date: datetime) -> Dict[str, Any]:
        # Returns in period
        returns_q = db.query(
            func.count(ReturnRequest.id).label("total"),
            func.sum(
                case(
                    (RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), 1),
                    else_=0,
                )
            ).label("suspicious"),
            func.sum(
                case(
                    (RiskAssessment.risk_level == "HIGH", 1),
                    else_=0,
                )
            ).label("high_risk"),
            func.sum(ReturnRequest.refund_amount).label("total_refund"),
            func.sum(
                case(
                    (RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), ReturnRequest.refund_amount),
                    else_=0.0,
                )
            ).label("suspicious_refund"),
        ).outerjoin(RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id).filter(
            ReturnRequest.created_at >= s_date,
            ReturnRequest.created_at <= e_date,
        ).one()

        # Delivered orders in period
        delivered_orders = db.query(func.count(Order.id)).filter(
            Order.status == "DELIVERED",
            Order.created_at >= s_date,
            Order.created_at <= e_date,
        ).scalar() or 0

        tot = returns_q.total or 0
        susp = returns_q.suspicious or 0
        hr = returns_q.high_risk or 0
        s_ref = float(returns_q.suspicious_refund or 0.0)
        tot_ref = float(returns_q.total_refund or 0.0)

        rate_pct = round((tot / delivered_orders * 100.0), 2) if delivered_orders > 0 else 0.0

        return {
            "total": tot,
            "suspicious": susp,
            "high_risk": hr,
            "return_rate_pct": rate_pct,
            "suspicious_refund": s_ref,
            "total_refund": tot_ref,
        }

    curr = _get_period_counts(curr_start, curr_end)
    prev = _get_period_counts(prev_start, prev_end)

    # Status counts in current period
    status_counts = db.query(
        func.sum(case((ReturnRequest.status.in_([STATE_PENDING, STATE_UNDER_REVIEW]), 1), else_=0)).label("pending"),
        func.sum(case((ReturnRequest.status == STATE_APPROVED, 1), else_=0)).label("approved"),
        func.sum(case((ReturnRequest.status == STATE_REJECTED, 1), else_=0)).label("rejected"),
        func.sum(case((ReturnRequest.status == STATE_ESCALATED, 1), else_=0)).label("escalated"),
        func.sum(case((ReturnRequest.status == STATE_ADDITIONAL_EVIDENCE_REQUIRED, 1), else_=0)).label("ev_req"),
        func.sum(case((ReturnRequest.status == STATE_APPROVED, ReturnRequest.refund_amount), else_=0.0)).label("app_val"),
        func.sum(case((ReturnRequest.status == STATE_REJECTED, ReturnRequest.refund_amount), else_=0.0)).label("rej_val"),
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).one()

    # Build comparisons
    tot_comp = MetricComparison(
        current=float(curr["total"]),
        previous=float(prev["total"]),
        change=float(curr["total"] - prev["total"]),
        change_pct=_safe_pct_change(float(curr["total"]), float(prev["total"])),
    )
    susp_comp = MetricComparison(
        current=float(curr["suspicious"]),
        previous=float(prev["suspicious"]),
        change=float(curr["suspicious"] - prev["suspicious"]),
        change_pct=_safe_pct_change(float(curr["suspicious"]), float(prev["suspicious"])),
    )
    hr_comp = MetricComparison(
        current=float(curr["high_risk"]),
        previous=float(prev["high_risk"]),
        change=float(curr["high_risk"] - prev["high_risk"]),
        change_pct=_safe_pct_change(float(curr["high_risk"]), float(prev["high_risk"])),
    )
    rate_comp = MetricComparison(
        current=float(curr["return_rate_pct"]),
        previous=float(prev["return_rate_pct"]),
        change=round(float(curr["return_rate_pct"] - prev["return_rate_pct"]), 2),
        change_pct=_safe_pct_change(float(curr["return_rate_pct"]), float(prev["return_rate_pct"])),
    )
    susp_val_comp = MetricComparison(
        current=round(curr["suspicious_refund"], 2),
        previous=round(prev["suspicious_refund"], 2),
        change=round(curr["suspicious_refund"] - prev["suspicious_refund"], 2),
        change_pct=_safe_pct_change(curr["suspicious_refund"], prev["suspicious_refund"]),
    )

    return AnalyticsOverviewResponse(
        total_returns=tot_comp,
        suspicious_returns=susp_comp,
        high_risk_returns=hr_comp,
        return_rate_pct=rate_comp,
        pending_review_count=status_counts.pending or 0,
        approved_count=status_counts.approved or 0,
        rejected_count=status_counts.rejected or 0,
        escalated_count=status_counts.escalated or 0,
        evidence_requested_count=status_counts.ev_req or 0,
        suspicious_refund_value=susp_val_comp,
        total_requested_refund_value=round(curr["total_refund"], 2),
        total_approved_refund_value=round(float(status_counts.app_val or 0.0), 2),
        total_rejected_refund_value=round(float(status_counts.rej_val or 0.0), 2),
        time_range=time_range,
        start_date=curr_start,
        end_date=curr_end,
    )


def compute_trends(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> ReturnTrendResponse:
    """Computes chronological daily return request and suspicious return volumes."""
    # Query grouped by date
    date_col = func.date(ReturnRequest.created_at)
    rows = db.query(
        date_col.label("day"),
        func.count(ReturnRequest.id).label("total"),
        func.sum(case((RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), 1), else_=0)).label("suspicious"),
        func.sum(case((RiskAssessment.risk_level == "HIGH", 1), else_=0)).label("high_risk"),
        func.sum(ReturnRequest.refund_amount).label("refund_val"),
    ).outerjoin(
        RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).group_by(date_col).order_by(date_col.asc()).all()

    points: List[ReturnTrendPoint] = []
    for r in rows:
        points.append(
            ReturnTrendPoint(
                date=str(r.day),
                total_returns=r.total or 0,
                suspicious_returns=r.suspicious or 0,
                high_risk_returns=r.high_risk or 0,
                refund_amount=round(float(r.refund_val or 0.0), 2),
            )
        )

    return ReturnTrendResponse(
        points=points,
        total_points=len(points),
        start_date=curr_start,
        end_date=curr_end,
    )


def compute_risk_distribution(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> RiskDistributionResponse:
    """Calculates risk tier counts and percentages across evaluated returns."""
    rows = db.query(
        RiskAssessment.risk_level,
        func.count(RiskAssessment.id).label("count"),
    ).join(
        ReturnRequest, ReturnRequest.id == RiskAssessment.return_request_id
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).group_by(RiskAssessment.risk_level).all()

    tier_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
    total = 0
    for level, count in rows:
        if level in tier_counts:
            tier_counts[level] = count
            total += count

    tiers: List[RiskDistributionTier] = []
    for level in ["LOW", "MEDIUM", "HIGH"]:
        c = tier_counts[level]
        pct = round((c / total * 100.0), 1) if total > 0 else 0.0
        tiers.append(RiskDistributionTier(tier=level, count=c, percentage=pct))

    return RiskDistributionResponse(tiers=tiers, total_evaluated=total)


def compute_return_reasons(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> ReturnReasonResponse:
    """Analyzes volume and suspicious concentration percentage per customer return reason."""
    total_claims = db.query(func.count(ReturnRequest.id)).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).scalar() or 0

    rows = db.query(
        ReturnRequest.reason,
        func.count(ReturnRequest.id).label("count"),
        func.sum(case((RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), 1), else_=0)).label("suspicious_count"),
        func.sum(ReturnRequest.refund_amount).label("refund_sum"),
    ).outerjoin(
        RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).group_by(ReturnRequest.reason).order_by(func.count(ReturnRequest.id).desc()).all()

    insights: List[ReturnReasonInsight] = []
    for r in rows:
        c = r.count or 0
        s_count = r.suspicious_count or 0
        pct_of_total = round((c / total_claims * 100.0), 1) if total_claims > 0 else 0.0
        susp_conc = round((s_count / c * 100.0), 1) if c > 0 else 0.0

        insights.append(
            ReturnReasonInsight(
                reason=r.reason,
                claims_count=c,
                percentage_of_total=pct_of_total,
                suspicious_count=s_count,
                suspicious_concentration_pct=susp_conc,
                total_refund_amount=round(float(r.refund_sum or 0.0), 2),
            )
        )

    return ReturnReasonResponse(reasons=insights, total_claims=total_claims)


def compute_product_insights(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> ProductRiskResponse:
    """Evaluates return rate, high-risk counts, and suspicious rates per catalog product."""
    products = db.query(Product).all()

    insights: List[ProductRiskInsight] = []
    for p in products:
        # Orders for this product
        orders_count = db.query(func.count(OrderItem.id)).join(Order).filter(
            OrderItem.product_id == p.id,
            Order.status == "DELIVERED",
        ).scalar() or 0

        # Returns for this product in selected period
        ret_stats = db.query(
            func.count(ReturnRequest.id).label("total_ret"),
            func.sum(case((RiskAssessment.risk_level == "HIGH", 1), else_=0)).label("high_risk_ret"),
            func.sum(case((RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), 1), else_=0)).label("susp_ret"),
            func.sum(ReturnRequest.refund_amount).label("refund_val"),
        ).outerjoin(
            RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
        ).filter(
            ReturnRequest.product_id == p.id,
            ReturnRequest.created_at >= curr_start,
            ReturnRequest.created_at <= curr_end,
        ).one()

        returns_count = ret_stats.total_ret or 0
        high_risk_count = ret_stats.high_risk_ret or 0
        susp_count = ret_stats.susp_ret or 0
        refund_val = float(ret_stats.refund_val or 0.0)

        ret_rate = round((returns_count / orders_count * 100.0), 1) if orders_count > 0 else 0.0
        susp_rate = round((susp_count / returns_count * 100.0), 1) if returns_count > 0 else 0.0

        # Attention flag threshold: >=3 returns with >=20% return rate, OR >=2 high-risk returns
        attention_flag = (returns_count >= 3 and ret_rate >= 20.0) or (high_risk_count >= 2)

        insights.append(
            ProductRiskInsight(
                product_id=p.id,
                product_name=p.name,
                sku=p.sku,
                category=p.category,
                price=p.price,
                orders_count=orders_count,
                returns_count=returns_count,
                return_rate_pct=ret_rate,
                high_risk_returns=high_risk_count,
                suspicious_return_rate_pct=susp_rate,
                total_refund_value=round(refund_val, 2),
                attention_flag=attention_flag,
            )
        )

    # Order by highest returns, then high risk
    insights.sort(key=lambda x: (x.returns_count, x.high_risk_returns), reverse=True)
    return ProductRiskResponse(products=insights, total_products=len(insights))


def compute_customer_patterns(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
    sort_by: str = "returns",
) -> CustomerRiskResponse:
    """
    Computes merchant-only customer return pattern insights.
    Strictly restricted to merchant intelligence; never exposes auth/PII credentials.
    """
    customers = db.query(User).filter(User.role == "customer").all()
    now = datetime.now(timezone.utc)
    recent_30d_mark = now - timedelta(days=30)

    insights: List[CustomerRiskInsight] = []
    for c in customers:
        orders_count = db.query(func.count(Order.id)).filter(Order.user_id == c.id).scalar() or 0

        # Lifetime / Period Return Aggregates
        ret_stats = db.query(
            func.count(ReturnRequest.id).label("total_ret"),
            func.sum(case((ReturnRequest.created_at >= recent_30d_mark, 1), else_=0)).label("recent_ret"),
            func.sum(case((RiskAssessment.risk_level == "HIGH", 1), else_=0)).label("hr_ret"),
            func.sum(case((ReturnRequest.status == STATE_APPROVED, 1), else_=0)).label("app_ret"),
            func.sum(case((ReturnRequest.status == STATE_REJECTED, 1), else_=0)).label("rej_ret"),
            func.sum(ReturnRequest.refund_amount).label("total_ref_val"),
        ).outerjoin(
            RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
        ).filter(
            ReturnRequest.user_id == c.id,
        ).one()

        tot_ret = ret_stats.total_ret or 0
        recent_ret = ret_stats.recent_ret or 0
        hr_ret = ret_stats.hr_ret or 0
        app_ret = ret_stats.app_ret or 0
        rej_ret = ret_stats.rej_ret or 0
        ref_val = float(ret_stats.total_ref_val or 0.0)

        ret_ratio = round((tot_ret / orders_count * 100.0), 1) if orders_count > 0 else 0.0
        trust = c.customer_profile.trust_score if c.customer_profile else 100.0

        insights.append(
            CustomerRiskInsight(
                user_id=c.id,
                customer_name=c.full_name,
                customer_email=c.email,
                total_orders=orders_count,
                total_returns=tot_ret,
                return_ratio_pct=ret_ratio,
                recent_returns_30d=recent_ret,
                high_risk_returns=hr_ret,
                approved_returns=app_ret,
                rejected_returns=rej_ret,
                total_refund_value=round(ref_val, 2),
                trust_score=round(trust, 1),
            )
        )

    # Sort based on parameter
    sort_key = (sort_by or "returns").lower()
    if sort_key == "return_ratio":
        insights.sort(key=lambda x: x.return_ratio_pct, reverse=True)
    elif sort_key == "high_risk":
        insights.sort(key=lambda x: x.high_risk_returns, reverse=True)
    elif sort_key == "refund_value":
        insights.sort(key=lambda x: x.total_refund_value, reverse=True)
    else:  # default "returns"
        insights.sort(key=lambda x: x.total_returns, reverse=True)

    return CustomerRiskResponse(customers=insights, total_customers=len(insights))


def compute_evidence_insights(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> EvidenceIntelligenceSummary:
    """Aggregates computer-vision evidence quality, hashing, and consistency metrics."""
    q = db.query(
        func.count(EvidenceAnalysis.id).label("total_analyzed"),
        func.sum(case((EvidenceAnalysis.quality_level == "POOR", 1), else_=0)).label("poor_qual"),
        func.sum(case((EvidenceAnalysis.duplicate_detected == True, 1), else_=0)).label("dup_match"),
        func.sum(
            case(
                (and_(EvidenceAnalysis.product_similarity_score.isnot(None), EvidenceAnalysis.product_similarity_score < 40.0), 1),
                else_=0,
            )
        ).label("low_sim"),
        func.sum(case((EvidenceAnalysis.damage_signal == "POSSIBLE", 1), else_=0)).label("possible_dmg"),
        func.avg(EvidenceAnalysis.evidence_consistency_score).label("avg_consistency"),
    ).join(
        EvidenceFile, EvidenceFile.id == EvidenceAnalysis.evidence_file_id
    ).join(
        ReturnRequest, ReturnRequest.id == EvidenceFile.return_request_id
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).one()

    tot = q.total_analyzed or 0
    poor = q.poor_qual or 0
    dup = q.dup_match or 0
    low_sim = q.low_sim or 0
    dmg = q.possible_dmg or 0
    avg_cons = float(q.avg_consistency or 0.0)

    poor_pct = round((poor / tot * 100.0), 1) if tot > 0 else 0.0
    dup_pct = round((dup / tot * 100.0), 1) if tot > 0 else 0.0
    low_sim_pct = round((low_sim / tot * 100.0), 1) if tot > 0 else 0.0

    return EvidenceIntelligenceSummary(
        total_evidence_analyzed=tot,
        poor_quality_count=poor,
        poor_quality_pct=poor_pct,
        duplicate_match_count=dup,
        duplicate_match_pct=dup_pct,
        low_similarity_count=low_sim,
        low_similarity_pct=low_sim_pct,
        possible_damage_count=dmg,
        avg_consistency_score=round(avg_cons, 1),
    )


def compute_decision_analytics(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> DecisionAnalyticsResponse:
    """Computes merchant approval, rejection, and escalation outcome metrics."""
    q = db.query(
        func.count(ReturnRequest.id).label("total"),
        func.sum(case((ReturnRequest.status == STATE_APPROVED, 1), else_=0)).label("approved"),
        func.sum(case((ReturnRequest.status == STATE_REJECTED, 1), else_=0)).label("rejected"),
        func.sum(case((ReturnRequest.status == STATE_ESCALATED, 1), else_=0)).label("escalated"),
        func.sum(case((ReturnRequest.status == STATE_ADDITIONAL_EVIDENCE_REQUIRED, 1), else_=0)).label("ev_req"),
        func.sum(case((ReturnRequest.status.in_([STATE_PENDING, STATE_UNDER_REVIEW]), 1), else_=0)).label("pending"),
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).one()

    tot = q.total or 0
    app = q.approved or 0
    rej = q.rejected or 0
    esc = q.escalated or 0
    ev_req = q.ev_req or 0
    pend = q.pending or 0

    decided = app + rej
    app_rate = round((app / decided * 100.0), 1) if decided > 0 else 0.0
    rej_rate = round((rej / decided * 100.0), 1) if decided > 0 else 0.0
    esc_rate = round((esc / tot * 100.0), 1) if tot > 0 else 0.0
    ev_rate = round((ev_req / tot * 100.0), 1) if tot > 0 else 0.0

    return DecisionAnalyticsResponse(
        total_returns=tot,
        decided_returns=decided,
        approved=app,
        rejected=rej,
        escalated=esc,
        evidence_requested=ev_req,
        pending_review=pend,
        approval_rate_pct=app_rate,
        rejection_rate_pct=rej_rate,
        escalation_rate_pct=esc_rate,
        evidence_request_rate_pct=ev_rate,
    )


def compute_risk_vs_decision_matrix(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> RiskVsDecisionMatrix:
    """Generates cross-tabulation comparing AI/Rules Risk Level against human merchant outcome."""
    matrix_rows: List[RiskVsDecisionRow] = []

    for level in ["LOW", "MEDIUM", "HIGH"]:
        q = db.query(
            func.count(ReturnRequest.id).label("total"),
            func.sum(case((ReturnRequest.status == STATE_APPROVED, 1), else_=0)).label("approved"),
            func.sum(case((ReturnRequest.status == STATE_REJECTED, 1), else_=0)).label("rejected"),
            func.sum(case((ReturnRequest.status == STATE_ESCALATED, 1), else_=0)).label("escalated"),
            func.sum(case((ReturnRequest.status.in_([STATE_PENDING, STATE_UNDER_REVIEW, STATE_ADDITIONAL_EVIDENCE_REQUIRED]), 1), else_=0)).label("review"),
        ).join(
            RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
        ).filter(
            RiskAssessment.risk_level == level,
            ReturnRequest.created_at >= curr_start,
            ReturnRequest.created_at <= curr_end,
        ).one()

        matrix_rows.append(
            RiskVsDecisionRow(
                risk_level=level,
                total=q.total or 0,
                approved=q.approved or 0,
                rejected=q.rejected or 0,
                escalated=q.escalated or 0,
                pending_or_review=q.review or 0,
            )
        )

    return RiskVsDecisionMatrix(rows=matrix_rows)


def compute_financial_metrics(
    db: Session,
    curr_start: datetime,
    curr_end: datetime,
) -> FinancialMetricsResponse:
    """Calculates refund capital requested, approved, rejected/avoided, and suspicious exposure."""
    q = db.query(
        func.sum(ReturnRequest.refund_amount).label("tot_req"),
        func.sum(case((ReturnRequest.status == STATE_APPROVED, ReturnRequest.refund_amount), else_=0.0)).label("tot_app"),
        func.sum(case((ReturnRequest.status == STATE_REJECTED, ReturnRequest.refund_amount), else_=0.0)).label("tot_rej"),
        func.sum(
            case(
                (RiskAssessment.risk_level.in_(["MEDIUM", "HIGH"]), ReturnRequest.refund_amount),
                else_=0.0,
            )
        ).label("susp_val"),
        func.avg(ReturnRequest.refund_amount).label("avg_ref"),
        func.avg(
            case(
                (RiskAssessment.risk_level == "HIGH", ReturnRequest.refund_amount),
                else_=None,
            )
        ).label("avg_hr_ref"),
    ).outerjoin(
        RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
    ).filter(
        ReturnRequest.created_at >= curr_start,
        ReturnRequest.created_at <= curr_end,
    ).one()

    tot_req = float(q.tot_req or 0.0)
    tot_app = float(q.tot_app or 0.0)
    tot_rej = float(q.tot_rej or 0.0)
    susp_val = float(q.susp_val or 0.0)
    avg_ref = float(q.avg_ref or 0.0)
    avg_hr = float(q.avg_hr_ref or 0.0)

    return FinancialMetricsResponse(
        total_requested_refund=round(tot_req, 2),
        total_approved_refund=round(tot_app, 2),
        total_rejected_refund=round(tot_rej, 2),
        suspicious_refund_value=round(susp_val, 2),
        avoided_refund_value=round(tot_rej, 2),
        avg_refund_amount=round(avg_ref, 2),
        avg_high_risk_refund_amount=round(avg_hr, 2),
    )


def generate_attention_alerts(db: Session) -> AttentionAlertsResponse:
    """
    Evaluates real live database state to generate targeted operational attention alerts.
    Thresholds:
      - CRITICAL: Pending HIGH-risk claims awaiting review (>0)
      - WARNING: Duplicate photo reuse detected across claims (>0)
      - WARNING: Claims awaiting additional customer evidence (>0)
      - INFO: Escalated claims requiring specialist investigation (>0)
    """
    alerts: List[AttentionAlertItem] = []

    # 1. High-risk returns pending review
    hr_pending = db.query(func.count(ReturnRequest.id)).join(
        RiskAssessment, RiskAssessment.return_request_id == ReturnRequest.id
    ).filter(
        ReturnRequest.status.in_([STATE_PENDING, STATE_UNDER_REVIEW]),
        RiskAssessment.risk_level == "HIGH",
    ).scalar() or 0

    if hr_pending > 0:
        alerts.append(
            AttentionAlertItem(
                severity="CRITICAL",
                title=f"{hr_pending} High-Risk Return{'s' if hr_pending > 1 else ''} Pending Review",
                message="Elevated fraud indicators detected. Requires manual inspection before authorization.",
                metric_value=f"{hr_pending} claim{'s' if hr_pending > 1 else ''}",
                action_target="/returns",
            )
        )

    # 2. Duplicate evidence reuse detected
    dup_matches = db.query(func.count(EvidenceAnalysis.id)).filter(
        EvidenceAnalysis.duplicate_detected == True
    ).scalar() or 0

    if dup_matches > 0:
        alerts.append(
            AttentionAlertItem(
                severity="WARNING",
                title=f"{dup_matches} Duplicate Evidence Match{'es' if dup_matches > 1 else ''}",
                message="Computer vision perceptual difference hashing detected identical photos reused across returns.",
                metric_value=f"{dup_matches} photo{'s' if dup_matches > 1 else ''}",
                action_target="/returns",
            )
        )

    # 3. Claims awaiting additional customer evidence
    evidence_pending = db.query(func.count(ReturnRequest.id)).filter(
        ReturnRequest.status == STATE_ADDITIONAL_EVIDENCE_REQUIRED
    ).scalar() or 0

    if evidence_pending > 0:
        alerts.append(
            AttentionAlertItem(
                severity="WARNING",
                title=f"{evidence_pending} Claim{'s' if evidence_pending > 1 else ''} Awaiting Customer Evidence",
                message="Merchant instructions delivered. Awaiting customer photo re-upload.",
                metric_value=f"{evidence_pending} pending",
                action_target="/returns",
            )
        )

    # 4. Escalated claims
    escalated_count = db.query(func.count(ReturnRequest.id)).filter(
        ReturnRequest.status == STATE_ESCALATED
    ).scalar() or 0

    if escalated_count > 0:
        alerts.append(
            AttentionAlertItem(
                severity="INFO",
                title=f"{escalated_count} Escalated Claim{'s' if escalated_count > 1 else ''} In Investigation",
                message="Assigned to senior staff or fraud investigation queue.",
                metric_value=f"{escalated_count} claim{'s' if escalated_count > 1 else ''}",
                action_target="/returns",
            )
        )

    critical_c = sum(1 for a in alerts if a.severity == "CRITICAL")
    warning_c = sum(1 for a in alerts if a.severity == "WARNING")
    info_c = sum(1 for a in alerts if a.severity == "INFO")

    return AttentionAlertsResponse(
        alerts=alerts,
        critical_count=critical_c,
        warning_count=warning_c,
        info_count=info_c,
    )


def get_customer_detail_history(db: Session, customer_id: int) -> Dict[str, Any]:
    """
    Fetches the complete profile, order history, and return history for a specific
    customer. Restricted to merchant/admin access only (enforced at endpoint level).
    """
    # --- Customer Profile ---
    user = db.query(User).filter(User.id == customer_id).first()
    if not user:
        return None

    profile = user.customer_profile

    # --- Orders ---
    orders = (
        db.query(Order)
        .filter(Order.user_id == customer_id)
        .order_by(Order.created_at.desc())
        .all()
    )

    orders_data = []
    for order in orders:
        items_data = []
        for item in order.items:
            items_data.append({
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else f"Product #{item.product_id}",
                "category": item.product.category if item.product else "General",
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            })
        orders_data.append({
            "id": order.id,
            "order_number": order.order_number,
            "total_amount": order.total_amount,
            "status": order.status,
            "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
            "created_at": order.created_at.isoformat() if order.created_at else None,
            "items": items_data,
        })

    # --- Return Requests ---
    returns = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.user_id == customer_id)
        .order_by(ReturnRequest.created_at.desc())
        .all()
    )

    returns_data = []
    total_refund_value = 0.0
    high_risk_count = 0

    for ret in returns:
        ra = ret.risk_assessment
        risk_score = ra.risk_score if ra else None
        risk_level = ra.risk_level if ra else None
        ml_probability = ra.ml_probability if ra else None
        recommended_action = ra.recommended_action if ra else None

        if risk_level == "HIGH":
            high_risk_count += 1

        refund_amount = float(ret.refund_amount or 0.0)
        total_refund_value += refund_amount

        returns_data.append({
            "id": ret.id,
            "return_reference": ret.return_reference,
            "order_id": ret.order_id,
            "order_number": ret.order.order_number if ret.order else None,
            "product_name": ret.product.name if ret.product else None,
            "product_category": ret.product.category if ret.product else None,
            "reason": ret.reason,
            "status": ret.status,
            "refund_status": ret.refund_status,
            "refund_amount": refund_amount,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "ml_probability": ml_probability,
            "recommended_action": recommended_action,
            "evidence_count": len(ret.evidence_files),
            "created_at": ret.created_at.isoformat() if ret.created_at else None,
        })

    # --- Summary Stats ---
    total_orders = len(orders)
    total_returns = len(returns)
    approved_returns = sum(1 for r in returns if r.status == STATE_APPROVED)
    rejected_returns = sum(1 for r in returns if r.status == STATE_REJECTED)
    return_ratio_pct = round((total_returns / total_orders * 100.0), 1) if total_orders > 0 else 0.0
    trust_score = float(profile.trust_score) if profile else 100.0

    return {
        "customer_id": user.id,
        "user_id": user.id,
        "customer_name": user.full_name,
        "customer_email": user.email,
        "is_active": user.is_active,
        "trust_score": trust_score,
        "total_orders": total_orders,
        "total_returns": total_returns,
        "approved_returns": approved_returns,
        "rejected_returns": rejected_returns,
        "high_risk_return_count": high_risk_count,
        "total_refund_value": round(total_refund_value, 2),
        "return_ratio_pct": return_ratio_pct,
        "orders": orders_data,
        "returns": returns_data,
    }
