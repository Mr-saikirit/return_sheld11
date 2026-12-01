"""
SQLAlchemy database model for Evidence Analysis.
Stores detailed computer-vision quality, hashing, similarity, and consistency metrics.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, Float, Boolean, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship

from backend.app.database.session import Base


class EvidenceAnalysis(Base):
    __tablename__ = "evidence_analyses"

    id = Column(Integer, primary_key=True, index=True)
    evidence_file_id = Column(
        Integer,
        ForeignKey("evidence_files.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Resolution and file metrics
    image_width = Column(Integer, nullable=True)
    image_height = Column(Integer, nullable=True)
    aspect_ratio = Column(Float, nullable=True)
    file_size_bytes = Column(Integer, nullable=True)

    # Visual quality metrics
    blur_score = Column(Float, nullable=True)
    brightness_score = Column(Float, nullable=True)
    contrast_score = Column(Float, nullable=True)
    quality_level = Column(String(20), nullable=False, default="GOOD")

    # Perceptual hashing and duplicate reuse
    perceptual_hash = Column(String(64), nullable=True, index=True)
    duplicate_detected = Column(Boolean, default=False, nullable=False)
    matched_evidence_id = Column(Integer, nullable=True)

    # Product similarity matching
    product_similarity_score = Column(Float, nullable=True)
    similarity_level = Column(String(20), nullable=True)
    similarity_status = Column(String(50), nullable=True)

    # Surface damage heuristic signals
    damage_signal = Column(String(20), default="NOT_ANALYZED", nullable=False)
    damage_confidence = Column(Float, nullable=True)

    # Consolidated evidence consistency
    evidence_consistency_score = Column(Integer, default=0, nullable=False)
    consistency_level = Column(String(30), default="HIGH_CONSISTENCY", nullable=False)

    # Metadata & versioning
    analysis_status = Column(String(20), default="COMPLETED", nullable=False)
    analyzer_version = Column(String(50), default="evidence-v1.0", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    evidence_file = relationship("EvidenceFile", back_populates="analysis")
