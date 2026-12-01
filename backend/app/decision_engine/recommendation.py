"""
Operational Action Recommendation Engine — Phase 6.

Translates multi-layer risk assessment results (Rules + ML + Evidence Intelligence)
into operational action recommendations for merchants.

GOVERNANCE DIRECTIVE:
All outputs from this engine are recommendations intended to guide merchant decision-makers.
Return Shield NEVER executes automated return rejections, approvals, or customer account
actions without merchant confirmation.
"""

from typing import Tuple, List, Optional
from .constants import (
    ACTION_AUTO_APPROVE_RECOMMENDED,
    ACTION_STANDARD_REVIEW,
    ACTION_ADDITIONAL_REVIEW,
    ACTION_MANUAL_REVIEW,
)


def get_recommended_action(
    risk_score: int,
    risk_level: str,
    signals: Optional[List[dict]] = None,
) -> Tuple[str, str]:
    """
    Computes an operational action recommendation and explanatory rationale
    based on the composite risk score and risk tier.

    Returns:
        (recommended_action, recommendation_reason)
    """
    clamped_score = max(0, min(100, risk_score))

    if clamped_score <= 15:
        action = ACTION_AUTO_APPROVE_RECOMMENDED
        reason = (
            f"Minimal risk score ({clamped_score}/100) with clean return profile. "
            "Recommended for accelerated or standard approval."
        )
    elif clamped_score <= 29:
        action = ACTION_STANDARD_REVIEW
        reason = (
            f"Low risk score ({clamped_score}/100) within normal variance. "
            "Standard operational return verification recommended."
        )
    elif clamped_score <= 69:
        action = ACTION_ADDITIONAL_REVIEW
        reason = (
            f"Moderate risk score ({clamped_score}/100) with elevated signals. "
            "Additional inspection of merchandise condition or claim history recommended."
        )
    else:
        action = ACTION_MANUAL_REVIEW
        reason = (
            f"High risk score ({clamped_score}/100) driven by compounding behavioral or evidence indicators. "
            "Manual review and supervisor or specialist investigation recommended."
        )

    # Signal-based adjustment: if high-severity adverse signals are detected, elevate to at least ADDITIONAL_REVIEW
    if signals and any(s.get("severity") == "HIGH" for s in signals):
        if action in (ACTION_AUTO_APPROVE_RECOMMENDED, ACTION_STANDARD_REVIEW):
            action = ACTION_ADDITIONAL_REVIEW
            reason = (
                f"Risk score is {clamped_score}/100, but high-severity adverse signals were detected. "
                "Additional inspection of merchandise condition or claim history recommended."
            )

    return action, reason
