# Hosting Configuration

## Proposed providers

- **API:** Render Python web service from the repository root.
- **Database:** Neon PostgreSQL.
- **Customer and merchant apps:** Two independent Vercel projects.
- **Evidence storage:** Private Cloudflare R2 bucket; required for production.

Provider selection follows the repository structure: the API import and model
artifact are rooted at the repository root, while the two Vite apps have
independent package manifests and build directories.

## API service

`render.yaml` configures the API with:

- Build: `pip install -r backend/requirements.txt`
- Start: `alembic upgrade head && exec uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/ready`
- Runtime: Python 3.11.11

Set `DATABASE_URL`, `JWT_SECRET`, `API_KEY`, `CORS_ORIGINS`, and the R2
credentials as provider secrets/values. `CORS_ORIGINS` must contain the actual
customer and merchant origin URLs; the names are not available yet.
`DATABASE_URL` must be the provider's SSL-enabled PostgreSQL URL. Use
generated, distinct secret values. Follow
[FILE_STORAGE_DEPLOYMENT.md](./FILE_STORAGE_DEPLOYMENT.md) to create a private
R2 bucket and scope its access token. Do not pass backend secrets to Vercel.

The initial start command runs migrations before serving. Keep this at one API
instance until migration execution is moved to a serialized release command.
An existing production database must not receive the initial baseline without
the schema-adoption checks documented in `PRODUCTION_DATABASE.md`.

## Frontend projects

For each project set root to `frontend/customer` or `frontend/merchant`,
provide `VITE_API_URL` in its Vercel environment, and deploy with the checked-in
Vercel build/output/rewrite settings. The Vite build refuses to produce a
production bundle if the API URL is missing.

## Deployment status and access requirements

These manifests prepare the repository for provider setup; they do not create
provider resources. This workspace has no Git metadata or remote configured,
and no provider connection/credentials were supplied. No public deployment,
database, storage bucket, or production URL has been created or verified.

Before going live, confirm the single-store deployment boundary, provision the
managed database and private R2 bucket, provide the real frontend origins,
connect a GitHub repository, and configure provider secrets. The current
workspace has no Git metadata or remote configured, so public deployment is
not yet possible.
