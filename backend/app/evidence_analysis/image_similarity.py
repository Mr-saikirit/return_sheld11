"""
Product Image Similarity Matcher.

Estimates visual consistency between customer-uploaded return evidence
and the merchant's expected product reference image.
"""

from typing import Optional, Tuple, Dict, Any
from pathlib import Path
import logging
import urllib.request
import cv2
import numpy as np

from .constants import (
    SIMILARITY_HIGH_THRESHOLD,
    SIMILARITY_MODERATE_THRESHOLD,
)
from .schemas import ProductSimilarityResult
from .image_hash import PerceptualHasher

logger = logging.getLogger(__name__)


class ProductImageMatcher:
    """Compares customer evidence against product catalog reference image."""

    @classmethod
    def compare(
        cls,
        evidence_bgr: np.ndarray,
        product_image_ref: Optional[str],
    ) -> ProductSimilarityResult:
        """
        Compares customer evidence image with product reference image.
        If reference is unavailable or unreadable, returns REFERENCE_IMAGE_UNAVAILABLE.
        """
        if not product_image_ref or not str(product_image_ref).strip():
            return ProductSimilarityResult(
                product_similarity_score=None,
                similarity_level="UNAVAILABLE",
                similarity_status="REFERENCE_IMAGE_UNAVAILABLE",
                comparison_details={"reason": "No catalog reference image assigned to product."},
            )

        ref_bgr = cls._load_reference_image(product_image_ref)
        if ref_bgr is None or ref_bgr.size == 0:
            return ProductSimilarityResult(
                product_similarity_score=None,
                similarity_level="UNAVAILABLE",
                similarity_status="REFERENCE_IMAGE_UNAVAILABLE",
                comparison_details={"reason": f"Could not load reference image from '{product_image_ref}'."},
            )

        # 1. Color Distribution Similarity (HSV Histogram Correlation)
        color_sim = cls._calculate_color_similarity(evidence_bgr, ref_bgr)

        # 2. Structural & Perceptual Similarity (dHash Distance)
        gray_ev = cv2.cvtColor(evidence_bgr, cv2.COLOR_BGR2GRAY)
        gray_ref = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY)
        hash_ev = PerceptualHasher.compute_dhash(gray_ev)
        hash_ref = PerceptualHasher.compute_dhash(gray_ref)
        hamming_dist = PerceptualHasher.hamming_distance(hash_ev, hash_ref)
        structural_sim = max(0.0, 1.0 - (hamming_dist / 64.0))

        # 3. Composite Similarity (Weighted 60% Color + 40% Structure)
        # Note: In e-commerce, product packaging/color scheme is a strong primary signal.
        composite_score = round(max(0.0, min(1.0, (color_sim * 0.60) + (structural_sim * 0.40))), 3)

        if composite_score >= SIMILARITY_HIGH_THRESHOLD:
            sim_level = "HIGH"
        elif composite_score >= SIMILARITY_MODERATE_THRESHOLD:
            sim_level = "MODERATE"
        else:
            sim_level = "LOW"

        return ProductSimilarityResult(
            product_similarity_score=composite_score,
            similarity_level=sim_level,
            similarity_status="COMPLETED",
            comparison_details={
                "color_correlation": round(color_sim, 3),
                "structural_similarity": round(structural_sim, 3),
                "hamming_distance": hamming_dist,
            },
        )

    @classmethod
    def _calculate_color_similarity(cls, img1_bgr: np.ndarray, img2_bgr: np.ndarray) -> float:
        """Computes normalized HSV 2D histogram correlation."""
        hsv1 = cv2.cvtColor(img1_bgr, cv2.COLOR_BGR2HSV)
        hsv2 = cv2.cvtColor(img2_bgr, cv2.COLOR_BGR2HSV)

        # 30 hue bins, 32 saturation bins
        hist1 = cv2.calcHist([hsv1], [0, 1], None, [30, 32], [0, 180, 0, 256])
        hist2 = cv2.calcHist([hsv2], [0, 1], None, [30, 32], [0, 180, 0, 256])

        cv2.normalize(hist1, hist1, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        cv2.normalize(hist2, hist2, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

        correlation = float(cv2.compareHist(hist1, hist2, cv2.HISTCMP_CORREL))
        # Correlation is in [-1.0, 1.0]; clamp to [0.0, 1.0]
        return max(0.0, correlation)

    @staticmethod
    def _load_reference_image(ref_source: str) -> Optional[np.ndarray]:
        """Loads reference image from local path or remote URL."""
        try:
            # Check local file path first
            local_path = Path(ref_source)
            if local_path.exists() and local_path.is_file():
                data = np.fromfile(str(local_path), dtype=np.uint8)
                return cv2.imdecode(data, cv2.IMREAD_COLOR)

            # Check if source is a URL
            if ref_source.startswith("http://") or ref_source.startswith("https://"):
                req = urllib.request.Request(
                    ref_source,
                    headers={"User-Agent": "ReturnShield-EvidenceAnalysis/1.0"},
                )
                with urllib.request.urlopen(req, timeout=3.5) as response:
                    img_array = np.asarray(bytearray(response.read()), dtype=np.uint8)
                    return cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        except Exception as exc:
            logger.debug(f"Reference image load exception for '{ref_source}': {exc}")

        return None
