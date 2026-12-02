# Frontend Deployment

## Combined Render frontend

The Render Blueprint builds the customer and merchant apps into one static
site, so they share one deployed URL:

- Customer storefront: `/`
- Merchant portal: `/merchant/`

The customer navigation links to the merchant portal, and the merchant
sidebar links back to the customer storefront. Their existing sign-in flows
and role validation remain separate.

In Render, sync the `returnshield-dashboard` static site from `render.yaml`,
set `VITE_API_URL` to the API's public URL ending in `/api/v1` (for example,
`https://<api-service>.onrender.com/api/v1`), and add the dashboard site's
origin to the API service's `CORS_ORIGINS`. The Vite build fails if
`VITE_API_URL` is missing. This variable is public; never put backend API keys,
database URLs, or signing secrets in a `VITE_` variable.

The Render rewrites support direct navigation and refreshes on merchant
dashboard routes. The two apps are built separately and combined under the
same static-site publish directory.

For local development, run either app from its own directory as before; the
merchant portal uses the `/merchant` base path only in production builds.

## Authentication and evidence

The existing apps store bearer tokens in `localStorage`. This is not changed
by deployment configuration and should be considered in the production
threat model. Merchant evidence previews currently construct image URLs from
the API origin and the stored evidence path. They must be updated to use the
authorized retrieval flow when private object storage is implemented.

## Verification state

The React/Vite dev servers were previously confirmed to serve pages locally.
Production builds with a non-empty `VITE_API_URL` are required for release
verification. Live login, API integration, uploads, responsive browser
coverage, and deployed route rewrites have not been verified.
