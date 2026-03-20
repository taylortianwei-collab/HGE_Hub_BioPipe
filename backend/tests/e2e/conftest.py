# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""
E2E test fixtures for BioPipe-LIMS integration tests.

This module provides fixtures for:
- Test client with authentication
- Auth tokens for API requests
- Temporary directories for test data
- RSA keypair for license signing
- Mock machine fingerprint for deterministic tests
"""
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from licensing.crypto import generate_rsa_keypair, sign_license_data
from licensing.models import LicenseBalance, RSAKeyPair


# Test constants
TEST_MACHINE_ID = "e2e-test-machine-fingerprint"
TEST_USER_EMAIL = "e2e.user@example.com"
TEST_USER_PASSWORD = "StrongPass123!"
TEST_ADMIN_EMAIL = "e2e.admin@example.com"
TEST_ADMIN_PASSWORD = "AdminPass123!"


@pytest.fixture
def e2e_media_root(tmp_path):
    """Create a temporary media root for E2E tests."""
    media_root = tmp_path / "e2e-media"
    media_root.mkdir(parents=True, exist_ok=True)
    return str(media_root)


@pytest.fixture
def e2e_pipeline_storage(tmp_path):
    """Create a temporary pipeline storage for E2E tests."""
    storage = tmp_path / "e2e-pipeline-storage"
    storage.mkdir(parents=True, exist_ok=True)
    return str(storage)


@pytest.fixture
def rsa_keypair():
    """Generate RSA keypair for license signing."""
    private_key_pem, public_key_pem = generate_rsa_keypair()
    return {
        "private_key": private_key_pem,
        "public_key": public_key_pem,
    }


@pytest.fixture
def active_rsa_keypair(rsa_keypair):
    """Create active RSA keypair in database."""
    keypair = RSAKeyPair.objects.create(
        name="e2e-active-key",
        public_key=rsa_keypair["public_key"],
        is_active=True,
    )
    return keypair


@pytest.fixture
def test_user():
    """Create test user for E2E tests."""
    User = get_user_model()
    user, _ = User.objects.get_or_create(
        email=TEST_USER_EMAIL,
        defaults={"password": "dummy"}
    )
    user.set_password(TEST_USER_PASSWORD)
    user.save()
    return user


@pytest.fixture
def admin_user():
    """Create admin user for E2E tests."""
    User = get_user_model()
    admin, _ = User.objects.get_or_create(
        email=TEST_ADMIN_EMAIL,
        defaults={"password": "dummy", "is_staff": True, "is_superuser": True}
    )
    admin.set_password(TEST_ADMIN_PASSWORD)
    admin.is_staff = True
    admin.is_superuser = True
    admin.save()
    return admin


@pytest.fixture
def auth_client(test_user):
    """Create authenticated API client."""
    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD},
        format="json",
    )
    assert login_response.status_code == 200, f"Login failed: {login_response.data}"
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def admin_client(admin_user):
    """Create authenticated admin API client."""
    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD},
        format="json",
    )
    assert login_response.status_code == 200, f"Login failed: {login_response.data}"
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def unauth_client():
    """Create unauthenticated API client."""
    return APIClient()


@pytest.fixture
def mock_machine_fingerprint(monkeypatch):
    """Mock machine fingerprint for deterministic tests."""
    monkeypatch.setattr(
        "licensing.lic_parser.generate_machine_fingerprint",
        lambda: TEST_MACHINE_ID,
    )
    return TEST_MACHINE_ID


@pytest.fixture
def signed_license_upload(rsa_keypair, mock_machine_fingerprint):
    """Factory fixture for creating signed license uploads."""
    def _create(
        pipeline_id: str,
        amount: int,
        lic_id: str | None = None,
        expires_days: int = 365,
        machine_id: str | None = None,
    ):
        current_lic_id = lic_id or str(uuid.uuid4())
        expires_at = (datetime.now(timezone.utc) + timedelta(days=expires_days)).isoformat().replace("+00:00", "Z")
        
        payload = {
            "lic_id": current_lic_id,
            "pipeline_id": pipeline_id,
            "amount": amount,
            "machine_id": machine_id or TEST_MACHINE_ID,
            "expires_at": expires_at,
        }
        
        signature = sign_license_data(rsa_keypair["private_key"], payload)
        payload["signature"] = base64.b64encode(signature).decode("utf-8")
        
        return SimpleUploadedFile(
            f"{pipeline_id}_{current_lic_id[:8]}.lic",
            json.dumps(payload).encode("utf-8"),
            content_type="application/json",
        ), current_lic_id
    
    return _create


@pytest.fixture
def create_pipeline():
    """Factory fixture for creating pipelines."""
    def _create(
        pipeline_id: str,
        abbreviation: str | None = None,
        storage_path: str = "/tmp/test-pipeline",
        default_params: dict | None = None,
    ):
        pipeline_model = apps.get_model("pipelines", "Pipeline")
        pipeline, _ = pipeline_model.objects.get_or_create(
            pipeline_id=pipeline_id,
            defaults={
                "name": f"Pipeline {pipeline_id}",
                "abbreviation": abbreviation or pipeline_id[:10].upper(),
                "version": "1.0.0",
                "storage_path": storage_path,
                "tsv_columns": ["sample_id", "fastq_1", "fastq_2"],
                "default_params": default_params or {"profile": "docker"},
            }
        )
        return pipeline
    return _create


@pytest.fixture
def set_license_balance():
    """Factory fixture for setting license balance."""
    def _set(pipeline, balance: int):
        lic_balance, _ = LicenseBalance.objects.get_or_create(
            pipeline=pipeline,
            defaults={
                "balance": balance,
                "total_granted": balance,
                "total_consumed": 0,
            }
        )
        lic_balance.balance = balance
        lic_balance.total_granted = balance
        lic_balance.save()
        return lic_balance
    return _set


@pytest.fixture
def create_project(test_user):
    """Factory fixture for creating projects."""
    def _create(name: str, description: str = "", status: str = "active"):
        project_model = apps.get_model("projects", "Project")
        project, _ = project_model.objects.get_or_create(
            name=name,
            defaults={
                "description": description or f"Test project: {name}",
                "status": status,
                "created_by": test_user,
            }
        )
        return project
    return _create


@pytest.fixture
def create_batch(test_user):
    """Factory fixture for creating batches."""
    def _create(
        batch_id: str,
        pipeline,
        status: str = "pending",
        output_dir: str = "/tmp/test-batch",
        total_samples: int = 0,
        project=None,
    ):
        batch_model = apps.get_model("analysis", "Batch")
        batch, _ = batch_model.objects.get_or_create(
            batch_id=batch_id,
            defaults={
                "pipeline": pipeline,
                "created_by": test_user,
                "status": status,
                "output_dir": output_dir,
                "total_samples": total_samples,
                "project": project,
            }
        )
        return batch
    return _create


@pytest.fixture
def create_sample():
    """Factory fixture for creating samples."""
    def _create(batch, sample_id: str, status: str = "pending"):
        sample_model = apps.get_model("analysis", "Sample")
        sample, _ = sample_model.objects.get_or_create(
            batch=batch,
            sample_id=sample_id,
            defaults={
                "fastq_1": f"/data/fastq/{sample_id}_R1.fastq.gz",
                "fastq_2": f"/data/fastq/{sample_id}_R2.fastq.gz",
                "status": status,
                "license_deducted": status == "completed",
            }
        )
        return sample
    return _create


@pytest.fixture
def sample_tsv_file(tmp_path):
    """Factory fixture for creating sample TSV files."""
    def _create(content: str, filename: str = "samples.tsv"):
        sample_file = tmp_path / filename
        sample_file.write_text(content, encoding="utf-8")
        return SimpleUploadedFile(
            filename,
            sample_file.read_bytes(),
            content_type="text/tab-separated-values",
        )
    return _create


@pytest.fixture
def prepare_pipeline_storage(tmp_path):
    """Factory fixture for preparing pipeline storage with required files."""
    def _prepare(with_prefix: bool = False):
        storage_root = tmp_path / f"pipeline_storage_{uuid.uuid4().hex[:8]}"
        pipeline_dir = storage_root / "pipeline"
        if with_prefix:
            pipeline_dir = storage_root / "archive_prefix" / "pipeline"
        
        pipeline_dir.mkdir(parents=True, exist_ok=True)
        (pipeline_dir / "main.nf").write_text("nextflow.enable.dsl=2\n", encoding="utf-8")
        (pipeline_dir / "nextflow").write_text("#!/bin/bash\n", encoding="utf-8")
        
        return str(storage_root)
    return _prepare
