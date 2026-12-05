# Merchant account provisioning

Public merchant self-registration remains disabled. Merchant accounts are
created by an authenticated administrator, and each merchant password must be
at least 12 characters.

## Create the first administrator

The free Render plan does not include Shell access. In the Render service's
**Environment** settings, add both:

- `BOOTSTRAP_ADMIN_EMAIL`: your administrator email
- `BOOTSTRAP_ADMIN_PASSWORD`: a unique password of 12-72 characters

Save the changes and wait for the service to restart. On startup, the app
creates this administrator only if no admin account exists. It never changes
an existing account. After confirming you can sign in, remove both bootstrap
variables from Render and save again. Keep `ALLOW_MERCHANT_REGISTRATION=false`.

For deployments with database shell access, `python scripts/create_admin.py`
provides an interactive alternative; password input is hidden.

Sign in at `/merchant/login`. Administrators will see **Merchant Accounts** in
the portal navigation and can create merchant accounts there. The same operation
is available through `POST /api/v1/auth/merchants` with an administrator's
Bearer token.

Merchant accounts currently share the same single-store dashboard and data.
This account provisioning feature does not provide tenant isolation.

## Showcase data

The database migration adds fictional demo customers, orders, returns, and risk
assessments for the merchant dashboard. The customer emails use `example.com`,
and orders and returns are prefixed with `DEMO-`; these are synthetic records,
not real customer data. Merchant accounts share this demo store data.
