# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
import json
from pathlib import Path

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "analysis.trigger@example.com"):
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


def _prepare_pipeline_storage(root: Path, with_prefix: bool = False) -> str:
    pipeline_dir = root / "pipeline"
    if with_prefix:
        pipeline_dir = root / "archive_prefix" / "pipeline"

    pipeline_dir.mkdir(parents=True, exist_ok=True)
    (pipeline_dir / "main.nf").write_text("nextflow.enable.dsl=2\n", encoding="utf-8")
    (pipeline_dir / "nextflow").write_text("#!/bin/bash\n", encoding="utf-8")
    return str(root)


def _create_pipeline(
    pipeline_id: str,
    *,
    storage_path: str,
    abbreviation: str = "TRG",
    default_params: dict | None = None,
):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    return pipeline_model.objects.create(
        pipeline_id=pipeline_id,
        name=f"Pipeline {pipeline_id}",
        abbreviation=abbreviation,
        version="1.0.0",
        storage_path=storage_path,
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params=default_params
        or {
            "profile": "docker",
            "params": {"threads": 4, "memory": "8G"},
        },
    )


def _set_license_balance(pipeline, balance: int):
    license_balance_model = apps.get_model("licensing", "LicenseBalance")
    return license_balance_model.objects.create(
        pipeline=pipeline,
        balance=balance,
        total_granted=balance,
        total_consumed=0,
    )


def test_analysis_trigger_creates_batch_samples_and_artifacts(tmp_path):
    storage_root = tmp_path / "pipeline_storage"
    storage_path = _prepare_pipeline_storage(storage_root, with_prefix=True)
    pipeline = _create_pipeline("trigger_pipe_success", storage_path=storage_path)
    _set_license_balance(pipeline, balance=10)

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

    output_root = tmp_path / "outputs"
    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
            "output_dir": str(output_root),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({"profile": "local", "params": {"threads": 12, "mode": "fast"}}),
        },
        format="multipart",
    )

    assert response.status_code == 201
    assert response.data["batch_id"].startswith("TRG")
    assert response.data["status"] == "pending"
    assert response.data["total_samples"] == 2

    batch_dir = Path(response.data["output_dir"])
    sample_tsv = batch_dir / "sample.tsv"
    work_sh = batch_dir / "work.sh"
    assert sample_tsv.exists()
    assert work_sh.exists()

    sample_lines = sample_tsv.read_text(encoding="utf-8").splitlines()
    assert sample_lines[0] == "sample_id\tfastq_1\tfastq_2"
    assert sample_lines[1:] == [
        "S1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz",
        "S1\tS1_L002_R1.fastq.gz\tS1_L002_R2.fastq.gz",
        "S2\tS2_L001_R1.fastq.gz\t",
    ]

    work_content = work_sh.read_text(encoding="utf-8")
    assert "nextflow\" run \"" in work_content
    assert "main.nf\"" in work_content
    assert "--samplesheet" in work_content
    assert "--sif" in work_content
    assert "-with-trace" in work_content
    assert "-bg" in work_content
    assert work_content.index("--mode") < work_content.index("--threads")

    batch_model = apps.get_model("analysis", "Batch")
    sample_model = apps.get_model("analysis", "Sample")
    batch = batch_model.objects.get(batch_id=response.data["batch_id"])
    samples = list(sample_model.objects.filter(batch=batch).order_by("sample_id"))

    assert batch.status == "pending"
    assert batch.output_dir == str(batch_dir)
    assert batch.sif_path == "/data/images/mngs.sif"
    assert batch.total_samples == 2
    assert len(samples) == 2
    assert samples[0].sample_id == "S1"
    assert samples[0].fastq_1 == "S1_L001_R1.fastq.gz,S1_L002_R1.fastq.gz"
    assert samples[0].fastq_2 == "S1_L001_R2.fastq.gz,S1_L002_R2.fastq.gz"
    assert samples[1].sample_id == "S2"
    assert samples[1].fastq_1 == "S2_L001_R1.fastq.gz"
    assert samples[1].fastq_2 == ""


def test_analysis_trigger_returns_402_when_license_balance_is_insufficient(tmp_path):
    storage_root = tmp_path / "pipeline_storage"
    pipeline = _create_pipeline(
        "trigger_pipe_402",
        storage_path=_prepare_pipeline_storage(storage_root),
    )
    _set_license_balance(pipeline, balance=1)

    client = _auth_client(email="analysis.trigger.402@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "sample_id\tfastq_1\tfastq_2\n"
            "S1\ta_R1.fastq.gz\ta_R2.fastq.gz\n"
            "S2\tb_R1.fastq.gz\tb_R2.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    output_root = tmp_path / "outputs"
    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
            "output_dir": str(output_root),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({"params": {"threads": 2}}),
        },
        format="multipart",
    )

    assert response.status_code == 402
    assert response.data["detail"] == "Insufficient license balance. Available: 1, required: 2."

    batch_model = apps.get_model("analysis", "Batch")
    sample_model = apps.get_model("analysis", "Sample")
    assert batch_model.objects.count() == 0
    assert sample_model.objects.count() == 0
    assert not output_root.exists()


def test_analysis_trigger_returns_400_when_fastq_2_comma_count_mismatches_fastq_1(tmp_path):
    storage_root = tmp_path / "pipeline_storage"
    pipeline = _create_pipeline(
        "trigger_pipe_bad_fastq2",
        storage_path=_prepare_pipeline_storage(storage_root),
    )
    _set_license_balance(pipeline, balance=5)

    client = _auth_client(email="analysis.trigger.bad.fastq2@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "sample_id\tfastq_1\tfastq_2\n"
            "S1\tR1_L001.fastq.gz,R1_L002.fastq.gz\tR2_L001.fastq.gz,R2_L002.fastq.gz,R2_L003.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    output_root = tmp_path / "outputs"
    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "pipeline_id": pipeline.pipeline_id,
            "sample_file": upload,
            "output_dir": str(output_root),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({"params": {"threads": 2}}),
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert "has 2 fastq_1 entries but 3 fastq_2 entries" in response.data["detail"]

    batch_model = apps.get_model("analysis", "Batch")
    sample_model = apps.get_model("analysis", "Sample")
    assert batch_model.objects.count() == 0
    assert sample_model.objects.count() == 0
    assert not output_root.exists() or not any(output_root.iterdir())


def test_analysis_trigger_multi_pipeline_creates_independent_batches_and_artifacts(tmp_path):
    storage_a = _prepare_pipeline_storage(tmp_path / "pipeline_storage_a", with_prefix=True)
    storage_b = _prepare_pipeline_storage(tmp_path / "pipeline_storage_b")

    pipeline_a = _create_pipeline("trigger_multi_a", storage_path=storage_a, abbreviation="A1")
    pipeline_b = _create_pipeline("trigger_multi_b", storage_path=storage_b, abbreviation="B2")
    _set_license_balance(pipeline_a, balance=10)
    _set_license_balance(pipeline_b, balance=10)

    client = _auth_client(email="analysis.trigger.multi@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "pipeline_id\tsample_id\tfastq_1\tfastq_2\n"
            "trigger_multi_a\tS1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
            "trigger_multi_a\tS1\tS1_L002_R1.fastq.gz\tS1_L002_R2.fastq.gz\n"
            "trigger_multi_b\tS2\tS2_L001_R1.fastq.gz\t\n"
            "trigger_multi_b\tS3\tS3_L001_R1.fastq.gz\tS3_L001_R2.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    output_root = tmp_path / "outputs"
    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "sample_file": upload,
            "output_dir": str(output_root),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({"params": {"threads": 8}}),
            "params_per_pipeline": json.dumps(
                {
                    "trigger_multi_a": {"params": {"mode": "fast"}},
                    "trigger_multi_b": {"profile": "cluster"},
                }
            ),
        },
        format="multipart",
    )

    assert response.status_code == 201
    assert "batches" in response.data
    assert len(response.data["batches"]) == 2

    prefixes = {batch_data["batch_id"][:2] for batch_data in response.data["batches"]}
    assert prefixes == {"A1", "B2"}

    batch_model = apps.get_model("analysis", "Batch")
    sample_model = apps.get_model("analysis", "Sample")
    created_batches = list(
        batch_model.objects.filter(batch_id__in=[b["batch_id"] for b in response.data["batches"]])
    )
    assert len(created_batches) == 2

    batches_by_pipeline = {batch.pipeline.pipeline_id: batch for batch in created_batches}
    batch_a = batches_by_pipeline["trigger_multi_a"]
    batch_b = batches_by_pipeline["trigger_multi_b"]

    sample_tsv_a = Path(batch_a.output_dir) / "sample.tsv"
    work_sh_a = Path(batch_a.output_dir) / "work.sh"
    sample_tsv_b = Path(batch_b.output_dir) / "sample.tsv"
    work_sh_b = Path(batch_b.output_dir) / "work.sh"
    assert sample_tsv_a.exists() and work_sh_a.exists()
    assert sample_tsv_b.exists() and work_sh_b.exists()

    assert sample_tsv_a.read_text(encoding="utf-8").splitlines() == [
        "sample_id\tfastq_1\tfastq_2",
        "S1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz",
        "S1\tS1_L002_R1.fastq.gz\tS1_L002_R2.fastq.gz",
    ]
    assert sample_tsv_b.read_text(encoding="utf-8").splitlines() == [
        "sample_id\tfastq_1\tfastq_2",
        "S2\tS2_L001_R1.fastq.gz\t",
        "S3\tS3_L001_R1.fastq.gz\tS3_L001_R2.fastq.gz",
    ]

    samples_a = list(sample_model.objects.filter(batch=batch_a).order_by("sample_id"))
    samples_b = list(sample_model.objects.filter(batch=batch_b).order_by("sample_id"))
    assert batch_a.total_samples == 1
    assert batch_b.total_samples == 2
    assert len(samples_a) == 1
    assert len(samples_b) == 2
    assert samples_a[0].sample_id == "S1"
    assert samples_a[0].fastq_1 == "S1_L001_R1.fastq.gz,S1_L002_R1.fastq.gz"
    assert samples_a[0].fastq_2 == "S1_L001_R2.fastq.gz,S1_L002_R2.fastq.gz"
    assert batch_a.parameters == {
        "profile": "docker",
        "params": {"threads": 8, "memory": "8G", "mode": "fast"},
    }
    assert batch_b.parameters == {
        "profile": "cluster",
        "params": {"threads": 8, "memory": "8G"},
    }


def test_analysis_trigger_multi_pipeline_returns_400_when_row_pipeline_id_missing(tmp_path):
    storage_a = _prepare_pipeline_storage(tmp_path / "pipeline_storage_a")
    pipeline_a = _create_pipeline("trigger_multi_missing_row", storage_path=storage_a, abbreviation="M1")
    _set_license_balance(pipeline_a, balance=10)

    client = _auth_client(email="analysis.trigger.multi.missing.row@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "pipeline_id\tsample_id\tfastq_1\tfastq_2\n"
            "\tS1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "sample_file": upload,
            "output_dir": str(tmp_path / "outputs"),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({}),
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert response.data["detail"] == "pipeline_id is required for each sample row."


def test_analysis_trigger_multi_pipeline_returns_400_for_unknown_pipeline_id_in_file(tmp_path):
    client = _auth_client(email="analysis.trigger.multi.unknown.pipeline@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "pipeline_id\tsample_id\tfastq_1\tfastq_2\n"
            "unknown_pipeline\tS1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "sample_file": upload,
            "output_dir": str(tmp_path / "outputs"),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({}),
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert response.data["detail"] == "Invalid pipeline_id values in sample file: unknown_pipeline."


def test_analysis_trigger_multi_pipeline_precheck_is_all_or_nothing_on_license(tmp_path):
    storage_a = _prepare_pipeline_storage(tmp_path / "pipeline_storage_a")
    storage_b = _prepare_pipeline_storage(tmp_path / "pipeline_storage_b")
    pipeline_a = _create_pipeline("trigger_multi_license_a", storage_path=storage_a, abbreviation="L1")
    pipeline_b = _create_pipeline("trigger_multi_license_b", storage_path=storage_b, abbreviation="L2")
    _set_license_balance(pipeline_a, balance=10)
    _set_license_balance(pipeline_b, balance=0)

    client = _auth_client(email="analysis.trigger.multi.license@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "pipeline_id\tsample_id\tfastq_1\tfastq_2\n"
            "trigger_multi_license_a\tS1\tS1_L001_R1.fastq.gz\t\n"
            "trigger_multi_license_b\tS2\tS2_L001_R1.fastq.gz\t\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    output_root = tmp_path / "outputs"
    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "sample_file": upload,
            "output_dir": str(output_root),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({}),
        },
        format="multipart",
    )

    assert response.status_code == 402
    assert response.data["detail"] == "Insufficient license balance. Available: 0, required: 1."

    batch_model = apps.get_model("analysis", "Batch")
    sample_model = apps.get_model("analysis", "Sample")
    assert batch_model.objects.count() == 0
    assert sample_model.objects.count() == 0
    assert not output_root.exists()


def test_analysis_trigger_multi_pipeline_requires_pipeline_id_header(tmp_path):
    storage_a = _prepare_pipeline_storage(tmp_path / "pipeline_storage_a")
    pipeline_a = _create_pipeline("trigger_multi_missing_header", storage_path=storage_a, abbreviation="H1")
    _set_license_balance(pipeline_a, balance=10)

    client = _auth_client(email="analysis.trigger.multi.missing.header@example.com")
    upload = SimpleUploadedFile(
        "samples.tsv",
        (
            "sample_id\tfastq_1\tfastq_2\n"
            "S1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
        ).encode("utf-8"),
        content_type="text/tab-separated-values",
    )

    response = client.post(
        "/api/v1/analysis/trigger/",
        {
            "sample_file": upload,
            "output_dir": str(tmp_path / "outputs"),
            "sif_path": "/data/images/mngs.sif",
            "params": json.dumps({}),
        },
        format="multipart",
    )

    assert response.status_code == 400
    assert response.data["detail"] == "Missing required columns: pipeline_id"
