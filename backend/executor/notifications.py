# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.mail import send_mail

from utilities.models import Notification


def _build_batch_message(batch: Any) -> str:
    return "\n".join(
        [
            f"Batch ID: {batch.batch_id}",
            f"Pipeline: {batch.pipeline.name}",
            f"Status: {batch.status}",
            f"Total samples: {batch.total_samples}",
            f"Completed samples: {batch.completed_samples}",
            f"Failed samples: {batch.failed_samples}",
            f"Output directory: {batch.output_dir}",
            f"Run time seconds: {int(batch.run_time_seconds)}",
        ]
    )


def _send_batch_email(batch: Any, *, failed: bool) -> None:
    user = getattr(batch, "created_by", None)
    if user is None or not getattr(user, "email", ""):
        return

    subject_state = "Failed" if failed else "Completed"
    subject = f"BioPipe: Batch {batch.batch_id} {subject_state}"
    send_mail(
        subject=subject,
        message=_build_batch_message(batch),
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@biopipe.local"),
        recipient_list=[user.email],
        fail_silently=False,
    )


def _create_batch_notification(batch: Any, *, failed: bool) -> Notification:
    state = "Failed" if failed else "Completed"
    level = "error" if failed else "success"
    return Notification.objects.create(
        user=batch.created_by,
        level=level,
        title=f"Batch {batch.batch_id} {state}",
        message=_build_batch_message(batch),
        source="batch_monitor",
        related_type="Batch",
        related_id=batch.batch_id,
    )


def notify_batch_completed(batch: Any) -> Notification:
    _send_batch_email(batch, failed=False)
    return _create_batch_notification(batch, failed=False)


def notify_batch_failed(batch: Any) -> Notification:
    _send_batch_email(batch, failed=True)
    return _create_batch_notification(batch, failed=True)


def notify_batch_status_transition(batch: Any, previous_status: str, new_status: str) -> Notification | None:
    if previous_status == new_status:
        return None
    if new_status == "completed":
        return notify_batch_completed(batch)
    if new_status == "failed":
        return notify_batch_failed(batch)
    return None


def notify_system_error(title: str, message: str, user: Any = None) -> Notification:
    return Notification.objects.create(
        user=user,
        level="error",
        title=title,
        message=message,
        source="system",
        related_type="",
        related_id="",
    )
