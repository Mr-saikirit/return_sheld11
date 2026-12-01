# ReturnShield Deployment Readiness Audit

Audit date: 2026-12-01

This is a read-only assessment of the repository before production-preparation
changes. The local `.env` file was not opened or copied. Findings below describe
the code and configuration that are present, not the broader capability list in
the supplied deployment brief.

## 1. Repository deployment architecture

- The backend is a synchronous SQLAlchemy/FastAPI application. Its import path
  from the repository root is `backend.app.main:app`.
- The customer and merchant interfaces are separate React 18/Vite 6 apps under
  `frontend/customer` and `frontend/merchant`. Each has its own `package.json`
  and build output directory (`dist`); there is no shared frontend workspace.
- The root Docker Compose file builds one API service from the repository root.
  The Dockerfile copies the entire build context and starts Uvicorn on fixed
  port 8000. There is no `.dockerignore`.
- The workspace does not contain Git repository metadata, hosting manifests,
  provider-specific deployment configuration, or an active database migration
  system. Git-based provider deployment cannot be connected from this checkout
  as it stands.

## 2. Backend deployment requirements

- `backend/requirements.txt` is the dependency manifest. The documented and
  verified local interpreter is Python 3.10.0; the existing Dockerfile uses
  Python 3.11 slim. The model metadata was produced with Python 3.10 and
  scikit-learn 1.7.2; the requirements pin scikit-learn to 1.7.2.
- Install from the repository root with `pip install -r backend/requirements.txt`.
  The correct ASGI import path is `backend.app.main:app`.
- The application creates the `uploads` directory relative to the process
  working directory, reads `.env` relative to that working directory, and
  creates database tables on startup. A cloud service must use the repository
  root as its working/root directory unless these paths are made independent
  of the current directory.
- The current `/health` and `/api/v1/health` handlers always return `ok`.
  Startup catches database initialization errors and continues; model loading
  can also fail without failing startup. There is no database/model readiness
  endpoint or production startup validation, so the existing health response
  does not establish that the service is ready.
- The Dockerfile hardcodes port 8000. A managed service start command must
  instead bind to its supplied `PORT` and must not enable reload.
- Logging is directed to stdout. The lifespan has no explicit engine disposal
  on shutdown.

## 3. Frontend deployment requirements

- Build each app from its own directory with `npm ci` and `npm run build`;
  Vite outputs to `dist`. The local runtime is Node 24.13.0/npm 11.7.0. The
  project does not declare a Node engine range.
- The merchant app reads `VITE_API_URL` but its fallback targets port 8000 on
  the current hostname. The main customer app hardcodes
  `http://localhost:8000/api/v1`; the customer API helper and customer
  dashboard also contain localhost defaults. A production build would
  therefore call a developer-local API unless all active call sites are
  corrected.
- Both apps use client-side routes. No production SPA rewrite configuration
  is present. The customer and merchant apps should be deployed as separate
  frontend projects, each with its own API base URL.
- Frontend tokens are stored in `localStorage`; no backend secrets should be
  exposed through Vite variables.

## 4. Database requirements

- SQLAlchemy is configured to use SQLite by default and supports PostgreSQL
  through the installed `psycopg2-binary` driver. The existing PostgreSQL
  engine enables `pool_pre_ping`, a pool size of 10, and 20 overflow
  connections; timeout/recycle/SSL policy is not explicitly configured.
- The application calls `Base.metadata.create_all()` during startup. The
  only schema adjustment is a SQLite-specific `PRAGMA table_info` check for
  risk columns. There are no Alembic files or usable PostgreSQL migrations.
  `create_all()` will not evolve existing tables to match changed models.
- An existing local SQLite database is present. It must not be copied to
  production or replaced without an explicit data-migration decision.
- Production must use a managed PostgreSQL URL and an explicit, reviewed
  schema-migration path. No production database has been provisioned or
  connection-tested.

## 5. Model and AI artifact requirements

- The API loads `models/return_fraud_model_v1_1_0.joblib` from a path derived
  from the source tree. The artifact is about 223 KB and its service validates
  feature names, feature count, and suspicious class before serving.
- `models/model_metadata.json` records Python 3.10, scikit-learn 1.7.2, and
  synthetic training data. Its reported perfect test metrics are not evidence
  of real-world fraud performance; model limitations explicitly note this.
- OpenCV-based evidence quality, perceptual hash, product-image comparison,
  and damage heuristics are implemented. The dependency list includes
  `opencv-python-headless`, NumPy (transitively), pandas, joblib, and
  scikit-learn.
- The repository does not contain an NLP explanation-analysis module, an LLM
  provider client/configuration, or a controlled generative investigation
  agent/tool workflow. Those capabilities in the supplied overview are not
  deployable from this codebase and must not be represented as verified.
- No model artifact download step is required by the active API model service.
  The artifact must be included in the backend deployment image.

## 6. Evidence and file storage requirements

- Development evidence remains in `uploads/`; production now requires private
  Supabase Storage. The public static mount has been removed. Evidence is returned
  only by an authenticated route after customer ownership or merchant-role
  authorization, and the analyzer reads bytes from the storage adapter.
- Uploads have a configured size limit and validate decoded JPEG/PNG content
  and matching extensions. Supabase S3 credentials, a private bucket, production
  connectivity, and migration of any existing local evidence are still
  required before live deployment.

## 7. Security and operational findings

- The configuration module has development JWT and API-key defaults, and
  `.env.example` contains demo secret values. Production configuration must
  replace these with generated values and reject development defaults.
- Public registration accepts `customer`, `merchant`, and `admin` roles. An
  unauthenticated caller can request the `admin` role; this must be closed
  before a public deployment.
- Merchant endpoints authorize by role, but the data model has no store or
  tenant ownership on products, orders, or returns. Merchant reads are
  effectively global. The current schema supports a single shared store, not
  cross-merchant isolation for a multi-tenant service.
- There is no rate limiting.
- The image matcher makes outbound HTTP(S) requests to catalog image URLs;
  enforce trusted/controlled reference URLs before allowing user-controlled
  values in a public deployment.
- `.gitignore` excludes `.env`, databases, uploads, virtual environments, and
  Node modules. The Docker build context does not honor `.gitignore` and can
  copy these files because `.dockerignore` is absent.
- No production CORS origins, database credentials, storage credentials, LLM
  credentials, or hosting-provider credentials were supplied in the
  repository audit. The local `.env` contents were intentionally not inspected.

## 8. Deployment blockers

**Must resolve before public production use**

1. Prevent self-service admin registration and validate production secrets.
2. Decide whether this deployment is intentionally single-store or requires
   tenant isolation. The existing data model cannot enforce merchant isolation.
3. Use managed PostgreSQL and introduce a reviewed migration baseline before
   relying on schema changes in production.
4. Provision and verify the configured private Supabase Storage bucket and migrate any
   existing local evidence before using a populated production database.
5. Configure truthful readiness checks and fail startup on required
   dependency/model failures.
6. Make the active customer and merchant frontend API URLs environment-driven;
   add SPA route rewrites for the selected static host.
7. Exclude secrets, local databases, uploads, virtual environments, and
   `node_modules` from Docker build context.
8. Supply a Git remote/repository and hosting-provider access. This checkout
   has no Git metadata, so automated Git-provider deployment and branch/status
   checks are unavailable.

**Capability mismatch**

- NLP analysis, a generative AI assistant, and an autonomous/controlled
  investigation agent are not present in the implementation or backend
  dependencies. No deployment configuration can enable those features
  without adding functionality, which is outside deployment-only preparation.
- The bundled fraud model uses synthetic training data; it can be deployed as
  the existing model, but its displayed offline metrics must not be treated as
  production validation.

## 9. Recommended deployment configuration

- **API:** Render web service, rooted at the repository root so
  `backend.app.main` and the model path resolve. Install with
  `pip install -r backend/requirements.txt`; run
  `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` without reload;
  configure `/health` only after it becomes a truthful readiness check.
- **Database:** Neon PostgreSQL using `DATABASE_URL` with the supported
  `postgresql+psycopg2` driver, after a non-destructive migration strategy is
  added and tested.
- **Frontends:** Two independent Vercel projects rooted at
  `frontend/customer` and `frontend/merchant`, using `npm ci`, `npm run build`,
  output `dist`, a `VITE_API_URL` for each, and SPA rewrites.
- **Evidence:** Private Supabase Storage and authenticated retrieval are implemented.
  The bucket and credentials remain unconfigured and must be provisioned and
  verified before production uploads.
- **Runtime:** Python 3.11 is consistent with the existing Docker image and
  the active model's pinned scikit-learn dependency; verify inference in that
  runtime. Use a currently supported Node LTS release for Vercel builds.

This configuration is a recommendation, not a deployment claim. No hosting
resource, production database, or public URL has been created or verified.
