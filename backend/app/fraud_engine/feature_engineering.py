from datetime import datetime, timezone, timedelta
from typing import Dict, Any
from sqlalchemy.orm import Session

from backend.app.models.order import Order
from backend.app.models.return_request import ReturnRequest
from backend.app.models.product import Product
from backend.app.models.evidence import EvidenceFile
from backend.app.models.user import CustomerProfile


from backend.app.evidence_analysis.evidence_analyzer import aggregate_return_evidence


def extract_return_risk_features(db: Session, return_req: ReturnRequest) -> Dict[str, Any]:
    """
    Extracts deterministic risk signals across customer history,
    order frequency, return velocity, evidence availability, and
    Phase 5 Evidence & Image Intelligence.
    """
    customer_id = return_req.user_id

    # 1. Total order history
    total_orders = db.query(Order).filter(Order.user_id == customer_id).count()

    # 2. Historical returns (excluding current return request)
    all_past_returns = (
        db.query(ReturnRequest)
        .filter(ReturnRequest.user_id == customer_id, ReturnRequest.id != return_req.id)
        .all()
    )
    total_returns = len(all_past_returns)

    # 3. Return ratio
    return_ratio = round(total_returns / total_orders, 3) if total_orders > 0 else 0.0

    # 4. Recent return velocity (last 7 days and last 30 days)
    now = datetime.now(timezone.utc)
    cutoff_7d = now - timedelta(days=7)
    cutoff_30d = now - timedelta(days=30)

    returns_last_7d = 0
    returns_last_30d = 0

    for r in all_past_returns:
        created_at = r.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if created_at >= cutoff_7d:
            returns_last_7d += 1
        if created_at >= cutoff_30d:
            returns_last_30d += 1

    # 5. Refund history and return outcomes
    approved_refunds = [
        r for r in all_past_returns if r.refund_status in ["APPROVED", "REFUNDED"]
    ]
    refund_count = len(approved_refunds)
    refund_ratio = round(refund_count / total_orders, 3) if total_orders > 0 else 0.0

    previous_approved_returns = sum(1 for r in all_past_returns if r.status == "APPROVED")
    previous_rejected_returns = sum(1 for r in all_past_returns if r.status == "REJECTED")

    # 6. Product returnability context
    product = db.query(Product).filter(Product.id == return_req.product_id).first()
    is_returnable = product.is_returnable if product else True

    # 7. Return timing relative to delivery
    order = db.query(Order).filter(Order.id == return_req.order_id).first()
    days_since_delivery = None
    if order and order.delivered_at:
        deliv = order.delivered_at
        if deliv.tzinfo is None:
            deliv = deliv.replace(tzinfo=timezone.utc)
        ret_time = return_req.created_at
        if ret_time.tzinfo is None:
            ret_time = ret_time.replace(tzinfo=timezone.utc)
        days_since_delivery = max(0, (ret_time - deliv).days)

    # 8. Repeated return reasons check
    current_reason = (return_req.reason or "").strip().lower()
    repeated_reason_count = sum(
        1 for r in all_past_returns if (r.reason or "").strip().lower() == current_reason
    )

    # 9. Evidence file availability
    evidence_count = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.return_request_id == return_req.id)
        .count()
    )

    # 10. Phase 5 Evidence & Image Intelligence Aggregation
    evidence_summary = aggregate_return_evidence(db, return_req.id)

    return {
        "customer_id": customer_id,
        "return_id": return_req.id,
        "total_orders": total_orders,
        "total_returns": total_returns,
        "return_ratio": return_ratio,
        "returns_last_7d": returns_last_7d,
        "returns_last_30d": returns_last_30d,
        "refund_count": refund_count,
        "total_refunds": refund_count,
        "refund_ratio": refund_ratio,
        "previous_refunds": refund_count,
        "previous_approved_returns": previous_approved_returns,
        "previous_rejected_returns": previous_rejected_returns,
        "is_returnable": is_returnable,
        "days_since_delivery": days_since_delivery,
        "current_reason": return_req.reason,
        "repeated_reason_count": repeated_reason_count,
        "evidence_count": evidence_count,
        "evidence_analyzed": bool(evidence_summary.get("analyzed_count", 0) > 0) if isinstance(evidence_summary, dict) else False,
        "evidence_consistency_score": evidence_summary.get("evidence_consistency_score") if isinstance(evidence_summary, dict) else None,
        "evidence_quality_level": evidence_summary.get("overall_quality") if isinstance(evidence_summary, dict) else None,
        "evidence_duplicate_detected": bool(evidence_summary.get("duplicate_detected", False)) if isinstance(evidence_summary, dict) else False,
        "product_similarity_score": evidence_summary.get("avg_product_similarity") if isinstance(evidence_summary, dict) else None,
        "damage_signal": evidence_summary.get("damage_signal") if isinstance(evidence_summary, dict) else None,
    }

