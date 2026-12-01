"""
Pydantic schemas for Evidence Analysis.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class ImageQualityMetrics(BaseModel):
    width: int = Field(..., description="Image width in pixels")
    height: int = Field(..., description="Image height in pixels")
    aspect_ratio: float = Field(..., description="Width / Height aspect ratio")
    file_size_bytes: int = Field(..., description="Image file size in bytes")
    blur_score: float = Field(..., description="Laplacian variance sharpness metric")
    brightness_score: float = Field(..., description="Mean grayscale brightness intensity (0-255)")
    contrast_score: float = Field(..., description="Grayscale standard deviation contrast metric")
    quality_level: str = Field(..., description="GOOD, ACCEPTABLE, or POOR")
    is_readable: bool = Field(True, description="Whether image meets baseline visual readability")

    model_config = ConfigDict(from_attributes=True)


class PerceptualHashResult(BaseModel):
    hash_hex: str = Field(..., description="64-bit difference hash (dHash) hex string")
    duplicate_detected: bool = Field(False, description="True if identical/near-duplicate image found in prior claims")
    matched_evidence_id: Optional[int] = Field(None, description="Referenced evidence ID of prior identical claim")
    hamming_distance: Optional[int] = Field(None, description="Hamming distance to nearest matching evidence")

    model_config = ConfigDict(from_attributes=True)


class ProductSimilarityResult(BaseModel):
    product_similarity_score: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Normalized similarity metric [0.0 - 1.0]"
    )
    similarity_level: str = Field(
        ..., description="HIGH, MODERATE, LOW, or UNAVAILABLE"
    )
    similarity_status: str = Field(
        ..., description="COMPLETED or REFERENCE_IMAGE_UNAVAILABLE"
    )
    comparison_details: Optional[Dict[str, Any]] = Field(
        default=None, description="Detailed visual comparison metrics"
    )

    model_config = ConfigDict(from_attributes=True)


class DamageAnalysisResult(BaseModel):
    damage_signal: str = Field(
        ..., description="NOT_DETECTED, POSSIBLE, UNCLEAR, or NOT_ANALYZED"
    )
    damage_confidence: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Heuristic confidence [0.0 - 1.0]"
    )
    anomaly_regions_count: int = Field(0, description="Count of detected edge/color anomaly regions")
    notes: Optional[str] = Field(None, description="Contextual observation notes")

    model_config = ConfigDict(from_attributes=True)


class EvidenceAnalysisResponse(BaseModel):
    id: Optional[int] = None
    evidence_id: int = Field(..., description="Foreign key to target evidence file ID")
    return_request_id: Optional[int] = Field(None, description="Associated return request ID")
    analysis_status: str = Field("COMPLETED", description="COMPLETED, FAILED, or PENDING")
    quality_level: str = Field(..., description="GOOD, ACCEPTABLE, or POOR")
    blur_score: float = Field(..., description="Laplacian variance blur score")
    brightness_score: float = Field(..., description="Mean brightness score")
    contrast_score: float = Field(..., description="Contrast metric")
    perceptual_hash: str = Field(..., description="Perceptual hash string")
    duplicate_detected: bool = Field(False, description="Duplicate evidence indicator")
    matched_evidence_id: Optional[int] = Field(None, description="ID of duplicate reference evidence")
    product_similarity_score: Optional[float] = Field(None, description="Similarity to reference product")
    similarity_level: Optional[str] = Field(None, description="Similarity tier")
    similarity_status: Optional[str] = Field(None, description="Reference availability status")
    damage_signal: str = Field("NOT_ANALYZED", description="Damage heuristic indicator")
    damage_confidence: Optional[float] = Field(None, description="Damage heuristic confidence")
    evidence_consistency_score: int = Field(
        ..., ge=0, le=100, description="Consolidated 0-100 evidence consistency score (lower is cleaner)"
    )
    consistency_level: str = Field(..., description="HIGH_CONSISTENCY, MODERATE_CONSISTENCY, or LOW_CONSISTENCY")
    analyzer_version: str = Field("evidence-v1.0", description="Analyzer engine version")
    created_at: Optional[datetime] = Field(None, description="Timestamp of analysis")

    model_config = ConfigDict(from_attributes=True)


class ReturnEvidenceSummary(BaseModel):
    return_id: int
    evidence_count: int
    analyzed_count: int
    overall_quality: str
    duplicate_detected: bool
    avg_product_similarity: Optional[float]
    damage_signal: str
    evidence_consistency_score: int
    consistency_level: str
    analyses: List[EvidenceAnalysisResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
