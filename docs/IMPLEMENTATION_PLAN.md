# ReturnShield Implementation Plan

**Status:** Phase 0 audit and Phase 1 ML pipeline standardization complete; Phases 2–11 not started.  
**Approval gate:** Approved before Phase 1. Existing behavior and API contracts remain the compatibility baseline.

## Principles

- Extend the active FastAPI, SQLAlchemy, fraud, evidence, decision, and React modules; do not rebuild the application.
- Correct the verified authorization/data-isolation blockers before introducing AI context construction or agent tools.
- Keep numerical risk scores deterministic and separate from NLP confidence and LLM narrative.
- Use explicit database migrations for all schema changes.
- Keep merchant decisions, refunds, and customer-facing evidence requests behind existing authorized merchant workflows.
- No fabricated provider output or unsupported model-performance claims. External LLM use remains disabled until configured with a backend-only secret.
- Preserve existing routes and payloads where possible; use adapters and tests for essential behavior changes.
- Keep legacy/demo files until reference analysis and regression tests demonstrate safe consolidation.

## Phase-by-phase work

| Phase | Existing files/modules and action | Expected outcome | Required validation / dependency |
|---|---|---|---|
| 0 — Audit (complete) | Added `docs/REPOSITORY_AUDIT.md`, `docs/IMPLEMENTATION_PLAN.md`, and `docs/API_COMPATIBILITY.md`. No runtime files removed. | Source-backed inventory, actual route contract, risks, baseline, and roadmap. | Findings and plan reviewed/approved before Phase 1. Baseline failures are documented. |
| 1 — ML pipeline (complete) | Added strict dataset validation and a shared versioned training/evaluation pipeline. `scripts/train_model.py` is canonical; `scripts/retrain_model.py`, `ml/training/*`, and `ml/inference.py` are compatibility wrappers. The deterministic generator now enforces feature relationships. Generated the v1.1.0 artifact and provenance/evaluation metadata; pinned scikit-learn to the runtime version. | One authoritative validated training/inference pipeline; reproducible evaluation and compatible artifact without changing the existing risk formula. | 7 dataset tests, 10 ML regression tests, and 73 backend tests passed (excluding the Pillow-dependent evidence suite); artifact checksum and wrapper evaluation verified. Metrics are explicitly labeled synthetic-only. |
| 2 — NLP | Add `backend/app/nlp_engine/` and validated schemas/services; connect to existing `ReturnRequest.reason` and `reason_details`. Persist versioned findings only if required by the approved workflow schema. | Explainable category, keyword/entity, mismatch, and missing-detail findings with explicit non-calibrated confidence/limitations when no labeled corpus exists. Similarity is an investigation-only signal. | Focused tests for empty/unclear/mismatched text, privacy, structured output, and no numerical-score mutation. No labeled dataset currently exists; evaluation claims must be limited accordingly. |
| 3 — Generative AI | Add `backend/app/ai_assistant/` provider interface and grounded context builder; extend settings using environment configuration only. Start with one configurable API provider and no-op/unavailable behavior unless credentials are configured. | Backend-only, validated assistant response grounded in authorized backend records; provider failure leaves rules/ML/NLP/CV unaffected. | Mocked deterministic tests for provider errors, timeout, malformed output, injection text, context scope, and sensitive-data minimization. A live provider test requires an explicit secret and user authorization; never read `.env` into logs. |
| 4 — Controlled agent | Add `backend/app/agents/` with a fixed, typed tool registry over existing services. Reuse `ReturnDecisionEvent`; add investigation activity/task persistence only if the workflow needs fields not represented by existing models. | Bounded retrieval/analysis/report/task sequence with least privilege; no approve/reject/refund or permission-changing tools. | Tests for merchant authorization/isolation, sequence, invalid tool input/output, failures, retries/idempotency, audit events, and prohibited financial actions. Depends on Phase 9 tenant and role controls. |
| 5 — Evidence hardening | Preserve `backend/app/evidence_analysis/` algorithms; harden `backend/app/services/return_service.py::attach_evidence`, evidence routes, and retrieval. Keep top-level `evidence_analysis/` stubs only until reference checks. Do not add a pretrained model absent suitable validation data. | Existing objective heuristics preserved, uploaded files content/size checked, protected storage/retrieval, explicit analysis failure status. | Existing image tests plus invalid signature, oversized file, corrupt image, unauthorized/cross-tenant evidence tests. Add `Pillow` to dependencies if still required by tests/implementation. |
| 6 — Investigation engine | Add `backend/app/investigation_engine/` to call existing rules, ML, NLP, evidence, and assistant services. Define a typed result that labels component status and limitations; keep numerical scores on the existing scoring path. | One partial-failure-aware investigation response; no duplicate risk aggregation and no LLM-derived score. | Tests for successful and partial component failures, backward-compatible risk score, duplicate findings, missing evidence, and response validation. Depends on Phases 1–5 and 9. |
| 7 — Workflow/database | Extend `backend/app/models/`, `backend/app/services/`, and active return routes only where missing investigation/task/activity state is proven. Add versioned migration tooling and migration(s). Preserve `MerchantDecision`, `ReturnDecisionEvent`, and `InternalNote`. | Separate investigation lifecycle from refund/return status; human-authorized task completion and customer-facing evidence requests; audit remains append-oriented. | Migration from an existing SQLite demo DB and configured PostgreSQL DB; existing decision workflow regression tests; explicit merchant approval and authorization tests. |
| 8 — Merchant UI | Extend active inline components in `frontend/merchant/src/App.jsx` and its API helper; do not create a second dashboard. Remove/consolidate placeholder page modules only after import/reference checks. Standardize API base handling in both active apps, including customer `App.jsx`. | Real API-backed NLP/investigation findings, timeline and assistant panel with loading/error/empty states, responsive presentation, fact/recommendation distinction. | Customer and merchant production builds; UI/API tests for loading, authorization, errors, empty results, refresh, and human decisions. No mock outputs. |
| 9 — Security | Fix registration role assignment in `backend/app/api/v1/endpoints/auth.py`; introduce tenant ownership/filtering in the active models/services/routes; harden default secrets in `backend/app/core/config.py` and `.env.example`; close public evidence access; add request/upload limits and remove sensitive error details. Preserve safe customer views. | Enforced role provisioning, merchant isolation, safe secrets, protected evidence, and explicit error behavior. | Cross-merchant/object access, customer-vs-merchant, registration escalation, evidence, and secret/config tests. A migration/backfill strategy for the single-store demo is required. |
| 10 — Regression | Preserve and repair `tests/`; add targeted unit/API/integration tests per implemented phase. Stabilize pytest, Pillow, and scikit-learn versions/artifact. | Reproducible backend tests, both frontend builds, startup/API checks, migrations, and accurate `docs/TEST_REPORT.md`. | Full suite must collect and run; record exact passed/failed/skipped counts and external-provider tests as mocked vs live. |
| 11 — Documentation/demo | Update `README.md` and architecture/API/database/demo docs after behavior stabilizes. Replace unsupported claims in existing phase docs. | Setup, API, migrations, real capabilities, synthetic limitations, provider setup, and demo all match source. | Recheck every documented route and command; no planned feature described as complete. |

## Dependencies and order notes

- Phase 1 can proceed independently after approval, but ML artifact compatibility is a current regression and should be fixed before claiming a live model result.
- Phase 9 authorization and tenant ownership must be implemented before Phase 3 context construction or Phase 4 agent tools. The requested phase ordering is retained, but those features must remain disabled until these prerequisites pass.
- Phase 5 evidence hardening should precede production use of any evidence URLs or CV context.
- Phases 2–8 depend on approved scope, tested integration contracts, and the previous applicable phase exit criteria.
- There is no configured/validated real-world NLP corpus, computer-vision validation dataset, or verified external LLM credential in this audit. The `.env` file was not inspected. Real evaluation/live-provider claims are therefore unavailable until the relevant artifacts and configuration are explicitly supplied.

## Current blockers to resolve

1. Public user registration can select privileged roles.
2. Tenant isolation is absent.
3. Generic status patch bypasses state transition and audit logic.
4. Full test collection is blocked by missing `Pillow`; the root test environment also has a pytest internal startup error.

## Approval

Phase 1 is complete following approval. NLP, LLM, and agent integration remain gated on the Phase 9 authorization and tenant-isolation controls.
