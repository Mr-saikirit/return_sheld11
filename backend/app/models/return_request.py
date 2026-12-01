from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database.session import Base
from backend.app.models.base import TimestampMixin


class ReturnRequest(Base, TimestampMixin):
    __tablename__ = "return_requests"

    id = Column(Integer, primary_key=True, index=True)
    return_reference = Column(String(100), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    reason = Column(String(200), nullable=False)
    reason_details = Column(Text, default="", nullable=False)
    status = Column(String(50), default="PENDING", nullable=False)  # PENDING, UNDER_REVIEW, ADDITIONAL_EVIDENCE_REQUIRED, APPROVED, REJECTED, ESCALATED, COMPLETED
    refund_status = Column(String(50), default="NONE", nullable=False)  # NONE, PENDING, APPROVED, COMPLETED, REJECTED
    refund_amount = Column(Float, default=0.0, nullable=False)
    customer_message = Column(Text, nullable=True)  # Safe instructions or status updates for customer

    user = relationship("User", back_populates="return_requests")
    order = relationship("Order", back_populates="return_requests")
    product = relationship("Product", back_populates="return_requests")
    risk_assessment = relationship("RiskAssessment", back_populates="return_request", uselist=False, cascade="all, delete-orphan")
    evidence_files = relationship("EvidenceFile", back_populates="return_request", cascade="all, delete-orphan")
    decisions = relationship("MerchantDecision", back_populates="return_request", cascade="all, delete-orphan", order_by="MerchantDecision.created_at.desc()")
    audit_events = relationship("ReturnDecisionEvent", back_populates="return_request", cascade="all, delete-orphan", order_by="ReturnDecisionEvent.created_at.asc()")
    internal_notes = relationship("InternalNote", back_populates="return_request", cascade="all, delete-orphan", order_by="InternalNote.created_at.desc()")

