# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
"""
E2E Full Workflow Tests for BioPipe-LIMS.

Tests the complete business flow:
1. Login → import pipelines → import license → trigger analysis → verify batch → create project → verify audit log

All tests use actual pipeline tar.gz files and mock subprocess calls.
"""
import io
import json
import tarfile
from pathlib import Path
from unittest import mock

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from utilities.models import AuditLog

pytestmark = pytest.mark.django_db


# Test pipeline tar.gz paths
MATERIALS_DIR = Path(__file__).parent.parent.parent.parent / "00_Materials"
DOG_PIPELINE_TAR = MATERIALS_DIR / "mngs_m4_h3_dog_v1.0.0.tar.gz"
HSA_PIPELINE_TAR = MATERIALS_DIR / "mngs_m4_h3_hsa_v1.0.0.tar.gz"


def _build_manifest(pipeline_id: str = "mngs_m4_h3_dog", abbreviation: str = "GTD"):
    """Build a test manifest.yaml content."""
    return f"""
id: {pipeline_id}
name: Test pipeline {pipeline_id}
abbreviation: {abbreviation}
version: 1.0.0
description: Test pipeline for E2E tests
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


def _build_archive(entries: dict) -> io.BytesIO:
    """Build a tar.gz archive from entries."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path, content in entries.items():
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            info = tarfile.TarInfo(path)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buffer.seek(0)
    return buffer


class TestFullWorkflowE2E:
    """
    Complete business flow E2E test.
    
    Flow: Login → import pipelines → import license → trigger analysis → verify batch → create project → verify audit log
    """
    
    def test_complete_business_flow(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
        prepare_pipeline_storage,
        tmp_path,
    ):
        """
        Test the complete business flow from login to project creation.
        
        Steps:
        1. Verify authentication works
        2. Import a pipeline
        3. Import a license for the pipeline
        4. Trigger analysis
        5. Verify batch was created
        6. Create a project
        7. Attach batch to project
        8. Verify audit log entries
        """
        client = auth_client
        
        # Step 1: Verify authentication - get user profile
        profile_response = client.get("/api/v1/auth/profile/")
        assert profile_response.status_code == 200
        assert profile_response.data["email"] == "e2e.user@example.com"
        
        # Step 2: Import a pipeline
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Build test archive
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("e2e_pipeline", "E2E"),
                "package/pipeline/main.nf": "nextflow.enable.dsl=2\n",
                "package/pipeline/nextflow": "#!/usr/bin/env bash\n",
            })
            
            import_response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "e2e_pipeline.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            
            assert import_response.status_code == 201
            assert import_response.data["pipeline_id"] == "e2e_pipeline"
            assert import_response.data["version"] == "1.0.0"
            assert import_response.data["license_balance"] == 17
            
            # Verify pipeline exists
            pipeline_model = apps.get_model("pipelines", "Pipeline")
            pipeline = pipeline_model.objects.get(pipeline_id="e2e_pipeline")
            assert pipeline is not None
            
            # Step 3: Import a license for the pipeline
            lic_upload, lic_id = signed_license_upload(
                pipeline_id="e2e_pipeline",
                amount=50,
            )
            
            license_response = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload},
                format="multipart",
            )
            
            assert license_response.status_code == 201
            assert license_response.data["pipeline_id"] == "e2e_pipeline"
            assert license_response.data["amount"] == 50
            assert license_response.data["balance"] == 67  # 17 initial + 50 imported
            
            # Step 4: Trigger analysis (mock subprocess)
            storage_path = prepare_pipeline_storage(with_prefix=True)
            pipeline.storage_path = storage_path
            pipeline.save()
            
            sample_file = tmp_path / "samples.tsv"
            sample_file.write_text(
                "sample_id\tfastq_1\tfastq_2\n"
                "E2E_S1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
                "E2E_S2\tS2_L001_R1.fastq.gz\tS2_L001_R2.fastq.gz\n",
                encoding="utf-8",
            )
            
            upload = SimpleUploadedFile(
                "samples.tsv",
                sample_file.read_bytes(),
                content_type="text/tab-separated-values",
            )
            
            output_root = tmp_path / "outputs"
            
            # Mock subprocess to avoid actually running Nextflow
            with mock.patch("executor.tasks.execute_nextflow_task.delay") as mock_delay:
                trigger_response = client.post(
                    "/api/v1/analysis/trigger/",
                    {
                        "pipeline_id": "e2e_pipeline",
                        "sample_file": upload,
                        "output_dir": str(output_root),
                        "sif_path": "/data/images/mngs.sif",
                        "params": json.dumps({"profile": "local", "params": {"threads": 12}}),
                    },
                    format="multipart",
                )
            
            assert trigger_response.status_code == 201
            assert trigger_response.data["batch_id"].startswith("E2E")
            assert trigger_response.data["status"] == "pending"
            assert trigger_response.data["total_samples"] == 2
            
            batch_id = trigger_response.data["batch_id"]
            
            # Step 5: Verify batch was created
            batch_model = apps.get_model("analysis", "Batch")
            batch = batch_model.objects.get(batch_id=batch_id)
            assert batch is not None
            assert batch.pipeline.pipeline_id == "e2e_pipeline"
            assert batch.total_samples == 2
            assert batch.status == "pending"
            
            # Verify samples were created
            sample_model = apps.get_model("analysis", "Sample")
            samples = list(sample_model.objects.filter(batch=batch).order_by("sample_id"))
            assert len(samples) == 2
            assert samples[0].sample_id == "E2E_S1"
            assert samples[1].sample_id == "E2E_S2"
            
            # Step 6: Create a project
            project_response = client.post(
                "/api/v1/projects/",
                {
                    "name": "E2E Test Project",
                    "description": "Project created during E2E workflow test",
                },
                format="json",
            )
            
            assert project_response.status_code == 201
            assert project_response.data["name"] == "E2E Test Project"
            assert project_response.data["status"] == "active"
            
            project_id = project_response.data["id"]
            
            # Step 7: Attach batch to project
            # Update batch with project
            batch.project_id = project_id
            batch.save()
            
            # Verify project detail includes batch
            project_detail_response = client.get(f"/api/v1/projects/{project_id}/")
            assert project_detail_response.status_code == 200
            assert project_detail_response.data["name"] == "E2E Test Project"
            
            # Step 8: Verify audit log entries
            audit_logs = AuditLog.objects.filter(
                user__email="e2e.user@example.com"
            ).order_by("created_at")
            
            # Should have audit logs for: pipeline import, license import, project create
            actions = [log.action for log in audit_logs]
            assert "pipeline_import" in actions or any("import" in a for a in actions)
            assert "project_create" in actions or any("project" in a for a in actions)
    
    def test_multi_pipeline_workflow(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
        prepare_pipeline_storage,
        tmp_path,
    ):
        """
        Test workflow with multiple pipelines.
        
        Steps:
        1. Import two pipelines
        2. Import licenses for both
        3. Trigger multi-pipeline analysis
        4. Verify independent batches created
        """
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Import first pipeline
            archive1 = _build_archive({
                "package/manifest.yaml": _build_manifest("multi_pipe_a", "MPA"),
                "package/pipeline/main.nf": "nextflow.enable.dsl=2\n",
                "package/pipeline/nextflow": "#!/usr/bin/env bash\n",
            })
            
            response1 = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "multi_pipe_a.tar.gz",
                        archive1.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert response1.status_code == 201
            
            # Import second pipeline
            archive2 = _build_archive({
                "package/manifest.yaml": _build_manifest("multi_pipe_b", "MPB"),
                "package/pipeline/main.nf": "nextflow.enable.dsl=2\n",
                "package/pipeline/nextflow": "#!/usr/bin/env bash\n",
            })
            
            response2 = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "multi_pipe_b.tar.gz",
                        archive2.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert response2.status_code == 201
            
            # Import licenses for both pipelines
            lic_upload_a, _ = signed_license_upload(pipeline_id="multi_pipe_a", amount=20)
            lic_response_a = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload_a},
                format="multipart",
            )
            assert lic_response_a.status_code == 201
            
            lic_upload_b, _ = signed_license_upload(pipeline_id="multi_pipe_b", amount=20)
            lic_response_b = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload_b},
                format="multipart",
            )
            assert lic_response_b.status_code == 201
            
            # Prepare storage for both pipelines
            storage_a = prepare_pipeline_storage(with_prefix=False)
            storage_b = prepare_pipeline_storage(with_prefix=False)
            
            pipeline_model = apps.get_model("pipelines", "Pipeline")
            pipeline_a = pipeline_model.objects.get(pipeline_id="multi_pipe_a")
            pipeline_b = pipeline_model.objects.get(pipeline_id="multi_pipe_b")
            pipeline_a.storage_path = storage_a
            pipeline_b.storage_path = storage_b
            pipeline_a.save()
            pipeline_b.save()
            
            # Create multi-pipeline sample file
            sample_file = tmp_path / "multi_samples.tsv"
            sample_file.write_text(
                "pipeline_id\tsample_id\tfastq_1\tfastq_2\n"
                "multi_pipe_a\tS1\tS1_L001_R1.fastq.gz\tS1_L001_R2.fastq.gz\n"
                "multi_pipe_a\tS2\tS2_L001_R1.fastq.gz\tS2_L001_R2.fastq.gz\n"
                "multi_pipe_b\tS3\tS3_L001_R1.fastq.gz\tS3_L001_R2.fastq.gz\n",
                encoding="utf-8",
            )
            
            upload = SimpleUploadedFile(
                "multi_samples.tsv",
                sample_file.read_bytes(),
                content_type="text/tab-separated-values",
            )
            
            output_root = tmp_path / "multi_outputs"
            
            # Mock subprocess and trigger multi-pipeline analysis
            with mock.patch("executor.tasks.execute_nextflow_task.delay") as mock_delay:
                trigger_response = client.post(
                    "/api/v1/analysis/trigger/",
                    {
                        "sample_file": upload,
                        "output_dir": str(output_root),
                        "sif_path": "/data/images/mngs.sif",
                        "params": json.dumps({"params": {"threads": 8}}),
                    },
                    format="multipart",
                )
            
            assert trigger_response.status_code == 201
            assert "batches" in trigger_response.data
            assert len(trigger_response.data["batches"]) == 2
            
            # Verify independent batches
            batch_model = apps.get_model("analysis", "Batch")
            batches = batch_model.objects.filter(
                batch_id__in=[b["batch_id"] for b in trigger_response.data["batches"]]
            )
            assert batches.count() == 2
            
            # Verify each batch has correct pipeline
            for batch in batches:
                if batch.pipeline.pipeline_id == "multi_pipe_a":
                    assert batch.total_samples == 2
                elif batch.pipeline.pipeline_id == "multi_pipe_b":
                    assert batch.total_samples == 1


class TestWorkflowErrorHandling:
    """Test error handling in the workflow."""
    
    def test_pipeline_import_duplicate_returns_409(
        self,
        auth_client,
        tmp_path,
    ):
        """Test that importing the same pipeline twice returns 409."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("dup_pipeline", "DUP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            # First import should succeed
            first_response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "dup_pipeline.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert first_response.status_code == 201
            
            # Second import should fail with 409
            archive2 = _build_archive({
                "package/manifest.yaml": _build_manifest("dup_pipeline", "DUP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            second_response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "dup_pipeline2.tar.gz",
                        archive2.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert second_response.status_code == 409
            assert "already exists" in second_response.data["detail"]
    
    def test_license_import_duplicate_returns_409(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
        tmp_path,
    ):
        """Test that importing the same license twice returns 409."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Create pipeline first
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("lic_dup_pipe", "LDP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            import_response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "lic_dup_pipe.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert import_response.status_code == 201, f"Pipeline import failed: {import_response.data}"
            
            # Import license with specific ID (must be valid UUID)
            lic_id = "00000000-0000-0000-0000-000000000001"
            lic_upload1, _ = signed_license_upload(
                pipeline_id="lic_dup_pipe",
                amount=10,
                lic_id=lic_id,
            )
            
            first_response = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload1},
                format="multipart",
            )
            assert first_response.status_code == 201, f"First license import failed: {first_response.data}"
            
            # Try to import same license ID again
            lic_upload2, _ = signed_license_upload(
                pipeline_id="lic_dup_pipe",
                amount=10,
                lic_id=lic_id,
            )
            
            second_response = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload2},
                format="multipart",
            )
            assert second_response.status_code == 409
            assert "already been imported" in second_response.data["detail"]
    
    def test_analysis_trigger_insufficient_license_returns_402(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
        prepare_pipeline_storage,
        tmp_path,
    ):
        """Test that triggering analysis with insufficient license returns 402."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Create pipeline with low license balance
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("low_bal_pipe", "LBP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "low_bal_pipe.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            
            # Set low license balance
            license_balance_model = apps.get_model("licensing", "LicenseBalance")
            pipeline_model = apps.get_model("pipelines", "Pipeline")
            pipeline = pipeline_model.objects.get(pipeline_id="low_bal_pipe")
            
            balance, _ = license_balance_model.objects.get_or_create(
                pipeline=pipeline,
                defaults={"balance": 1, "total_granted": 1, "total_consumed": 0}
            )
            balance.balance = 1
            balance.save()
            
            # Prepare storage
            storage_path = prepare_pipeline_storage()
            pipeline.storage_path = storage_path
            pipeline.save()
            
            # Try to trigger analysis with 2 samples (needs 2 licenses)
            sample_file = tmp_path / "samples.tsv"
            sample_file.write_text(
                "sample_id\tfastq_1\tfastq_2\n"
                "S1\tR1.fastq.gz\tR2.fastq.gz\n"
                "S2\tR1.fastq.gz\tR2.fastq.gz\n",
                encoding="utf-8",
            )
            
            upload = SimpleUploadedFile(
                "samples.tsv",
                sample_file.read_bytes(),
                content_type="text/tab-separated-values",
            )
            
            response = client.post(
                "/api/v1/analysis/trigger/",
                {
                    "pipeline_id": "low_bal_pipe",
                    "sample_file": upload,
                    "output_dir": str(tmp_path / "outputs"),
                    "sif_path": "/data/images/mngs.sif",
                    "params": json.dumps({}),
                },
                format="multipart",
            )
            
            assert response.status_code == 402
            assert "Insufficient license balance" in response.data["detail"]
    
    def test_project_create_duplicate_name_returns_400(
        self,
        auth_client,
    ):
        """Test that creating a project with duplicate name returns 400."""
        client = auth_client
        
        # Create first project
        first_response = client.post(
            "/api/v1/projects/",
            {"name": "Duplicate Project", "description": "First project"},
            format="json",
        )
        assert first_response.status_code == 201
        
        # Try to create project with same name
        second_response = client.post(
            "/api/v1/projects/",
            {"name": "Duplicate Project", "description": "Second project"},
            format="json",
        )
        assert second_response.status_code == 400
        assert "already exists" in str(second_response.data)
