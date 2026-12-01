"""
Image Quality and Readability Analyzer.

Evaluates objective image metrics using OpenCV:
- Dimensions (width, height, aspect ratio)
- Blur level via Laplacian variance
- Brightness via mean intensity
- Contrast via standard deviation
- Classification into GOOD, ACCEPTABLE, or POOR quality tiers
"""

from typing import Tuple, Union
from pathlib import Path
import cv2
import numpy as np

from .constants import (
    MIN_RESOLUTION_WIDTH,
    MIN_RESOLUTION_HEIGHT,
    BLUR_THRESHOLD_POOR,
    BLUR_THRESHOLD_ACCEPTABLE,
    BRIGHTNESS_LOW,
    BRIGHTNESS_HIGH,
    CONTRAST_LOW,
)
from .schemas import ImageQualityMetrics


class ImageQualityAnalyzer:
    """Computes objective visual quality and readability metrics for evidence images."""

    @staticmethod
    def load_image(image_source: Union[Path, bytes]) -> Tuple[np.ndarray, np.ndarray]:
        """
        Safely loads an image from a local path or stored byte stream using OpenCV.
        Returns (bgr_image, gray_image).
        Raises ValueError if image cannot be read or is corrupt.
        """
        if isinstance(image_source, bytes):
            image_bytes = np.frombuffer(image_source, dtype=np.uint8)
        else:
            if not image_source.exists():
                raise FileNotFoundError(f"Image file does not exist at {image_source}")
            # Use imdecode with numpy to handle potential Windows unicode paths
            image_bytes = np.fromfile(str(image_source), dtype=np.uint8)
        bgr = cv2.imdecode(image_bytes, cv2.IMREAD_COLOR)

        if bgr is None or bgr.size == 0:
            raise ValueError("Failed to decode evidence image. The file may be corrupted.")

        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        return bgr, gray

    @classmethod
    def analyze(cls, image_source: Union[Path, bytes]) -> ImageQualityMetrics:
        """
        Executes complete quality and readability assessment on target image.
        """
        file_size_bytes = (
            len(image_source)
            if isinstance(image_source, bytes)
            else image_source.stat().st_size if image_source.exists() else 0
        )
        bgr, gray = cls.load_image(image_source)
        height, width = gray.shape[:2]
        aspect_ratio = round(width / max(1, height), 3)

        # 1. Blur Detection (Laplacian Variance)
        # Low variance indicates low high-frequency content (blurry / out of focus).
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        blur_score = float(laplacian.var())

        # 2. Brightness Score (Mean Luminance in [0, 255])
        brightness_score = float(np.mean(gray))

        # 3. Contrast Score (Standard Deviation of Luminance)
        contrast_score = float(np.std(gray))

        # 4. Quality Level Classification
        quality_level, is_readable = cls._classify_quality(
            width=width,
            height=height,
            blur_score=blur_score,
            brightness_score=brightness_score,
            contrast_score=contrast_score,
        )

        return ImageQualityMetrics(
            width=width,
            height=height,
            aspect_ratio=aspect_ratio,
            file_size_bytes=file_size_bytes,
            blur_score=round(blur_score, 2),
            brightness_score=round(brightness_score, 2),
            contrast_score=round(contrast_score, 2),
            quality_level=quality_level,
            is_readable=is_readable,
        )

    @staticmethod
    def _classify_quality(
        width: int,
        height: int,
        blur_score: float,
        brightness_score: float,
        contrast_score: float,
    ) -> Tuple[str, bool]:
        """
        Evaluates visual metrics against centralized thresholds.
        """
        # Critical failure: below minimum resolution
        if width < MIN_RESOLUTION_WIDTH or height < MIN_RESOLUTION_HEIGHT:
            return "POOR", False

        # Severe blur
        if blur_score < BLUR_THRESHOLD_POOR:
            return "POOR", False

        # Severe lighting extremes (underexposed or washed out)
        if brightness_score < BRIGHTNESS_LOW or brightness_score > BRIGHTNESS_HIGH:
            if blur_score < BLUR_THRESHOLD_ACCEPTABLE or contrast_score < CONTRAST_LOW:
                return "POOR", False
            return "ACCEPTABLE", True

        # Low contrast
        if contrast_score < CONTRAST_LOW:
            return "ACCEPTABLE", True

        # Moderate blur
        if blur_score < BLUR_THRESHOLD_ACCEPTABLE:
            return "ACCEPTABLE", True

        return "GOOD", True
