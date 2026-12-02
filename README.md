# 🛡️ Return Shield

> **AI-Powered Return & Refund Fraud Prevention Engine for Modern E-Commerce**

---

## 1. What Return Shield Is

**Return Shield** is a dedicated fraud and risk assessment platform designed to safeguard e-commerce merchants against abusive, fraudulent, and non-compliant return/refund requests. 

Rather than serving solely as a standalone store, Return Shield is designed **API-first** as a modular risk evaluation service. It integrates seamlessly into e-commerce storefronts, order management systems, and merchant administrative workflows to evaluate return claims in real-time.

---

## 2. Problem Being Solved

Online retailers face massive financial losses and logistical overhead due to return and refund policy abuse, including:
* **Wardrobing & serial returns**: High-frequency ordering and returning of high-value goods.
* **Non-returnable item claims**: Attempts to return sealed or hygiene-critical goods (e.g., opened smartphones, unsealed cosmetics).
* **False damage claims & inconsistent evidence**: Fabricated defect allegations supported by recycled, low-resolution, or timestamp-inconsistent photos.
* **Binary risk decisions**: Traditional systems either naively accept every claim or indiscriminately reject customers based on a single metric, degrading customer trust.

Return Shield solves this by synthesizing multiple signals into an **explainable risk score (0–100)**, an actionable **risk tier (LOW / MEDIUM / HIGH)**, and concrete, auditable reasons for human-in-the-loop review.

```
Example Evaluation:
Risk Score: 91 / 100
Risk Level: HIGH
Reasons:
  • Product is non-returnable
  • Customer has unusually high return frequency (4 returns in 30 days)
  • Multiple previous refund claims without verified physical defects
  • Evidence metadata shows low resolution & timestamp inconsistency
Recommended Action: MANUAL_REVIEW
```

---

## 3. Core Architecture

Return Shield separates client storefront presentation from centralized risk orchestration:

```
[ Customer Storefront ] ──(Initiate Return)──> [ E-Commerce Platform ]
                                                      │
                                                      ▼
                                       [ Return Shield API (FastAPI) ]
                                                      │
                                      ┌───────────────┴───────────────┐
                                      ▼                               ▼
                           [ Policy & Rule Engine ]        [ Evidence Intelligence ]
                                      │                               │
                                      └───────────────┬───────────────┘
                                                      ▼
                                         [ Hybrid Risk Synthesizer ]
                                      (Score 0-100, Tier, Explanations)
                                                      │
                                      ┌───────────────┴───────────────┐
                                      ▼                               ▼
                          [ Customer Status Alert ]       [ Merchant Risk Portal ]
                          ("Under Review" / "Approved")   (Approve / Escalate / Reject)
```

### Future Mobile / Edge Intelligence Compatibility
The API and data models are architected to support future on-device edge verification:
```
iQOO / Android Device ➔ Camera ➔ On-device AI (ONNX) ➔ Evidence Features ➔ Return Shield API ➔ Fraud Engine ➔ Risk Score
```

---

## 4. Technology Stack

### Backend
* **Python 3.10+ / 3.14**
* **FastAPI**: High-performance asynchronous API framework with automatic OpenAPI documentation.
* **Uvicorn**: ASGI web server.
* **SQLAlchemy 2.0**: Object-relational mapping and database abstraction.
* **Pydantic V2 & Pydantic-Settings**: Type validation and environment management.
* **PyJWT & Passlib / Bcrypt**: JWT bearer authentication and secure password hashing.
* **PostgreSQL / SQLite**: PostgreSQL for production/staging with zero-friction SQLite fallback for local developer onboarding.

### Frontend
* **React 18 & Vite**: Ultra-fast build and developer server.
* **React Router DOM 6**: Single-page application routing.
* **Vanilla Modern CSS**: Curated tokens, responsive grids, dark/glassmorphic aesthetic without bulky CSS frameworks.

### Testing & Infrastructure
* **Pytest & HTTPX**: Automated API, auth, database, and health check testing.
* **Docker & Docker Compose**: Containerized multi-service deployment.

---

## 5. Folder Structure

```
ReturnShield/
├── .env.example              # Template for environment configuration
├── .gitignore                # Ignored directories and secret files
├── README.md                 # Master project documentation
├── backend/
│   ├── requirements.txt      # Backend Python dependencies
│   └── app/
│       ├── main.py           # FastAPI app instance, CORS, error handling, /health
│       ├── core/
│       │   ├── config.py     # Pydantic Settings and environment parsing
│       │   ├── logging.py    # Structured logging configuration
│       │   └── security.py   # JWT token utilities & API Key security
│       ├── database/
│       │   └── session.py    # SQLAlchemy engine, session generator (get_db)
│       ├── models/           # SQLAlchemy declarative models
│       │   ├── base.py       # Timestamp mixins
│       │   ├── user.py       # User, CustomerProfile, MerchantProfile
│       │   ├── product.py    # Catalog items & returnability flags
│       │   ├── order.py      # Orders & order items
│       │   ├── return_request.py # Return requests & refund states
│       │   ├── risk_assessment.py # Risk score, tier, explainability reasons
│       │   ├── evidence.py   # Photo evidence metadata
│       │   └── api_key.py    # Merchant API keys
│       ├── schemas/          # Pydantic data validation schemas
│       │   ├── auth.py       # Token, user registration, and login schemas
│       │   ├── health.py     # HealthResponse schema
│       │   └── risk.py       # RiskAssessmentResponse schema
│       ├── api/
│       │   └── v1/
│       │       ├── api.py    # Aggregated API v1 router
│       │       └── endpoints/
│       │           ├── health.py # /api/v1/health endpoint
│       │           └── auth.py   # /api/v1/auth/login, register, me
│       ├── services/         # Business logic layer (Phase 2)
│       └── fraud_engine/     # Rule-based & ML risk engine (Phase 2)
├── frontend/
│   ├── customer/             # Customer Storefront (Vite + React, port 5173)
│   │   ├── index.html
│   │   ├── package.json
│   │   ├── vite.config.js
│   │   └── src/
│   │       ├── App.jsx       # Customer routing & application shell
│   │       ├── index.css     # Modern responsive store theme
│   │       └── main.jsx      # React entrypoint
│   └── merchant/             # Merchant Risk Portal (Vite + React, port 5174)
│       ├── index.html
│       ├── package.json
│       ├── vite.config.js
│       └── src/
│           ├── App.jsx       # Risk dashboard, queues, explainability drilldown
│           ├── index.css     # Executive analytics dark theme
│           └── main.jsx      # React entrypoint
├── docs/
│   └── architecture.md       # Detailed technical architecture & fraud flow
└── tests/
    ├── conftest.py           # Pytest fixtures & test database setup
    ├── test_api.py           # API key security tests
    ├── test_auth.py          # Password hashing, JWT token cycle, auth flow
    ├── test_database.py      # Schema table registration tests
    └── test_health.py        # /health and /api/v1/health automated tests
```

---

## 6. How to Run the Backend

### Prerequisites
* Python 3.10+ (tested on Python 3.14)
* pip

### Installation & Execution
```powershell
# 1. Clone or navigate to the repository
cd ReturnShield

# 2. Configure environment
copy .env.example .env

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Run database tests
python -m pytest tests/

# 5. Start the FastAPI development server
python -m uvicorn backend.app.main:app --reload --port 8000
```

* **Interactive API Documentation (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **Alternative Documentation (ReDoc)**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
* **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)

---

## 7. How to Run the Frontend

The frontends are decoupled and run independently on separate ports.

### Customer Storefront (Port 5173)
```powershell
cd frontend/customer
npm install
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) to view the customer catalog, product return policies, order simulation, and return submission shell.

### Merchant Risk Portal (Port 5174)
```powershell
cd frontend/merchant
npm install
npm run dev
```
Open [http://localhost:5174](http://localhost:5174) to inspect incoming return claims, multi-factor risk scores, explainable drivers, and merchant resolution actions.

---

## 8. Environment Variables

Environment variables are managed centrally via `.env`. A complete template is provided in `.env.example`:

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Deployment environment mode | `development` |
| `LOG_LEVEL` | Console logger verbosity | `INFO` |
| `PROJECT_NAME` | Service title shown in OpenAPI docs | `Return Shield API` |
| `API_V1_PREFIX` | Versioned route prefix | `/api/v1` |
| `DATABASE_URL` | PostgreSQL or local SQLite URI | `sqlite:///./returnshield.db` |
| `JWT_SECRET` | Secret key for signing JWT tokens | Strong 32+ character string |
| `JWT_ALGORITHM` | JWT cryptographic signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Lifetime of user access tokens | `1440` (24 hours) |
| `API_KEY` | Secret key for merchant API integration | `rs_live_demo_merchant_secret_key_12345` |
| `CORS_ORIGINS` | Comma-delimited list of allowed web origins | `http://localhost:5173,http://localhost:5174` |
| `RISK_LOW_THRESHOLD` | Threshold below which returns auto-qualify | `35` |
| `RISK_HIGH_THRESHOLD` | Threshold above which returns require manual review | `70` |

---

## 9. Current Implementation Status (Phase 1 Completed)

✅ **Clean Project Structure**: Monolithic prototypes replaced with a modular FastAPI service layer and isolated React workspaces.  
✅ **FastAPI Initialization**: Global CORS, structured logging, validation exception handlers, and `/health` + `/api/v1/health` endpoints.  
✅ **Database Architecture**: Full SQLAlchemy declarative models created for `users`, `customer_profiles`, `merchant_profiles`, `products`, `orders`, `order_items`, `return_requests`, `risk_assessments`, `evidence_files`, and `api_keys`. PostgreSQL ready with SQLite local fallback.  
✅ **Authentication & Security Foundations**: Native bcrypt password hashing, JWT creation & decoding, and `require_api_key` dependency for system integrations.  
✅ **Customer Frontend Shell**: React 18 + Vite storefront with routes for Home, Catalog, Product Details, Orders, Return Requests, Return Status, and Dashboard.  
✅ **Merchant Frontend Shell**: React 18 + Vite portal on port 5174 with Executive Dashboard, Claims Queue, Explainable Risk Details, and Customer History.  
✅ **Automated Test Suite**: 9 passing pytest tests covering health checks, security token cycles, API key authorization, and database schema registrations.  
✅ **Zero-Risk Policy**: No fake mock algorithms, no hardcoded scores disguised as AI, and no premature stub clutter.

---

## 10. Future Development Phases

* **Phase 2 — Core Return & Refund Workflow**: End-to-end integration of return request creation, customer alerts, and merchant decision dispatch.
* **Phase 3 — Hybrid Fraud / Risk Engine**: Rule-based heuristic scoring engine (return frequency, policy eligibility, order velocity, claim value anomaly).
* **Phase 4 — Explainable ML Model**: Scikit-learn lightweight explainable classification/scoring with feature importance extraction.
* **Phase 5 — Evidence & Vision Analysis**: OpenCV image analysis for blur detection, duplicate detection, and visual damage verification.
* **Phase 6 — Mobile / Edge Integration**: On-device AI (ONNX) evidence capture pipeline for mobile/iQOO devices.
* **Phase 7 — Production Deployment**: Docker multi-container compose, PostgreSQL provisioning, and API key management dashboard.

## Production Deployment Preparation

The current deployment audit, provider configuration, database migration
baseline, AI capability limits, and evidence-storage blockers are documented in
[docs/DEPLOYMENT_READINESS.md](docs/DEPLOYMENT_READINESS.md). See
[docs/HOSTING_CONFIGURATION.md](docs/HOSTING_CONFIGURATION.md) for the proposed
Render, Neon, and Vercel setup. Production deployment is not complete until
the documented tenant-isolation and private evidence-storage requirements are
resolved and provider resources are configured.

### Render API build and start commands

Deploy the API as a Render **Web Service** with the repository root (`.`) as
its Root Directory. The root is required for the Python import path, Alembic,
and model assets.

```text
Build: python -m pip install -r backend/requirements.txt
Start: python -m alembic upgrade head && exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-10000}
```

The matching `render.yaml` blueprint also defines the runtime and environment
variables. See [docs/HOSTING_CONFIGURATION.md](docs/HOSTING_CONFIGURATION.md)
for the required production settings and project layout.