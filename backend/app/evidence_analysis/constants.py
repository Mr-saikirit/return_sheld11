"""
Constants and configuration thresholds for Evidence & Image Intelligence Layer.
"""

ANALYZER_VERSION: str = "evidence-v1.0"

# Resolution bounds
MIN_RESOLUTION_WIDTH: int = 200
MIN_RESOLUTION_HEIGHT: int = 200
MAX_ANALYSIS_DIMENSION: int = 1280  # Resize for performance during heavy operations

# Blur evaluation thresholds (OpenCV Laplacian variance)
# Images with variance < BLUR_THRESHOLD_POOR are considered noticeably blurry.
BLUR_THRESHOLD_POOR: float = 60.0
BLUR_THRESHOLD_ACCEPTABLE: float = 140.0

# Brightness evaluation thresholds (mean grayscale intensity [0, 255])
BRIGHTNESS_LOW: float = 40.0
BRIGHTNESS_HIGH: float = 220.0

# Contrast evaluation thresholds (standard deviation of grayscale intensity)
CONTRAST_LOW: float = 25.0

# Perceptual hash duplicate threshold
# 64-bit dHash Hamming distance <= 8 indicates visually identical or near-duplicate images.
HASH_HAMMING_THRESHOLD_DUPLICATE: int = 8

# Product image similarity thresholds
SIMILARITY_HIGH_THRESHOLD: float = 0.68
SIMILARITY_MODERATE_THRESHOLD: float = 0.38

# Evidence consistency score bounds (0–100 scale)
# Lower score = High Consistency (genuine indicators, sharp image, matches product)
# Higher score = Low Consistency (suspicious indicators, blurry, reused, mismatch)
CONSISTENCY_TIER_HIGH_MAX: int = 29
CONSISTENCY_TIER_MODERATE_MAX: int = 69

# Damage heuristic thresholds
DAMAGE_EDGE_DENSITY_HIGH: float = 0.12
DAMAGE_ANOMALY_AREA_MIN: int = 150
