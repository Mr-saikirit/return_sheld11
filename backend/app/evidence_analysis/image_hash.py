"""
Perceptual Hashing & Duplicate Detection.

Implements difference hashing (dHash) to generate 64-bit visual fingerprints of images.
Detects visually identical or near-duplicate evidence across claims even if files have
different filenames, formats, compression levels, or SHA-256 hashes.
"""

from typing import Optional, Tuple, List
from pathlib import Path
import cv2
import numpy as np
from sqlalchemy.orm import Session

from .constants import HASH_HAMMING_THRESHOLD_DUPLICATE
from .schemas import PerceptualHashResult


class PerceptualHasher:
    """Computes difference hash (dHash) and measures visual similarity distance."""

    @staticmethod
    def compute_dhash(gray_image: np.ndarray, hash_size: int = 8) -> str:
        """
        Computes 64-bit difference hash (dHash) using relative horizontal gradients:
        1. Resize to (hash_size + 1, hash_size) -> (9, 8)
        2. Compare adjacent horizontal pixels (P[x] > P[x+1])
        3. Convert 64 boolean values into 16-character hexadecimal string
        """
        if gray_image is None or gray_image.size == 0:
            raise ValueError("Invalid image provided for perceptual hashing.")

        # Resize to 9 columns x 8 rows
        resized = cv2.resize(
            gray_image, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA
        )

        # Compute horizontal gradient boolean array: True if column x > column x+1
        diff = resized[:, 1:] > resized[:, :-1]

        # Flatten into 64-bit integer
        decimal_value = 0
        for bit in diff.flatten():
            decimal_value = (decimal_value << 1) | int(bit)

        # 16-character zero-padded hex string
        return f"{decimal_value:016x}"

    @classmethod
    def compute_dhash_from_path(cls, image_path: Path) -> str:
        """Loads image from disk and computes dHash."""
        image_bytes = np.fromfile(str(image_path), dtype=np.uint8)
        bgr = cv2.imdecode(image_bytes, cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError(f"Could not read image for hashing at: {image_path}")
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        return cls.compute_dhash(gray)

    @staticmethod
    def hamming_distance(hash1_hex: str, hash2_hex: str) -> int:
        """
        Calculates Hamming distance (count of differing bits) between two 64-bit hex hashes.
        Distance of 0 means visually identical.
        Distance <= 8 indicates near-duplicate or scaled/compressed copies.
        """
        try:
            val1 = int(hash1_hex, 16)
            val2 = int(hash2_hex, 16)
            return bin(val1 ^ val2).count("1")
        except (ValueError, TypeError):
            return 64  # Maximum difference on parse error

    @classmethod
    def check_for_duplicates(
        cls,
        target_hash: str,
        current_evidence_id: Optional[int],
        db: Session,
    ) -> PerceptualHashResult:
        """
        Queries existing evidence analyses in database to find visually identical
        or near-duplicate photos from prior returns.
        """
        from backend.app.models.evidence_analysis import EvidenceAnalysis

        # Fetch prior evidence analyses
        query = db.query(EvidenceAnalysis).filter(EvidenceAnalysis.perceptual_hash.isnot(None))
        if current_evidence_id is not None:
            query = query.filter(EvidenceAnalysis.evidence_file_id != current_evidence_id)

        prior_analyses = query.all()

        min_distance = 64
        matched_id = None

        for record in prior_analyses:
            if not record.perceptual_hash:
                continue
            dist = cls.hamming_distance(target_hash, record.perceptual_hash)
            if dist < min_distance:
                min_distance = dist
                matched_id = record.evidence_file_id

        is_duplicate = min_distance <= HASH_HAMMING_THRESHOLD_DUPLICATE

        return PerceptualHashResult(
            hash_hex=target_hash,
            duplicate_detected=is_duplicate,
            matched_evidence_id=matched_id if is_duplicate else None,
            hamming_distance=min_distance if matched_id is not None else None,
        )
