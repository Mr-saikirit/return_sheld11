"""
Merchant Decision, Audit Log, and Internal Notes Database Models — Phase 6.

Provides persistent, auditable models for:
1. MerchantDecision: Recorded merchant decisions (APPROVE, REJECT, REQUEST_EVIDENCE, ESCALATE).
2. ReturnDecisionEvent: Immutable audit log tracking lifecycle events and status transitions.
3. InternalNote: Confidential merchant/staff notes attached to a return claim.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship

from backend.app.database.session import Base
from backend.app.models.base import TimestampMixin


class MerchantDecision(Base, TimestampMixin):
    """
    Records a formal merchant decision on a return request.
    The merchant maintains final authority over approvals, rejections,
    evidence requests, and escalations.
    """
    __tablename__ = "merchant_decisions"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(Integer, ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    decision = Column(String(50), nullable=False)  # APPROVED, REJECTED, ADDITIONAL_EVIDENCE_REQUIRED, ESCALATED
    reason = Column(String(100), nullable=True)     # Structured enum reason code
    customer_message = Column(Text, nullable=True)  # Safe message shown to customer
    internal_note = Column(Text, nullable=True)     # Private merchant-only note
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)

    return_request = relationship("ReturnRequest", back_populates="decisions")
    merchant = relationship("User")


class ReturnDecisionEvent(Base):
    """
    Immutable audit log event for all return operations.
    Captures who did what, when, previous status, new status, and context.
    """
    __tablename__ = "return_decision_events"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(Integer, ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_role = Column(String(50), nullable=False, default="merchant")  # merchant, admin, customer, system

    action = Column(String(50), nullable=False)  # RETURN_CREATED, RISK_ANALYZED, EVIDENCE_ANALYZED, EVIDENCE_UPLOADED, EVIDENCE_REQUESTED, RETURN_APPROVED, RETURN_REJECTED, RETURN_ESCALATED, NOTE_ADDED
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=True)
    reason = Column(String(100), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    return_request = relationship("ReturnRequest", back_populates="audit_events")
    actor = relationship("User")


class InternalNote(Base, TimestampMixin):
    """
    Confidential internal merchant notes attached to a return claim.
    Strictly isolated and never accessible to customer accounts.
    """
    __tablename__ = "internal_notes"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(Integer, ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    note = Column(Text, nullable=False)

    return_request = relationship("ReturnRequest", back_populates="internal_notes")
    merchant = relationship("User")
