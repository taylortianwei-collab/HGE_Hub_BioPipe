# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any, cast

from celery import shared_task
from django.utils import timezone

from analysis.models import Batch

from .monitor import NextflowMonitor
from .notifications import notify_system_error


@shared_task(bind=True, name="executor.execute_nextflow")
def execute_nextflow_task(self, batch_id: str) -> dict[str, object]:
    batch = cast(Any, Batch).objects.select_related("pipeline").get(batch_id=batch_id)

    now = timezone.now()
    if not batch.started_at:
        batch.started_at = now
    batch.status = "running"
    batch.last_heartbeat = now

    task_id = getattr(getattr(self, "request", None), "id", None)
    if task_id:
        batch.celery_task_id = task_id

    subprocess.Popen(["bash", batch.work_sh_path], cwd=batch.output_dir)

    pid_file = Path(batch.output_dir) / "pipeline.pid"
    pid_value: int | None = None
    for _ in range(20):
        if pid_file.exists():
            raw = pid_file.read_text(encoding="utf-8").strip()
            if raw:
                try:
                    pid_value = int(raw)
                except ValueError:
                    pid_value = None
            break
        time.sleep(0.05)

    batch.pid = pid_value
    batch.save(
        update_fields=[
            "status",
            "started_at",
            "last_heartbeat",
            "celery_task_id",
            "pid",
        ]
    )

    return {
        "batch_id": batch.batch_id,
        "status": batch.status,
        "pid": batch.pid,
        "celery_task_id": batch.celery_task_id,
    }


@shared_task(name="executor.monitor_batch")
def monitor_batch_task() -> dict[str, int]:
    monitor = NextflowMonitor()
    batches = cast(Any, Batch).objects.filter(status="running")
    checked = 0
    timeouts = 0

    for batch in batches:
        checked += 1
        try:
            monitor.update_batch_status(batch)
            if monitor.check_heartbeat_timeout(batch):
                timeouts += 1
        except Exception as exc:
            notify_system_error(
                title=f"Batch monitor failed for {batch.batch_id}",
                message=str(exc),
                user=batch.created_by,
            )

    return {"checked_batches": checked, "timed_out_batches": timeouts}


@shared_task(name="executor.deliver_project")
def deliver_project_task(delivery_id: int) -> dict[str, Any]:
    import fnmatch
    import shutil
    from pathlib import Path

    from django.core.mail import send_mail
    from django.conf import settings as django_settings

    from projects.models import ProjectDelivery

    delivery = cast(Any, ProjectDelivery).objects.select_related("project").get(pk=delivery_id)
    delivery.status = "in_progress"
    delivery.save(update_fields=["status"])

    try:
        if delivery.delivery_type == "external_storage":
            dest_path = Path(delivery.destination)
            dest_path.mkdir(parents=True, exist_ok=True)

            project = delivery.project
            batches = project.batches.all()

            include_patterns = delivery.include_patterns or ["*"]
            exclude_patterns = delivery.exclude_patterns or []

            total_files = 0
            transferred_files = 0
            total_size = 0

            for batch in batches:
                batch_dir = Path(batch.output_dir)
                if not batch_dir.exists():
                    continue

                for src_file in batch_dir.rglob("*"):
                    if not src_file.is_file():
                        continue

                    rel_path = src_file.relative_to(batch_dir)
                    rel_str = str(rel_path)

                    if any(fnmatch.fnmatch(rel_str, pat) for pat in exclude_patterns):
                        continue

                    if not any(fnmatch.fnmatch(rel_str, pat) for pat in include_patterns):
                        continue

                    total_files += 1
                    total_size += src_file.stat().st_size

            delivery.total_files = total_files
            delivery.total_size_bytes = total_size
            delivery.save(update_fields=["total_files", "total_size_bytes"])

            for batch in batches:
                batch_dir = Path(batch.output_dir)
                if not batch_dir.exists():
                    continue

                batch_dest = dest_path / batch.batch_id

                for src_file in batch_dir.rglob("*"):
                    if not src_file.is_file():
                        continue

                    rel_path = src_file.relative_to(batch_dir)
                    rel_str = str(rel_path)

                    if any(fnmatch.fnmatch(rel_str, pat) for pat in exclude_patterns):
                        continue

                    if not any(fnmatch.fnmatch(rel_str, pat) for pat in include_patterns):
                        continue

                    dest_file = batch_dest / rel_path
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dest_file)
                    transferred_files += 1
                    delivery.transferred_files = transferred_files
                    delivery.save(update_fields=["transferred_files"])

            delivery.status = "completed"
            delivery.completed_at = timezone.now()
            delivery.save(
                update_fields=["status", "completed_at", "transferred_files"]
            )

        elif delivery.delivery_type == "email":
            project = delivery.project
            batches = project.batches.all()

            include_patterns = delivery.include_patterns or ["*.html", "*.tsv"]
            exclude_patterns = delivery.exclude_patterns or ["work/", "*.log"]

            attachments = []
            total_size = 0
            max_total_size = 25 * 1024 * 1024

            for batch in batches:
                batch_dir = Path(batch.output_dir)
                if not batch_dir.exists():
                    continue

                for src_file in batch_dir.rglob("*"):
                    if not src_file.is_file():
                        continue

                    rel_path = src_file.relative_to(batch_dir)
                    rel_str = str(rel_path)

                    if any(fnmatch.fnmatch(rel_str, pat) for pat in exclude_patterns):
                        continue

                    if not any(fnmatch.fnmatch(rel_str, pat) for pat in include_patterns):
                        continue

                    file_size = src_file.stat().st_size
                    if total_size + file_size > max_total_size:
                        break

                    attachments.append(src_file)
                    total_size += file_size

            subject = f"Project Delivery: {project.name}"
            message = f"""Project: {project.name}
Description: {project.description}
Batches: {batches.count()}
Files attached: {len(attachments)}
Total size: {total_size} bytes

This is an automated delivery from BioPipe-LIMS.
"""
            recipient = delivery.destination
            if "@" in recipient:
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=getattr(django_settings, "DEFAULT_FROM_EMAIL", "noreply@biopipe.local"),
                    recipient_list=[recipient],
                    fail_silently=False,
                )

            delivery.status = "completed"
            delivery.completed_at = timezone.now()
            delivery.total_files = len(attachments)
            delivery.transferred_files = len(attachments)
            delivery.total_size_bytes = total_size
            delivery.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "total_files",
                    "transferred_files",
                    "total_size_bytes",
                ]
            )

        else:
            delivery.status = "failed"
            delivery.error_message = f"Delivery type '{delivery.delivery_type}' is not implemented."
            delivery.save(update_fields=["status", "error_message"])

    except Exception as exc:
        delivery.status = "failed"
        delivery.error_message = str(exc)
        delivery.save(update_fields=["status", "error_message"])
        raise

    return {
        "delivery_id": delivery.id,
        "status": delivery.status,
        "total_files": delivery.total_files,
        "transferred_files": delivery.transferred_files,
    }
