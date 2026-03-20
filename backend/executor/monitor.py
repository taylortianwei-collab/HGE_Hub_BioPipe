# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path
from typing import Any, cast

from django.db import transaction
from django.utils import timezone

from analysis.models import Batch, Sample
from licensing.services import LicenseService

from .notifications import notify_batch_status_transition


@dataclass(frozen=True)
class TraceRecord:
    task_id: str
    hash: str
    process: str
    tag: str
    status: str
    exit: str
    submit: str
    start: str
    complete: str
    duration: str
    realtime: str
    cpu: str
    mem: str
    rss: str
    vmem: str


class NextflowMonitor:
    TRACE_FILENAME = "trace.txt"
    PIPELINE_COMPLETED_MARKER = "PIPELINE_COMPLETED"
    PIPELINE_FAILED_MARKER = "PIPELINE_FAILED"
    SAMPLE_COMPLETION_MARKER = "COMPLETION.MARKER"

    def parse_trace_file(self, trace_path: Path | str) -> list[TraceRecord]:
        trace_file = Path(trace_path)
        if not trace_file.exists() or trace_file.stat().st_size == 0:
            return []

        records: list[TraceRecord] = []
        with trace_file.open("r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            for row in reader:
                records.append(
                    TraceRecord(
                        task_id=str(row.get("task_id", "")),
                        hash=str(row.get("hash", "")),
                        process=str(row.get("process", "")),
                        tag=str(row.get("tag", "")).strip(),
                        status=str(row.get("status", "")).strip().upper(),
                        exit=str(row.get("exit", "")).strip(),
                        submit=str(row.get("submit", "")),
                        start=str(row.get("start", "")),
                        complete=str(row.get("complete", "")),
                        duration=str(row.get("duration", "")),
                        realtime=str(row.get("realtime", "")),
                        cpu=str(row.get("%cpu", "")),
                        mem=str(row.get("%mem", "")),
                        rss=str(row.get("rss", "")),
                        vmem=str(row.get("vmem", "")),
                    )
                )
        return records

    def check_marker_files(self, batch_dir: Path | str) -> dict[str, Any]:
        root = Path(batch_dir)
        completed_marker = root / self.PIPELINE_COMPLETED_MARKER
        failed_marker = root / self.PIPELINE_FAILED_MARKER
        sample_ids: set[str] = set()

        results_dir = root / "results"
        if results_dir.exists() and results_dir.is_dir():
            for marker in results_dir.rglob(self.SAMPLE_COMPLETION_MARKER):
                sample_id = marker.parent.name.strip()
                if sample_id:
                    sample_ids.add(sample_id)

        return {
            "pipeline_completed": completed_marker.exists(),
            "pipeline_failed": failed_marker.exists(),
            "completed_sample_ids": sample_ids,
        }

    def update_batch_status(self, batch: Batch) -> Batch:
        previous_status = batch.status
        trace_path = Path(batch.output_dir) / self.TRACE_FILENAME
        trace_records = self.parse_trace_file(trace_path)
        markers = self.check_marker_files(batch.output_dir)

        trace_by_sample: dict[str, list[TraceRecord]] = {}
        for record in trace_records:
            sample_id = record.tag.strip()
            if not sample_id:
                continue
            trace_by_sample.setdefault(sample_id, []).append(record)

        now = timezone.now()
        all_samples = list(batch.samples.all())

        for sample in all_samples:
            new_status = self._resolve_sample_status(sample, trace_by_sample.get(sample.sample_id, []), markers)
            if new_status == sample.status:
                continue

            sample.status = new_status
            if new_status == "running" and sample.started_at is None:
                sample.started_at = now
            if new_status in {"completed", "failed"} and sample.completed_at is None:
                sample.completed_at = now
            sample.save(update_fields=["status", "started_at", "completed_at"])

            if new_status == "completed":
                self._deduct_sample_license_once(sample)

        refreshed_samples = list(batch.samples.all())
        completed_count = sum(1 for item in refreshed_samples if item.status == "completed")
        failed_count = sum(1 for item in refreshed_samples if item.status == "failed")
        total = batch.total_samples or len(refreshed_samples)

        batch.completed_samples = completed_count
        batch.failed_samples = failed_count
        batch.last_heartbeat = now

        if markers["pipeline_failed"]:
            batch.status = "failed"
            if batch.completed_at is None:
                batch.completed_at = now
        elif markers["pipeline_completed"]:
            batch.status = "failed" if failed_count > 0 else "completed"
            if batch.completed_at is None:
                batch.completed_at = now
        elif total > 0 and completed_count + failed_count >= total:
            batch.status = "failed" if failed_count > 0 else "completed"
            if batch.completed_at is None:
                batch.completed_at = now
        else:
            batch.status = "running"

        batch.save(
            update_fields=[
                "status",
                "completed_samples",
                "failed_samples",
                "completed_at",
                "last_heartbeat",
            ]
        )
        notify_batch_status_transition(batch, previous_status, batch.status)
        return batch

    def check_heartbeat_timeout(self, batch: Batch, timeout_minutes: int = 30) -> bool:
        markers = self.check_marker_files(batch.output_dir)
        if markers["pipeline_completed"] or markers["pipeline_failed"]:
            return False

        threshold = timezone.now() - timedelta(minutes=timeout_minutes)
        trace_path = Path(batch.output_dir) / self.TRACE_FILENAME
        trace_timestamp: datetime | None = None
        if trace_path.exists():
            trace_timestamp = datetime.fromtimestamp(trace_path.stat().st_mtime, tz=dt_timezone.utc)

        last_activity = trace_timestamp or batch.last_heartbeat
        if last_activity is None or last_activity > threshold:
            return False

        previous_status = batch.status
        now = timezone.now()
        batch.status = "failed"
        batch.completed_at = now
        batch.last_heartbeat = now
        batch.save(update_fields=["status", "completed_at", "last_heartbeat"])
        notify_batch_status_transition(batch, previous_status, batch.status)
        return True

    def _resolve_sample_status(
        self,
        sample: Sample,
        sample_traces: list[TraceRecord],
        markers: dict[str, Any],
    ) -> str:
        if sample.sample_id in markers["completed_sample_ids"]:
            return "completed"

        statuses = {record.status for record in sample_traces}
        if "FAILED" in statuses:
            return "failed"
        if any(record.exit not in {"", "0"} for record in sample_traces):
            return "failed"
        if statuses.intersection({"COMPLETED", "CACHED"}):
            return "completed"
        if sample_traces:
            return "running"
        return cast(str, sample.status)

    def _deduct_sample_license_once(self, sample: Sample) -> None:
        with cast(Any, transaction.atomic)():
            locked_sample = Sample.objects.select_for_update().get(pk=sample.pk)
            if locked_sample.license_deducted:
                return

            pipeline_id = str(locked_sample.batch.pipeline.pipeline_id)
            service = LicenseService()
            deductor = getattr(service, "deduct_license", None)
            if callable(deductor):
                deductor(locked_sample.batch.pipeline, 1)
            else:
                service.deduct(pipeline_id, 1)

            locked_sample.license_deducted = True
            locked_sample.save(update_fields=["license_deducted"])
