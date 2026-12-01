from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from backend.app.schemas.risk import RiskAssessmentResponse


class ReturnCreate(BaseModel):
    order_id: int
    product_id: int
    reason: str = Field(..., min_length=3)
    reason_details: str = Field(default="", max_length=1500)


class ReturnStatusUpdate(BaseModel):
    status: Optional[str] = Field(None, description="PENDING, UNDER_REVIEW, APPROVED, REJECTED, COMPLETED")
    refund_status: Optional[str] = Field(None, description="NOT_REQUESTED, PENDING, APPROVED, REFUNDED, REJECTED")


from backend.app.evidence_analysis.schemas import EvidenceAnalysisResponse
from backend.app.decision_engine.schemas import (
    MerchantDecisionResponse,
    InternalNoteResponse,
    AuditLogEventResponse,
)


class EvidenceFileRead(BaseModel):
    id: int
    return_request_id: int
    file_name: str
    file_path: str
    mime_type: str
    file_size_bytes: Optional[int] = None
    created_at: datetime
    analysis: Optional[EvidenceAnalysisResponse] = None

    model_config = ConfigDict(from_attributes=True)


class ReturnRead(BaseModel):
    id: int
    return_reference: str
    order_id: int
    order_number: Optional[str] = None
    user_id: int
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    product_id: int
    product_name: Optional[str] = None
    product_image: Optional[str] = None
    product_category: Optional[str] = None
    product_price: Optional[float] = None
    reason: str
    reason_details: str
    status: str
    refund_status: str
    refund_amount: float
    customer_message: Optional[str] = None
    created_at: datetime
    evidence_files: List[EvidenceFileRead] = []
    risk_assessment: Optional[RiskAssessmentResponse] = None
    merchant_decision: Optional[MerchantDecisionResponse] = None
    internal_notes: Optional[List[InternalNoteResponse]] = None
    audit_trail: Optional[List[AuditLogEventResponse]] = None

    model_config = ConfigDict(from_attributes=True)

