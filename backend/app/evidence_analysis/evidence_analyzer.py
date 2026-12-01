"""
Central Orchestrator for Evidence & Image Intelligence Layer.

Orchestrates single-image analysis and return-level multi-evidence aggregation.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import logging
from sqlalchemy.orm import Session

from backend.app.models.evidence import EvidenceFile
from backend.app.models.return_request import ReturnRequest
from backend.app.models.evidence_analysis import EvidenceAnalysis
from backend.app.services.evidence_storage import read_evidence

from .constants import (
    ANALYZER_VERSION,
    CONSISTENCY_TIER_HIGH_MAX,
    CONSISTENCY_TIER_MODERATE_MAX,
)
from .image_quality import ImageQualityAnalyzer
from .image_hash import PerceptualHasher
from .image_similarity import ProductImageMatcher
from .damage_analysis import DamageAnalyzer
from .schemas import ReturnEvidenceSummary, EvidenceAnalysisResponse

logger = logging.getLogger(__name__)

def calculate_evidence_consistency_score(
    quality_level: str,
    duplicate_detected: bool,
    similarity_score: Optional[float],
    similarity_status: str,
    damage_signal: str,
) -> int:
    """
    Computes a normalized evidence consistency penalty score from 0 to 100.
    0 - 29: HIGH CONSISTENCY (clean evidence, high quality, consistent with product)
    30 - 69: MODERATE CONSISTENCY (moderate blur or minor ambiguity)
    70 - 100: LOW CONSISTENCY (elevated suspicion: duplicate reuse, severe blur, or product mismatch)
    """
    score = 0

    # 1. Quality contribution
    if quality_level == "POOR":
        score += 35
    elif quality_level == "ACCEPTABLE":
        score += 10

    # 2. Duplicate reuse contribution
    if duplicate_detected:
        score += 30

    # 3. Product similarity contribution
    if similarity_status == "COMPLETED" and similarity_score is not None:
        if similarity_score < 0.38:
            score += 25
        elif similarity_score < 0.68:
            score += 10

    # 4. Damage anomaly heuristic
    if damage_signal == "POSSIBLE":
        score += 5  # Moderate confirmation bonus/penalty for physical inspection

    return max(0, min(100, score))


def get_consistency_level(score: int) -> str:
    """Maps consistency score to descriptive tier."""
    if score <= CONSISTENCY_TIER_HIGH_MAX:
        return "HIGH_CONSISTENCY"
    elif score <= CONSISTENCY_TIER_MODERATE_MAX:
        return "MODERATE_CONSISTENCY"
    return "LOW_CONSISTENCY"


def analyze_evidence_file(db: Session, evidence_file: EvidenceFile) -> EvidenceAnalysis:
    """
    Executes complete computer-vision analysis pipeline on a single EvidenceFile:
    1. Loads image and measures quality (dimensions, blur, brightness, contrast)
    2. Computes perceptual dHash and checks duplicate evidence
    3. Compares against catalog product reference image
    4. Evaluates damage heuristics
    5. Computes normalized evidence consistency score
    6. Persists/updates EvidenceAnalysis record in database
    """
    image_bytes = read_evidence(evidence_file.file_path)

    # 1. Quality Analysis
    quality_metrics = ImageQualityAnalyzer.analyze(image_bytes)
    bgr, gray = ImageQualityAnalyzer.load_image(image_bytes)

    # 2. Perceptual Hashing & Duplicate Detection
    target_hash = PerceptualHasher.compute_dhash(gray)
    hash_result = PerceptualHasher.check_for_duplicates(
        target_hash=target_hash,
        current_evidence_id=evidence_file.id,
        db=db,
    )

    # 3. Product Catalog Similarity Matching
    product_ref_url = None
    if evidence_file.return_request and evidence_file.return_request.product:
        product_ref_url = evidence_file.return_request.product.image_url

    similarity_result = ProductImageMatcher.compare(
        evidence_bgr=bgr,
        product_image_ref=product_ref_url,
    )

    # 4. Damage Analysis
    damage_result = DamageAnalyzer.analyze(
        bgr_image=bgr,
        gray_image=gray,
        blur_score=quality_metrics.blur_score,
    )

    # 5. Evidence Consistency Score
    consistency_score = calculate_evidence_consistency_score(
        quality_level=quality_metrics.quality_level,
        duplicate_detected=hash_result.duplicate_detected,
        similarity_score=similarity_result.product_similarity_score,
        similarity_status=similarity_result.similarity_status,
        damage_signal=damage_result.damage_signal,
    )
    consistency_level = get_consistency_level(consistency_score)

    # 6. Persist or update record
    analysis = (
        db.query(EvidenceAnalysis)
        .filter(EvidenceAnalysis.evidence_file_id == evidence_file.id)
        .first()
    )

    if analysis:
        analysis.image_width = quality_metrics.width
        analysis.image_height = quality_metrics.height
        analysis.aspect_ratio = quality_metrics.aspect_ratio
        analysis.file_size_bytes = quality_metrics.file_size_bytes
        analysis.blur_score = quality_metrics.blur_score
        analysis.brightness_score = quality_metrics.brightness_score
        analysis.contrast_score = quality_metrics.contrast_score
        analysis.quality_level = quality_metrics.quality_level
        analysis.perceptual_hash = target_hash
        analysis.duplicate_detected = hash_result.duplicate_detected
        analysis.matched_evidence_id = hash_result.matched_evidence_id
        analysis.product_similarity_score = similarity_result.product_similarity_score
        analysis.similarity_level = similarity_result.similarity_level
        analysis.similarity_status = similarity_result.similarity_status
        analysis.damage_signal = damage_result.damage_signal
        analysis.damage_confidence = damage_result.damage_confidence
        analysis.evidence_consistency_score = consistency_score
        analysis.consistency_level = consistency_level
        analysis.analysis_status = "COMPLETED"
        analysis.analyzer_version = ANALYZER_VERSION
        analysis.created_at = datetime.now(timezone.utc)
    else:
        analysis = EvidenceAnalysis(
            evidence_file_id=evidence_file.id,
            image_width=quality_metrics.width,
            image_height=quality_metrics.height,
            aspect_ratio=quality_metrics.aspect_ratio,
            file_size_bytes=quality_metrics.file_size_bytes,
            blur_score=quality_metrics.blur_score,
            brightness_score=quality_metrics.brightness_score,
            contrast_score=quality_metrics.contrast_score,
            quality_level=quality_metrics.quality_level,
            perceptual_hash=target_hash,
            duplicate_detected=hash_result.duplicate_detected,
            matched_evidence_id=hash_result.matched_evidence_id,
            product_similarity_score=similarity_result.product_similarity_score,
            similarity_level=similarity_result.similarity_level,
            similarity_status=similarity_result.similarity_status,
            damage_signal=damage_result.damage_signal,
            damage_confidence=damage_result.damage_confidence,
            evidence_consistency_score=consistency_score,
            consistency_level=consistency_level,
            analysis_status="COMPLETED",
            analyzer_version=ANALYZER_VERSION,
            created_at=datetime.now(timezone.utc),
        )
        db.add(analysis)

    db.commit()
    db.refresh(analysis)
    return analysis


def aggregate_return_evidence(db: Session, return_id: int) -> Dict[str, Any]:
    """
    Analyzes and aggregates all evidence files attached to a return claim.
    Produces return-level evidence signals consumed by the risk engine.
    """
    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.return_request_id == return_id)
        .all()
    )

    if not evidence_files:
        return {
            "evidence_count": 0,
            "analyzed_count": 0,
            "overall_quality": "NO_EVIDENCE",
            "duplicate_detected": False,
            "avg_product_similarity": None,
            "damage_signal": "NOT_ANALYZED",
            "evidence_consistency_score": 0,
            "consistency_level": "HIGH_CONSISTENCY",
            "analyses": [],
        }

    analyses: List[EvidenceAnalysis] = []
    for ef in evidence_files:
        try:
            if not ef.analysis:
                analysis = analyze_evidence_file(db, ef)
            else:
                analysis = ef.analysis
            analyses.append(analysis)
        except Exception as exc:
            logger.warning(f"Error analyzing evidence #{ef.id}: {exc}")

    if not analyses:
        return {
            "evidence_count": len(evidence_files),
            "analyzed_count": 0,
            "overall_quality": "UNREADABLE",
            "duplicate_detected": False,
            "avg_product_similarity": None,
            "damage_signal": "NOT_ANALYZED",
            "evidence_consistency_score": 30,
            "consistency_level": "MODERATE_CONSISTENCY",
            "analyses": [],
        }

    # Aggregate Quality: Worst-case determines if inspection is required
    qualities = [a.quality_level for a in analyses]
    if "POOR" in qualities:
        overall_quality = "POOR"
    elif "ACCEPTABLE" in qualities:
        overall_quality = "ACCEPTABLE"
    else:
        overall_quality = "GOOD"

    # Duplicate reuse: Any duplicate flags the claim
    any_duplicate = any(a.duplicate_detected for a in analyses)

    # Product Similarity: Average of available similarity scores
    similarity_scores = [
        a.product_similarity_score
        for a in analyses
        if a.product_similarity_score is not None
    ]
    avg_similarity = (
        round(sum(similarity_scores) / len(similarity_scores), 3)
        if similarity_scores
        else None
    )

    # Damage Signal: Highest severity flag
    damage_signals = [a.damage_signal for a in analyses]
    if "POSSIBLE" in damage_signals:
        overall_damage = "POSSIBLE"
    elif "UNCLEAR" in damage_signals:
        overall_damage = "UNCLEAR"
    elif "NOT_DETECTED" in damage_signals:
        overall_damage = "NOT_DETECTED"
    else:
        overall_damage = "NOT_ANALYZED"

    # Aggregate Consistency: Peak penalty across images ensures single flawed image is flagged
    peak_consistency = max(a.evidence_consistency_score for a in analyses)

    return {
        "evidence_count": len(evidence_files),
        "analyzed_count": len(analyses),
        "overall_quality": overall_quality,
        "duplicate_detected": any_duplicate,
        "avg_product_similarity": avg_similarity,
        "damage_signal": overall_damage,
        "evidence_consistency_score": peak_consistency,
        "consistency_level": get_consistency_level(peak_consistency),
        "analyses": analyses,
    }
