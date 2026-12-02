# Frontend Deployment

## Single-origin frontend and API

The Render Docker image builds both Vite apps and serves them from the same
FastAPI service and origin:

- Customer storefront: `/`
- Merchant portal: `/merchant/`
- API: `/api/v1`

The customer navigation links to the merchant portal, and the merchant
sidebar links back to the customer storefront. Their existing sign-in flows
and role validation remain separate.

The Docker build sets `VITE_API_URL=/api/v1`, so both frontends use the API on
the same origin. No separate frontend deployment or frontend API URL setting is
needed.

The merchant Vite build uses `/merchant/` for its assets and router basename.
FastAPI serves the built bundles and falls back to each app's `index.html` for
client-side routes, allowing direct navigation and page refreshes.

For local development, run either app from its own directory as before; the
merchant portal uses the `/merchant` base path only in production builds.

## Authentication and evidence

The existing apps store bearer tokens in `localStorage`. This is not changed
by deployment configuration and should be considered in the production
threat model. Merchant evidence previews currently construct image URLs from
the API origin and the stored evidence path. They must be updated to use the
authorized retrieval flow when private object storage is implemented.

## Verification state

Both production Vite builds pass with the same-origin API URL. Docker image
builds and live Render deployment still need to be verified. Live login,
API integration, uploads, and responsive browser coverage have not been
verified.
