# Frontend Deployment

## Separate frontend projects

Deploy these as separate Vercel projects, with each app directory as that
project's root:

| App | Root | Build | Output |
| --- | --- | --- | --- |
| Customer storefront | `frontend/customer` | `npm ci && npm run build` | `dist` |
| Merchant portal | `frontend/merchant` | `npm ci && npm run build` | `dist` |

Each root contains a `vercel.json` SPA rewrite so client-side routes resolve
to `index.html`. Set `VITE_API_URL` in the corresponding Vercel project's
environment to the real backend API base URL, ending in `/api/v1`. No
production domain has been guessed or embedded in the code.

The Vite build fails if `VITE_API_URL` is missing. During local development,
the apps retain a localhost API fallback. Frontend variables are public build
inputs: never place backend API keys, database URLs, or signing secrets in a
`VITE_` variable.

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
