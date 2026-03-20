#!/usr/bin/env python3
"""
Seed test data for E2E integration tests.

This script:
1. Seeds test data using actual pipeline tar.gz files
2. Creates test users
3. Creates test projects
4. Generates test .lic files

Usage:
    python scripts/seed_test_data.py
"""
import base64
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Add backend to path for Django imports
BACKEND_DIR = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

# Configure Django settings before importing Django modules
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "biopipe.test_settings")

import django
django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from licensing.crypto import generate_rsa_keypair, sign_license_data
from licensing.models import LicenseBalance, RSAKeyPair
from pipelines.models import Pipeline
from projects.models import Project
from analysis.models import Batch, Sample

# Test data paths
MATERIALS_DIR = Path(__file__).parent.parent / "00_Materials"
DOG_PIPELINE_TAR = MATERIALS_DIR / "mngs_m4_h3_dog_v1.0.0.tar.gz"
HSA_PIPELINE_TAR = MATERIALS_DIR / "mngs_m4_h3_hsa_v1.0.0.tar.gz"

# Test constants
TEST_MACHINE_ID = "test-machine-e2e"
TEST_USER_EMAIL = "e2e.test@example.com"
TEST_USER_PASSWORD = "StrongPass123!"
TEST_ADMIN_EMAIL = "e2e.admin@example.com"
TEST_ADMIN_PASSWORD = "AdminPass123!"


def create_test_users():
    """Create test users for E2E tests."""
    User = get_user_model()
    
    # Create regular test user
    user, created = User.objects.get_or_create(
        email=TEST_USER_EMAIL,
        defaults={"password": "dummy"}
    )
    user.set_password(TEST_USER_PASSWORD)
    user.save()
    print(f"{'Created' if created else 'Updated'} test user: {TEST_USER_EMAIL}")
    
    # Create admin test user
    admin, created = User.objects.get_or_create(
        email=TEST_ADMIN_EMAIL,
        defaults={"password": "dummy", "is_staff": True, "is_superuser": True}
    )
    admin.set_password(TEST_ADMIN_PASSWORD)
    admin.is_staff = True
    admin.is_superuser = True
    admin.save()
    print(f"{'Created' if created else 'Updated'} admin user: {TEST_ADMIN_EMAIL}")
    
    return user, admin


def create_rsa_keypair():
    """Create RSA keypair for license signing."""
    private_key_pem, public_key_pem = generate_rsa_keypair()
    
    # Create or update active RSA keypair
    keypair, created = RSAKeyPair.objects.get_or_create(
        name="e2e-test-key",
        defaults={
            "public_key": public_key_pem,
            "is_active": True,
        }
    )
    
    if not created:
        keypair.public_key = public_key_pem
        keypair.is_active = True
        keypair.save()
    
    print(f"{'Created' if created else 'Updated'} RSA keypair: e2e-test-key")
    return private_key_pem, public_key_pem


def import_pipeline_from_tar(tar_path: Path, user):
    """Import a pipeline from a tar.gz file."""
    from pipelines.services import PipelineService
    
    if not tar_path.exists():
        print(f"Warning: Pipeline tar not found: {tar_path}")
        return None
    
    # Read tar file
    with open(tar_path, "rb") as f:
        tar_content = f.read()
    
    # Create upload file
    upload = SimpleUploadedFile(
        name=tar_path.name,
        content=tar_content,
        content_type="application/gzip"
    )
    
    # Import pipeline
    service = PipelineService()
    try:
        pipeline = service.import_pipeline(upload, imported_by=user)
        print(f"Imported pipeline: {pipeline.pipeline_id} v{pipeline.version}")
        return pipeline
    except Exception as e:
        print(f"Failed to import {tar_path.name}: {e}")
        # Try to get existing pipeline
        pipeline_id = tar_path.stem.rsplit("_v", 1)[0]
        pipeline = Pipeline.objects.filter(pipeline_id=pipeline_id).first()
        if pipeline:
            print(f"Using existing pipeline: {pipeline.pipeline_id}")
            return pipeline
        return None


def generate_license_file(
    private_key_pem: str,
    pipeline_id: str,
    amount: int,
    output_dir: Path,
    lic_id: str | None = None,
    expires_days: int = 365,
):
    """Generate a test .lic file."""
    current_lic_id = lic_id or str(uuid.uuid4())
    expires_at = (datetime.now(timezone.utc) + timedelta(days=expires_days)).isoformat().replace("+00:00", "Z")
    
    payload = {
        "lic_id": current_lic_id,
        "pipeline_id": pipeline_id,
        "amount": amount,
        "machine_id": TEST_MACHINE_ID,
        "expires_at": expires_at,
    }
    
    # Sign the payload
    signature = sign_license_data(private_key_pem, payload)
    payload["signature"] = base64.b64encode(signature).decode("utf-8")
    
    # Write license file
    output_dir.mkdir(parents=True, exist_ok=True)
    lic_file = output_dir / f"{pipeline_id}_{current_lic_id[:8]}.lic"
    lic_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    
    print(f"Generated license file: {lic_file.name} (amount={amount})")
    return lic_file, current_lic_id


def set_license_balance(pipeline, balance: int):
    """Set license balance for a pipeline."""
    lic_balance, created = LicenseBalance.objects.get_or_create(
        pipeline=pipeline,
        defaults={
            "balance": balance,
            "total_granted": balance,
            "total_consumed": 0,
        }
    )
    
    if not created:
        lic_balance.balance = balance
        lic_balance.total_granted = balance
        lic_balance.save()
    
    print(f"Set license balance for {pipeline.pipeline_id}: {balance}")
    return lic_balance


def create_test_project(name: str, user, description: str = ""):
    """Create a test project."""
    project, created = Project.objects.get_or_create(
        name=name,
        defaults={
            "description": description or f"Test project: {name}",
            "status": "active",
            "created_by": user,
        }
    )
    print(f"{'Created' if created else 'Using existing'} project: {name}")
    return project


def create_test_batch(pipeline, user, batch_id: str, project=None, status: str = "completed"):
    """Create a test batch."""
    batch, created = Batch.objects.get_or_create(
        batch_id=batch_id,
        defaults={
            "pipeline": pipeline,
            "created_by": user,
            "status": status,
            "output_dir": f"/tmp/test-batches/{batch_id}",
            "total_samples": 2,
            "completed_samples": 2 if status == "completed" else 0,
            "project": project,
        }
    )
    print(f"{'Created' if created else 'Using existing'} batch: {batch_id}")
    return batch


def create_test_sample(batch, sample_id: str, status: str = "completed"):
    """Create a test sample."""
    sample, created = Sample.objects.get_or_create(
        batch=batch,
        sample_id=sample_id,
        defaults={
            "fastq_1": f"/data/fastq/{sample_id}_R1.fastq.gz",
            "fastq_2": f"/data/fastq/{sample_id}_R2.fastq.gz",
            "status": status,
            "license_deducted": True,
        }
    )
    print(f"{'Created' if created else 'Using existing'} sample: {sample_id}")
    return sample


def main():
    """Main seeding function."""
    print("=" * 60)
    print("BioPipe-LIMS E2E Test Data Seeding")
    print("=" * 60)
    
    # Override MEDIA_ROOT for test environment
    test_media = Path("/tmp/biopipe-e2e-media")
    test_media.mkdir(parents=True, exist_ok=True)
    
    with override_settings(MEDIA_ROOT=str(test_media)):
        # 1. Create test users
        print("\n--- Creating Test Users ---")
        user, admin = create_test_users()
        
        # 2. Create RSA keypair for license signing
        print("\n--- Creating RSA Keypair ---")
        private_key_pem, public_key_pem = create_rsa_keypair()
        
        # 3. Import pipelines from tar.gz files
        print("\n--- Importing Pipelines ---")
        dog_pipeline = import_pipeline_from_tar(DOG_PIPELINE_TAR, user)
        hsa_pipeline = import_pipeline_from_tar(HSA_PIPELINE_TAR, user)
        
        # 4. Set license balances
        print("\n--- Setting License Balances ---")
        if dog_pipeline:
            set_license_balance(dog_pipeline, balance=100)
        if hsa_pipeline:
            set_license_balance(hsa_pipeline, balance=100)
        
        # 5. Generate test license files
        print("\n--- Generating License Files ---")
        lic_dir = test_media / "licenses"
        if dog_pipeline:
            generate_license_file(
                private_key_pem,
                dog_pipeline.pipeline_id,
                amount=50,
                output_dir=lic_dir,
            )
        if hsa_pipeline:
            generate_license_file(
                private_key_pem,
                hsa_pipeline.pipeline_id,
                amount=50,
                output_dir=lic_dir,
            )
        
        # 6. Create test projects
        print("\n--- Creating Test Projects ---")
        project1 = create_test_project(
            "E2E Test Project Alpha",
            user,
            "First E2E test project for integration testing"
        )
        project2 = create_test_project(
            "E2E Test Project Beta",
            user,
            "Second E2E test project for integration testing"
        )
        
        # 7. Create test batches and samples
        print("\n--- Creating Test Batches and Samples ---")
        if dog_pipeline:
            batch1 = create_test_batch(
                dog_pipeline, user, "GTD000001",
                project=project1, status="completed"
            )
            create_test_sample(batch1, "E2E_S1", status="completed")
            create_test_sample(batch1, "E2E_S2", status="completed")
            
            batch2 = create_test_batch(
                dog_pipeline, user, "GTD000002",
                project=project2, status="running"
            )
            create_test_sample(batch2, "E2E_S3", status="running")
            create_test_sample(batch2, "E2E_S4", status="pending")
        
        if hsa_pipeline:
            batch3 = create_test_batch(
                hsa_pipeline, user, "HSA000001",
                project=project1, status="completed"
            )
            create_test_sample(batch3, "E2E_S5", status="completed")
            create_test_sample(batch3, "E2E_S6", status="completed")
    
    print("\n" + "=" * 60)
    print("E2E Test Data Seeding Complete!")
    print("=" * 60)
    print(f"\nTest Users:")
    print(f"  - Regular: {TEST_USER_EMAIL} / {TEST_USER_PASSWORD}")
    print(f"  - Admin:   {TEST_ADMIN_EMAIL} / {TEST_ADMIN_PASSWORD}")
    print(f"\nTest Media: {test_media}")
    print(f"License Files: {test_media / 'licenses'}")
    print("\nReady for E2E tests!")


if __name__ == "__main__":
    main()
