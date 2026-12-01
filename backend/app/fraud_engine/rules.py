from typing import Dict, Any, List
from backend.app.schemas.risk import RiskSignalDetail


def evaluate_rules(features: Dict[str, Any]) -> List[RiskSignalDetail]:
    """
    Evaluates risk rules across customer history, velocity, policy, and evidence.
    Returns a list of triggered RiskSignalDetail instances.
    
    Guaranteed constraint: Max single contribution is capped at 25 points,
    ensuring no single signal alone can ever trigger MEDIUM (>=30) or HIGH (>=70) risk.
    """
    signals: List[RiskSignalDetail] = []

    # 1. Return Ratio & Order History
    return_ratio = features.get("return_ratio", 0.0)
    total_orders = features.get("total_orders", 0)
    if return_ratio >= 0.50 and total_orders >= 4:
        signals.append(
            RiskSignalDetail(
                name="RETURN_RATIO",
                score_contribution=25,
                severity="HIGH",
                reason=f"Customer has an unusually high return ratio ({int(return_ratio * 100)}% across {total_orders} total orders)",
                raw_value=return_ratio,
            )
        )
    elif return_ratio >= 0.35 and total_orders >= 3:
        signals.append(
            RiskSignalDetail(
                name="RETURN_RATIO",
                score_contribution=15,
                severity="MEDIUM",
                reason=f"Customer has an elevated return ratio ({int(return_ratio * 100)}% across {total_orders} total orders)",
                raw_value=return_ratio,
            )
        )
    elif return_ratio >= 0.20 and total_orders >= 3:
        signals.append(
            RiskSignalDetail(
                name="RETURN_RATIO",
                score_contribution=8,
                severity="LOW",
                reason=f"Customer has a moderate return ratio ({int(return_ratio * 100)}% across {total_orders} total orders)",
                raw_value=return_ratio,
            )
        )

    # 2. Recent Return Velocity (7-day and 30-day window)
    returns_7d = features.get("returns_last_7d", 0)
    returns_30d = features.get("returns_last_30d", 0)
    if returns_7d >= 3:
        signals.append(
            RiskSignalDetail(
                name="RECENT_RETURN_VELOCITY",
                score_contribution=20,
                severity="HIGH",
                reason=f"Rapid return velocity: {returns_7d} return requests submitted within the past 7 days",
                raw_value={"last_7d": returns_7d, "last_30d": returns_30d},
            )
        )
    elif returns_7d >= 2 or returns_30d >= 4:
        signals.append(
            RiskSignalDetail(
                name="RECENT_RETURN_VELOCITY",
                score_contribution=12,
                severity="MEDIUM",
                reason=f"Elevated return velocity: {returns_7d} returns in past 7 days, {returns_30d} in past 30 days",
                raw_value={"last_7d": returns_7d, "last_30d": returns_30d},
            )
        )
    elif returns_30d >= 2:
        signals.append(
            RiskSignalDetail(
                name="RECENT_RETURN_VELOCITY",
                score_contribution=6,
                severity="LOW",
                reason=f"Multiple returns in short period: {returns_30d} returns in past 30 days",
                raw_value={"last_7d": returns_7d, "last_30d": returns_30d},
            )
        )

    # 3. Refund Frequency and History
    refund_count = features.get("refund_count", 0)
    refund_ratio = features.get("refund_ratio", 0.0)
    if refund_ratio >= 0.40 and refund_count >= 3:
        signals.append(
            RiskSignalDetail(
                name="REFUND_FREQUENCY",
                score_contribution=18,
                severity="HIGH",
                reason=f"High refund claims history ({refund_count} previous refunds, {int(refund_ratio * 100)}% refund rate)",
                raw_value={"count": refund_count, "ratio": refund_ratio},
            )
        )
    elif refund_count >= 2:
        signals.append(
            RiskSignalDetail(
                name="REFUND_FREQUENCY",
                score_contribution=10,
                severity="MEDIUM",
                reason=f"Repeated refund claims on previous orders ({refund_count} past refunds)",
                raw_value={"count": refund_count, "ratio": refund_ratio},
            )
        )

    # 4. Repeated Return Reason Pattern
    repeated_reason_count = features.get("repeated_reason_count", 0)
    current_reason = features.get("current_reason", "")
    if repeated_reason_count >= 3:
        signals.append(
            RiskSignalDetail(
                name="REPEATED_REASON",
                score_contribution=15,
                severity="HIGH",
                reason=f"Identical claim pattern: Reason '{current_reason}' claimed {repeated_reason_count} times previously",
                raw_value={"reason": current_reason, "occurrences": repeated_reason_count},
            )
        )
    elif repeated_reason_count >= 2:
        signals.append(
            RiskSignalDetail(
                name="REPEATED_REASON",
                score_contribution=8,
                severity="MEDIUM",
                reason=f"Repeated claim pattern: Reason '{current_reason}' claimed {repeated_reason_count} times previously",
                raw_value={"reason": current_reason, "occurrences": repeated_reason_count},
            )
        )

    # 5. Return Timing Relative to Delivery
    days_since_delivery = features.get("days_since_delivery")
    if days_since_delivery is not None and days_since_delivery == 0:
        signals.append(
            RiskSignalDetail(
                name="RETURN_TIMING",
                score_contribution=8,
                severity="LOW",
                reason="Immediate return claim submitted on the exact day of order delivery",
                raw_value={"days_since_delivery": days_since_delivery},
            )
        )

    # 6. Product Policy Context
    is_returnable = features.get("is_returnable", True)
    if not is_returnable:
        signals.append(
            RiskSignalDetail(
                name="PRODUCT_POLICY",
                score_contribution=10,
                severity="MEDIUM",
                reason="Return request submitted for a product designated as non-returnable by merchant policy",
                raw_value={"is_returnable": False},
            )
        )

    # 7. Evidence Availability
    evidence_count = features.get("evidence_count", 0)
    if evidence_count == 0:
        signals.append(
            RiskSignalDetail(
                name="EVIDENCE_PRESENCE",
                score_contribution=5,
                severity="LOW",
                reason="No supporting evidence or condition photos submitted with the return request",
                raw_value={"evidence_count": evidence_count},
            )
        )

    # 8. Evidence Duplicate Detection (Image Perceptual Hash Reuse)
    if features.get("evidence_duplicate_detected", False):
        signals.append(
            RiskSignalDetail(
                name="EVIDENCE_REUSE",
                score_contribution=18,
                severity="HIGH",
                reason="Evidence photo matches previously submitted return evidence (perceptual hash match)",
                raw_value={"duplicate_detected": True},
            )
        )

    # 9. Evidence Visual Quality & Readability
    quality_level = features.get("evidence_quality_level")
    if quality_level == "POOR":
        signals.append(
            RiskSignalDetail(
                name="EVIDENCE_QUALITY",
                score_contribution=12,
                severity="MEDIUM",
                reason="Uploaded evidence photo exhibits poor visual quality or severe blur, limiting verification reliability",
                raw_value={"quality_level": quality_level},
            )
        )

    # 10. Product Catalog Reference Similarity
    product_sim = features.get("product_similarity_score")
    if product_sim is not None and product_sim < 30.0:
        signals.append(
            RiskSignalDetail(
                name="PRODUCT_IMAGE_SIMILARITY",
                score_contribution=14,
                severity="MEDIUM",
                reason=f"Uploaded evidence exhibits low visual similarity ({product_sim}/100) with catalog reference product",
                raw_value={"product_similarity_score": product_sim},
            )
        )

    # 11. Overall Evidence Consistency
    consistency_score = features.get("evidence_consistency_score")
    if (
        features.get("evidence_analyzed", False)
        and consistency_score is not None
        and consistency_score < 40
    ):
        signals.append(
            RiskSignalDetail(
                name="EVIDENCE_CONSISTENCY",
                score_contribution=10,
                severity="LOW",
                reason=f"Overall visual evidence consistency score is low ({consistency_score}/100) across quality, reference matching, and claim signals",
                raw_value={"consistency_score": consistency_score},
            )
        )

    return signals

