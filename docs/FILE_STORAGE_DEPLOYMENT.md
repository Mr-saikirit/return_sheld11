# Evidence File Storage Deployment

## Storage behavior

Development uses the local `uploads/` directory. Production requires private
Cloudflare R2 storage and fails configuration validation if the R2 endpoint,
bucket, and access credentials are missing. R2 objects use opaque keys and are
never exposed through a public static mount or public bucket URL.

Evidence bytes are served by `GET /api/v1/evidence/{id}/file`. The API permits
the owning customer or an authenticated merchant/administrator to retrieve
the file, and the merchant portal fetches the image with its bearer token.
Responses are marked `private, no-store`. The computer-vision analyzer reads
the same bounded byte stream through the storage adapter.

Uploads accept JPEG and PNG image content only, enforce
`MAX_EVIDENCE_FILE_SIZE_BYTES` (10 MiB by default), verify that the decoded
format matches the file extension, and store the detected MIME type rather
than trusting the client-provided type.

## Cloudflare R2 setup

1. Create a private R2 bucket; do not enable public access or a public custom
   domain for evidence.
2. Create an R2 API token scoped to that bucket with object read, write, delete,
   and bucket read/list permissions so the service can verify readiness.
3. Configure these environment variables in the backend host's secret settings:
   - `EVIDENCE_STORAGE_BACKEND=r2`
   - `R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com`
   - `R2_BUCKET=<private bucket name>`
   - `R2_ACCESS_KEY_ID=<R2 access key ID>`
   - `R2_SECRET_ACCESS_KEY=<R2 secret access key>`
   - Optionally override `MAX_EVIDENCE_FILE_SIZE_BYTES`.
4. Verify `/ready` reports `evidence_storage: available`, upload a valid image
   as a customer, and confirm the owning customer and merchant can preview it.
   Confirm an unrelated customer is denied access.

`render.yaml` declares the backend selector and prompts for the R2 settings;
the account ID, bucket, and credentials must be entered in Render. Never put
real access keys in source control or chat.

## Existing local evidence

Local development files remain in `uploads/`, and existing database paths
continue to be readable in development. This change does not copy or delete
existing files. Before moving a populated database to production, explicitly
migrate each referenced local object to the private R2 bucket and update its
`EvidenceFile.file_path` to its `r2://` object key. Do not deploy a populated
database with unmigrated local evidence paths.
