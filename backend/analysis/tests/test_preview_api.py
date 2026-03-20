# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "analysis.api@example.com"):
    user_model = get_user_model()
    user_model.objects.create_user(email=email, password="StrongPass123!")

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": "StrongPass123!"},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def _create_pipeline(
    pipeline_id: str,
    *,
    tsv_columns: list[str] | None = None,
    default_params: dict | None = None,
):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    return pipeline_model.objects.create(
        pipeline_id=pipeline_id,
        name=f"Pipeline {pipeline_id}",
        abbreviation="PREV",
        version="1.0.0",
        storage_path=f"/tmp/{pipeline_id}",
        tsv_columns=tsv_columns or ["sample_id", "fastq_1", "fastq_2"],
        default_params=default_params or {"profile": "local", "params": {}},
    )


def test_analysis_preview_merges_samples_and_overrides_default_parameters(tmp_path):
    pipeline = _create_pipeline(
        "preview_pipe_1",
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "local", "params": {"threads": 8, "memory": "16G"}},
    )
    client = _auth_client()

    sample_file = tmp_path / "samples.tsv"
    sample_file.write_text(
        "sample_id\tfastq_1\tfastq_2\n"
        "S1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
        "S1\tS1_L002_R1.fastq.gz\tS1_L002_R2.fastq.gz\n"
        "S2\tS2_L001_R1.fastq.gz\t\n",
        encoding="utf-8",
    )

    upload = SimpleUploadedFile(
        "samples.tsv",
        sample_file.read_bytes(),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/preview/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
            "params": json.dumps({"params": {"threads": 12}, "new_flag": True}),
        },
        format="multipart",
    )

    assert response.status_code == 200
    assert set(response.data.keys()) == {"samples", "parameters"}
    assert response.data["samples"] == [
        {
            "sample_id": "S1",
            "fastq_1": "S1_L001_R1.fastq.gz,S1_L002_R1.fastq.gz",
            "fastq_2": "S1_L001_R2.fastq.gz,S1_L002_R2.fastq.gz",
        },
        {
            "sample_id": "S2",
            "fastq_1": "S2_L001_R1.fastq.gz",
            "fastq_2": "",
        },
    ]
    assert response.data["parameters"] == {
        "profile": "local",
        "params": {"threads": 12, "memory": "16G"},
        "new_flag": True,
    }


def test_analysis_preview_returns_400_when_sample_file_is_missing():
    pipeline = _create_pipeline("preview_pipe_2")
    client = _auth_client(email="analysis.missing.file@example.com")

    response = client.post(
        "/api/v1/analysis/preview/",
        {"pipeline_id": pipeline.pipeline_id},
        format="multipart",
    )

    assert response.status_code == 400
    assert "sample_file" in response.data


def test_analysis_preview_returns_400_when_pipeline_id_is_missing(tmp_path):
    client = _auth_client(email="analysis.missing.pipeline@example.com")

    sample_file = tmp_path / "samples.tsv"
    sample_file.write_text("sample_id\tfastq_1\tfastq_2\nS1\ta\tb\n", encoding="utf-8")
    upload = SimpleUploadedFile(
        "samples.tsv",
        sample_file.read_bytes(),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/preview/",
        {"sample_file": upload},
        format="multipart",
    )

    assert response.status_code == 400
    assert "pipeline_id" in response.data


def test_analysis_preview_returns_400_for_unsupported_file_format(tmp_path):
    pipeline = _create_pipeline("preview_pipe_3")
    client = _auth_client(email="analysis.bad.format@example.com")

    sample_file = tmp_path / "samples.txt"
    sample_file.write_text("sample_id\tfastq_1\tfastq_2\nS1\ta\tb\n", encoding="utf-8")
    upload = SimpleUploadedFile("samples.txt", sample_file.read_bytes(), content_type="text/plain")

    response = client.post(
        "/api/v1/analysis/preview/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert "sample_file" in response.data


def test_analysis_preview_returns_400_for_missing_required_columns(tmp_path):
    pipeline = _create_pipeline(
        "preview_pipe_4",
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
    )
    client = _auth_client(email="analysis.bad.columns@example.com")

    sample_file = tmp_path / "samples.tsv"
    sample_file.write_text("sample_id\tfastq_1\nS1\tS1_R1.fastq.gz\n", encoding="utf-8")
    upload = SimpleUploadedFile(
        "samples.tsv",
        sample_file.read_bytes(),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/preview/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert "detail" in response.data
    assert "Missing required columns" in response.data["detail"]


def test_pipeline_defaults_endpoint_returns_default_parameters():
    pipeline = _create_pipeline(
        "preview_pipe_5",
        default_params={"profile": "docker", "params": {"threads": 6}},
    )
    client = _auth_client(email="analysis.defaults@example.com")

    response = client.get(f"/api/v1/analysis/pipelines/{pipeline.pipeline_id}/defaults/")

    assert response.status_code == 200
    assert response.data == {"parameters": {"profile": "docker", "params": {"threads": 6}}}


def test_analysis_preview_and_defaults_endpoints_require_authentication():
    pipeline = _create_pipeline("preview_pipe_6")
    client = APIClient()

    upload = SimpleUploadedFile(
        "samples.tsv",
        b"sample_id\tfastq_1\tfastq_2\nS1\ta\tb\n",
        content_type="text/tab-separated-values",
    )
    preview_response = client.post(
        "/api/v1/analysis/preview/",
        {"pipeline_id": pipeline.pipeline_id, "sample_file": upload},
        format="multipart",
    )
    defaults_response = client.get(f"/api/v1/analysis/pipelines/{pipeline.pipeline_id}/defaults/")

    assert preview_response.status_code == 401
    assert defaults_response.status_code == 401
