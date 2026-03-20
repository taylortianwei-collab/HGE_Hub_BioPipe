# pyright: reportAttributeAccessIssue=false
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from ..crypto import generate_rsa_keypair, sign_license_data
from ..models import LicenseBalance, RSAKeyPair


pytestmark = pytest.mark.django_db


def _auth_client(email: str = "license.api@example.com"):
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
        "topup.lic",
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


def test_license_import_endpoint_imports_valid_license(monkeypatch):
    client = _auth_client(email="license.import@example.com")

    private_key_pem, public_key_pem = generate_rsa_keypair()
    RSAKeyPair.objects.create(name="active", public_key=public_key_pem, is_active=True)

    pipeline = _create_pipeline("api_pipe_1")
    LicenseBalance.objects.create(pipeline=pipeline, balance=4, total_granted=4, total_consumed=0)

    machine_id = "stable-machine"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: machine_id)
    upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=6,
    )

    response = client.post("/api/v1/licenses/import/", {"file": upload}, format="multipart")

    assert response.status_code == 201
    assert response.data["pipeline_id"] == pipeline.pipeline_id
    assert response.data["amount"] == 6
    assert response.data["balance"] == 10


def test_license_import_endpoint_returns_409_for_reused_lic_id(monkeypatch):
    client = _auth_client(email="license.conflict@example.com")

    private_key_pem, public_key_pem = generate_rsa_keypair()
    RSAKeyPair.objects.create(name="active", public_key=public_key_pem, is_active=True)

    pipeline = _create_pipeline("api_pipe_2")
    LicenseBalance.objects.create(pipeline=pipeline, balance=2, total_granted=2, total_consumed=0)

    machine_id = "stable-machine"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: machine_id)

    duplicated_lic_id = str(uuid.uuid4())
    first_upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=1,
        lic_id=duplicated_lic_id,
    )
    second_upload = _signed_license_upload(
        private_key_pem=private_key_pem,
        pipeline_id=pipeline.pipeline_id,
        machine_id=machine_id,
        amount=1,
        lic_id=duplicated_lic_id,
    )

    assert client.post("/api/v1/licenses/import/", {"file": first_upload}, format="multipart").status_code == 201

    response = client.post("/api/v1/licenses/import/", {"file": second_upload}, format="multipart")
    assert response.status_code == 409
    assert "already been imported" in response.data["detail"]


def test_pipeline_license_balance_endpoint_returns_current_balance():
    client = _auth_client(email="license.balance@example.com")

    pipeline = _create_pipeline("api_pipe_3")
    LicenseBalance.objects.create(pipeline=pipeline, balance=19, total_granted=25, total_consumed=6)

    response = client.get(f"/api/v1/pipelines/{pipeline.pipeline_id}/license/")

    assert response.status_code == 200
    assert response.data == {
        "pipeline_id": pipeline.pipeline_id,
        "balance": 19,
        "total_granted": 25,
        "total_consumed": 6,
    }


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@biopipe.local",
    LICENSE_TOPUP_REQUEST_RECIPIENTS=["ops@biopipe.local"],
)
def test_topup_request_endpoint_sends_email_and_returns_202():
    client = _auth_client(email="license.topup@example.com")
    pipeline = _create_pipeline("api_pipe_4")
    LicenseBalance.objects.create(pipeline=pipeline, balance=3, total_granted=10, total_consumed=7)

    response = client.post(
        f"/api/v1/pipelines/{pipeline.pipeline_id}/license/topup-request/",
        {"message": "Please add 50 additional runs."},
        format="json",
    )

    assert response.status_code == 202
    assert response.data["detail"] == "Top-up request sent successfully."
    assert len(mail.outbox) == 1
    assert pipeline.pipeline_id in mail.outbox[0].subject
    assert "license.topup@example.com" in mail.outbox[0].body
    assert "Please add 50 additional runs." in mail.outbox[0].body
    assert mail.outbox[0].to == ["ops@biopipe.local"]


def test_license_endpoints_require_authentication():
    pipeline = _create_pipeline("api_pipe_5")
    LicenseBalance.objects.create(pipeline=pipeline, balance=0, total_granted=0, total_consumed=0)

    client = APIClient()

    import_response = client.post("/api/v1/licenses/import/", {}, format="multipart")
    balance_response = client.get(f"/api/v1/pipelines/{pipeline.pipeline_id}/license/")
    topup_response = client.post(
        f"/api/v1/pipelines/{pipeline.pipeline_id}/license/topup-request/",
        {},
        format="json",
    )

    assert import_response.status_code == 401
    assert balance_response.status_code == 401
    assert topup_response.status_code == 401
