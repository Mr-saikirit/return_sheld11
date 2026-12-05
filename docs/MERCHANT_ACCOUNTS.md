# Merchant account provisioning

Public merchant self-registration remains disabled. Merchant accounts are
created by an authenticated administrator, and each merchant password must be
at least 12 characters.

## Create the first administrator

In the Render service's **Shell**, run:

```sh
python scripts/create_admin.py
```

The script prompts for the administrator's name, email, and password. Password
input is hidden. It only creates an administrator; it does not modify existing
accounts.

Sign in at `/merchant/login`. Administrators will see **Merchant Accounts** in
the portal navigation and can create merchant accounts there. The same operation
is available through `POST /api/v1/auth/merchants` with an administrator's
Bearer token.

Merchant accounts currently share the same single-store dashboard and data.
This account provisioning feature does not provide tenant isolation.
