# Evidence File Storage Deployment

## Storage behavior

Development uses the local `uploads/` directory. Production requires private
Supabase Storage and fails configuration validation if the S3-compatible
endpoint, region, bucket, and access credentials are missing. Evidence objects
use opaque keys and are never exposed through a public static mount or public
bucket URL.

Evidence bytes are served by `GET /api/v1/evidence/{id}/file`. The API permits
the owning customer or an authenticated merchant/administrator to retrieve
the file, and the merchant portal fetches the image with its bearer token.
Responses are marked `private, no-store`. The computer-vision analyzer reads
the same bounded byte stream through the storage adapter.

Uploads accept JPEG and PNG image content only, enforce
`MAX_EVIDENCE_FILE_SIZE_BYTES` (10 MiB by default), verify that the decoded
format matches the file extension, and store the detected MIME type rather
than trusting the client-provided type.

## Supabase Storage setup

1. Create a Supabase project on the Free plan and create a private Storage
   bucket. Do not enable public access for evidence.
2. In the project's Storage S3 settings, generate S3 access keys and copy the
   endpoint and region shown there. Supabase S3 access keys are server-side
   credentials with access to all buckets that bypass Row Level Security; do
   not put them in either frontend or source control.
3. Configure these environment variables in the backend host's secret settings:
   - `EVIDENCE_STORAGE_BACKEND=supabase`
   - `SUPABASE_S3_ENDPOINT_URL=https://<project-ref>.storage.supabase.co/storage/v1/s3`
   - `SUPABASE_S3_REGION=<region shown in Supabase S3 settings>`
   - `SUPABASE_S3_BUCKET=<private bucket name>`
   - `SUPABASE_S3_ACCESS_KEY_ID=<server-side S3 access key>`
   - `SUPABASE_S3_SECRET_ACCESS_KEY=<server-side S3 secret key>`
   - Optionally override `MAX_EVIDENCE_FILE_SIZE_BYTES`.
4. Verify `/ready` reports `evidence_storage: available`, upload a valid image
   as a customer, and confirm the owning customer and merchant can preview it.
   Confirm an unrelated customer is denied access.

Supabase's Free plan currently includes 1 GB of file storage and pauses
projects after one week of inactivity. Review its current quotas before
production use. The API's S3 keys are server-side only and must be entered
directly in Render's secret settings, never in chat or Vercel.

`render.yaml` declares the backend selector and prompts for the S3 settings;
the project endpoint, region, bucket, and credentials must be entered in
Render. Never put real access keys in source control or chat.

## Existing local evidence

Local development files remain in `uploads/`, and existing database paths
continue to be readable in development. This change does not copy or delete
existing files. Before moving a populated database to production, explicitly
migrate each referenced local object to the private Supabase bucket and update
its `EvidenceFile.file_path` to its `supabase://` object key. Do not deploy a
populated database with unmigrated local evidence paths.
