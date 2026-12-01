import io
from types import SimpleNamespace

import pytest

from backend.app.services import evidence_storage


class FakeR2Client:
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


def test_r2_store_read_and_delete(monkeypatch):
    client = FakeR2Client()
    monkeypatch.setattr(
        evidence_storage,
        "settings",
        SimpleNamespace(
            EVIDENCE_STORAGE_BACKEND="r2",
            R2_BUCKET="private-evidence",
            MAX_EVIDENCE_FILE_SIZE_BYTES=1024,
        ),
    )
    monkeypatch.setattr(evidence_storage, "_r2_client", lambda: client)

    file_path = evidence_storage.store_evidence("evidence/one.jpg", b"image bytes", "image/jpeg")

    assert file_path == "r2://evidence/one.jpg"
    assert evidence_storage.read_evidence(file_path) == b"image bytes"
    evidence_storage.delete_evidence(file_path)
    assert ("private-evidence", "evidence/one.jpg") not in client.objects


def test_r2_storage_rejects_path_traversal(monkeypatch):
    monkeypatch.setattr(
        evidence_storage,
        "settings",
        SimpleNamespace(EVIDENCE_STORAGE_BACKEND="r2", R2_BUCKET="private-evidence"),
    )
    with pytest.raises(evidence_storage.EvidenceStorageError, match="Invalid evidence storage key"):
        evidence_storage.store_evidence("../outside.jpg", b"image bytes", "image/jpeg")
