from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any

from backend.app.core.config import PROJECT_ROOT, settings


class EvidenceStorageError(Exception):
    """Raised when evidence storage cannot complete an operation."""


class EvidenceNotFoundError(FileNotFoundError):
    """Raised when an evidence object does not exist in storage."""


@lru_cache(maxsize=1)
def _supabase_s3_client() -> Any:
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise EvidenceStorageError("The boto3 package is required for Supabase Storage.") from exc

    return boto3.client(
        "s3",
        endpoint_url=settings.SUPABASE_S3_ENDPOINT_URL,
        region_name=settings.SUPABASE_S3_REGION,
        aws_access_key_id=settings.SUPABASE_S3_ACCESS_KEY_ID,
        aws_secret_access_key=settings.SUPABASE_S3_SECRET_ACCESS_KEY,
        config=Config(
            connect_timeout=3,
            read_timeout=10,
            retries={"max_attempts": 2},
            s3={"addressing_style": "path"},
        ),
    )


def _validate_key(key: str) -> str:
    path = PurePosixPath(key)
    if (
        not key
        or "\\" in key
        or ":" in key
        or "\x00" in key
        or path.is_absolute()
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise EvidenceStorageError("Invalid evidence storage key.")
    return path.as_posix()


def _local_path(key: str) -> Path:
    root = (PROJECT_ROOT / "uploads").resolve()
    path = (root / _validate_key(key)).resolve()
    if root not in path.parents:
        raise EvidenceStorageError("Invalid local evidence storage path.")
    return path


def store_evidence(key: str, content: bytes, content_type: str) -> str:
    key = _validate_key(key)
    if settings.EVIDENCE_STORAGE_BACKEND.lower() == "supabase":
        try:
            _supabase_s3_client().put_object(
                Bucket=settings.SUPABASE_S3_BUCKET,
                Key=key,
                Body=content,
                ContentType=content_type,
            )
        except Exception as exc:
            raise EvidenceStorageError("Unable to store evidence in Supabase Storage.") from exc
        return f"supabase://{key}"

    path = _local_path(key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    except OSError as exc:
        raise EvidenceStorageError("Unable to store evidence locally.") from exc
    return f"/uploads/{key}"


def read_evidence(file_path: str) -> bytes:
    if file_path.startswith("supabase://"):
        key = _validate_key(file_path[len("supabase://"):])
        try:
            response = _supabase_s3_client().get_object(
                Bucket=settings.SUPABASE_S3_BUCKET,
                Key=key,
            )
            body = response["Body"]
            try:
                content = body.read(settings.MAX_EVIDENCE_FILE_SIZE_BYTES + 1)
            finally:
                body.close()
        except Exception as exc:
            if _is_missing_object(exc):
                raise EvidenceNotFoundError("Evidence object was not found.") from exc
            raise EvidenceStorageError("Unable to read evidence from Supabase Storage.") from exc
        if len(content) > settings.MAX_EVIDENCE_FILE_SIZE_BYTES:
            raise EvidenceStorageError("Stored evidence exceeds the configured size limit.")
        return content

    if file_path.startswith("/uploads/"):
        path = _local_path(file_path[len("/uploads/"):])
        try:
            if path.stat().st_size > settings.MAX_EVIDENCE_FILE_SIZE_BYTES:
                raise EvidenceStorageError("Stored evidence exceeds the configured size limit.")
            content = path.read_bytes()
        except FileNotFoundError as exc:
            raise EvidenceNotFoundError("Evidence file was not found.") from exc
        except OSError as exc:
            raise EvidenceStorageError("Unable to read local evidence.") from exc
        if len(content) > settings.MAX_EVIDENCE_FILE_SIZE_BYTES:
            raise EvidenceStorageError("Stored evidence exceeds the configured size limit.")
        return content

    raise EvidenceStorageError("Unsupported evidence storage reference.")


def delete_evidence(file_path: str) -> None:
    if file_path.startswith("supabase://"):
        key = _validate_key(file_path[len("supabase://"):])
        try:
            _supabase_s3_client().delete_object(
                Bucket=settings.SUPABASE_S3_BUCKET,
                Key=key,
            )
        except Exception as exc:
            raise EvidenceStorageError("Unable to delete evidence from Supabase Storage.") from exc
        return

    if file_path.startswith("/uploads/"):
        path = _local_path(file_path[len("/uploads/"):])
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise EvidenceStorageError("Unable to delete local evidence.") from exc
        return

    raise EvidenceStorageError("Unsupported evidence storage reference.")


def check_evidence_storage() -> None:
    if settings.EVIDENCE_STORAGE_BACKEND.lower() == "supabase":
        try:
            _supabase_s3_client().head_bucket(Bucket=settings.SUPABASE_S3_BUCKET)
        except Exception as exc:
            raise EvidenceStorageError(
                "Supabase Storage bucket is not reachable with the configured credentials."
            ) from exc


def _is_missing_object(exc: Exception) -> bool:
    response = getattr(exc, "response", {})
    error = response.get("Error", {}) if isinstance(response, dict) else {}
    return error.get("Code") in {"NoSuchKey", "NotFound", "404"}
