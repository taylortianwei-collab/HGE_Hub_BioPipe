# pyright: reportAttributeAccessIssue=false
import io
import tarfile

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from pipelines.services import PipelineImportService


pytestmark = pytest.mark.django_db


def _manifest_text():
    return """
id: secure_pipeline
name: Secure Pipeline
abbreviation: SEC
version: 1.0.0
license:
  initiate: 1
""".strip()


def _tar_with_entries(entries):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for entry in entries:
            path = entry["path"]
            if entry.get("type") == "symlink":
                info = tarfile.TarInfo(path)
                info.type = tarfile.SYMTYPE
                info.linkname = entry.get("linkname", "target")
                tar.addfile(info)
                continue

            data = entry.get("content", b"")
            if isinstance(data, str):
                data = data.encode("utf-8")

            info = tarfile.TarInfo(path)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    buffer.seek(0)
    return buffer


def _auth_client():
    user_model = get_user_model()
    user_model.objects.create_user(email="pipeline.security@example.com", password="StrongPass123!")

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": "pipeline.security@example.com", "password": "StrongPass123!"},
        format="json",
    )
    access_token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    return client


def _upload_archive(client, archive_buffer, filename):
    upload = SimpleUploadedFile(filename, archive_buffer.getvalue(), content_type="application/gzip")
    return client.post("/api/v1/pipelines/import/", {"file": upload}, format="multipart")


def test_import_rejects_path_traversal_entries(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        archive = _tar_with_entries(
            [
                {"path": "pkg/manifest.yaml", "content": _manifest_text()},
                {"path": "pkg/pipeline/main.nf", "content": "content"},
                {"path": "pkg/pipeline/nextflow", "content": "content"},
                {"path": "../../etc/passwd", "content": "pwnd"},
            ]
        )

        response = _upload_archive(client, archive, "traversal.tar.gz")
        assert response.status_code == 400
        assert "path traversal" in response.data["detail"].lower()


def test_import_rejects_symlink_entries(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        archive = _tar_with_entries(
            [
                {"path": "pkg/manifest.yaml", "content": _manifest_text()},
                {"path": "pkg/pipeline/main.nf", "content": "content"},
                {"path": "pkg/pipeline/nextflow", "content": "content"},
                {"path": "pkg/pipeline/malicious-link", "type": "symlink", "linkname": "/etc/passwd"},
            ]
        )

        response = _upload_archive(client, archive, "symlink.tar.gz")
        assert response.status_code == 400
        assert "links" in response.data["detail"].lower()


def test_import_rejects_missing_required_files(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        archive = _tar_with_entries(
            [
                {"path": "pkg/manifest.yaml", "content": _manifest_text()},
                {"path": "pkg/pipeline/main.nf", "content": "content"},
            ]
        )

        response = _upload_archive(client, archive, "missing.tar.gz")
        assert response.status_code == 400
        assert "missing required files" in response.data["detail"].lower()


def test_import_rejects_oversize_member(tmp_path, monkeypatch):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        monkeypatch.setattr(PipelineImportService, "MAX_MEMBER_SIZE", 8)

        archive = _tar_with_entries(
            [
                {"path": "pkg/manifest.yaml", "content": _manifest_text()},
                {"path": "pkg/pipeline/main.nf", "content": "123456789"},
                {"path": "pkg/pipeline/nextflow", "content": "ok"},
            ]
        )

        response = _upload_archive(client, archive, "oversize-member.tar.gz")
        assert response.status_code == 413


def test_import_rejects_oversize_total_extracted_bytes(tmp_path, monkeypatch):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        monkeypatch.setattr(PipelineImportService, "MAX_MEMBER_SIZE", 64)
        monkeypatch.setattr(PipelineImportService, "MAX_TOTAL_EXTRACTED_SIZE", 10)

        archive = _tar_with_entries(
            [
                {"path": "pkg/manifest.yaml", "content": _manifest_text()},
                {"path": "pkg/pipeline/main.nf", "content": "123456"},
                {"path": "pkg/pipeline/nextflow", "content": "123456"},
            ]
        )

        response = _upload_archive(client, archive, "oversize-total.tar.gz")
        assert response.status_code == 413
