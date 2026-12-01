"""
Decision Engine Constants & Transition Rules — Phase 6.

Centralizes operational action recommendations, valid return lifecycle states,
structured rejection/escalation reasons, and state machine transition constraints.
"""

from typing import Dict, Set

# Operational Actions (Guidance Recommendations only; never automatically executed)
ACTION_AUTO_APPROVE_RECOMMENDED = "AUTO_APPROVE_RECOMMENDED"
ACTION_STANDARD_REVIEW = "STANDARD_REVIEW"
ACTION_ADDITIONAL_REVIEW = "ADDITIONAL_REVIEW"
ACTION_MANUAL_REVIEW = "MANUAL_REVIEW"

RECOMMENDED_ACTIONS = [
    ACTION_AUTO_APPROVE_RECOMMENDED,
    ACTION_STANDARD_REVIEW,
    ACTION_ADDITIONAL_REVIEW,
    ACTION_MANUAL_REVIEW,
]

# Return Lifecycle States
STATE_REQUESTED = "REQUESTED"
STATE_PENDING = "PENDING"
STATE_UNDER_REVIEW = "UNDER_REVIEW"
STATE_ADDITIONAL_EVIDENCE_REQUIRED = "ADDITIONAL_EVIDENCE_REQUIRED"
STATE_APPROVED = "APPROVED"
STATE_REJECTED = "REJECTED"
STATE_ESCALATED = "ESCALATED"
STATE_COMPLETED = "COMPLETED"

VALID_RETURN_STATES = [
    STATE_REQUESTED,
    STATE_PENDING,
    STATE_UNDER_REVIEW,
    STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    STATE_APPROVED,
    STATE_REJECTED,
    STATE_ESCALATED,
    STATE_COMPLETED,
]

# Allowed State Machine Transitions
ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    STATE_PENDING: {
        STATE_UNDER_REVIEW,
        STATE_APPROVED,
        STATE_REJECTED,
        STATE_ADDITIONAL_EVIDENCE_REQUIRED,
        STATE_ESCALATED,
    },
    STATE_REQUESTED: {
        STATE_UNDER_REVIEW,
        STATE_APPROVED,
        STATE_REJECTED,
        STATE_ADDITIONAL_EVIDENCE_REQUIRED,
        STATE_ESCALATED,
    },
    STATE_UNDER_REVIEW: {
        STATE_APPROVED,
        STATE_REJECTED,
        STATE_ADDITIONAL_EVIDENCE_REQUIRED,
        STATE_ESCALATED,
    },
    STATE_ADDITIONAL_EVIDENCE_REQUIRED: {
        STATE_UNDER_REVIEW,  # Automatically upon uploading new evidence
        STATE_REJECTED,
        STATE_ESCALATED,
    },
    STATE_ESCALATED: {
        STATE_UNDER_REVIEW,
        STATE_APPROVED,
        STATE_REJECTED,
        STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    },
    STATE_APPROVED: {
        STATE_COMPLETED,
    },
    STATE_REJECTED: set(),   # Terminal state
    STATE_COMPLETED: set(),  # Terminal state
}

# Structured Rejection Reasons
REJECTION_REASONS = [
    "RETURN_WINDOW_EXPIRED",
    "PRODUCT_NON_RETURNABLE",
    "INSUFFICIENT_EVIDENCE",
    "POLICY_VIOLATION",
    "DUPLICATE_RETURN_PATTERN",
    "EVIDENCE_INCONSISTENCY",
    "MANUAL_REVIEW_DECISION",
    "OTHER",
]

# Default Customer-Safe Explanations for Rejection Reasons
CUSTOMER_SAFE_REJECTION_MESSAGES: Dict[str, str] = {
    "RETURN_WINDOW_EXPIRED": "Your return request was submitted outside of the allowed store return policy window.",
    "PRODUCT_NON_RETURNABLE": "This product is designated as non-returnable under our standard store policy.",
    "INSUFFICIENT_EVIDENCE": "The submitted photo evidence was insufficient to verify the reported condition.",
    "POLICY_VIOLATION": "The return claim does not meet our store return guidelines and terms of service.",
    "DUPLICATE_RETURN_PATTERN": "The claim could not be processed in accordance with our return verification policy.",
    "EVIDENCE_INCONSISTENCY": "The submitted visual documentation did not meet product verification criteria.",
    "MANUAL_REVIEW_DECISION": "After manual review by our returns team, this return claim could not be accepted.",
    "OTHER": "Your return request did not meet our verification criteria under store return policy.",
}

# Structured Escalation Reasons
ESCALATION_REASONS = [
    "HIGH_RISK_PATTERN",
    "MULTIPLE_SIGNAL_CONFLICT",
    "EVIDENCE_CONFLICT",
    "HIGH_VALUE_RETURN",
    "MANUAL_INVESTIGATION_REQUIRED",
    "OTHER",
]

# Audit Log Action Codes
ACTION_RETURN_CREATED = "RETURN_CREATED"
ACTION_RISK_ANALYZED = "RISK_ANALYZED"
ACTION_EVIDENCE_ANALYZED = "EVIDENCE_ANALYZED"
ACTION_EVIDENCE_UPLOADED = "EVIDENCE_UPLOADED"
ACTION_EVIDENCE_REQUESTED = "EVIDENCE_REQUESTED"
ACTION_RETURN_APPROVED = "RETURN_APPROVED"
ACTION_RETURN_REJECTED = "RETURN_REJECTED"
ACTION_RETURN_ESCALATED = "RETURN_ESCALATED"
ACTION_NOTE_ADDED = "NOTE_ADDED"
