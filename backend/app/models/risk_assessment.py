from datetime import datetime, timezone
from sqlalchemy import Column, Integer, Float, Boolean, String, JSON, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from backend.app.database.session import Base
from backend.app.models.base import TimestampMixin


class RiskAssessment(Base, TimestampMixin):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    return_request_id = Column(
        Integer,
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    customer_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    # Risk Score: 0 - 100 (Final composite score)
    risk_score = Column(Integer, nullable=False)
    # Rule Score: 0 - 100 (Deterministic rule engine contribution)
    rule_score = Column(Integer, nullable=True)
    # ML Probability: 0.0 - 1.0 (Machine learning suspicion probability)
    ml_probability = Column(Float, nullable=True)
    # ML Score: 0 - 100 (ml_probability * 100)
    ml_score = Column(Integer, nullable=True)
    # Flag whether ML model was available for evaluation
    ml_available = Column(Boolean, default=True, nullable=False)
    # Risk Level: LOW / MEDIUM / HIGH
    risk_level = Column(String(20), nullable=False)
    # Recommended Action: AUTO_APPROVE / ADDITIONAL_REVIEW / MANUAL_REVIEW
    recommended_action = Column(String(50), nullable=False)
    # Explainable reasons: list of human-readable driver descriptions
    reasons = Column(JSON, default=list, nullable=False)
    # Detailed signal breakdown: list of dicts with name, contribution, value, reason
    signals = Column(JSON, default=list, nullable=False)

    evaluated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    engine_version = Column(String(50), default="2.0.0-rules+ml", nullable=False)

    return_request = relationship("ReturnRequest", back_populates="risk_assessment")
    customer = relationship("User")

    @property
    def final_risk_score(self) -> int:
        """Alias for risk_score representing the combined risk score."""
        return self.risk_score
