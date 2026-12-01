from typing import List, Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.return_request import ReturnRequest
from backend.app.core.config import settings
from backend.app.core.security import get_current_token_payload
from backend.app.core.logging import logger
from backend.app.schemas.risk import RiskAssessmentResponse
from backend.app.schemas.return_request import (
    ReturnCreate,
    ReturnRead,
    ReturnStatusUpdate,
    EvidenceFileRead,
)
from backend.app.services.return_service import (
    create_return_request,
    get_return_requests,
    get_return_by_id,
    update_return_status,
    attach_evidence,
)
from backend.app.fraud_engine.risk_scoring import evaluate_return_risk
from backend.app.evidence_analysis.schemas import EvidenceAnalysisResponse
from backend.app.evidence_analysis.evidence_analyzer import analyze_evidence_file
from backend.app.models.decision import MerchantDecision, ReturnDecisionEvent, InternalNote
from backend.app.decision_engine.constants import (
    STATE_APPROVED,
    STATE_REJECTED,
    STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    STATE_ESCALATED,
    STATE_UNDER_REVIEW,
    REJECTION_REASONS,
    ESCALATION_REASONS,
    ACTION_RISK_ANALYZED,
    ACTION_RETURN_APPROVED,
    ACTION_RETURN_REJECTED,
    ACTION_EVIDENCE_REQUESTED,
    ACTION_RETURN_ESCALATED,
    ACTION_NOTE_ADDED,
)
from backend.app.decision_engine.schemas import (
    DecisionApproveRequest,
    DecisionRejectRequest,
    DecisionRequestEvidenceRequest,
    DecisionEscalateRequest,
    InternalNoteCreate,
    InternalNoteResponse,
    AuditLogEventResponse,
    MerchantDecisionResponse,
)
from backend.app.decision_engine.rules import (
    validate_state_transition,
    get_customer_safe_rejection_message,
)

router = APIRouter()


def _evidence_file_url(evidence_id: int) -> str:
    return f"{settings.API_V1_PREFIX}/evidence/{evidence_id}/file"


def _format_return(ret: ReturnRequest, is_merchant: bool = True) -> Dict[str, Any]:
    """
    Transforms ReturnRequest model into ReturnRead response dictionary.
    Safety constraint: Risk assessments, internal notes, decisions, and audit trails
    are only exposed to merchants/admins.
    Customers receive clean return details with risk_assessment=None and no internal evidence metrics.
    """
    evidence_files = []
    for ef in ret.evidence_files:
        analysis_resp = None
        if is_merchant and ef.analysis:
            a = ef.analysis
            analysis_resp = EvidenceAnalysisResponse(
                id=a.id,
                evidence_id=a.evidence_file_id,
                return_request_id=ret.id,
                analysis_status=a.analysis_status,
                quality_level=a.quality_level,
                blur_score=a.blur_score or 0.0,
                brightness_score=a.brightness_score or 0.0,
                contrast_score=a.contrast_score or 0.0,
                perceptual_hash=a.perceptual_hash or "",
                duplicate_detected=a.duplicate_detected,
                matched_evidence_id=a.matched_evidence_id,
                product_similarity_score=a.product_similarity_score,
                similarity_level=a.similarity_level,
                similarity_status=a.similarity_status,
                damage_signal=a.damage_signal,
                damage_confidence=a.damage_confidence,
                evidence_consistency_score=a.evidence_consistency_score,
                consistency_level=a.consistency_level,
                analyzer_version=a.analyzer_version,
                created_at=a.created_at,
            )

        evidence_files.append(
            EvidenceFileRead(
                id=ef.id,
                return_request_id=ef.return_request_id,
                file_name=ef.file_name,
                file_path=_evidence_file_url(ef.id),
                mime_type=ef.mime_type,
                file_size_bytes=ef.file_size_bytes,
                created_at=ef.created_at,
                analysis=analysis_resp,
            )
        )

    risk_assessment_data = None
    merchant_decision_data = None
    internal_notes_data = None
    audit_trail_data = None

    if is_merchant:
        if ret.risk_assessment:
            ra = ret.risk_assessment
            risk_assessment_data = RiskAssessmentResponse(
                id=ra.id,
                return_id=ra.return_request_id,
                return_reference=ret.return_reference,
                customer_id=ra.customer_id,
                rule_score=ra.rule_score,
                ml_probability=ra.ml_probability,
                ml_score=ra.ml_score,
                ml_available=ra.ml_available if hasattr(ra, "ml_available") else True,
                final_risk_score=ra.risk_score,
                risk_score=ra.risk_score,
                risk_level=ra.risk_level,
                recommended_action=ra.recommended_action,
                reasons=ra.reasons or [],
                signals=ra.signals or [],
                engine_version=ra.engine_version,
                evaluated_at=ra.evaluated_at,
            )

        if ret.decisions and len(ret.decisions) > 0:
            latest_d = ret.decisions[0]
            merchant_name = latest_d.merchant.full_name if latest_d.merchant else f"Merchant #{latest_d.merchant_id}"
            merchant_decision_data = MerchantDecisionResponse(
                id=latest_d.id,
                return_request_id=ret.id,
                merchant_id=latest_d.merchant_id,
                merchant_name=merchant_name,
                decision=latest_d.decision,
                reason=latest_d.reason,
                customer_message=latest_d.customer_message,
                internal_note=latest_d.internal_note,
                previous_status=latest_d.previous_status,
                new_status=latest_d.new_status,
                decided_at=latest_d.created_at,
            )

        internal_notes_data = [
            InternalNoteResponse(
                id=n.id,
                return_request_id=ret.id,
                merchant_id=n.merchant_id,
                merchant_name=n.merchant.full_name if n.merchant else f"Merchant #{n.merchant_id}",
                note=n.note,
                created_at=n.created_at,
            )
            for n in ret.internal_notes
        ]

        audit_trail_data = [
            AuditLogEventResponse(
                id=e.id,
                return_request_id=ret.id,
                actor_id=e.actor_id,
                actor_role=e.actor_role,
                actor_name=e.actor.full_name if e.actor else ("System Engine" if e.actor_role == "system" else None),
                action=e.action,
                previous_status=e.previous_status,
                new_status=e.new_status,
                reason=e.reason,
                note=e.note,
                created_at=e.created_at,
            )
            for e in ret.audit_events
        ]

    return {
        "id": ret.id,
        "return_reference": ret.return_reference,
        "order_id": ret.order_id,
        "order_number": ret.order.order_number if ret.order else None,
        "user_id": ret.user_id,
        "customer_name": ret.user.full_name if ret.user else None,
        "customer_email": ret.user.email if ret.user else None,
        "product_id": ret.product_id,
        "product_name": ret.product.name if ret.product else None,
        "product_image": ret.product.image_url if ret.product else None,
        "product_category": ret.product.category if ret.product else None,
        "product_price": ret.product.price if ret.product else None,
        "reason": ret.reason,
        "reason_details": ret.reason_details,
        "status": ret.status,
        "refund_status": ret.refund_status,
        "refund_amount": ret.refund_amount,
        "customer_message": ret.customer_message,
        "created_at": ret.created_at,
        "evidence_files": evidence_files,
        "risk_assessment": risk_assessment_data,
        "merchant_decision": merchant_decision_data,
        "internal_notes": internal_notes_data,
        "audit_trail": audit_trail_data,
    }



@router.post("", response_model=ReturnRead, status_code=status.HTTP_201_CREATED)
def submit_return_request(
    return_in: ReturnCreate,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Submit a return request for an eligible order item and run initial risk analysis."""
    user_id = int(token_payload["sub"])
    return_req = create_return_request(db, user_id=user_id, return_in=return_in)
    # Run Return Shield Combined Risk Engine immediately
    try:
        evaluate_return_risk(db, return_id=return_req.id)
        db.refresh(return_req)
    except Exception:
        # Avoid blocking return submission if risk engine encountered an issue
        logger.exception("Initial risk assessment failed for return %s.", return_req.id)
    return _format_return(return_req, is_merchant=False)


@router.get("", response_model=List[ReturnRead])
def list_return_requests(
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve return requests (customers see their own, merchants see all)."""
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]
    returns = get_return_requests(db, user_id=user_id, is_merchant=is_merchant)
    return [_format_return(r, is_merchant=is_merchant) for r in returns]


@router.get("/{return_id}", response_model=ReturnRead)
def retrieve_return_request(
    return_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve details of a single return request."""
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=is_merchant)
    return _format_return(return_req, is_merchant=is_merchant)


@router.patch("/{return_id}/status", response_model=ReturnRead)
def update_status(
    return_id: int,
    update_in: ReturnStatusUpdate,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant-only endpoint to update return and refund status."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can update return statuses.",
        )
    return_req = update_return_status(db, return_id=return_id, update_in=update_in)
    return _format_return(return_req, is_merchant=True)


@router.post("/{return_id}/evidence", response_model=EvidenceFileRead, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    return_id: int,
    file: UploadFile = File(...),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Upload and attach photo evidence to a return request."""
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]
    evidence = await attach_evidence(db, return_id=return_id, user_id=user_id, file=file, is_merchant=is_merchant)

    # Perform automated image intelligence analysis if file is an image format
    analysis_resp = None
    try:
        mime = (evidence.mime_type or "").lower()
        if mime.startswith("image/") or evidence.file_name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            analysis = analyze_evidence_file(db, evidence)
            # Re-evaluate return risk with newly extracted evidence signals
            evaluate_return_risk(db, return_id=return_id)
            db.refresh(evidence)
            if is_merchant and analysis:
                analysis_resp = EvidenceAnalysisResponse(
                    id=analysis.id,
                    evidence_id=analysis.evidence_file_id,
                    return_request_id=return_id,
                    analysis_status=analysis.analysis_status,
                    quality_level=analysis.quality_level,
                    blur_score=analysis.blur_score or 0.0,
                    brightness_score=analysis.brightness_score or 0.0,
                    contrast_score=analysis.contrast_score or 0.0,
                    perceptual_hash=analysis.perceptual_hash or "",
                    duplicate_detected=analysis.duplicate_detected,
                    matched_evidence_id=analysis.matched_evidence_id,
                    product_similarity_score=analysis.product_similarity_score,
                    similarity_level=analysis.similarity_level,
                    similarity_status=analysis.similarity_status,
                    damage_signal=analysis.damage_signal,
                    damage_confidence=analysis.damage_confidence,
                    evidence_consistency_score=analysis.evidence_consistency_score,
                    consistency_level=analysis.consistency_level,
                    analyzer_version=analysis.analyzer_version,
                    created_at=analysis.created_at,
                )
    except Exception:
        # Non-blocking analysis fallback to ensure upload succeeds
        logger.exception("Evidence analysis failed for return %s.", return_id)

    return EvidenceFileRead(
        id=evidence.id,
        return_request_id=evidence.return_request_id,
        file_name=evidence.file_name,
        file_path=_evidence_file_url(evidence.id),
        mime_type=evidence.mime_type,
        file_size_bytes=evidence.file_size_bytes,
        created_at=evidence.created_at,
        analysis=analysis_resp,
    )


@router.post("/{return_id}/analyze-risk", response_model=RiskAssessmentResponse)
def analyze_return_risk(
    return_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """
    Execute Return Shield Combined Risk Engine to evaluate risk for a return request.
    Extracts features, evaluates deterministic rules, computes ML probability, and combines
    them (70% rule / 30% ML) with explainable reasons and recommendations.
    """
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]
    return_req = get_return_by_id(
        db, return_id=return_id, user_id=user_id, is_merchant=is_merchant
    )

    assessment = evaluate_return_risk(db, return_id=return_id)

    # Log audit event for risk analysis
    audit = ReturnDecisionEvent(
        return_request_id=return_id,
        actor_id=user_id if is_merchant else None,
        actor_role="merchant" if is_merchant else "system",
        action=ACTION_RISK_ANALYZED,
        previous_status=return_req.status,
        new_status=return_req.status,
        note=f"Evaluated Risk Score: {assessment.risk_score}/100 ({assessment.risk_level}), Recommendation: {assessment.recommended_action}",
    )
    db.add(audit)
    db.commit()

    return RiskAssessmentResponse(
        id=assessment.id,
        return_id=assessment.return_request_id,
        return_reference=return_req.return_reference,
        customer_id=assessment.customer_id,
        rule_score=assessment.rule_score,
        ml_probability=assessment.ml_probability,
        ml_score=assessment.ml_score,
        ml_available=assessment.ml_available if hasattr(assessment, "ml_available") else True,
        final_risk_score=assessment.risk_score,
        risk_score=assessment.risk_score,
        risk_level=assessment.risk_level,
        recommended_action=assessment.recommended_action,
        reasons=assessment.reasons or [],
        signals=assessment.signals or [],
        engine_version=assessment.engine_version,
        evaluated_at=assessment.evaluated_at,
    )


# ==============================================================================
# Phase 6: Merchant Decision & Return Operations Endpoints
# ==============================================================================

@router.post("/{return_id}/approve", response_model=ReturnRead)
def approve_return(
    return_id: int,
    payload: DecisionApproveRequest = DecisionApproveRequest(),
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant approves a return request. Authorizes refund and records immutable audit log."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can approve return claims.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    is_valid, err_msg = validate_state_transition(return_req.status, STATE_APPROVED)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    prev_status = return_req.status
    return_req.status = STATE_APPROVED
    return_req.refund_status = "APPROVED"
    if payload.refund_amount is not None:
        return_req.refund_amount = payload.refund_amount

    return_req.customer_message = "Your return request has been approved. Your refund has been authorized under store policy."

    decision = MerchantDecision(
        return_request_id=return_req.id,
        merchant_id=user_id,
        decision=STATE_APPROVED,
        customer_message=return_req.customer_message,
        internal_note=payload.merchant_note,
        previous_status=prev_status,
        new_status=STATE_APPROVED,
    )
    db.add(decision)

    audit = ReturnDecisionEvent(
        return_request_id=return_req.id,
        actor_id=user_id,
        actor_role=role,
        action=ACTION_RETURN_APPROVED,
        previous_status=prev_status,
        new_status=STATE_APPROVED,
        note=payload.merchant_note or "Return claim approved by merchant.",
    )
    db.add(audit)

    db.commit()
    db.refresh(return_req)
    return _format_return(return_req, is_merchant=True)


@router.post("/{return_id}/reject", response_model=ReturnRead)
def reject_return(
    return_id: int,
    payload: DecisionRejectRequest,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant rejects a return request with structured reason and safe customer explanation."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can reject return claims.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    if payload.reason not in REJECTION_REASONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid rejection reason '{payload.reason}'. Allowed reasons: {REJECTION_REASONS}",
        )

    is_valid, err_msg = validate_state_transition(return_req.status, STATE_REJECTED)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    prev_status = return_req.status
    return_req.status = STATE_REJECTED
    return_req.refund_status = "REJECTED"

    safe_msg = get_customer_safe_rejection_message(payload.reason, payload.customer_message)
    return_req.customer_message = safe_msg

    decision = MerchantDecision(
        return_request_id=return_req.id,
        merchant_id=user_id,
        decision=STATE_REJECTED,
        reason=payload.reason,
        customer_message=safe_msg,
        internal_note=payload.internal_note,
        previous_status=prev_status,
        new_status=STATE_REJECTED,
    )
    db.add(decision)

    audit = ReturnDecisionEvent(
        return_request_id=return_req.id,
        actor_id=user_id,
        actor_role=role,
        action=ACTION_RETURN_REJECTED,
        previous_status=prev_status,
        new_status=STATE_REJECTED,
        reason=payload.reason,
        note=payload.internal_note or f"Return rejected for reason: {payload.reason}",
    )
    db.add(audit)

    db.commit()
    db.refresh(return_req)
    return _format_return(return_req, is_merchant=True)


@router.post("/{return_id}/request-evidence", response_model=ReturnRead)
def request_additional_evidence(
    return_id: int,
    payload: DecisionRequestEvidenceRequest,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant requests additional evidence from customer, transitioning state to ADDITIONAL_EVIDENCE_REQUIRED."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can request additional evidence.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    is_valid, err_msg = validate_state_transition(return_req.status, STATE_ADDITIONAL_EVIDENCE_REQUIRED)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    prev_status = return_req.status
    return_req.status = STATE_ADDITIONAL_EVIDENCE_REQUIRED
    return_req.customer_message = payload.instructions.strip()

    decision = MerchantDecision(
        return_request_id=return_req.id,
        merchant_id=user_id,
        decision=STATE_ADDITIONAL_EVIDENCE_REQUIRED,
        customer_message=return_req.customer_message,
        internal_note=payload.internal_note,
        previous_status=prev_status,
        new_status=STATE_ADDITIONAL_EVIDENCE_REQUIRED,
    )
    db.add(decision)

    audit = ReturnDecisionEvent(
        return_request_id=return_req.id,
        actor_id=user_id,
        actor_role=role,
        action=ACTION_EVIDENCE_REQUESTED,
        previous_status=prev_status,
        new_status=STATE_ADDITIONAL_EVIDENCE_REQUIRED,
        note=f"Instructions sent to customer: {payload.instructions.strip()}",
    )
    db.add(audit)

    db.commit()
    db.refresh(return_req)
    return _format_return(return_req, is_merchant=True)


@router.post("/{return_id}/escalate", response_model=ReturnRead)
def escalate_return(
    return_id: int,
    payload: DecisionEscalateRequest,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant escalates a return claim for specialist or supervisor review."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can escalate return claims.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    if payload.reason not in ESCALATION_REASONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid escalation reason '{payload.reason}'. Allowed reasons: {ESCALATION_REASONS}",
        )

    is_valid, err_msg = validate_state_transition(return_req.status, STATE_ESCALATED)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err_msg)

    prev_status = return_req.status
    return_req.status = STATE_ESCALATED
    return_req.customer_message = "Your return claim has been assigned to a specialist for review."

    decision = MerchantDecision(
        return_request_id=return_req.id,
        merchant_id=user_id,
        decision=STATE_ESCALATED,
        reason=payload.reason,
        customer_message=return_req.customer_message,
        internal_note=payload.internal_note,
        previous_status=prev_status,
        new_status=STATE_ESCALATED,
    )
    db.add(decision)

    audit = ReturnDecisionEvent(
        return_request_id=return_req.id,
        actor_id=user_id,
        actor_role=role,
        action=ACTION_RETURN_ESCALATED,
        previous_status=prev_status,
        new_status=STATE_ESCALATED,
        reason=payload.reason,
        note=payload.internal_note or f"Return escalated: {payload.reason}",
    )
    db.add(audit)

    db.commit()
    db.refresh(return_req)
    return _format_return(return_req, is_merchant=True)


@router.post("/{return_id}/notes", response_model=InternalNoteResponse, status_code=status.HTTP_201_CREATED)
def add_internal_note(
    return_id: int,
    payload: InternalNoteCreate,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Merchant adds a private internal note to a return claim. Never exposed to customers."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only merchants and administrators can add internal notes.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    note = InternalNote(
        return_request_id=return_req.id,
        merchant_id=user_id,
        note=payload.note.strip(),
    )
    db.add(note)

    audit = ReturnDecisionEvent(
        return_request_id=return_req.id,
        actor_id=user_id,
        actor_role=role,
        action=ACTION_NOTE_ADDED,
        previous_status=return_req.status,
        new_status=return_req.status,
        note=f"Internal note added: {payload.note.strip()[:60]}...",
    )
    db.add(audit)

    db.commit()
    db.refresh(note)
    return InternalNoteResponse(
        id=note.id,
        return_request_id=note.return_request_id,
        merchant_id=note.merchant_id,
        merchant_name=note.merchant.full_name if note.merchant else f"Merchant #{note.merchant_id}",
        note=note.note,
        created_at=note.created_at,
    )


@router.get("/{return_id}/decision-history", response_model=List[AuditLogEventResponse])
def get_decision_history(
    return_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve full chronological audit trail and decision events for a return claim (Merchant only)."""
    role = token_payload.get("role")
    if role not in ["merchant", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Decision history and audit trail are restricted to merchants and administrators.",
        )
    user_id = int(token_payload["sub"])
    return_req = get_return_by_id(db, return_id=return_id, user_id=user_id, is_merchant=True)

    return [
        AuditLogEventResponse(
            id=e.id,
            return_request_id=e.return_request_id,
            actor_id=e.actor_id,
            actor_role=e.actor_role,
            actor_name=e.actor.full_name if e.actor else ("System Engine" if e.actor_role == "system" else None),
            action=e.action,
            previous_status=e.previous_status,
            new_status=e.new_status,
            reason=e.reason,
            note=e.note,
            created_at=e.created_at,
        )
        for e in return_req.audit_events
    ]

