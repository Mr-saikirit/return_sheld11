"""
Pydantic Schemas for Phase 6 Merchant Decision & Operations Layer.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict

from .constants import REJECTION_REASONS, ESCALATION_REASONS


class DecisionApproveRequest(BaseModel):
    merchant_note: Optional[str] = Field(None, description="Optional internal note regarding approval justification.")
    refund_amount: Optional[float] = Field(None, ge=0.0, description="Optional custom refund amount if different from default.")


class DecisionRejectRequest(BaseModel):
    reason: str = Field(..., description=f"Structured rejection reason. Allowed: {REJECTION_REASONS}")
    customer_message: Optional[str] = Field(None, description="Polite customer-safe explanation. If omitted, standard policy message is used.")
    internal_note: Optional[str] = Field(None, description="Confidential internal note explaining the rejection driver.")


class DecisionRequestEvidenceRequest(BaseModel):
    instructions: str = Field(..., min_length=5, description="Clear instructions for the customer specifying required evidence.")
    internal_note: Optional[str] = Field(None, description="Optional internal staff context.")


class DecisionEscalateRequest(BaseModel):
    reason: str = Field(..., description=f"Structured escalation reason. Allowed: {ESCALATION_REASONS}")
    internal_note: Optional[str] = Field(None, description="Detailed context for senior team or fraud investigator.")


class InternalNoteCreate(BaseModel):
    note: str = Field(..., min_length=1, description="Internal merchant note.")


class InternalNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    return_request_id: int
    merchant_id: int
    merchant_name: Optional[str] = None
    note: str
    created_at: datetime


class AuditLogEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    return_request_id: int
    actor_id: Optional[int] = None
    actor_role: str
    actor_name: Optional[str] = None
    action: str
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    reason: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime


class MerchantDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    return_request_id: int
    merchant_id: int
    merchant_name: Optional[str] = None
    decision: str
    reason: Optional[str] = None
    customer_message: Optional[str] = None
    internal_note: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    decided_at: datetime


class RecommendedActionResponse(BaseModel):
    recommended_action: str
    recommendation_reason: str
    risk_score: int
    risk_level: str
    is_recommendation_only: bool = True
