import io
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.services import evidence_storage


class FakeSupabaseS3Client:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[(Bucket, Key)] = (Body, ContentType)

    def get_object(self, Bucket, Key):
        body, _ = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(body)}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key), None)

    def head_bucket(self, Bucket):
        return None


def test_supabase_s3_client_uses_project_settings_and_path_style(monkeypatch):
    settings = SimpleNamespace(
        SUPABASE_S3_ENDPOINT_URL="https://project-ref.storage.supabase.co/storage/v1/s3",
        SUPABASE_S3_REGION="us-east-1",
        SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
        SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
    )
    client = object()
    boto3_module = ModuleType("boto3")
    boto3_module.client = Mock(return_value=client)
    botocore_module = ModuleType("botocore")
    botocore_module.__path__ = []
    botocore_config_module = ModuleType("botocore.config")

    class FakeConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    botocore_config_module.Config = FakeConfig
    monkeypatch.setattr(evidence_storage, "settings", settings)
    monkeypatch.setitem(sys.modules, "boto3", boto3_module)
    monkeypatch.setitem(sys.modules, "botocore", botocore_module)
    monkeypatch.setitem(sys.modules, "botocore.config", botocore_config_module)
    evidence_storage._supabase_s3_client.cache_clear()
    try:
        result = evidence_storage._supabase_s3_client()
    finally:
        evidence_storage._supabase_s3_client.cache_clear()

    assert result is client
    boto3_module.client.assert_called_once()
    assert boto3_module.client.call_args.kwargs["endpoint_url"] == settings.SUPABASE_S3_ENDPOINT_URL
    assert boto3_module.client.call_args.kwargs["region_name"] == settings.SUPABASE_S3_REGION
    assert boto3_module.client.call_args.kwargs["config"].kwargs["s3"] == {
        "addressing_style": "path"
    }


def test_supabase_store_read_and_delete(monkeypatch):
    client = FakeSupabaseS3Client()
    monkeypatch.setattr(
        evidence_storage,
        "settings",
        SimpleNamespace(
            EVIDENCE_STORAGE_BACKEND="supabase",
            SUPABASE_S3_BUCKET="private-evidence",
            MAX_EVIDENCE_FILE_SIZE_BYTES=1024,
        ),
    )
    monkeypatch.setattr(evidence_storage, "_supabase_s3_client", lambda: client)

    file_path = evidence_storage.store_evidence("evidence/one.jpg", b"image bytes", "image/jpeg")

    assert file_path == "supabase://evidence/one.jpg"
    assert evidence_storage.read_evidence(file_path) == b"image bytes"
    evidence_storage.delete_evidence(file_path)
    assert ("private-evidence", "evidence/one.jpg") not in client.objects


def test_supabase_storage_rejects_path_traversal(monkeypatch):
    monkeypatch.setattr(
        evidence_storage,
        "settings",
        SimpleNamespace(
            EVIDENCE_STORAGE_BACKEND="supabase",
            SUPABASE_S3_BUCKET="private-evidence",
        ),
    )
    with pytest.raises(evidence_storage.EvidenceStorageError, match="Invalid evidence storage key"):
        evidence_storage.store_evidence("../outside.jpg", b"image bytes", "image/jpeg")
