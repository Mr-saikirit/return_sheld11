# Return Shield — Merchant Decision Engine & Return Operations Guide (Phase 6)

## 1. Executive Summary & Core Governance Philosophy

The **Return Shield Merchant Decision Engine** operationalizes fraud risk predictions, deterministic rule evaluations, and computer vision evidence signals into structured workflows for merchants.

### Core Governance Principles:
1. **Merchant Retains Final Decision Authority:** The platform provides advisory intelligence and recommended operational actions. The system **never automatically approves, rejects, suspends, or blocks** customers without human merchant confirmation.
2. **Strict Customer Confidentiality & Data Isolation:** Customers are never exposed to internal fraud risk scores, rule scores, ML probabilities, or confidential internal notes. Rejections are always communicated via customer-safe, policy-compliant explanations.
3. **Immutable Audit Logging:** Every status change, merchant decision, evidence request, and staff note is immutably recorded in an audit trail with actor details, timestamps, and previous/new status values.
4. **State Machine Integrity:** All return transitions are strictly validated by a deterministic state machine to prevent corrupting transitions (e.g. attempting to approve an already rejected claim).

---

## 2. Risk Score to Operational Recommendation Mapping

Return Shield translates multi-layer risk intelligence (70% Deterministic Rules + 30% Random Forest ML + Computer Vision Evidence Heuristics) into four operational recommendations:

| Composite Risk Score | Risk Level | Recommended Action | Operational Rationale & Guidance |
| :--- | :--- | :--- | :--- |
| **0 – 15** | `LOW` | `AUTO_APPROVE_RECOMMENDED` | Minimal risk profile with clean customer order history. Meets standard return eligibility. Suggested for accelerated or standard merchant approval. |
| **16 – 29** | `LOW` | `STANDARD_REVIEW` | Low-to-moderate variance. Standard merchant inspection recommended prior to refund issuance. |
| **30 – 69** | `MEDIUM` | `ADDITIONAL_REVIEW` | Moderate risk score or adverse evidence consistency signal (e.g. poor image quality or duplicate image reuse). Requesting additional photographic evidence or defect documentation is recommended. |
| **70 – 100** | `HIGH` | `MANUAL_REVIEW` | Elevated risk driven by compounding behavioral patterns or high fraud indicators. Manual investigation, cross-checking order history, or escalation to senior staff is recommended. |

> [!IMPORTANT]
> **Adverse Signal Elevation:** If any high-severity adverse signal is triggered (e.g. perceptual hash image reuse across accounts), the decision engine automatically elevates the recommendation to at least `ADDITIONAL_REVIEW`, even if the numerical composite score falls in the lower tiers.

---

## 3. Return Lifecycle State Machine

Return Shield governs all return claims through a formal lifecycle state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Customer Submits Claim
    REQUESTED --> UNDER_REVIEW: Initial Risk Evaluated
    PENDING --> UNDER_REVIEW: Assigned for Inspection
    UNDER_REVIEW --> APPROVED: Merchant Confirms Approval
    UNDER_REVIEW --> REJECTED: Merchant Rejects Claim
    UNDER_REVIEW --> ADDITIONAL_EVIDENCE_REQUIRED: Merchant Requests Photos
    UNDER_REVIEW --> ESCALATED: Merchant Escalates
    ADDITIONAL_EVIDENCE_REQUIRED --> UNDER_REVIEW: Customer Uploads New Evidence
    ADDITIONAL_EVIDENCE_REQUIRED --> REJECTED: Evidence Timeout / Unmet
    ESCALATED --> UNDER_REVIEW: Specialist Completes Review
    ESCALATED --> APPROVED: Senior Staff Approves
    ESCALATED --> REJECTED: Senior Staff Rejects
    APPROVED --> COMPLETED: Refund Dispatched
    REJECTED --> [*]: Terminal State
    COMPLETED --> [*]: Terminal State
```

### Transition Matrix (`ALLOWED_TRANSITIONS`):
- `REQUESTED` / `PENDING`: Can transition to `UNDER_REVIEW`, `APPROVED`, `REJECTED`, `ADDITIONAL_EVIDENCE_REQUIRED`, `ESCALATED`.
- `UNDER_REVIEW`: Can transition to `APPROVED`, `REJECTED`, `ADDITIONAL_EVIDENCE_REQUIRED`, `ESCALATED`.
- `ADDITIONAL_EVIDENCE_REQUIRED`: Can transition to `UNDER_REVIEW` (automatically triggered upon uploading new evidence), `REJECTED`, or `ESCALATED`.
- `ESCALATED`: Can transition to `UNDER_REVIEW`, `APPROVED`, `REJECTED`, or `ADDITIONAL_EVIDENCE_REQUIRED`.
- `APPROVED`: Can only transition to `COMPLETED`.
- `REJECTED`: Terminal state. No further transitions permitted.
- `COMPLETED`: Terminal state. No further transitions permitted.

---

## 4. Merchant Decision Actions

Merchants execute decisions through role-protected endpoints that enforce audit logging:

1. **Approve Return (`POST /api/v1/returns/{id}/approve`):**
   - Updates status to `APPROVED` and `refund_status` to `APPROVED`.
   - Records a `MerchantDecision` row with `decision="APPROVED"`.
   - Emits a `RETURN_APPROVED` audit event.
   - Allows an optional custom refund amount and an internal approval justification note.

2. **Reject Return (`POST /api/v1/returns/{id}/reject`):**
   - Updates status to `REJECTED` and `refund_status` to `REJECTED`.
   - Records structured rejection reason, customer-facing safe message, and optional internal staff note.
   - Emits a `RETURN_REJECTED` audit event.

3. **Request Additional Evidence (`POST /api/v1/returns/{id}/request-evidence`):**
   - Updates status to `ADDITIONAL_EVIDENCE_REQUIRED`.
   - Sets `customer_message` to clear merchant instructions (e.g. "Please upload photo of serial barcode").
   - Emits an `EVIDENCE_REQUESTED` audit event.

4. **Escalate Return (`POST /api/v1/returns/{id}/escalate`):**
   - Updates status to `ESCALATED`.
   - Records structured escalation reason and investigator notes.
   - Emits a `RETURN_ESCALATED` audit event.

5. **Record Internal Staff Note (`POST /api/v1/returns/{id}/notes`):**
   - Creates a confidential `InternalNote` associated with the return and merchant actor.
   - Emits a `NOTE_ADDED` audit event.

---

## 5. Structured Rejection Reasons & Customer-Safe Messaging

To protect business intelligence and prevent adversarial probing, raw fraud scores or model probabilities are **never** shared with customers.

| Structured Reason Code | Default Customer-Safe Explanation | Merchant Internal Use Case |
| :--- | :--- | :--- |
| `RETURN_WINDOW_EXPIRED` | *"Your return request was submitted outside of the allowed store return policy window."* | Claim submitted past product window (e.g. >15 days). |
| `PRODUCT_NON_RETURNABLE` | *"This product is designated as non-returnable under our standard store policy."* | Product is custom/engraved, consumable, or hygiene-sealed. |
| `INSUFFICIENT_EVIDENCE` | *"The submitted photo evidence was insufficient to verify the reported condition."* | Blurry photos, missing serial number, or lack of defect photo. |
| `POLICY_VIOLATION` | *"The return claim does not meet our store return guidelines and terms of service."* | Terms of service breach or unauthorized claim submission. |
| `DUPLICATE_RETURN_PATTERN` | *"The claim could not be processed in accordance with our return verification policy."* | Duplicate photo reuse detected across accounts. |
| `EVIDENCE_INCONSISTENCY` | *"The submitted visual documentation did not meet product verification criteria."* | Photo does not match catalog item or serial number mismatch. |
| `MANUAL_REVIEW_DECISION` | *"After manual review by our returns team, this return claim could not be accepted."* | Specialist determination following detailed inspection. |
| `OTHER` | *"Your return request did not meet our verification criteria under store return policy."* | Custom merchant reason. |

---

## 6. Structured Escalation Reasons

When a return cannot be decided immediately by frontline agents, it can be escalated with structured reason codes:
- `HIGH_RISK_PATTERN`: Composite risk score >= 70 with compounding behavioral signals.
- `MULTIPLE_SIGNAL_CONFLICT`: High rule score but low ML probability, or contradictory customer claims.
- `EVIDENCE_CONFLICT`: Computer vision perceptual hash matched another claim in the database.
- `HIGH_VALUE_RETURN`: Merchandise claim value exceeds standard frontline authorization threshold.
- `MANUAL_INVESTIGATION_REQUIRED`: Suspected serial swap, empty box claim, or courier inquiry required.
- `OTHER`: Discretionary merchant escalation.

---

## 7. Evidence Re-Upload & Review Advancement Workflow

When a return is in `ADDITIONAL_EVIDENCE_REQUIRED`:
1. The customer portal displays a high-visibility amber prompt with the merchant's exact instructions and an inline file picker.
2. When the customer uploads a new photo via `POST /api/v1/returns/{id}/evidence`:
   - Return Shield securely stores the file in `uploads/evidence/`.
   - Phase 5 Computer Vision pipeline immediately processes blur variance, brightness/contrast, dHash, and catalog similarity.
   - The Return Service automatically advances status to `UNDER_REVIEW`.
   - The audit log records an `EVIDENCE_UPLOADED` event.
   - The merchant dashboard displays the new photos and updated CV metrics ready for review.

---

## 8. Confidential Internal Notes System

- Internal notes are stored in the `internal_notes` table with `return_request_id`, `merchant_id`, `note`, and `created_at`.
- When a customer calls `GET /api/v1/returns/{id}` or `GET /api/v1/returns`, the serializer explicitly sets `internal_notes = None`, `merchant_decision = None`, and `audit_trail = None`.
- Only authenticated users with `role="merchant"` or `role="admin"` can view or post internal notes.

---

## 9. Immutable Audit Trail & Decision Logging

All return operations produce immutable records in the `return_decision_events` table:

```json
{
  "id": 104,
  "return_request_id": 17,
  "actor_id": 2,
  "actor_role": "merchant",
  "actor_name": "Electronics Hub Operations",
  "action": "RETURN_APPROVED",
  "previous_status": "UNDER_REVIEW",
  "new_status": "APPROVED",
  "reason": null,
  "note": "Customer claim verified by merchant.",
  "created_at": "2026-09-14T19:07:57.548000"
}
```

Logged actions include:
- `RETURN_CREATED`
- `RISK_ANALYZED`
- `EVIDENCE_UPLOADED`
- `EVIDENCE_ANALYZED`
- `EVIDENCE_REQUESTED`
- `RETURN_APPROVED`
- `RETURN_REJECTED`
- `RETURN_ESCALATED`
- `NOTE_ADDED`

---

## 10. API Specification Reference

| Endpoint | Method | Role Required | Request Body | Description |
| :--- | :--- | :--- | :--- | :--- |
| `/api/v1/returns/{id}/approve` | `POST` | Merchant | `{ merchant_note?, refund_amount? }` | Approves claim and authorizes refund |
| `/api/v1/returns/{id}/reject` | `POST` | Merchant | `{ reason, customer_message?, internal_note? }` | Rejects claim with safe customer explanation |
| `/api/v1/returns/{id}/request-evidence` | `POST` | Merchant | `{ instructions, internal_note? }` | Sets state to `ADDITIONAL_EVIDENCE_REQUIRED` |
| `/api/v1/returns/{id}/escalate` | `POST` | Merchant | `{ reason, internal_note? }` | Escalates claim to `ESCALATED` status |
| `/api/v1/returns/{id}/notes` | `POST` | Merchant | `{ note }` | Creates confidential internal note |
| `/api/v1/returns/{id}/decision-history` | `GET` | Merchant | None | Retrieves chronological audit trail events |

---

## 11. UI/UX Implementation Details

- **Merchant Portal (`http://localhost:5174`):**
  - **Advisory Recommendation Banner:** Prominently highlights the calculated action (`AUTO_APPROVE_RECOMMENDED`, `STANDARD_REVIEW`, `ADDITIONAL_REVIEW`, `MANUAL_REVIEW`) with clear disclaimer that the merchant retains final decision authority.
  - **Decision Modals:** Tailored confirmation dialogs for Approval, Rejection (with structured reason dropdown and safe text preview), Evidence Request (instruction editor), and Escalation.
  - **Internal Notes Thread:** Confidential threaded view with quick-add note composer.
  - **Audit Timeline:** Chronological timeline showing status transitions, actors, and events.
- **Customer Storefront (`http://localhost:5173`):**
  - High-contrast action banner when in `ADDITIONAL_EVIDENCE_REQUIRED` with inline evidence photo uploader.
  - Polite, non-accusatory status messages for Approved, Rejected, and In-Review states.

---

## 12. Governance & Compliance Disclaimer

> [!CAUTION]
> **RETURN SHIELD GOVERNANCE NOTICE:**
> The Return Shield Fraud Engine, Machine Learning model, and Evidence Image Intelligence layer generate predictive risk scores, advisory indicators, and operational recommendations solely to assist authorized merchant personnel in evaluation. Return Shield does not execute automated rejections, account terminations, or blacklisting. The merchant retains 100% final decision authority regarding all return approvals, rejections, policy exceptions, and refund disbursements.
