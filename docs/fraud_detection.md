# Return Shield — Fraud Detection & Risk Scoring Engine

This document provides complete technical specifications for the **Return Shield Phase 3 Deterministic Fraud Detection & Risk Scoring Engine**.

---

## 1. Architecture of the Fraud Detection System

The Return Shield Fraud Engine operates as an explainable, deterministic risk scoring system that evaluates incoming e-commerce return claims against historical and situational signals:

```
Customer Return Request
          │
          ▼
Return Shield API (POST /returns or POST /returns/{id}/analyze-risk)
          │
          ▼
Feature Engineering Layer (`extract_return_risk_features`)
 ├─ Order history & return count
 ├─ 7-day & 30-day return velocity
 ├─ Refund counts & ratios
 ├─ Product policy & returnability window
 ├─ Delivery-to-return interval
 └─ Attached evidence availability
          │
          ▼
Rules Engine (`evaluate_rules`)
 └─ Evaluates 7 independent risk signals with strict point caps (max 25 pts)
          │
          ▼
Scoring & Decision Aggregator (`calculate_risk_score`)
 ├─ Composite score: 0 – 100
 ├─ Risk Tier: LOW / MEDIUM / HIGH
 └─ Recommended Action: AUTO_APPROVE / STANDARD_REVIEW / ADDITIONAL_REVIEW / MANUAL_REVIEW
          │
          ▼
Explainability Layer (`generate_explanations`)
 └─ Produces prioritized, human-readable risk drivers for merchant transparency
          │
          ▼
Persistence (`risk_assessments` table in database)
          │
          ▼
Merchant Dashboard (`frontend/merchant`)
 └─ Human-in-the-loop review and final decision controls
```

---

## 2. Risk Signals Evaluated

Return Shield extracts and inspects seven distinct behavioral and situational signals:

| Signal Identifier | Description | Evaluation Logic | Severity | Max Points |
| :--- | :--- | :--- | :--- | :--- |
| **`RETURN_RATIO`** | Lifetime return frequency relative to total order volume | Ratio $\ge 0.50$ & orders $\ge 4$: +25 pts<br>Ratio $\ge 0.35$ & orders $\ge 3$: +15 pts<br>Ratio $\ge 0.20$ & orders $\ge 3$: +8 pts | HIGH / MED / LOW | **25 pts** |
| **`RECENT_RETURN_VELOCITY`**| Short-term velocity spike across 7-day and 30-day windows | Returns past 7d $\ge 3$: +20 pts<br>Past 7d $\ge 2$ or 30d $\ge 4$: +12 pts<br>Past 30d $\ge 2$: +6 pts | HIGH / MED / LOW | **20 pts** |
| **`REFUND_FREQUENCY`** | History of previous cash/store credit refunds extracted | Refund ratio $\ge 0.40$ & count $\ge 3$: +18 pts<br>Refund count $\ge 2$: +10 pts | HIGH / MED | **18 pts** |
| **`REPEATED_REASON`** | Customer filing identical claims across distinct orders | Same reason claimed $\ge 3\times$: +15 pts<br>Same reason claimed $\ge 2\times$: +8 pts | HIGH / MED | **15 pts** |
| **`RETURN_TIMING`** | Elapsed days between parcel delivery and return initiation | Claim filed same day as delivery (day 0): +8 pts | LOW | **8 pts** |
| **`PRODUCT_POLICY`** | Claim filed against non-returnable categories | Item flagged `is_returnable = False`: +10 pts | MEDIUM | **10 pts** |
| **`EVIDENCE_PRESENCE`** | Supporting photos attached to validate physical condition | 0 evidence photos attached: +5 pts | LOW | **5 pts** |

---

## 3. Risk Score Calculation Method

The composite risk score is calculated as a bounded, deterministic sum of all triggered signal contributions:

$$\text{Risk Score} = \min\left(100, \max\left(0, \sum_{i=1}^{7} \text{Signal Contribution}_i\right)\right)$$

* **Full Compounding Sum:** $25 + 20 + 18 + 15 + 8 + 10 + 5 = 101 \rightarrow \mathbf{100/100}$ (clamped).
* **Determinism Guarantee:** Given identical input signals, the engine is 100% deterministic with zero randomness or drifting seeds.

---

## 4. Thresholds, Risk Tiers, and Action Mapping

Return Shield divides the 0–100 continuum into three distinct operational tiers:

| Score Range | Risk Tier | Recommended Action | Operational Meaning |
| :---: | :---: | :---: | :--- |
| **0 – 15** | **LOW** | `AUTO_APPROVE` | Clean customer profile. Minimal or zero risk indicators. Eligible for zero-friction return processing. |
| **16 – 29** | **LOW** | `STANDARD_REVIEW` | Normal customer with minor single-signal noise (e.g. missing photo or first delivery day return). Standard processing. |
| **30 – 69** | **MEDIUM** | `ADDITIONAL_REVIEW` | Multiple compounding risk signals detected (e.g., elevated return ratio + velocity spike). Merchant inspection recommended before refund payout. |
| **70 – 100** | **HIGH** | `MANUAL_REVIEW` | Severe, high-frequency abuse pattern (high return ratio + velocity + repeated refunds + identical claim reasons). Human-in-the-loop review mandatory. |

---

## 5. Why Explainability is Important

In fraud detection, black-box decisions destroy trust:
1. **Merchant Accountability:** Merchants cannot take legally defensible actions or explain decisions to customers if the system merely outputs an opaque "Score: 84".
2. **Customer Relationship Management:** Genuine customers who experience legitimate defects must not be alienated. Explainability allows merchants to see *why* an alert fired and grant exceptions when appropriate.
3. **Auditability & Compliance:** Under consumer protection and fair credit laws, automated adverse actions must have explicit, auditable rationales.

---

## 6. Multi-Signal Rule: Why No Single Signal Triggers HIGH

> **Core Philosophy:** Return Shield never convicts a customer based on one isolated signal.

* **Mathematical Cap:** The single highest-weighted signal in the entire system is `RETURN_RATIO` at **25 points**.
* **Tier Boundary:** The `MEDIUM` tier begins at **30 points**, and `HIGH` begins at **70 points**.
* **Proof:**
  $$\max(\text{Single Signal}) = 25 < 30 \implies \text{Always LOW Tier}$$
* Even if a customer has a 100% return ratio or submitted 3 returns in a week, that individual signal can never exceed 25 points. To reach **HIGH (70+)**, a return must exhibit **at least 3 to 4 compounding suspicious behaviors simultaneously**.

---

## 7. Available API Endpoints

### 1. `POST /api/v1/returns`
- Submits return claim and automatically executes initial risk evaluation.
- Returns `ReturnRead` including embedded `risk_assessment`.

### 2. `POST /api/v1/returns/{return_id}/analyze-risk`
- Triggers on-demand evaluation or re-evaluation of return request risk.
- **Access:** Authenticated Merchant or requesting Customer.
- **Response:**
  ```json
  {
    "id": 1,
    "return_id": 4,
    "return_reference": "RET-2026-A1B2",
    "customer_id": 2,
    "risk_score": 78,
    "risk_level": "HIGH",
    "recommended_action": "MANUAL_REVIEW",
    "reasons": [
      "Customer has an unusually high return ratio (67% across 6 total orders)",
      "Rapid return velocity: 3 return requests submitted within the past 7 days",
      "High refund claims history (3 previous refunds, 50% refund rate)",
      "Identical claim pattern: Reason 'Item missing parts' claimed 3 times previously"
    ],
    "signals": [
      {
        "name": "RETURN_RATIO",
        "score_contribution": 25,
        "severity": "HIGH",
        "reason": "Customer has an unusually high return ratio (67% across 6 total orders)",
        "raw_value": 0.67
      },
      {
        "name": "RECENT_RETURN_VELOCITY",
        "score_contribution": 20,
        "severity": "HIGH",
        "reason": "Rapid return velocity: 3 return requests submitted within the past 7 days",
        "raw_value": {"last_7d": 3, "last_30d": 4}
      }
    ],
    "engine_version": "1.0.0-rules",
    "evaluated_at": "2026-09-09T22:00:00Z"
  }
  ```

### 3. `GET /api/v1/returns/{return_id}`
- Retrieves return claim details with full `risk_assessment` object.

---

## 8. Database Schema for Risk Assessment

Stored in table `risk_assessments`:

```sql
CREATE TABLE risk_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    return_request_id INTEGER NOT NULL UNIQUE REFERENCES return_requests(id) ON DELETE CASCADE,
    customer_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    risk_score INTEGER NOT NULL,            -- 0 to 100
    risk_level VARCHAR(20) NOT NULL,        -- LOW / MEDIUM / HIGH
    recommended_action VARCHAR(50) NOT NULL,-- AUTO_APPROVE / STANDARD_REVIEW / ADDITIONAL_REVIEW / MANUAL_REVIEW
    reasons JSON NOT NULL,                  -- List of string driver explanations
    signals JSON NOT NULL,                  -- List of signal dicts (name, contribution, severity, reason)
    engine_version VARCHAR(50) NOT NULL,    -- e.g. "1.0.0-rules"
    evaluated_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
```

---

## 9. Example Output with Explainable Reasons

### Scenario: Chronic Wardrobing / High-Frequency Serial Returner
```
Risk Score: 78 / 100
Risk Level: HIGH
Recommended Action: MANUAL_REVIEW

Explainable Reasons:
1. Customer has an unusually high return ratio (67% across 6 total orders)
2. Rapid return velocity: 3 return requests submitted within the past 7 days
3. High refund claims history (3 previous refunds, 50% refund rate)
4. Identical claim pattern: Reason 'Item missing parts' claimed 3 times previously

Contributing Signals:
 • RETURN_RATIO           (+25 pts)  [HIGH]
 • RECENT_RETURN_VELOCITY (+20 pts)  [HIGH]
 • REFUND_FREQUENCY       (+18 pts)  [HIGH]
 • REPEATED_REASON        (+15 pts)  [HIGH]
```

### Scenario: First-Time Buyer with Changed Mind
```
Risk Score: 0 / 100
Risk Level: LOW
Recommended Action: AUTO_APPROVE

Explainable Reasons:
1. Clean customer profile: No suspicious frequency, velocity, policy, or claim pattern indicators detected.

Contributing Signals:
 (None triggered)
```

---

## 10. How This Engine Sets Up Phase 4 (ML) and Phase 5 (Vision)

The Phase 3 deterministic engine establishes clean interfaces that directly enable upcoming phases:

1. **Feature Pipeline Reusability:**
   The `extract_return_risk_features` dictionary already outputs standardized numerical vectors (`return_ratio`, `returns_last_7d`, `refund_ratio`, etc.) that can be fed into **scikit-learn** classifiers (RandomForest / GradientBoosting) in Phase 4.
2. **Hybrid Scoring Architecture:**
   In Phase 4, the risk calculation will blend deterministic rules with ML probability:
   $$\text{Final Score} = \text{round}(w_{\text{rules}} \times \text{Score}_{\text{rules}} + w_{\text{ML}} \times \text{Score}_{\text{ML}})$$
3. **Vision Placeholder Integration:**
   In `extract_return_risk_features`, the field `"evidence_consistency_score": "NOT_ANALYZED"` is reserved for Phase 5 OpenCV image analysis (detecting tampering, stock image duplicates, and damage inconsistencies).
