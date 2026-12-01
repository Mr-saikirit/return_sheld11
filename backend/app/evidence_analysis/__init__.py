"""
Return Shield Evidence & Image Intelligence Layer.

Provides modular computer-vision analysis for customer-uploaded return evidence:
- Image quality & readability analysis
- Perceptual difference hashing (dHash) & duplicate/reuse detection
- Product reference catalog image similarity matching
- Conservative visual damage & surface anomaly heuristics
- Normalized evidence consistency scoring (0-100)
"""

from .constants import ANALYZER_VERSION
from .evidence_analyzer import (
    analyze_evidence_file,
    aggregate_return_evidence,
)
from .image_quality import ImageQualityAnalyzer
from .image_hash import PerceptualHasher
from .image_similarity import ProductImageMatcher
from .damage_analysis import DamageAnalyzer

__all__ = [
    "ANALYZER_VERSION",
    "analyze_evidence_file",
    "aggregate_return_evidence",
    "ImageQualityAnalyzer",
    "PerceptualHasher",
    "ProductImageMatcher",
    "DamageAnalyzer",
]
