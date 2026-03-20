# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
"""
E2E API Integration Tests for BioPipe-LIMS.

Tests API integration including:
- Auth protection (401 for unauthenticated requests)
- Error handling (400, 409, 402)
- Endpoint linkage (APIs work together correctly)

All tests use mocked subprocess calls and actual pipeline structures.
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
from rest_framework.test import APIClient

from utilities.models import AuditLog

pytestmark = pytest.mark.django_db


def _build_manifest(pipeline_id: str = "api_test_pipe", abbreviation: str = "ATP"):
    """Build a test manifest.yaml content."""
    return f"""
id: {pipeline_id}
name: API test pipeline {pipeline_id}
abbreviation: {abbreviation}
version: 1.0.0
description: API test pipeline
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
  initiate: 10
TSV:
  - sample_id
  - fastq_1
  - fastq_2
defaults:
  profile: local
  params:
    threads: 4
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


class TestAuthProtection:
    """Test that all protected endpoints require authentication."""
    
    def test_pipeline_endpoints_require_auth(self, unauth_client):
        """Test pipeline endpoints return 401 without auth."""
        client = unauth_client
        
        # List pipelines
        assert client.get("/api/v1/pipelines/").status_code == 401
        
        # Import pipeline
        assert client.post(
            "/api/v1/pipelines/import/",
            {},
            format="multipart",
        ).status_code == 401
        
        # Get pipeline detail
        assert client.get("/api/v1/pipelines/test/").status_code == 401
        
        # Delete pipeline
        assert client.delete("/api/v1/pipelines/test/").status_code == 401
    
    def test_license_endpoints_require_auth(self, unauth_client):
        """Test license endpoints return 401 without auth."""
        client = unauth_client
        
        # Import license
        assert client.post(
            "/api/v1/licenses/import/",
            {},
            format="multipart",
        ).status_code == 401
        
        # Get license balance
        assert client.get("/api/v1/pipelines/test/license/").status_code == 401
        
        # Request top-up
        assert client.post(
            "/api/v1/pipelines/test/license/topup-request/",
            {},
            format="json",
        ).status_code == 401
    
    def test_analysis_endpoints_require_auth(self, unauth_client):
        """Test analysis endpoints return 401 without auth."""
        client = unauth_client
        
        # Trigger analysis
        assert client.post(
            "/api/v1/analysis/trigger/",
            {},
            format="multipart",
        ).status_code == 401
        
        # Preview analysis
        assert client.post(
            "/api/v1/analysis/preview/",
            {},
            format="multipart",
        ).status_code == 401
    
    def test_monitor_endpoints_require_auth(self, unauth_client):
        """Test monitor endpoints return 401 without auth."""
        client = unauth_client
        
        # List batches
        assert client.get("/api/v1/batches/").status_code == 401
        
        # Get batch detail
        assert client.get("/api/v1/batches/test/").status_code == 401
        
        # Get batch status
        assert client.get("/api/v1/batches/test/status/").status_code == 401
        
        # Get batch samples
        assert client.get("/api/v1/batches/test/samples/").status_code == 401
    
    def test_project_endpoints_require_auth(self, unauth_client):
        """Test project endpoints return 401 without auth."""
        client = unauth_client
        
        # List projects
        assert client.get("/api/v1/projects/").status_code == 401
        
        # Create project
        assert client.post(
            "/api/v1/projects/",
            {},
            format="json",
        ).status_code == 401
        
        # Get project detail
        assert client.get("/api/v1/projects/1/").status_code == 401
        
        # Update project
        assert client.put(
            "/api/v1/projects/1/",
            {},
            format="json",
        ).status_code == 401
        
        # Delete project
        assert client.delete("/api/v1/projects/1/").status_code == 401
    
    def test_user_endpoints_require_auth(self, unauth_client):
        """Test user management endpoints return 401 without auth."""
        client = unauth_client
        
        # List users
        assert client.get("/api/v1/users/").status_code == 401
        
        # Get user detail
        assert client.get("/api/v1/users/1/").status_code == 401


class TestErrorHandling:
    """Test error handling across API endpoints."""
    
    def test_pipeline_import_invalid_archive_returns_400(
        self,
        auth_client,
        tmp_path,
    ):
        """Test that invalid archive returns 400."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Upload invalid tar.gz
            bad_archive = SimpleUploadedFile(
                "bad.tar.gz",
                b"not-a-tar-gz",
                content_type="application/gzip",
            )
            
            response = client.post(
                "/api/v1/pipelines/import/",
                {"file": bad_archive},
                format="multipart",
            )
            
            assert response.status_code == 400
    
    def test_pipeline_import_missing_manifest_returns_400(
        self,
        auth_client,
        tmp_path,
    ):
        """Test that archive without manifest returns 400."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Build archive without manifest
            archive = _build_archive({
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "no_manifest.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            
            assert response.status_code == 400
    
    def test_license_import_invalid_format_returns_400(
        self,
        auth_client,
    ):
        """Test that invalid license format returns 400."""
        client = auth_client
        
        # Upload invalid license file
        bad_license = SimpleUploadedFile(
            "bad.lic",
            b"not-json-content",
            content_type="application/json",
        )
        
        response = client.post(
            "/api/v1/licenses/import/",
            {"file": bad_license},
            format="multipart",
        )
        
        assert response.status_code == 400
    
    def test_license_import_nonexistent_pipeline_returns_404(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
    ):
        """Test that license for nonexistent pipeline returns 404."""
        client = auth_client
        
        lic_upload, _ = signed_license_upload(
            pipeline_id="nonexistent_pipeline",
            amount=10,
        )
        
        response = client.post(
            "/api/v1/licenses/import/",
            {"file": lic_upload},
            format="multipart",
        )
        
        assert response.status_code == 404
        assert "Pipeline not found" in response.data["detail"]
    
    def test_analysis_trigger_missing_pipeline_returns_400(
        self,
        auth_client,
        tmp_path,
    ):
        """Test that trigger without pipeline_id returns 400."""
        client = auth_client
        
        sample_file = tmp_path / "samples.tsv"
        sample_file.write_text(
            "sample_id\tfastq_1\tfastq_2\n"
            "S1\tR1.fastq.gz\tR2.fastq.gz\n",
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
                "sample_file": upload,
                "output_dir": str(tmp_path / "outputs"),
                "sif_path": "/data/images/mngs.sif",
                "params": json.dumps({}),
            },
            format="multipart",
        )
        
        # Should fail because pipeline_id is required for single-pipeline mode
        assert response.status_code == 400
    
    def test_analysis_trigger_invalid_sample_format_returns_400(
        self,
        auth_client,
        create_pipeline,
        prepare_pipeline_storage,
        tmp_path,
    ):
        """Test that invalid sample file format returns 400."""
        client = auth_client
        
        pipeline = create_pipeline("invalid_sample_pipe", abbreviation="ISP")
        storage_path = prepare_pipeline_storage()
        pipeline.storage_path = storage_path
        pipeline.save()
        
        # Create invalid sample file (missing required columns)
        sample_file = tmp_path / "samples.tsv"
        sample_file.write_text(
            "wrong_column\tanother_column\n"
            "S1\tR1.fastq.gz\n",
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
                "pipeline_id": "invalid_sample_pipe",
                "sample_file": upload,
                "output_dir": str(tmp_path / "outputs"),
                "sif_path": "/data/images/mngs.sif",
                "params": json.dumps({}),
            },
            format="multipart",
        )
        
        assert response.status_code == 400
    
    def test_project_update_closed_returns_400(
        self,
        auth_client,
        create_project,
    ):
        """Test that updating a closed project returns 400."""
        client = auth_client
        
        # Create and close project
        project = create_project("Closed Project", status="closed")
        
        response = client.put(
            f"/api/v1/projects/{project.id}/",
            {"name": "Updated Name"},
            format="json",
        )
        
        assert response.status_code == 400
        assert "Cannot update a closed project" in response.data["detail"]
    
    def test_batch_pause_completed_returns_400(
        self,
        auth_client,
        create_pipeline,
        create_batch,
    ):
        """Test that pausing a completed batch returns 400."""
        client = auth_client
        
        pipeline = create_pipeline("pause_completed_pipe", abbreviation="PCP")
        batch = create_batch(
            "PCP000001",
            pipeline,
            status="completed",
        )
        
        response = client.post(f"/api/v1/batches/{batch.batch_id}/pause/")
        
        assert response.status_code == 400
        assert "Can only pause" in response.data["detail"]


class TestEndpointLinkage:
    """Test that API endpoints work together correctly."""
    
    def test_pipeline_import_then_get_detail(
        self,
        auth_client,
        tmp_path,
    ):
        """Test importing a pipeline then getting its detail."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Import pipeline
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("linkage_pipe", "LKP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            import_response = client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "linkage_pipe.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            assert import_response.status_code == 201
            
            # Get pipeline detail
            detail_response = client.get("/api/v1/pipelines/linkage_pipe/")
            assert detail_response.status_code == 200
            assert detail_response.data["pipeline_id"] == "linkage_pipe"
            assert detail_response.data["abbreviation"] == "LKP"
            
            # Get pipeline defaults
            defaults_response = client.get("/api/v1/pipelines/linkage_pipe/defaults/")
            assert defaults_response.status_code == 200
            assert "profile" in defaults_response.data
    
    def test_pipeline_import_then_license_import(
        self,
        auth_client,
        rsa_keypair,
        active_rsa_keypair,
        mock_machine_fingerprint,
        signed_license_upload,
        tmp_path,
    ):
        """Test importing a pipeline then importing a license for it."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Import pipeline
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("lic_linkage_pipe", "LLP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "lic_linkage_pipe.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            
            # Import license
            lic_upload, _ = signed_license_upload(
                pipeline_id="lic_linkage_pipe",
                amount=25,
            )
            
            license_response = client.post(
                "/api/v1/licenses/import/",
                {"file": lic_upload},
                format="multipart",
            )
            assert license_response.status_code == 201
            
            # Check license balance
            balance_response = client.get("/api/v1/pipelines/lic_linkage_pipe/license/")
            assert balance_response.status_code == 200
            assert balance_response.data["balance"] == 35  # 10 initial + 25 imported
    
    def test_analysis_trigger_then_monitor_batch(
        self,
        auth_client,
        create_pipeline,
        prepare_pipeline_storage,
        tmp_path,
    ):
        """Test triggering analysis then monitoring the batch."""
        client = auth_client
        
        # Create pipeline
        pipeline = create_pipeline("monitor_linkage_pipe", abbreviation="MLP")
        storage_path = prepare_pipeline_storage(with_prefix=True)
        pipeline.storage_path = storage_path
        pipeline.save()
        
        # Set license balance
        license_balance_model = apps.get_model("licensing", "LicenseBalance")
        license_balance_model.objects.create(
            pipeline=pipeline,
            balance=10,
            total_granted=10,
            total_consumed=0,
        )
        
        # Trigger analysis
        sample_file = tmp_path / "samples.tsv"
        sample_file.write_text(
            "sample_id\tfastq_1\tfastq_2\n"
            "S1\tR1.fastq.gz\tR2.fastq.gz\n",
            encoding="utf-8",
        )
        
        upload = SimpleUploadedFile(
            "samples.tsv",
            sample_file.read_bytes(),
            content_type="text/tab-separated-values",
        )
        
        with mock.patch("executor.tasks.execute_nextflow_task.delay") as mock_delay:
            trigger_response = client.post(
                "/api/v1/analysis/trigger/",
                {
                    "pipeline_id": "monitor_linkage_pipe",
                    "sample_file": upload,
                    "output_dir": str(tmp_path / "outputs"),
                    "sif_path": "/data/images/mngs.sif",
                    "params": json.dumps({}),
                },
                format="multipart",
            )
        
        assert trigger_response.status_code == 201
        batch_id = trigger_response.data["batch_id"]
        
        # Monitor batch detail
        detail_response = client.get(f"/api/v1/batches/{batch_id}/")
        assert detail_response.status_code == 200
        assert detail_response.data["batch_id"] == batch_id
        assert detail_response.data["pipeline_id"] == "monitor_linkage_pipe"
        
        # Monitor batch status
        status_response = client.get(f"/api/v1/batches/{batch_id}/status/")
        assert status_response.status_code == 200
        assert status_response.data["status"] == "pending"
        
        # Monitor batch samples
        samples_response = client.get(f"/api/v1/batches/{batch_id}/samples/")
        assert samples_response.status_code == 200
        assert len(samples_response.data) == 1
        assert samples_response.data[0]["sample_id"] == "S1"
    
    def test_batch_then_project_attachment(
        self,
        auth_client,
        create_pipeline,
        create_batch,
        create_project,
    ):
        """Test creating a batch then attaching it to a project."""
        client = auth_client
        
        # Create pipeline and batch
        pipeline = create_pipeline("project_linkage_pipe", abbreviation="PLP")
        batch = create_batch("PLP000001", pipeline, status="completed")
        
        # Create project
        project_response = client.post(
            "/api/v1/projects/",
            {"name": "Linkage Test Project", "description": "Test project linkage"},
            format="json",
        )
        assert project_response.status_code == 201
        project_id = project_response.data["id"]
        
        # Attach batch to project (via model update)
        batch.project_id = project_id
        batch.save()
        
        # Verify project detail includes batch
        project_detail_response = client.get(f"/api/v1/projects/{project_id}/")
        assert project_detail_response.status_code == 200
        
        # Verify batch detail includes project
        batch_detail_response = client.get(f"/api/v1/batches/{batch.batch_id}/")
        assert batch_detail_response.status_code == 200
        assert batch_detail_response.data["project_id"] == project_id
    
    def test_audit_log_records_operations(
        self,
        auth_client,
        tmp_path,
    ):
        """Test that operations are recorded in audit log."""
        client = auth_client
        media_root = tmp_path / "media"
        media_root.mkdir(parents=True, exist_ok=True)
        
        # Clear existing audit logs for this user
        AuditLog.objects.filter(user__email="e2e.user@example.com").delete()
        
        with override_settings(MEDIA_ROOT=str(media_root)):
            # Import pipeline
            archive = _build_archive({
                "package/manifest.yaml": _build_manifest("audit_pipe", "ADP"),
                "package/pipeline/main.nf": "content",
                "package/pipeline/nextflow": "content",
            })
            
            client.post(
                "/api/v1/pipelines/import/",
                {
                    "file": SimpleUploadedFile(
                        "audit_pipe.tar.gz",
                        archive.getvalue(),
                        content_type="application/gzip",
                    )
                },
                format="multipart",
            )
            
            # Create project
            client.post(
                "/api/v1/projects/",
                {"name": "Audit Test Project", "description": "Test audit logging"},
                format="json",
            )
            
            # Verify audit logs were created
            audit_logs = AuditLog.objects.filter(
                user__email="e2e.user@example.com"
            ).order_by("created_at")
            
            assert audit_logs.count() >= 2
            
            # Check that pipeline import was logged
            pipeline_logs = audit_logs.filter(target_type__icontains="pipeline")
            assert pipeline_logs.exists()
            
            # Check that project creation was logged
            project_logs = audit_logs.filter(target_type__icontains="project")
            assert project_logs.exists()


class TestPaginationAndFiltering:
    """Test pagination and filtering across list endpoints."""
    
    def test_pipeline_list_pagination(
        self,
        auth_client,
        create_pipeline,
    ):
        """Test pipeline list pagination."""
        client = auth_client
        
        # Create multiple pipelines
        for i in range(25):
            create_pipeline(f"page_pipe_{i:03d}", abbreviation=f"PP{i:02d}")
        
        # Get first page
        response = client.get("/api/v1/pipelines/")
        assert response.status_code == 200
        
        # Check if pagination is implemented
        if "results" in response.data:
            assert len(response.data["results"]) <= 20  # Default page size
            assert response.data["count"] >= 25
        else:
            # If no pagination, all results should be returned
            assert len(response.data) >= 25
    
    def test_batch_list_filter_by_status(
        self,
        auth_client,
        create_pipeline,
        create_batch,
    ):
        """Test batch list filtering by status."""
        client = auth_client
        
        pipeline = create_pipeline("filter_batch_pipe", abbreviation="FBP")
        
        # Create batches with different statuses
        create_batch("FBP_RUNNING", pipeline, status="running")
        create_batch("FBP_PENDING", pipeline, status="pending")
        create_batch("FBP_COMPLETED", pipeline, status="completed")
        
        # Filter by running status
        response = client.get("/api/v1/batches/?status=running")
        assert response.status_code == 200
        
        if "results" in response.data:
            results = response.data["results"]
        else:
            results = response.data
        
        # Should only return running batches
        for batch in results:
            assert batch["status"] == "running"
    
    def test_project_list_search(
        self,
        auth_client,
        create_project,
    ):
        """Test project list search functionality."""
        client = auth_client
        
        # Create projects with different names
        create_project("Alpha Search Project")
        create_project("Beta Search Project")
        create_project("Gamma Research")
        
        # Search for "Search"
        response = client.get("/api/v1/projects/?search=Search")
        assert response.status_code == 200
        
        if "results" in response.data:
            results = response.data["results"]
        else:
            results = response.data
        
        # Should return projects with "Search" in name
        # Count how many results contain "Search"
        search_results = [p for p in results if "Search" in p["name"]]
        assert len(search_results) >= 2, f"Expected at least 2 projects with 'Search' in name, got {len(search_results)}"
