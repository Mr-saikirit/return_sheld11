# Return Shield — Phase 4 Machine Learning Risk Prediction Documentation

This document provides a comprehensive technical overview of the machine learning risk prediction model introduced in **Return Shield Phase 4**.

---

## 1. Executive Summary & Objective

In Phase 4, Return Shield introduces a machine learning intelligence layer that functions alongside the existing deterministic rule-based fraud engine. 

The system architecture follows a **two-tier consensus design**:
- **Rules explain WHY:** The deterministic rule engine enforces merchant policy, legal terms, returnability constraints, and single-signal guards.
- **ML estimates HOW LIKELY:** The machine learning model analyzes multi-dimensional behavioral patterns across customer order and return history to estimate the probability of suspicious behavior.

```
Customer / Order / Return Data
               │
               ▼
      Feature Engineering
         ┌─────┴─────┐
         ▼           ▼
    Rule Engine   ML Model
         │           │
     Rule Score   ML Probability
         │           │
         └─────┬─────┘
               ▼
     Combined Risk Engine
    (70% Rule + 30% ML)
               ▼
        Final Risk Score
      (0 - 100 Clamped)
               ▼
       LOW / MEDIUM / HIGH
               ▼
     Explainable Reasons
               ▼
      Merchant Decision
```

---

## 2. Dataset Specification

### 2.1 Storage Location
- **Path:** `data/return_history.csv`
- **Generation:** Deterministic synthetic generator in `scripts/train_model.py` (default seed `42`).
- **Generated records:** 1,000 (650 normal and 350 suspicious).
- **Validated training records:** 992 after 8 exact duplicate rows were removed (642 normal and 350 suspicious).
- The validator rejects missing or unexpected columns, invalid labels, conflicting duplicate features, and inconsistent count/ratio relationships. In particular, refunds and recent returns cannot exceed their related totals.

Regenerate the bundled synthetic data and model with:
```powershell
python scripts/train_model.py --generate-synthetic
```
Train from a supplied CSV with `python scripts/train_model.py --dataset path\to\data.csv`; add `--synthetic` if that input is synthetic. The evaluation compatibility entrypoint is `python ml/training/evaluate.py`.

### 2.2 Synthetic Data Patterns
The generator creates reproducible examples for pipeline testing; these labels and patterns are not independently verified fraud findings:
1. **Normal Customers (65%):**
   - Lower return frequency and occasional recent returns
   - Varying evidence and returnability values
2. **Serial Velocity Returners (Label 1):**
   - Elevated short-term return counts
3. **Refund Claim Exploiters (Label 1):**
   - Elevated refund frequency
4. **Immediate Claim / Zero-Evidence Claims (Label 1):**
   - Zero days since delivery (`days_since_delivery = 0`)
   - Zero uploaded evidence files (`evidence_count = 0`)
5. **Stealth Fraudsters (Label 1):**
   - Lower-intensity combinations of the generated suspicious signals

---

## 3. Feature Engineering & Schema Consistency

All features are defined in `backend/app/ml/feature_engineering.py`. The same schema (`FEATURE_COLUMNS`) and preprocessing pipeline are strictly enforced during training, evaluation, and live inference.

| Feature Column | Data Type | Description | Rationale |
| :--- | :--- | :--- | :--- |
| `total_orders` | Integer | Total lifetime orders placed by customer | Establishes customer baseline tenure |
| `total_returns` | Integer | Total past returns filed by customer | Measures historical return volume |
| `return_ratio` | Float | `total_returns / total_orders` | Quantifies propensity to return purchases |
| `returns_last_7d` | Integer | Return claims submitted within last 7 days | Captures acute return velocity spike |
| `returns_last_30d` | Integer | Return claims submitted within last 30 days | Captures sustained short-term velocity |
| `total_refunds` | Integer | Total approved/issued refund claims | Highlights financial restitution history |
| `refund_ratio` | Float | `total_refunds / total_orders` | Ratio of completed refunds to orders |
| `repeated_reason_count` | Integer | Number of past returns with identical claim reason | Detects automated or repetitive excuse patterns |
| `days_since_delivery` | Integer | Elapsed days between delivery and return claim | Identifies suspicious immediate claims (0 days) |
| `is_returnable` | Integer (0/1) | Whether merchant policy marks product returnable | Flags attempts to claim non-returnable merchandise |
| `evidence_count` | Integer | Number of photo/receipt files attached to claim | Absence of proof elevates risk |
| `previous_approved_returns` | Integer | Past returns successfully inspected and approved | Positive credit signal for genuine customers |
| `previous_rejected_returns` | Integer | Past returns rejected by merchant inspectors | Adverse history signal |
| `previous_refunds` | Integer | Number of previous refunds received | Financial payout tracking |

### Target Variable
- **`suspicious_label`**: Binary target
  - `0`: Normal return request
  - `1`: Suspicious return behavior

---

## 4. Strict Data Leakage Safeguards

> [!CAUTION]
> **Data Leakage Guarantee**:
> The deterministic rule engine output (`rule_score`), signal contribution breakdown, and categorical tier (`risk_level`) are **strictly excluded** from ML training and inference features.

If the ML model were trained using rule-derived risk scores, it would merely memorize the rule engine's threshold arithmetic rather than uncovering latent behavioral correlations across customer features. By training strictly on raw behavioral and order attributes, the ML model functions as an authentic, independent intelligence layer.

---

## 5. Model Selection & Architecture

### Algorithm: `RandomForestClassifier` (scikit-learn)
- **Classifiers considered:** LogisticRegression, GradientBoostingClassifier, RandomForestClassifier.
- **Why RandomForestClassifier:**
  1. **Non-linear interactions:** Effectively models complex feature interactions (e.g., return velocity in combination with zero evidence).
  2. **No scaling requirement:** Tree ensembles can train on the current mixed count/ratio features without feature standardization.
  3. **Probability interface:** `predict_proba()` supplies the class probability consumed by the existing risk score. These probabilities are not calibrated by this pipeline.
  4. **Existing integration:** The backend caches the model and preserves the current rule/ML score combination.

### Hyperparameters
```python
RandomForestClassifier(
    n_estimators=100,
    max_depth=6,
    min_samples_split=4,
    random_state=42,
)
```
- Constraining `max_depth=6` prevents overfitting to synthetic artifacts and ensures compact tree representations.

---

## 6. Training Process & Evaluation Metrics

### Split Methodology
- Stratified 80/20 train/test split (`random_state=42`, `stratify=y`):
  - Training set: 793 records
  - Testing set: 199 records (129 normal, 70 suspicious)
- Five-fold stratified cross-validation runs only on the training partition.

### Current Synthetic-Dataset Evaluation
Calculated by `backend/app/ml/training.py` using scikit-learn 1.7.2. The current held-out synthetic split reports accuracy, precision, recall, F1, and ROC-AUC of `1.0000`. Five-fold training-partition CV means are: accuracy `0.9987`, precision `0.9965`, recall `1.0000`, F1 `0.9982`, and ROC-AUC `1.0000`.

These high values reflect the generated labels and synthetic feature patterns. They are pipeline verification results only, not evidence that the model generalizes to real returns or detects real fraud.

### Precision vs. Recall in Return Fraud Detection
In e-commerce fraud detection, the trade-off between Precision and Recall carries distinct business consequences:
- **Recall Priority:** A false negative (missing a fraudulent return) results in direct merchandise loss, unwarranted refund payout, and operational restocking waste. Hence, maintaining high recall (>= 95%) is critical.
- **Precision Safeguard:** A false positive (falsely accusing a high-value, loyal customer of fraud) damages brand reputation and customer lifetime value (LTV).
- By pairing high-recall ML predictions with the deterministic rule engine (which requires compounding evidence before escalating to HIGH risk), Return Shield protects both merchant bottom lines and genuine customer trust.

---

## 7. Combined Risk Engine & Governance

### Combination Formula
```text
ML Score = round(ml_probability × 100)
Final Risk Score = round((rule_score × 0.70) + (ml_score × 0.30))
Clamped to range: [0, 100]
```

### Risk Level & Action Thresholds
- **0 – 29: LOW RISK** → Recommended Action: `AUTO_APPROVE` (<= 15) or `STANDARD_REVIEW` (16–29)
- **30 – 69: MEDIUM RISK** → Recommended Action: `ADDITIONAL_REVIEW`
- **70 – 100: HIGH RISK** → Recommended Action: `MANUAL_REVIEW`

### Governance Rationale for 70/30 Weighting
1. **Policy Auditability:** Merchants and legal stakeholders require deterministic justifications for adverse actions (e.g., denying a return under terms of service). The rule engine guarantees transparency.
2. **Single-Signal Guard:** Return Shield enforces a rule constraint where no single signal can contribute more than 25 points. A 70% rule weight ensures this safety guard is preserved.
3. **Graceful Fallback:** If the ML model file is missing or corrupted, the system falls back seamlessly to rule scoring (`final_risk_score = rule_score`, `ml_available: false`) without crashing or delaying merchant workflows.

---

## 8. Versioning & Model Artifacts

Model artifacts are stored in `models/`:
- **Model Binary:** `models/return_fraud_model_v1_1_0.joblib`
- **Metadata:** `models/model_metadata.json`
- **Model version:** `1.1.0`
- **Feature schema version:** `1.0.0`

Metadata records the dataset SHA-256, validation and duplicate report, feature types/defaults/transformations, training split and CV configuration, holdout and CV metrics, feature importances, runtime versions, and model artifact checksum.

---

## 9. Important Limitations & Synthetic Data Disclaimer

> [!WARNING]
> **Prototype / Demo Notice**:
> The Phase 4 model was trained and validated on **synthetic development data** generated deterministically for testing and architecture validation. The evaluation metrics reported above reflect prototype performance on synthetic data and **DO NOT constitute evidence of real-world fraud-detection performance**.

### Requirements for Production Deployment
Before production use, replace or supplement the synthetic dataset with representative, lawfully collected, reviewed outcomes; evaluate calibration, false-positive/false-negative costs, fairness, and drift; and retain human review for adverse decisions. The current model is a development/demo component and has no validated real-world performance claim. ONNX or mobile deployment is not currently implemented.
