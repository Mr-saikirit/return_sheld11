"""
Tests for Phase 5 — Evidence & Image Intelligence Layer.

Covers:
1. Visual quality analysis (sharp vs blurry, brightness, contrast)
2. Perceptual hashing (dHash) & Hamming distance
3. Duplicate detection across return evidence records
4. Product catalog reference visual similarity matching & graceful fallback
5. Conservative damage heuristics
6. Normalized 0-100 Evidence Consistency Score calculation
7. Dedicated Evidence API endpoints (POST /analyze, GET /analysis) with merchant authorization
8. Customer safety constraint: Customers cannot access internal evidence metrics
9. Fraud Engine rule integration with single-signal bounds (all contributions <= 20)
"""

import io
import os
import numpy as np
import cv2
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.database.session import SessionLocal
from backend.app.models.user import User
from backend.app.models.product import Product
from backend.app.models.order import Order, OrderItem
from backend.app.models.return_request import ReturnRequest
from backend.app.models.evidence import EvidenceFile
from backend.app.models.evidence_analysis import EvidenceAnalysis
from pathlib import Path
from backend.app.evidence_analysis.image_quality import ImageQualityAnalyzer
from backend.app.evidence_analysis.image_hash import PerceptualHasher
from backend.app.evidence_analysis.image_similarity import ProductImageMatcher
from backend.app.evidence_analysis.damage_analysis import DamageAnalyzer
from backend.app.evidence_analysis.evidence_analyzer import (
    calculate_evidence_consistency_score,
    get_consistency_level,
    analyze_evidence_file,
)
from backend.app.fraud_engine.rules import evaluate_rules
from backend.app.fraud_engine.risk_scoring import calculate_risk_score

client = TestClient(app)


def get_merchant_token() -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "merchant@returnshield.com", "password": "Merchant123!"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def get_customer_token() -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@returnshield.com", "password": "Customer123!"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


# Helper to create temporary synthetic test images
def create_synthetic_images(tmp_path):
    """Creates sharp, blurry, and solid test images."""
    # 1. Sharp high-contrast checkerboard
    sharp_img = np.zeros((300, 300, 3), dtype=np.uint8)
    for i in range(0, 300, 30):
        for j in range(0, 300, 30):
            if (i // 30 + j // 30) % 2 == 0:
                sharp_img[i:i+30, j:j+30] = [255, 255, 255]
            else:
                sharp_img[i:i+30, j:j+30] = [0, 0, 0]
    sharp_path = str(tmp_path / "sharp.jpg")
    cv2.imwrite(sharp_path, sharp_img)

    # 2. Heavily blurred image
    blurry_img = cv2.GaussianBlur(sharp_img, (51, 51), 0)
    blurry_path = str(tmp_path / "blurry.jpg")
    cv2.imwrite(blurry_path, blurry_img)

    # 3. Reference product image (similar to sharp)
    ref_img = sharp_img.copy()
    ref_path = str(tmp_path / "ref.jpg")
    cv2.imwrite(ref_path, ref_img)

    return sharp_path, blurry_path, ref_path


# ==============================================================================
# 1. Image Quality Analysis Tests
# ==============================================================================

def test_image_quality_sharp_vs_blurry(tmp_path):
    sharp_path, blurry_path, _ = create_synthetic_images(tmp_path)

    sharp_metrics = ImageQualityAnalyzer.analyze(Path(sharp_path))
    assert sharp_metrics.quality_level in ["GOOD", "ACCEPTABLE"]
    assert sharp_metrics.blur_score > 100.0  # High Laplacian variance
    assert sharp_metrics.is_readable is True

    blurry_metrics = ImageQualityAnalyzer.analyze(Path(blurry_path))
    assert blurry_metrics.quality_level == "POOR"
    assert blurry_metrics.blur_score < 100.0  # Low Laplacian variance
    assert blurry_metrics.is_readable is False


# ==============================================================================
# 2. Perceptual Hashing (dHash) & Duplicate Detection Tests
# ==============================================================================

def test_perceptual_hash_and_hamming_distance(tmp_path):
    sharp_path, blurry_path, _ = create_synthetic_images(tmp_path)

    hash_sharp = PerceptualHasher.compute_dhash_from_path(Path(sharp_path))
    assert len(hash_sharp) == 16  # 16-hex characters for 64 bits

    # Identical image yields distance 0
    dist_same = PerceptualHasher.hamming_distance(hash_sharp, hash_sharp)
    assert dist_same == 0

    # Blurring slightly changes dHash but structure is similar
    hash_blur = PerceptualHasher.compute_dhash_from_path(Path(blurry_path))
    dist_blur = PerceptualHasher.hamming_distance(hash_sharp, hash_blur)
    assert dist_blur < 20

    # Random noise yields higher distance
    noise_img = np.random.randint(0, 256, (300, 300, 3), dtype=np.uint8)
    noise_path = str(tmp_path / "noise.jpg")
    cv2.imwrite(noise_path, noise_img)
    hash_noise = PerceptualHasher.compute_dhash_from_path(Path(noise_path))
    dist_noise = PerceptualHasher.hamming_distance(hash_sharp, hash_noise)
    assert dist_noise > 10


# ==============================================================================
# 3. Product Catalog Visual Similarity Tests
# ==============================================================================

def test_product_similarity_with_and_without_reference(tmp_path):
    sharp_path, _, ref_path = create_synthetic_images(tmp_path)
    bgr, _ = ImageQualityAnalyzer.load_image(Path(sharp_path))

    # With reference: should compute similarity
    sim_result = ProductImageMatcher.compare(evidence_bgr=bgr, product_image_ref=ref_path)
    assert sim_result.similarity_status in ["COMPLETED", "COMPUTED"]
    assert sim_result.product_similarity_score is not None
    assert sim_result.similarity_level in ["HIGH", "MODERATE"]

    # Without reference: graceful fallback
    fallback_result = ProductImageMatcher.compare(evidence_bgr=bgr, product_image_ref=None)
    assert fallback_result.similarity_status == "REFERENCE_IMAGE_UNAVAILABLE"
    assert fallback_result.product_similarity_score is None


# ==============================================================================
# 4. Damage Heuristics Tests
# ==============================================================================

def test_damage_heuristics_clean_and_blurry(tmp_path):
    sharp_path, blurry_path, _ = create_synthetic_images(tmp_path)
    bgr_sharp, gray_sharp = ImageQualityAnalyzer.load_image(Path(sharp_path))
    bgr_blur, gray_blur = ImageQualityAnalyzer.load_image(Path(blurry_path))

    # Blurry image should not be analyzed for damage
    blurry_damage = DamageAnalyzer.analyze(bgr_blur, gray_blur, blur_score=40.0)
    assert blurry_damage.damage_signal == "NOT_ANALYZED"
    assert "blurry" in (blurry_damage.notes or "").lower()

    # Clean sharp image
    sharp_damage = DamageAnalyzer.analyze(bgr_sharp, gray_sharp, blur_score=250.0)
    assert sharp_damage.damage_signal in ["NOT_DETECTED", "POSSIBLE", "UNCLEAR"]


# ==============================================================================
# 5. Normalized Evidence Consistency Score Tests
# ==============================================================================

def test_calculate_evidence_consistency_score():
    # 1. Clean, unique, high-similarity evidence
    score_clean = calculate_evidence_consistency_score(
        quality_level="GOOD",
        duplicate_detected=False,
        similarity_score=0.85,
        similarity_status="COMPLETED",
        damage_signal="NOT_DETECTED",
    )
    assert score_clean <= 20
    assert get_consistency_level(score_clean) == "HIGH_CONSISTENCY"

    # 2. Duplicate evidence with poor quality
    score_dup = calculate_evidence_consistency_score(
        quality_level="POOR",
        duplicate_detected=True,
        similarity_score=0.20,
        similarity_status="COMPLETED",
        damage_signal="NOT_ANALYZED",
    )
    assert score_dup >= 70
    assert get_consistency_level(score_dup) == "LOW_CONSISTENCY"



# ==============================================================================
# 6. Evidence API Endpoints & Merchant Auth Tests
# ==============================================================================

def test_evidence_analyze_and_get_endpoints(tmp_path):
    merchant_token = get_merchant_token()
    customer_token = get_customer_token()
    headers_merchant = {"Authorization": f"Bearer {merchant_token}"}
    headers_customer = {"Authorization": f"Bearer {customer_token}"}

    # Fetch return list to find an evidence file
    list_res = client.get("/api/v1/returns", headers=headers_merchant)
    assert list_res.status_code == 200
    returns = list_res.json()
    assert len(returns) > 0

    # Ensure at least one return has a valid image evidence file
    db = SessionLocal()
    try:
        # Create synthetic valid JPEG file in uploads
        os.makedirs("uploads", exist_ok=True)
        test_file_path = "uploads/test_phase5_evidence.jpg"
        test_img = np.ones((200, 200, 3), dtype=np.uint8) * 128
        cv2.imwrite(test_file_path, test_img)

        target_return = db.query(ReturnRequest).first()
        evidence_file = EvidenceFile(
            return_request_id=target_return.id,
            file_name="test_phase5_evidence.jpg",
            file_path="/uploads/test_phase5_evidence.jpg",
            mime_type="image/jpeg",
            file_size_bytes=os.path.getsize(test_file_path),
        )
        db.add(evidence_file)
        db.commit()
        db.refresh(evidence_file)
        ev_id = evidence_file.id
    finally:
        db.close()

    # 1. Customer cannot run analysis on evidence endpoint -> 403 Forbidden
    cust_res = client.post(f"/api/v1/evidence/{ev_id}/analyze", headers=headers_customer)
    assert cust_res.status_code == 403

    # 2. Customer cannot view analysis endpoint -> 403 Forbidden
    cust_get = client.get(f"/api/v1/evidence/{ev_id}/analysis", headers=headers_customer)
    assert cust_get.status_code == 403

    # 3. Merchant can run analysis -> 200 OK
    merch_res = client.post(f"/api/v1/evidence/{ev_id}/analyze", headers=headers_merchant)
    assert merch_res.status_code == 200
    data = merch_res.json()
    assert data["evidence_id"] == ev_id
    assert data["analysis_status"] == "COMPLETED"
    assert data["quality_level"] in ["GOOD", "ACCEPTABLE", "POOR"]
    assert len(data["perceptual_hash"]) > 0
    assert 0 <= data["evidence_consistency_score"] <= 100

    # 4. Merchant can retrieve analysis -> 200 OK
    merch_get = client.get(f"/api/v1/evidence/{ev_id}/analysis", headers=headers_merchant)
    assert merch_get.status_code == 200
    assert merch_get.json()["id"] == data["id"]


# ==============================================================================
# 7. Customer Exposure Safety Constraint
# ==============================================================================

def test_customer_cannot_receive_internal_evidence_metrics():
    customer_token = get_customer_token()
    headers_customer = {"Authorization": f"Bearer {customer_token}"}

    # Fetch customer returns
    res = client.get("/api/v1/returns", headers=headers_customer)
    assert res.status_code == 200
    returns = res.json()
    for r in returns:
        # Customer should never receive risk assessment
        assert r["risk_assessment"] is None
        # Customer should never receive internal evidence analysis
        for ef in r["evidence_files"]:
            assert ef.get("analysis") is None


# ==============================================================================
# 8. Fraud Engine Single-Signal Bounds for Evidence Rules
# ==============================================================================

def test_evidence_rules_bounded_score_contribution():
    """
    CRITICAL SAFETY GUARANTEE:
    Verify that every evidence-derived signal in isolation:
    1. Has score_contribution <= 20
    2. Alone scores < 30 (strictly LOW risk tier)
    """
    evidence_test_cases = [
        # 1. Evidence duplicate detected alone
        {"evidence_duplicate_detected": True, "total_orders": 5, "evidence_count": 1, "is_returnable": True},
        # 2. Poor visual quality alone
        {"evidence_quality_level": "POOR", "total_orders": 5, "evidence_count": 1, "is_returnable": True},
        # 3. Low product reference similarity alone
        {"product_similarity_score": 15.0, "total_orders": 5, "evidence_count": 1, "is_returnable": True},
        # 4. Low overall evidence consistency alone
        {"evidence_analyzed": True, "evidence_consistency_score": 25, "total_orders": 5, "evidence_count": 1, "is_returnable": True},
    ]

    for idx, test_case in enumerate(evidence_test_cases):
        signals = evaluate_rules(test_case)
        assert len(signals) > 0
        for s in signals:
            assert s.score_contribution <= 20, f"Signal {s.name} contribution {s.score_contribution} exceeds 20-point bound!"
        score, level, action = calculate_risk_score(signals)
        assert score < 30, f"Evidence signal case {idx} scored {score} >= 30! Cannot trigger MEDIUM/HIGH risk in isolation."
        assert level == "LOW"
