"""
Conservative Damage & Surface Anomaly Heuristic Analyzer.

Analyzes edge density, localized gradient irregularities, and contour anomalies
to estimate whether visual features suggest physical damage or fractures.

GOVERNANCE DIRECTIVE:
This is a heuristic anomaly detector, NOT an authoritative damage verdict.
It identifies visual surface irregularities to aid human inspectors and never
makes absolute authenticity or defect determinations.
"""

from typing import Tuple, Dict, Any, Optional
import cv2
import numpy as np

from .constants import (
    DAMAGE_EDGE_DENSITY_HIGH,
    DAMAGE_ANOMALY_AREA_MIN,
    BLUR_THRESHOLD_POOR,
)
from .schemas import DamageAnalysisResult


class DamageAnalyzer:
    """Heuristic computer-vision analyzer for physical damage and surface anomalies."""

    @classmethod
    def analyze(
        cls,
        bgr_image: np.ndarray,
        gray_image: np.ndarray,
        blur_score: float,
    ) -> DamageAnalysisResult:
        """
        Evaluates potential surface damage cues.
        If image quality is too poor (e.g. extreme blur), returns NOT_ANALYZED.
        """
        # 1. Fallback guard: Extreme blur renders edge-based damage detection unreliable
        if blur_score < BLUR_THRESHOLD_POOR:
            return DamageAnalysisResult(
                damage_signal="NOT_ANALYZED",
                damage_confidence=0.0,
                anomaly_regions_count=0,
                notes="Image is excessively blurry for reliable surface damage heuristic analysis.",
            )

        height, width = gray_image.shape[:2]
        total_pixels = height * width

        # 2. Canny Edge Detection for Fracture & Crack Analysis
        blurred = cv2.GaussianBlur(gray_image, (5, 5), 0)
        edges = cv2.Canny(blurred, threshold1=50, threshold2=150)
        edge_pixel_count = int(np.count_nonzero(edges))
        edge_density = edge_pixel_count / max(1, total_pixels)

        # 3. Contour Anomaly Extraction (Clusters of Irregular High-Gradient Pixels)
        # Dilate edges to connect nearby fracture segments
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        dilated = cv2.dilate(edges, kernel, iterations=1)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Count significant anomaly regions
        anomaly_regions = [
            c for c in contours if cv2.contourArea(c) >= DAMAGE_ANOMALY_AREA_MIN
        ]
        anomaly_count = len(anomaly_regions)

        # 4. Heuristic Signal Classification
        # High edge density with multiple dense contour clusters suggests possible crack/break
        if edge_density >= DAMAGE_EDGE_DENSITY_HIGH and anomaly_count >= 3:
            damage_signal = "POSSIBLE"
            confidence = min(0.85, round(0.40 + (edge_density * 2.5), 2))
            notes = f"Detected {anomaly_count} high-density edge clusters consistent with possible surface disruption."
        elif edge_density >= (DAMAGE_EDGE_DENSITY_HIGH * 0.7) or anomaly_count >= 1:
            damage_signal = "UNCLEAR"
            confidence = 0.35
            notes = "Localized surface texture detected; visual features are ambiguous between texture and damage."
        else:
            damage_signal = "NOT_DETECTED"
            confidence = 0.70
            notes = "No pronounced edge disruption or fracture patterns detected."

        return DamageAnalysisResult(
            damage_signal=damage_signal,
            damage_confidence=confidence,
            anomaly_regions_count=anomaly_count,
            notes=notes,
        )
