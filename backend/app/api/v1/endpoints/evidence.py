"""
Evidence Analysis API Endpoints — Phase 5.

Provides dedicated endpoints for running and retrieving computer-vision
quality, hashing, product similarity, and damage analysis on uploaded evidence.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.core.security import get_current_token_payload
from backend.app.core.logging import logger
from backend.app.models.evidence import EvidenceFile
from backend.app.services.evidence_storage import (
    EvidenceNotFoundError,
    EvidenceStorageError,
    read_evidence,
)
from backend.app.evidence_analysis.evidence_analyzer import analyze_evidence_file
from backend.app.evidence_analysis.schemas import EvidenceAnalysisResponse

router = APIRouter()


@router.get("/{evidence_id}/file")
def get_evidence_file(
    evidence_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Response:
    """Return evidence bytes only to its customer or an authenticated merchant."""
    evidence_file = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not evidence_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file not found.")

    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in {"merchant", "admin"}
    return_request = evidence_file.return_request
    if not is_merchant and (not return_request or return_request.user_id != user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this evidence file.",
        )

    try:
        content = read_evidence(evidence_file.file_path)
    except EvidenceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file asset is missing from storage.",
        ) from exc
    except EvidenceStorageError as exc:
        logger.exception("Evidence retrieval failed for evidence %s.", evidence_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Evidence storage is temporarily unavailable.",
        ) from exc

    media_type = evidence_file.mime_type
    headers = {
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if media_type not in {"image/jpeg", "image/png"}:
        media_type = "application/octet-stream"
        headers["Content-Disposition"] = "attachment"

    return Response(
        content=content,
        media_type=media_type,
        headers=headers,
    )


def _format_analysis_response(analysis) -> EvidenceAnalysisResponse:
    """Helper to convert EvidenceAnalysis model to schema response."""
    return EvidenceAnalysisResponse(
        id=analysis.id,
        evidence_id=analysis.evidence_file_id,
        return_request_id=analysis.evidence_file.return_request_id if analysis.evidence_file else None,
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


@router.post("/{evidence_id}/analyze", response_model=EvidenceAnalysisResponse)
def run_evidence_analysis(
    evidence_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """
    Execute Evidence & Image Intelligence pipeline on specified evidence file:
    1. Validates evidence file existence
    2. Validates image MIME type and readable format
    3. Runs visual quality, perceptual dHash duplicate check, product matching, and damage heuristics
    4. Computes normalized evidence consistency score
    5. Stores and returns structured analysis
    """
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]

    evidence_file = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not evidence_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file with ID {evidence_id} not found.",
        )

    if not is_merchant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Evidence analysis is restricted to merchants and administrators.",
        )

    # Validate image MIME type
    mime = (evidence_file.mime_type or "").lower()
    if not (mime.startswith("image/") or evidence_file.file_name.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Evidence file '{evidence_file.file_name}' is not an analyzed image format (MIME: {mime}).",
        )

    try:
        analysis = analyze_evidence_file(db, evidence_file)
        return _format_analysis_response(analysis)
    except FileNotFoundError as exc:
        logger.warning("Evidence asset is missing for evidence %s: %s", evidence_id, exc)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file asset is missing from storage.",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or corrupted image: {exc}",
        )
    except Exception:
        logger.exception("Evidence analysis failed for evidence %s.", evidence_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Evidence analysis encountered an internal error.",
        )


@router.get("/{evidence_id}/analysis", response_model=EvidenceAnalysisResponse)
def get_evidence_analysis(
    evidence_id: int,
    token_payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve existing analysis results for an evidence file."""
    user_id = int(token_payload["sub"])
    is_merchant = token_payload.get("role") in ["merchant", "admin"]

    evidence_file = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not evidence_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence file with ID {evidence_id} not found.",
        )

    if not is_merchant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Evidence analysis is restricted to merchants and administrators.",
        )

    if not evidence_file.analysis:
        # Run analysis on-demand if not yet evaluated
        analysis = analyze_evidence_file(db, evidence_file)
    else:
        analysis = evidence_file.analysis

    return _format_analysis_response(analysis)
