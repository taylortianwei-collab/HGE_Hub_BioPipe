# pyright: reportAttributeAccessIssue=false
import io
import tarfile

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from licensing.models import LicenseBalance
from pipelines.models import Pipeline


pytestmark = pytest.mark.django_db


def _build_manifest():
    return """
id: mngs_m4_h3_dog
name: Dog gut microbiome profiling pipeline
abbreviation: GTD
version: 1.0.0
description: Dog pipeline
category: mNGS
vendor: BioPipe
homepage: https://example.com
contact:
  name: Support Team
  email: support@example.com
engine:
  type: nextflow
  entry: pipeline/main.nf
compute:
  runtime: apptainer
  image: mngs.sif
  image_size_mb: 123
license:
  initiate: 17
TSV:
  - sample_id
  - fastq_1
  - fastq_2
defaults:
  profile: local
  params:
    threads: 8
capabilities:
  - taxonomic_profiling
compatibility:
  os: [linux]
  arch: [x86_64]
""".strip()


def _build_archive(entries):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path, content in entries.items():
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            info = tarfile.TarInfo(path)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buffer.seek(0)
    return buffer


def _auth_client():
    user_model = get_user_model()
    user_model.objects.create_user(email="pipeline.api@example.com", password="StrongPass123!")

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": "pipeline.api@example.com", "password": "StrongPass123!"},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@override_settings(MEDIA_ROOT="/tmp/biopipe-test-media")
def test_pipeline_import_and_crud_endpoints_work(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()

        archive = _build_archive(
            {
                "package/manifest.yaml": _build_manifest(),
                "package/pipeline/main.nf": "nextflow.enable.dsl=2\n",
                "package/pipeline/nextflow": "#!/usr/bin/env bash\n",
                "package/icon.png": b"\x89PNG\r\n\x1a\nfake-png",
                "package/README.md": "Readme text",
                "package/pipeline/temp~": "ignore this",
            }
        )

        response = client.post(
            "/api/v1/pipelines/import/",
            {
                "file": SimpleUploadedFile(
                    "pipeline.tar.gz",
                    archive.getvalue(),
                    content_type="application/gzip",
                )
            },
            format="multipart",
        )

        assert response.status_code == 201
        assert response.data["pipeline_id"] == "mngs_m4_h3_dog"
        assert response.data["version"] == "1.0.0"
        assert response.data["license_balance"] == 17

        pipeline = Pipeline.objects.get(pipeline_id="mngs_m4_h3_dog")
        license_balance = LicenseBalance.objects.get(pipeline=pipeline)
        assert license_balance.balance == 17
        assert license_balance.total_granted == 17
        assert (media_root / "pipelines" / "mngs_m4_h3_dog_v1.0.0").exists()
        assert not (media_root / "pipelines" / "mngs_m4_h3_dog_v1.0.0" / "package" / "pipeline" / "temp~").exists()

        list_response = client.get("/api/v1/pipelines/")
        assert list_response.status_code == 200
        assert len(list_response.data) == 1
        assert list_response.data[0]["pipeline_id"] == "mngs_m4_h3_dog"

        detail_response = client.get("/api/v1/pipelines/mngs_m4_h3_dog/")
        assert detail_response.status_code == 200
        assert detail_response.data["abbreviation"] == "GTD"

        defaults_response = client.get("/api/v1/pipelines/mngs_m4_h3_dog/defaults/")
        assert defaults_response.status_code == 200
        assert defaults_response.data == {"profile": "local", "params": {"threads": 8}}

        icon_response = client.get("/api/v1/pipelines/mngs_m4_h3_dog/icon/")
        assert icon_response.status_code == 200
        assert icon_response.get("Content-Type") == "image/png"

        delete_response = client.delete("/api/v1/pipelines/mngs_m4_h3_dog/")
        assert delete_response.status_code == 204
        assert Pipeline.objects.filter(pipeline_id="mngs_m4_h3_dog").count() == 0


def test_pipeline_import_duplicate_returns_409(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()
        entries = {
            "pkg/manifest.yaml": _build_manifest(),
            "pkg/pipeline/main.nf": "content",
            "pkg/pipeline/nextflow": "content",
        }

        first_archive = _build_archive(entries)
        first_response = client.post(
            "/api/v1/pipelines/import/",
            {
                "file": SimpleUploadedFile(
                    "first.tar.gz", first_archive.getvalue(), content_type="application/gzip"
                )
            },
            format="multipart",
        )
        assert first_response.status_code == 201

        second_archive = _build_archive(entries)
        second_response = client.post(
            "/api/v1/pipelines/import/",
            {
                "file": SimpleUploadedFile(
                    "second.tar.gz", second_archive.getvalue(), content_type="application/gzip"
                )
            },
            format="multipart",
        )
        assert second_response.status_code == 409
        assert "already exists" in second_response.data["detail"]


def test_pipeline_import_invalid_archive_returns_400(tmp_path):
    media_root = tmp_path / "media"
    with override_settings(MEDIA_ROOT=str(media_root)):
        client = _auth_client()

        bad_archive = SimpleUploadedFile(
            "bad.tar.gz", b"not-a-tar-gz", content_type="application/gzip"
        )
        response = client.post(
            "/api/v1/pipelines/import/",
            {"file": bad_archive},
            format="multipart",
        )
        assert response.status_code == 400


def test_pipeline_endpoints_require_jwt():
    client = APIClient()
    assert client.get("/api/v1/pipelines/").status_code == 401
    assert client.post("/api/v1/pipelines/import/", {}, format="multipart").status_code == 401
