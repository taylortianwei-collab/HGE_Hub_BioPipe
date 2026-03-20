# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from django.apps import apps
from django.core import mail
from django.test import override_settings

from executor.notifications import (
    notify_batch_completed,
    notify_batch_failed,
    notify_batch_status_transition,
    notify_system_error,
)
from utilities.models import Notification


pytestmark = pytest.mark.django_db


def _create_batch(tmp_path: Path, status: str = "running"):
    user_model = apps.get_model("accounts", "CustomUser")
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    batch_model = apps.get_model("analysis", "Batch")

    user = user_model.objects.create_user(email=f"notify-{uuid4()}@example.com", password="StrongPass123!")
    storage_path = tmp_path / f"pipeline-storage-{uuid4()}"
    storage_path.mkdir(parents=True, exist_ok=True)
    pipeline = pipeline_model.objects.create(
        pipeline_id=f"notify-pipeline-{uuid4().hex[:8]}",
        name="Notification Pipeline",
        abbreviation="NTF",
        version="1.0.0",
        storage_path=str(storage_path),
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "local", "params": {}},
    )

    output_dir = tmp_path / f"batch-output-{uuid4()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return batch_model.objects.create(
        batch_id=f"NTF{uuid4().hex[:10]}",
        pipeline=pipeline,
        status=status,
        output_dir=str(output_dir),
        work_sh_path=str(output_dir / "work.sh"),
        log_path=str(output_dir / "nextflow.log"),
        total_samples=3,
        completed_samples=2,
        failed_samples=1,
        parameters={"profile": "local"},
        created_by=user,
    )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@biopipe.local",
)
def test_notify_batch_completed_sends_email_and_creates_notification(tmp_path):
    batch = _create_batch(tmp_path, status="completed")

    notification = notify_batch_completed(batch)

    assert notification.level == "success"
    assert notification.source == "batch_monitor"
    assert notification.related_type == "Batch"
    assert notification.related_id == batch.batch_id
    assert notification.user == batch.created_by

    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject == f"BioPipe: Batch {batch.batch_id} Completed"
    assert batch.batch_id in mail.outbox[0].body


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@biopipe.local",
)
def test_notify_batch_status_transition_to_failed(tmp_path):
    batch = _create_batch(tmp_path, status="failed")

    notification = notify_batch_status_transition(batch, "running", "failed")

    assert notification is not None
    assert notification.level == "error"
    assert notification.title == f"Batch {batch.batch_id} Failed"
    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject == f"BioPipe: Batch {batch.batch_id} Failed"


def test_notify_system_error_creates_broadcast_notification():
    created = notify_system_error("System task failed", "Unable to update monitor", user=None)

    db_item = Notification.objects.get(pk=created.pk)
    assert db_item.user is None
    assert db_item.level == "error"
    assert db_item.source == "system"
    assert db_item.title == "System task failed"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@biopipe.local",
)
def test_notify_batch_failed_direct_call(tmp_path):
    batch = _create_batch(tmp_path, status="failed")

    notification = notify_batch_failed(batch)

    assert notification.level == "error"
    assert notification.title == f"Batch {batch.batch_id} Failed"
    assert len(mail.outbox) == 1
