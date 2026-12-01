# Return Shield — Merchant Analytics, Fraud Insights & Operational Intelligence

## 1. Executive Summary & Architecture
The **Merchant Analytics & Intelligence Layer** (Phase 7) empowers e-commerce retailers with comprehensive, real-time operational visibility into store-wide return claims, fraud patterns, product vulnerabilities, and merchant decision outcomes.

Operating as an executive decision-support system alongside Return Shield's:
* **Rule-Based Deterministic Engine** (Phase 3)
* **Machine Learning Risk Model** (RandomForest, Phase 4)
* **Evidence & Image Intelligence Layer** (OpenCV, Phase 5)
* **Merchant Decision & Return Operations Engine** (Phase 6)

The Analytics service synthesizes raw transaction data, risk scores, visual consistency signals, and immutable decision audit logs into actionable merchant dashboards.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        RETURN SHIELD DATABASE                          │
│  orders • returns • risk_assessments • evidence • merchant_decisions  │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ SQL Aggregation & Safe Division
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│             ANALYTICS SERVICE (backend/app/services)                   │
│   • Time-bound Windowing (Presets & Custom Date Bounds)               │
│   • Period-over-Period Delta Computations (T - 2Δ to T - Δ)            │
│   • Zero-Division Defensive Guards (None / 0.0)                       │
│   • Merchant Role Authorization Checks (403 Forbidden for Customers)  │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ REST Endpoints (/api/v1/analytics/*)
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│                    MERCHANT DASHBOARD (App.jsx)                        │
│   • Executive KPI Cards with Period-over-Period Delta Badges          │
│   • Daily Return & Suspicion Trend SVG Visualization                   │
│   • AI Risk Distribution (Low / Medium / High)                        │
│   • Product Catalog Return & Fraud Vulnerability Heatmap              │
│   • Customer Return Pattern Intelligence (Confidential)               │
│   • OpenCV Visual Evidence Signals (Blur, Duplicates, Mismatches)     │
│   • Risk Engine vs Human Merchant Decision Matrix                      │
│   • Financial Exposure & Avoided Loss Accounting                      │
│   • Real-Time Attention Alerts (Critical / Warning / Info)            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Metrics Calculation Rules & Formulas

### Store-Wide Metrics
* **Total Returns:** Count of return requests filed with `created_at` within the active time window $[T_0, T_1]$.
* **Suspicious Returns:** Count of returns evaluated with `overall_risk_score >= 30` (Medium or High risk tier).
* **Suspicious Percentage:**
  $$\text{Suspicious Rate} = \left(\frac{\text{Suspicious Returns}}{\text{Total Returns}}\right) \times 100$$
  *(Guarded: Returns $0.0\%$ if Total Returns $= 0$)*.
* **High-Risk Returns:** Count of returns evaluated with `overall_risk_score >= 60` (High risk tier).
* **High-Risk Percentage:**
  $$\text{High-Risk Rate} = \left(\frac{\text{High-Risk Returns}}{\text{Total Returns}}\right) \times 100$$
* **Delivered Orders:** Count of orders in the database with status `DELIVERED` or `COMPLETED`.
* **Store Return Rate:**
  $$\text{Store Return Rate} = \left(\frac{\text{Total Returns}}{\text{Delivered Orders}}\right) \times 100$$
  *(Returns $0.0\%$ if Delivered Orders $= 0$)*.
* **Pending Decisions:** Count of active returns currently awaiting merchant review (`PENDING`, `UNDER_REVIEW`, `EVIDENCE_REQUESTED`).
* **Suspicious Refund Exposure:** Total refund currency (₹) of pending returns classified as Medium or High risk.

### Period-over-Period Comparison ($\Delta$)
For each KPI, the system computes the exact prior baseline period $[T_0 - \Delta, T_0]$ where $\Delta = T_1 - T_0$.
$$\text{Percentage Change} = \begin{cases}
\left(\frac{\text{Current} - \text{Previous}}{\text{Previous}}\right) \times 100 & \text{if } \text{Previous} > 0 \\
\text{None} & \text{if } \text{Previous} = 0
\end{cases}$$

---

## 3. Time Dimension & Filtering Architecture
The service parses flexible date criteria via `parse_date_bounds`:
* `7d`: Relative past 7 days ($T - 7\text{d}$ to $T$).
* `30d`: Relative past 30 days ($T - 30\text{d}$ to $T$, default).
* `90d`: Relative past 90 days ($T - 90\text{d}$ to $T$).
* `year` / `ytd`: Calendar year-to-date (Jan 1 of current year to present).
* `all`: Unbounded historical data.
* Custom bounds: `start_date` and `end_date` in ISO-8601 format (`YYYY-MM-DD`).

All database queries filter on `ReturnRequest.created_at`.

---

## 4. Daily Trends & Time-Series Analytics
Endpoint: `GET /api/v1/analytics/returns-trend`
Provides daily aggregation points:
* `date`: `YYYY-MM-DD`
* `total_returns`: Total claims submitted on date.
* `suspicious_returns`: Claims scoring $\ge 30$ on date.
* `high_risk_returns`: Claims scoring $\ge 60$ on date.
* `total_refund_amount`: Sum of requested refunds on date.

Visualized in the Merchant Portal via custom SVG bar chart with color overlays separating legitimate from suspicious claims.

---

## 5. Risk Distribution Analysis
Endpoint: `GET /api/v1/analytics/risk-distribution`
* **Low Risk ($0 \le \text{Score} < 30$):** Count, percentage share.
* **Medium Risk ($30 \le \text{Score} < 60$):** Count, percentage share.
* **High Risk ($60 \le \text{Score} \le 100$):** Count, percentage share.
* **Average Risk Score:** Mean `overall_risk_score` across all analyzed claims.

---

## 6. Return Reasons Breakdown
Endpoint: `GET /api/v1/analytics/return-reasons`
Analyzes customer return claims by stated reason (e.g. `DEFECTIVE`, `DAMAGED_IN_TRANSIT`, `WRONG_ITEM`, `NOT_AS_DESCRIBED`):
* Claim count and share of total returns.
* **Suspicious Concentration %:** Proportion of claims for this reason evaluated as Medium/High risk.
* Aggregate refund exposure per reason.

---

## 7. Product Vulnerability & Catalog Risk
Endpoint: `GET /api/v1/analytics/products`
Surfaces catalog-level return patterns to identify defective batches or high-theft items:
* Product title and SKU.
* Delivered order volume vs return count.
* **Return Rate %:** Highlights items exceeding normal return rates ($>15\%$).
* High-risk claim count and suspicious return percentage.
* Total refund amount issued/requested.
* Automated operational flags:
  * `⚠️ High Return Rate`: Return rate $\ge 15\%$.
  * `🚨 Suspicious Concentration`: Suspicious return rate $\ge 35\%$.
  * `🔥 High Value Loss`: Total refund value $\ge \text{₹}50,000$.

---

## 8. Customer Return Pattern Intelligence
Endpoint: `GET /api/v1/analytics/customers`
* **Merchant-Only Confidential Data:** Customer return velocity, high-risk frequency, and AI trust scores.
* Metrics:
  * Delivered orders and return count.
  * Return ratio % (returns / orders).
  * Recent returns in trailing 30 days.
  * Count of High-Risk claims.
  * Total refunded value.
  * **AI Trust Score ($0 - 100$):** Inverse penalty metric derived from customer risk history.
* Sortable by: `returns`, `return_ratio`, `high_risk`, `refund_value`.

---

## 9. Evidence & Image Intelligence Metrics
Endpoint: `GET /api/v1/analytics/evidence`
Aggregates OpenCV heuristics across all customer-submitted proofs:
* Total evidence files processed.
* **Poor Quality / Blur Count:** Images failing Laplacian variance blur detection.
* **Duplicate Detection Count:** Images matching existing perceptual hashes (dHash/pHash) across previous claims.
* **Catalog Mismatches:** Images with low color/shape similarity against catalog assets.
* **Damage Detected Signals:** Edge/anomaly cues flagged by computer vision.
* **Mean Visual Consistency Score:** Global average evidence confidence.

---

## 10. Operational Decision Engine Analytics
Endpoint: `GET /api/v1/analytics/decisions`
Tracks merchant resolution efficiency and action breakdowns:
* `total_decisions`: Total resolved claims in the period.
* `approved_count` & `approval_rate_pct`
* `rejected_count` & `rejection_rate_pct`
* `escalated_count` & `escalation_rate_pct`
* `evidence_requested_count`

---

## 11. Risk Engine vs Human Merchant Decision Matrix
Endpoint: `GET /api/v1/analytics/risk-vs-decision`
A cross-tabulation comparing Return Shield AI risk tiers with final human decisions:

| Risk Tier | Total Claims | Merchant Approved | Merchant Rejected | Escalated | Evidence Requested |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **LOW** | $N_{\text{low}}$ | $A_{\text{low}}$ | $R_{\text{low}}$ | $E_{\text{low}}$ | $ER_{\text{low}}$ |
| **MEDIUM** | $N_{\text{med}}$ | $A_{\text{med}}$ | $R_{\text{med}}$ | $E_{\text{med}}$ | $ER_{\text{med}}$ |
| **HIGH** | $N_{\text{high}}$ | $A_{\text{high}}$ ⚠️ | $R_{\text{high}}$ | $E_{\text{high}}$ | $ER_{\text{high}}$ |

*Surfaces human-in-the-loop overrides, such as High-Risk claims approved due to VIP customer goodwill or low claim amounts.*

---

## 12. Financial Exposure & Protected Capital Metrics
Endpoint: `GET /api/v1/analytics/financial`
* **Requested Refund Amount:** Total value of returns filed.
* **Approved Refund Amount:** Capital paid out to customers.
* **Avoided Fraud Loss (Protected Capital):** Sum of refunds denied/rejected through merchant review.
* **Suspicious Refund Exposure:** Value of pending claims currently in Medium/High risk tiers.
* **Average Claim Amounts:** Overall and approved averages.

---

## 13. Operational Attention Alerts Architecture
Endpoint: `GET /api/v1/analytics/alerts`
Real-time, rule-driven notifications triggered by live database conditions:
* **🚨 CRITICAL:** Pending claims with `HIGH` risk level awaiting urgent review.
* **⚠️ WARNING:** Duplicate image reuse detected in active claims.
* **⚠️ WARNING:** Pending claims awaiting customer-uploaded evidence.
* **ℹ️ INFO:** Claims escalated to supervisor investigation.

Each alert includes direct deep-links to the return claim inspection screen.

---

## 14. Security, Isolation & Role-Based Access Control
* **Merchant Authorization Required:** All endpoints enforce `_require_merchant_role`.
* **Customer Isolation:** Requests with customer JWT tokens or unauthenticated sessions are strictly rejected with `HTTP 403 Forbidden` / `401 Unauthorized`.
* **No Sensitive Leaks:** Endpoints never expose hashed passwords, API tokens, internal notes, or raw PII to unauthorized contexts.
* **Confidentiality Notice:** Customer intelligence displays explicit confidentiality warnings in the merchant interface.

---

## 15. Mandatory Governance & Decision-Support Disclaimer

> [!IMPORTANT]
> **GOVERNANCE & ADVISORY DISCLAIMER:**
> Return Shield analytics, risk scores, and intelligence signals are strictly designed for **operational decision support**.
> 
> * Return Shield **NEVER** automatically blocks, cancels, or rejects customer return claims.
> * Final decision authority rests **100% with authorized merchant personnel**.
> * Risk ratings and fraud scores represent statistical probabilities, not legal determinations of fraud.
> * Analytics metrics are derived exclusively from actual database transactions; no mock or synthetic scores are presented.
