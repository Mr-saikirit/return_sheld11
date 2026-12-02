# Hosting Configuration

## Deployment layout

- **Application:** One Render Docker web service from the repository root.
- **Database:** Neon PostgreSQL.
- **Evidence storage:** Private Supabase Storage bucket; required for production.

Supabase is used only for evidence-object storage; the application database
remains Neon PostgreSQL.

The Docker build compiles both Vite apps and packages them with the FastAPI
backend. The customer storefront is served at `/`, the merchant portal at
`/merchant/`, and API endpoints remain under `/api/v1` on the same origin.

## API service

`render.yaml` configures one Docker web service with:

- **Root Directory:** `.` (the repository root)
- **Dockerfile:** `deployment/Dockerfile`
- **Build:** Docker builds both frontends, then installs `backend/requirements.txt`
- **Start:** run Alembic migrations, then start Uvicorn on Render's `PORT`
- Health check: `/ready`

Keep the API files at the repository root with this layout; do not set Render's
Root Directory to `backend`, because the import path, Alembic configuration,
model assets, and frontend sources are resolved from the repository root:

```text
ReturnShield/
├── render.yaml
├── alembic.ini
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   └── main.py
│   └── migrations/
│       ├── env.py
│       └── versions/
├── frontend/
│   ├── customer/
│   └── merchant/
├── models/
│   └── return_fraud_model_v1_1_0.joblib
└── deployment/
    └── Dockerfile
```

The image includes the customer bundle at `backend/static/customer` and the
merchant bundle at `backend/static/merchant`. The merchant router and assets
use `/merchant/`; both frontends call the API at `/api/v1`.

Set `DATABASE_URL`, `JWT_SECRET`, `API_KEY`, `CORS_ORIGINS`, and the Supabase
S3 credentials as provider secrets/values. Since the frontends and API share
the Render origin, set `CORS_ORIGINS` to the service URL, for example
`https://return-sheld11.onrender.com`.
`DATABASE_URL` must be the provider's SSL-enabled PostgreSQL URL. Use
generated, distinct secret values. Follow
[FILE_STORAGE_DEPLOYMENT.md](./FILE_STORAGE_DEPLOYMENT.md) to create a private
Supabase Storage bucket and configure its server-side S3 keys. No backend
secrets are exposed to the frontends.

The initial start command runs migrations before serving. Keep this at one API
instance until migration execution is moved to a serialized release command.
An existing production database must not receive the initial baseline without
the schema-adoption checks documented in `PRODUCTION_DATABASE.md`.

## Frontend routes

The same Render service URL serves both experiences:

- Customer storefront: `/`
- Merchant portal: `/merchant/`

The Docker build sets the public frontend API base to the same-origin path
`/api/v1`, so no separate frontend environment variable or CORS origin is
needed.

## Deployment status and access requirements

The Render Blueprint uses the Free compute plan. The API service and dashboard
share one Render deployment URL. Supabase Storage and production secrets still
need to be configured and verified.

Before going live, provision a private Supabase Storage bucket, enter the
provider secrets in Render, and verify both portal paths and API routes. The
deployment remains single-store; do not use it for unrelated merchants without
tenant isolation.
