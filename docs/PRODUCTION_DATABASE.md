# Production Database

## Current database path

The API uses SQLAlchemy models in `backend/app/models` and accepts a
`DATABASE_URL`. Local development defaults to SQLite. Production configuration
now rejects SQLite and accepts PostgreSQL URLs using the installed
`psycopg2-binary` driver.

The PostgreSQL engine uses `pool_pre_ping`, a pool size of 5, 5 overflow
connections, a 30-second pool wait, a 30-minute connection recycle, and a
10-second connection timeout. Scale these limits against the managed
database's connection quota before adding API instances. Production settings
require an explicit SSL mode (`require`, `verify-ca`, or `verify-full`) in the
PostgreSQL URL; supply that URL as a secret and do not commit it.

## Migrations

Alembic is configured in the repository root. The initial migration,
`a5a4ad1fd1c0`, creates the current model tables and indexes. Apply it with:

```powershell
python -m alembic upgrade head
```

The follow-up migration `ce914e2b7a31` inserts the eight example catalog
products that are missing by SKU. It preserves any existing products and does
not seed demo accounts or orders. Production startup applies it with the other
Alembic migrations.

The generated baseline has been applied and checked against a fresh temporary
SQLite database. A live PostgreSQL connection has not been available, so
PostgreSQL-specific migration behavior remains unverified.

The baseline is for a new, empty production database. Do not run it against a
database that already contains ReturnShield tables: first verify the live
schema and use `alembic stamp head` only after confirming that it exactly
matches this migration. Do not drop, reset, or overwrite existing data.

Production startup deliberately does not call `Base.metadata.create_all()`.
Run migrations before starting the API. The Render start command currently
runs `alembic upgrade head` before Uvicorn; keep the API to one instance during
this initial setup, and move migration execution to a serialized release step
before scaling.

## Required configuration and verification

- `ENVIRONMENT=production`
- `DATABASE_URL=postgresql+psycopg2://...` (provider-issued, SSL-enabled)
- Generated `JWT_SECRET` and `API_KEY`
- `ALLOW_MERCHANT_REGISTRATION=false`
- Explicit non-local `CORS_ORIGINS`

Before any existing customer data is migrated, define and test a separate
backup, restore, and import procedure. No production database has been
provisioned, and no production data migration or connection test has run.
