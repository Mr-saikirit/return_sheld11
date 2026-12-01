# ReturnShield Repository Audit

**Audit date:** 2026-12-01  
**Scope:** Existing source, configuration, deployment files, documentation, and baseline checks. This is a read-only implementation audit; no features were removed or replaced.

**Follow-up:** Phase 1 was completed after this snapshot; the model pipeline and artifact compatibility findings below were resolved. See [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) and [ml_model.md](./ml_model.md) for the current state. Other findings remain as recorded at audit time.

## Executive summary

ReturnShield already has a substantial FastAPI/SQLAlchemy backend, customer and merchant React applications, rule-based and Random Forest risk scoring, image evidence analysis, decision operations, analytics, and backend tests. The main work is integration and hardening, not a clean rewrite.

The largest verified blockers are:

1. Public registration accepts `customer`, `merchant`, and `admin` roles from the request body.
2. Merchant routes expose global records; the data model has no merchant ownership/tenant key.
3. `PATCH /api/v1/returns/{id}/status` directly changes status/refund status without the formal transition rules or audit event.
4. The checked-in Random Forest artifact was serialized with scikit-learn 1.3.2 and fails prediction in the installed 1.7.2 environment.
5. Evidence uploads are served from a public static `/uploads` mount and are not size-limited or validated by file signature.
6. Risk/evidence exceptions are swallowed in return submission and upload flows, so a response can look successful while analysis is incomplete.

## Architecture found in source

- **API/runtime:** `backend/app/main.py` creates the FastAPI app, mounts `/health` and the `/api/v1` router, configures CORS, creates SQLAlchemy tables at startup, and mounts `uploads` as static files.
- **Active API:** `backend/app/api/v1/api.py` mounts auth, products, orders, returns, evidence, analytics, and health endpoints.
- **Persistence:** SQLAlchemy models in `backend/app/models/` are the runtime data model. SQLite is the local default; non-SQLite URLs use PostgreSQL-style engine settings.
- **Risk analysis:** `backend/app/fraud_engine/` extracts signals, runs deterministic rules, blends rule score and Random Forest probability at 70/30, and saves `RiskAssessment`.
- **ML inference:** `backend/app/ml/` holds the active feature schema and cached model service. The model artifact is `models/return_fraud_model.joblib`.
- **Evidence:** `backend/app/evidence_analysis/` implements image quality, dHash duplicate checks, catalog image comparison, damage heuristics, and persistence/aggregation.
- **Merchant workflow:** `backend/app/decision_engine/`, return endpoints, and `MerchantDecision`, `ReturnDecisionEvent`, and `InternalNote` models implement formal decisions and audit records.
- **Frontends:** The main screens and routes are implemented inline in `frontend/customer/src/App.jsx` and `frontend/merchant/src/App.jsx`. Both use Vite; their package scripts expose `dev`, `build`, and `preview`.

## Functionality to preserve

- Customer registration/login, product catalog, order placement/listing, return submission, status display, and evidence upload.
- Merchant login, analytics, returns queue/details, evidence review, risk analysis, approve/reject/request-evidence/escalate actions, internal notes, and audit history.
- Existing return-eligibility rules, deterministic fraud rules, Random Forest scoring, risk explanations, and existing image-analysis algorithms.
- Existing SQLAlchemy entities and request/response contracts unless a migration or compatibility adapter is necessary.
- Existing tests and both frontends; do not replace them with a new template.

## Incomplete or absent capabilities

- No NLP module, LLM provider, controlled AI-agent tools, unified investigation engine, investigation task lifecycle, or AI assistant endpoint exists in the source tree.
- Current evidence findings are heuristic image-processing outputs, not a validated pretrained damage-classification model.
- The merchant UI already has real risk/evidence details and an audit timeline, but no grounded LLM assistant or NLP analysis display. Separate files under `frontend/merchant/src/pages/` are simple placeholders and are not imported by the active `App.jsx`.
- No investigation-specific persistence schema or database migration framework is present. `database/migrations/` contains only `.gitkeep`.
- There are no frontend test scripts in the customer or merchant package manifests.

## Duplicate, legacy, and unreferenced code

- `backend/app/api/{auth,customers,merchant,orders,products,returns,risk}.py` and `backend/app/database/{connection,crud}.py` form a legacy SQLite API path; the active v1 router does not mount these routers.
- `backend/app/schemas/{return_schema,risk_schema}.py`, `backend/app/models/risk_result.py`, and `backend/app/services/{auth_service,risk_service}.py` include older/demo implementations alongside the active v1 schemas and services. For example, the legacy auth service returns a fixed demo token.
- `ml/inference.py`, `ml/training/*`, and `scripts/retrain_model.py` duplicate or diverge from the active `backend/app/ml/` and `scripts/train_model.py` pipeline. The legacy inference uses a different seven-feature schema and returns `0` when its artifact is missing.
- Top-level `evidence_analysis/*.py` modules are `analyze()` demo stubs; the operational image-analysis implementation is under `backend/app/evidence_analysis/`.
- The React `src/pages/` files in both apps contain placeholder components and are not imported by the active inline route implementations. Confirm references again before consolidating or deleting anything.
- `database/schema.sql` and `database/seed_data.sql` describe a different, legacy SQLite schema from the active SQLAlchemy models. `scripts/setup.py` uses that schema; the API instead calls `Base.metadata.create_all`.

These are consolidation candidates, not safe-to-delete files until reference checks and regression tests pass.

## Security and reliability findings

| Severity | Finding and evidence | Required treatment |
|---|---|---|
| Critical | `backend/app/api/v1/endpoints/auth.py::register_user` trusts `UserCreate.role`; `backend/app/schemas/auth.py::UserCreate` allows a caller-supplied role including `admin`. Registration is public. | Make public registration customer-only; use a separately authorized merchant provisioning path. Add privilege-escalation regression tests. |
| High | No merchant/store foreign key exists on products, orders, returns, evidence, or analytics ownership. Merchant routes treat merchant/admin as global and return all claims/customers. | Design tenant ownership and query scoping before adding AI context or agent tools; migrate existing demo records safely. |
| High | `PATCH /api/v1/returns/{return_id}/status` calls `update_return_status` directly. `ReturnStatusUpdate` accepts arbitrary strings, and this path does not validate `ALLOWED_TRANSITIONS`, create a `MerchantDecision`, or add a `ReturnDecisionEvent`. | Preserve the route only as a compatibility adapter, enforce the state machine, and record audited transitions; keep approve/reject/refund actions merchant-controlled. |
| High | `backend/app/main.py` mounts `uploads/` using `StaticFiles`, so evidence file paths are public URLs. `attach_evidence` checks extension and non-empty content, but not size, detected MIME/signature, or image decode before storing. | Add upload limits and content validation; replace public access with authenticated, ownership-scoped evidence retrieval. |
| High | `JWT_SECRET` and `API_KEY` have development defaults in `backend/app/core/config.py`; `.env.example` repeats fixed values. | Require strong secrets outside development and provide safe placeholders. `.env` is ignored by `.gitignore`; its contents were not inspected. Secret history/rotation cannot be established because this workspace is not a Git repository. |
| High | The public `/auth/register` endpoint also creates merchant profiles from the submitted role. A signed JWT carries the role supplied by the stored account. | Covered by the role-provisioning fix above; test `admin` and `merchant` registration attempts. |
| High | Active merchants can access returns, orders, evidence analyses, customer history, and analytics across all stores because the models and query filters are not tenant-scoped. | Resolve before production or external LLM/agent context access. |
| Medium | `submit_return_request` catches every risk-engine exception and silently passes. Evidence upload similarly suppresses analysis/risk exceptions; `aggregate_return_evidence` also logs and skips failed image analysis. | Return/retain the valid workflow result but expose an explicit partial-analysis status and diagnostic event/log; do not represent failed analysis as a clean negative finding. |
| Medium | `scripts/seed_database.py` calls `Base.metadata.drop_all()` before seeding. | Make destructive reset explicit and guard it against production configuration. Do not run as part of ordinary setup. |
| Medium | Startup schema migration uses SQLite `PRAGMA` and catches failures; `Base.metadata.create_all()` does not migrate existing PostgreSQL schemas. | Introduce explicit versioned migrations before schema changes. |
| Medium | `verify_password` truncates passwords to bcrypt's 72-byte limit, while request schemas do not reject longer values. | Define and test an explicit maximum or use a compatible pre-hash strategy; avoid silent password equivalence. |
| Medium | Evidence-analysis endpoint returns `str(exc)` in a 500 response. | Keep detailed error context in protected logs and return a generic client error identifier. |
| Medium | Customer/merchant UI API URLs are inconsistent for LAN use: the merchant main app now derives host from `window.location.hostname`, but the customer app still targets `localhost`. | Standardize a configurable API base across active UI code and preserve localhost defaults for development. |

## ML and evidence audit

- The active inference schema in `backend/app/ml/feature_engineering.py` defines 14 numeric features and a canonical order. The active `scripts/train_model.py` imports that schema.
- `scripts/retrain_model.py` hardcodes a second feature list and generates a separate 1,200-row synthetic dataset. `ml/training/train.py` trains a third model against `ml/data/sample_data.csv`; `ml/inference.py` expects seven different fields. These pipelines are not interchangeable.
- `data/return_history.csv` and model metadata identify a synthetic dataset. Stored metadata reports 1,000 records and metrics (accuracy 0.99, precision 1.0, recall 0.9714, F1 0.9855, ROC-AUC 1.0). These are recorded synthetic-data metrics, not independently reproduced during this audit and not real-world performance evidence.
- The artifact emits scikit-learn `InconsistentVersionWarning` (serialized with 1.3.2, loaded with 1.7.2). The prediction test fails with `DecisionTreeClassifier` missing `monotonic_cst`.
- The active computer-vision pipeline uses OpenCV/NumPy for quality, hashing, histogram similarity, and edge/contour heuristics; no pretrained CV model was found in the inspected implementation. `Pillow` is imported by `tests/test_evidence_analysis.py` but is not in `backend/requirements.txt`.
- `backend/requirements.txt` now includes `opencv-python-headless` (added in the preceding dependency fix); `Pillow` and a pinned/validated scikit-learn artifact version remain missing.

## Database and API compatibility observations

- Runtime relations connect `User` to customer/merchant profiles, orders, returns, and decisions; orders contain items, returns link order/user/product and have one risk assessment plus evidence, decisions, notes, and audit events.
- There is no investigation, agent-activity, task, or NLP persistence model. No migration tool/configuration was found.
- `api/openapi.yaml` documents only a legacy `/api/v1/risk/return-risk` API-key route. The active v1 router does not mount that route. See [API_COMPATIBILITY.md](./API_COMPATIBILITY.md) for the routes actually mounted.
- Several root documents are stale or placeholders. `docs/api_documentation.md`, `docs/database_design.md`, `docs/requirements.md`, `docs/evidence_analysis.md`, and the API README contain little beyond a title/summary; other phase documents make stronger claims than the current source confirms.
- `.gitignore` excludes `.env`, virtual environments, databases, uploads, node modules, caches, and `dist/`. The directory contains `.env`, but its values were deliberately not read.

## Baseline verification

| Check | Result |
|---|---|
| `GET http://127.0.0.1:8000/health` | HTTP 200; `{"status":"ok","service":"Return Shield API"}` in the current environment. Listener inspection showed `127.0.0.1:8000`, not a LAN interface. |
| `.\.venv\Scripts\python.exe -m pytest -q` | Pytest terminated during startup with an internal `NodeId` `_str_cache` error; no tests ran. |
| `.\backend\venv\Scripts\python.exe -m pytest -q` | Collection stopped because `PIL` is unavailable for `tests/test_evidence_analysis.py`. |
| `.\backend\venv\Scripts\python.exe -m pytest -q --ignore=tests/test_evidence_analysis.py` | 65 passed, 1 failed. Failure: `tests/test_ml_model.py::test_2_model_returns_probability_between_0_and_1`; model artifact/runtime scikit-learn incompatibility above. |
| `npm run build` in `frontend/customer` | Passed with Vite 6.4.3. |
| `npm run build` in `frontend/merchant` | Passed with Vite 6.4.3. |

No source files were removed or consolidated during this audit. No `.env` values were read. Feature implementation is pending approval of [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md).
