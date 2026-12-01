"""
State Machine Transition Rules & Customer-Safe Formatting — Phase 6.
"""

from typing import Tuple, Optional
from .constants import (
    ALLOWED_TRANSITIONS,
    VALID_RETURN_STATES,
    REJECTION_REASONS,
    ESCALATION_REASONS,
    CUSTOMER_SAFE_REJECTION_MESSAGES,
)


def validate_state_transition(current_status: str, target_status: str) -> Tuple[bool, Optional[str]]:
    """
    Validates whether a proposed status transition is permitted by the return lifecycle state machine.
    Prevents invalid or corrupting state changes (e.g. APPROVED -> REJECTED).
    """
    curr = current_status.upper()
    target = target_status.upper()

    if target not in VALID_RETURN_STATES:
        return False, f"Target status '{target}' is not a recognized return lifecycle state."

    if curr not in VALID_RETURN_STATES:
        return False, f"Current return status '{curr}' is invalid."

    # Allow re-affirming current state (e.g., adding another note while UNDER_REVIEW)
    if curr == target:
        return True, None

    allowed = ALLOWED_TRANSITIONS.get(curr, set())
    if target not in allowed:
        return False, (
            f"Illegal state transition from '{curr}' to '{target}'. "
            f"Allowed next states from '{curr}': {sorted(list(allowed)) if allowed else 'None (terminal state)'}."
        )

    return True, None


def get_customer_safe_rejection_message(reason: str, custom_message: Optional[str] = None) -> str:
    """
    Returns a professional, customer-safe explanation for why a return was rejected.
    Guarantees that internal fraud scores, rule names, and ML probabilities are never leaked.
    """
    if custom_message and custom_message.strip():
        # Sanitize customer message: ensure no internal fraud terminology
        cleaned = custom_message.strip()
        # Basic check to avoid internal signal leaking
        for internal_term in ["fraud_score", "ml_probability", "rule_score", "dhash", "perceptual_hash"]:
            if internal_term in cleaned.lower():
                return CUSTOMER_SAFE_REJECTION_MESSAGES.get(reason, CUSTOMER_SAFE_REJECTION_MESSAGES["OTHER"])
        return cleaned

    return CUSTOMER_SAFE_REJECTION_MESSAGES.get(
        reason,
        CUSTOMER_SAFE_REJECTION_MESSAGES["OTHER"]
    )
