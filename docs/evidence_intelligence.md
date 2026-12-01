# Return Shield — Evidence & Image Intelligence Layer Documentation

> **MANDATORY SYSTEM DISCLAIMER**
> Evidence & image intelligence signals are automated heuristics intended to assist merchant evaluation and physical inspection. An image alone does not prove fraud, authenticity, or defect. Return Shield does not execute automated return rejections or customer bans. All decisions remain in merchant control.

---

## 1. Overview and Purpose

In e-commerce return workflows, customer-uploaded photos serve as initial documentation for damaged, defective, or incorrect items. However, manual review of thousands of uploaded images is prone to fatigue, inconsistencies, and missed patterns such as recycled photos across different claims or unreadable, intentionally blurry uploads.

The **Evidence & Image Intelligence Layer** (Phase 5) is an automated, explainable computer-vision analysis pipeline built natively into Return Shield. It analyzes customer-uploaded evidence images and generates objective consistency signals that feed directly into the Return Shield Risk Engine.

### Core Objectives
1. **Assess Evidence Readability**: Quantify image blur, brightness, contrast, and resolution to determine whether an image is usable for claim evaluation.
2. **Detect Cross-Claim Photo Reuse**: Compute 64-bit perceptual difference hashes (dHash) to detect identical or near-duplicate photos reused across different returns or customer accounts.
3. **Compare Against Product Catalog**: Measure visual similarity between uploaded items and catalog reference products using combined color histogram and structural metrics.
4. **Surface Damage Heuristics Conservatively**: Identify localized edge density anomalies and contour irregularities without making definitive defect verdicts.
5. **Compute Evidence Consistency Score**: Normalize multi-factor signals into an explainable 0–100 consistency penalty score.
6. **Preserve Single-Signal Governance**: Ensure that no single evidence signal can trigger an elevated risk tier on its own.

---

## 2. Computer Vision Architecture & Technology

Return Shield utilizes standard, reliable, and lightweight computer vision libraries:
* **OpenCV (`opencv-python-headless`)**: High-performance image transformation, Laplacian variance computation, HSV color space histogram analysis, Canny edge detection, and contour extraction.
* **Pillow (PIL)**: Image decoding and cross-format compatibility (JPEG, PNG, WebP).
* **NumPy**: Fast array operations for bitwise Hamming distance and matrix operations.

```
+-------------------------------------------------------------------------------+
|                         Uploaded Evidence Image                               |
+-------------------------------------------------------------------------------+
                                       |
                   +-------------------+-------------------+
                   |                                       |
                   v                                       v
     +---------------------------+           +---------------------------+
     |   Visual Quality Engine   |           |  Perceptual Hash (dHash)  |
     |  - Laplacian Blur (Var)   |           |  - 64-bit gradient hash   |
     |  - Brightness (Mean)      |           |  - Cross-return DB scan   |
     |  - Contrast (Std Dev)     |           |  - Hamming distance <= 8  |
     +---------------------------+           +---------------------------+
                   |                                       |
                   v                                       v
     +---------------------------+           +---------------------------+
     | Product Catalog Matcher   |           | Conservative Damage Heur. |
     | - HSV Color Histogram     |           | - Canny edge density      |
     | - Structural correlation  |           | - Contour area anomalies  |
     | - Graceful ref fallback   |           | - Extreme blur fallback   |
     +---------------------------+           +---------------------------+
                   |                                       |
                   +-------------------+-------------------+
                                       |
                                       v
                +---------------------------------------------+
                |   Normalized Evidence Consistency Score     |
                |   (0 - 100 Penalty Score / Quality Tiers)   |
                +---------------------------------------------+
                                       |
                                       v
                +---------------------------------------------+
                |     Return Shield Combined Risk Engine      |
                |  (70% Deterministic Rules / 30% ML Consensus|
                +---------------------------------------------+
```

---

## 3. Image Quality & Readability Pipeline

Objective visual quality analysis ensures that return decisions are made on verifiable evidence.

| Metric | Measurement Technique | Thresholds | Quality Tier Impact |
|---|---|---|---|
| **Blur / Sharpness** | Variance of the Laplacian ($\sigma^2$) on grayscale image | $< 100.0$: POOR (Blurry)<br>$100.0 - 250.0$: ACCEPTABLE<br>$\ge 250.0$: GOOD | Blurry images cannot be inspected reliably; triggers `EVIDENCE_QUALITY` rule (+12 pts). |
| **Brightness** | Mean luminance intensity ($0 - 255$) | $< 40.0$: Underexposed (Too Dark)<br>$> 225.0$: Overexposed (Too Bright) | Extreme lighting reduces readability; downgrades tier to `ACCEPTABLE` or `POOR`. |
| **Contrast** | Standard deviation of luminance ($\sigma$) | $< 25.0$: Flat / Low Contrast | Low contrast washes out surface details. |
| **Resolution** | Dimensions $(W \times H)$ | Min $200 \times 200$ px | Sub-resolution images fail readability checks. |

### Quality Tier Classification
* **`GOOD`**: High sharpness ($\ge 250$), balanced lighting, and sufficient contrast.
* **`ACCEPTABLE`**: Moderate sharpness ($100 - 250$) and legible details.
* **`POOR`**: Severe blur ($< 100$) or extreme lighting preventing visual verification.

---

## 4. Perceptual Hashing (dHash) & Duplicate Detection

Cryptographic hashes (e.g., MD5, SHA-256) change completely if an image is re-saved, resized, or compressed. Return Shield implements **Difference Hashing (dHash)**, which captures the underlying luminance structure:

### Algorithm
1. **Grayscale Conversion**: Eliminates color variations.
2. **Dimension Resizing**: Resized to a fixed grid of 9 columns by 8 rows (72 pixels).
3. **Gradient Comparison**: Compares adjacent horizontal pixels: $P(x, y) > P(x+1, y)$.
4. **64-bit Binary Fingerprint**: Yields 64 boolean comparisons, packed into a 16-character hexadecimal string.
5. **Hamming Distance Comparison**: Measures bitwise difference between two hashes:
   $$\text{Distance} = \text{popcount}(H_1 \oplus H_2)$$

### Duplicate Matching Thresholds
* $\text{Distance} = 0$: Identical visual structure.
* $\text{Distance} \le 8$: Near-duplicate match (re-compressed, minor crop, or resolution change).
* $\text{Distance} > 8$: Different visual content.

When a match is found with evidence from a **different return request**, Return Shield flags `duplicate_detected = True` and links `matched_evidence_id`.

---

## 5. Catalog Reference Visual Similarity Matching

When an evidence image is uploaded, Return Shield attempts to verify visual consistency against the merchant's catalog reference photo:

1. **HSV Color Distribution**: Computes 2D Hue-Saturation histograms ($30 \times 32$ bins) for both evidence and catalog reference, measuring correlation via `cv2.compareHist(..., cv2.HISTCMP_CORREL)`.
2. **Structural Fingerprint**: Calculates normalized dHash similarity ($1.0 - \frac{\text{Hamming Distance}}{64}$).
3. **Composite Similarity Score**: Blends color and structural correlation into a $0 - 100\%$ score:
   $$\text{Score} = (\text{Color Correlation} \times 0.60 + \text{Structural Similarity} \times 0.40) \times 100$$
4. **Graceful Fallback**: If the product lacks a reference image (`image_url` is empty or remote image is unreachable), the matcher cleanly outputs `similarity_status = "REFERENCE_IMAGE_UNAVAILABLE"` and `product_similarity_score = None`. The risk engine does **not** penalize the customer for missing catalog assets.

---

## 6. Conservative Damage & Anomaly Heuristics

Physical defect evaluation is handled with strict conservatism:
* **Edge Density Analysis**: Runs Canny edge detection ($50, 150$ thresholds) to detect crack networks, tears, or glass fractures.
* **Contour Irregularities**: Filters contours by perimeter and area to flag concentrated surface disruptions.
* **Extreme Blur Safeguard**: If an image is classified as `POOR` blur ($< 100$ Laplacian variance), damage analysis returns `damage_signal = "NOT_ANALYZED"`, preventing blurry artifacts from being mistaken for cracks.
* **Allowed Outputs**:
  * `NOT_DETECTED`: Surface texture appears uniform.
  * `POSSIBLE`: Edge/contour clustering suggests potential surface irregularities.
  * `UNCLEAR`: Borderline edge density or partial lighting interference.
  * `NOT_ANALYZED`: Image unreadable or excessively blurry.

---

## 7. Normalized Evidence Consistency Score

The Evidence Consistency Score combines all extracted heuristics into a normalized $0 - 100$ penalty metric:

$$\text{Consistency Score} = \text{Quality Penalty} + \text{Reuse Penalty} + \text{Catalog Mismatch Penalty} + \text{Damage Ambiguity Penalty}$$

| Factor | Condition | Penalty Contribution |
|---|---|---|
| **Quality** | `POOR` quality / severe blur | $+35$ pts |
| **Quality** | `ACCEPTABLE` quality | $+10$ pts |
| **Reuse** | Duplicate dHash match across claims | $+30$ pts |
| **Catalog Match** | Low similarity ($< 38\%$) | $+25$ pts |
| **Catalog Match** | Moderate similarity ($38 - 68\%$) | $+10$ pts |
| **Damage Signal** | `POSSIBLE` damage anomaly | $+5$ pts (flagged for physical check) |

### Consistency Tier Definitions
* **$0 - 29$: `HIGH_CONSISTENCY`** (Green): Sharp, unique evidence matching the catalog product.
* **$30 - 69$: `MODERATE_CONSISTENCY`** (Amber): Minor blur, acceptable readability, or missing catalog reference.
* **$70 - 100$: `LOW_CONSISTENCY`** (Red): Compounding anomalies (e.g. photo reuse combined with unreadable blur).

---

## 8. Single-Signal Governance Guarantee

> [!IMPORTANT]
> **No single evidence signal can ever trigger MEDIUM ($\ge 30$) or HIGH ($\ge 70$) risk.**

Return Shield enforces strict score contribution limits across all evidence rules:
* `EVIDENCE_REUSE`: $+18$ pts (Max bound $\le 20$)
* `PRODUCT_IMAGE_SIMILARITY`: $+14$ pts (Max bound $\le 20$)
* `EVIDENCE_QUALITY`: $+12$ pts (Max bound $\le 20$)
* `EVIDENCE_CONSISTENCY`: $+10$ pts (Max bound $\le 20$)

Even if a photo is an exact duplicate of a previous return, it contributes at most $+18$ points, keeping the score within the `LOW` tier ($0 - 29$). Multiple independent risk factors across customer history, velocity, policy, and evidence must compound before a return reaches `HIGH` risk.

---

## 9. Integration with Return Shield Risk Engine

Evidence signals seamlessly enrich the Return Shield multi-layer architecture:
1. **Feature Engineering (`feature_engineering.py`)**: Gathers customer history, return velocity, and aggregated evidence metrics.
2. **Deterministic Rules (`rules.py`)**: Evaluates bounded evidence rules alongside return ratio, velocity, and policy rules.
3. **ML Classification (`model_service.py`)**: Evaluates behavioral patterns using the Phase 4 RandomForest model (14 canonical features).
4. **Combined Risk Score (`risk_scoring.py`)**: Blends 70% rule-based governance and 30% ML probability.
5. **Explainability (`explainability.py`)**: Presents prioritized, non-accusatory drivers explaining the score to merchants.

---

## 10. Customer Safety & Data Privacy

* **Zero Customer Exposure**: Customers never receive risk assessments, ML probabilities, rule breakdowns, or internal evidence metrics.
* **Customer API Responses**: `GET /api/v1/returns` and `GET /api/v1/returns/{id}` return clean customer data with `risk_assessment: null` and `analysis: null` on evidence files.
* **Role-Based Access Control**: `POST /api/v1/evidence/{id}/analyze` and `GET /api/v1/evidence/{id}/analysis` strictly require `merchant` or `admin` JWT tokens (returning `403 Forbidden` for customers).

---

## 11. Merchant Operations Workflow

1. **Claims Queue Overview**: The claims table displays photo count badges (`📷 2 Photos`) and alerts (`⚠️ Reuse Match` or `✓ Evaluated`).
2. **Claim Inspection**: Navigating to a return claim reveals the **Evidence & Image Intelligence** panel alongside the 70/30 Risk Engine breakdown.
3. **Review Signals**: Merchants examine image blur scores, duplicate detection status, catalog match percentage, and consistency meters.
4. **On-Demand Re-analysis**: Merchants can click `🔄 Re-run Image Intelligence` on any evidence photo to refresh computer-vision calculations in real time.
5. **Human Judgment**: Armed with objective metrics, merchants make the final decision: `Approve Return & Refund`, `Mark Under Review / Request Inspection`, or `Reject Return Claim`.

---

## 12. API Reference

### Analyze Evidence File
`POST /api/v1/evidence/{evidence_id}/analyze`
* **Authorization**: Bearer Token (Merchant or Admin role required)
* **Response Model**: `EvidenceAnalysisResponse`
```json
{
  "id": 14,
  "evidence_id": 8,
  "return_request_id": 11,
  "analysis_status": "COMPLETED",
  "quality_level": "GOOD",
  "blur_score": 342.6,
  "brightness_score": 138.2,
  "contrast_score": 52.4,
  "perceptual_hash": "f0e1c2b3a4958677",
  "duplicate_detected": false,
  "matched_evidence_id": null,
  "product_similarity_score": 88.5,
  "similarity_level": "HIGH",
  "similarity_status": "COMPLETED",
  "damage_signal": "NOT_DETECTED",
  "damage_confidence": 0.15,
  "evidence_consistency_score": 15,
  "consistency_level": "HIGH_CONSISTENCY",
  "analyzer_version": "evidence-v1.0",
  "created_at": "2026-09-14T14:35:00Z"
}
```

### Retrieve Evidence Analysis
`GET /api/v1/evidence/{evidence_id}/analysis`
* **Authorization**: Bearer Token (Merchant or Admin role required)
* **Response Model**: `EvidenceAnalysisResponse`

---

## 13. System Constraints & Boundary Rules

1. **No Absolute Authenticity Claims**: The system outputs "visual consistency" and "perceptual similarity", never "This product is authentic/fake".
2. **No Autonomous Customer Bans**: Return Shield never bans accounts or blocks returns automatically.
3. **Decoupled ML Safety**: Phase 4 ML training data and feature schemas remain intact. Evidence intelligence serves as deterministic rule signals and visual aids.
4. **Deterministic Reproducibility**: OpenCV and perceptual hashing algorithms produce bit-for-bit identical results on repeated runs.
