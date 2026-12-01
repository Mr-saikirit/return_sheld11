from datetime import datetime
from typing import List, Any, Optional
from pydantic import BaseModel, Field, ConfigDict


class RiskSignalDetail(BaseModel):
    name: str = Field(..., description="Signal identifier (e.g. RETURN_RATIO, RECENT_RETURN_VELOCITY)")
    score_contribution: int = Field(..., description="Points added to composite risk score")
    severity: str = Field(..., description="LOW, MEDIUM, or HIGH severity flag")
    reason: str = Field(..., description="Human-readable explanation of why signal triggered")
    raw_value: Optional[Any] = Field(None, description="Extracted raw metric value")

    model_config = ConfigDict(from_attributes=True)


class RiskAssessmentResponse(BaseModel):
    id: Optional[int] = None
    return_id: int = Field(..., description="Target return request ID")
    return_reference: str = Field(..., description="Human-friendly return reference (RET-XXXX)")
    customer_id: Optional[int] = Field(None, description="Customer user ID")
    rule_score: Optional[int] = Field(None, ge=0, le=100, description="Deterministic rule engine score (0-100)")
    ml_probability: Optional[float] = Field(None, ge=0.0, le=1.0, description="Machine learning suspicious return probability (0.0-1.0)")
    ml_score: Optional[int] = Field(None, ge=0, le=100, description="ML probability converted to 0-100 scale")
    ml_available: bool = Field(True, description="Whether ML model was available during evaluation")
    final_risk_score: int = Field(..., ge=0, le=100, description="Combined final risk score from 0 to 100")
    risk_score: int = Field(..., ge=0, le=100, description="Composite risk score (alias to final_risk_score)")
    risk_level: str = Field(..., description="Risk tier: LOW, MEDIUM, or HIGH")
    recommended_action: str = Field(..., description="Action recommendation: AUTO_APPROVE, ADDITIONAL_REVIEW, or MANUAL_REVIEW")
    reasons: List[str] = Field(default_factory=list, description="Primary explainable risk reasons")
    signals: List[RiskSignalDetail] = Field(default_factory=list, description="Detailed breakdown of all contributing signals")
    engine_version: str = Field(default="2.0.0-rules+ml", description="Scoring engine version")
    evaluated_at: datetime = Field(..., description="Timestamp of evaluation")

    model_config = ConfigDict(from_attributes=True)

