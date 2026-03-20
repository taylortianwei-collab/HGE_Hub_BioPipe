# pyright: reportAttributeAccessIssue=false
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile

from ..crypto import generate_rsa_keypair, sign_license_data
from ..models import LicenseBalance, LicenseImport, RSAKeyPair
from ..services import (
    InsufficientLicenseBalanceError,
    LicenseConflictError,
    LicenseService,
    LicenseServiceError,
)


pytestmark = pytest.mark.django_db


def _signed_license_upload(
    *,
    private_key_pem: str,
    pipeline_id: str,
    machine_id: str,
    amount: int,
    lic_id: str | None = None,
    expires_delta: timedelta = timedelta(days=1),
):
    current_lic_id = lic_id or str(uuid.uuid4())
    expires_at = (datetime.now(timezone.utc) + expires_delta).isoformat().replace("+00:00", "Z")
    payload = {
        "lic_id": current_lic_id,
        "pipeline_id": pipeline_id,
        "amount": amount,
        "machine_id": machine_id,
        "expires_at": expires_at,
    }
    signature = sign_license_data(private_key_pem, payload)
    payload["signature"] = base64.b64encode(signature).decode("utf-8")

    return SimpleUploadedFile(
        "license.lic",
        json.dumps(payload).encode("utf-8"),
        content_type="application/json",
    )


def _create_pipeline(pipeline_id: str):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    return pipeline_model.objects.create(
        pipeline_id=pipeline_id,
        name=f"Pipeline {pipeline_id}",
        abbreviation=pipeline_id[:10].upper(),
        version="1.0.0",
        storage_path=f"/tmp/{pipeline_id}",
    )


def test_import_license_increments_balance_and_records_import(monkeypatch):
    private_key_pem, public_key_pem = generate_rsa_keypair()
    RSAKeyPair.objects.create(name="primary", public_key=public_key_pem, is_active=True)

    pipeline = _create_pipeline("pipe_alpha")
    LicenseBalance.objects.create(pipeline=pipeline, balance=10, total_granted=10, total_consumed=0)

    machine_id = "machine-fingerprint-stable"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: machine_id)

    upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=7,
    )

    imported, balance = LicenseService().import_license(upload)

    assert imported.pipeline == pipeline
    assert imported.amount == 7
    assert imported.machine_id == machine_id
    assert balance.balance == 17
    assert balance.total_granted == 17
    assert balance.total_consumed == 0


def test_import_license_rejects_reused_lic_id(monkeypatch):
    private_key_pem, public_key_pem = generate_rsa_keypair()
    RSAKeyPair.objects.create(name="primary", public_key=public_key_pem, is_active=True)

    pipeline = _create_pipeline("pipe_beta")
    LicenseBalance.objects.create(pipeline=pipeline, balance=3, total_granted=3, total_consumed=0)

    machine_id = "machine-fingerprint-stable"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: machine_id)

    duplicated_lic_id = str(uuid.uuid4())
    first_upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=2,
        lic_id=duplicated_lic_id,
    )
    second_upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=2,
        lic_id=duplicated_lic_id,
    )

    service = LicenseService()
    service.import_license(first_upload)

    with pytest.raises(LicenseConflictError):
        service.import_license(second_upload)

    assert LicenseImport.objects.filter(lic_id=duplicated_lic_id).count() == 1


def test_import_license_rejects_expired_license(monkeypatch):
    private_key_pem, public_key_pem = generate_rsa_keypair()
    RSAKeyPair.objects.create(name="primary", public_key=public_key_pem, is_active=True)

    pipeline = _create_pipeline("pipe_gamma")
    LicenseBalance.objects.create(pipeline=pipeline, balance=1, total_granted=1, total_consumed=0)

    machine_id = "machine-fingerprint-stable"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: machine_id)

    upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=5,
        expires_delta=timedelta(days=-1),
    )

    with pytest.raises(LicenseServiceError, match="expired"):
        LicenseService().import_license(upload)


def test_deduct_updates_balance_with_atomic_guard():
    pipeline = _create_pipeline("pipe_delta")
    LicenseBalance.objects.create(pipeline=pipeline, balance=5, total_granted=5, total_consumed=0)

    service = LicenseService()
    updated = service.deduct(pipeline.pipeline_id, count=3)

    assert updated.balance == 2
    assert updated.total_granted == 5
    assert updated.total_consumed == 3


def test_deduct_rejects_when_balance_insufficient_without_negative_balance():
    pipeline = _create_pipeline("pipe_epsilon")
    LicenseBalance.objects.create(pipeline=pipeline, balance=1, total_granted=1, total_consumed=0)

    service = LicenseService()
    with pytest.raises(InsufficientLicenseBalanceError):
        service.deduct(pipeline.pipeline_id, count=2)

    refreshed = LicenseBalance.objects.get(pipeline=pipeline)
    assert refreshed.balance == 1
    assert refreshed.total_consumed == 0
