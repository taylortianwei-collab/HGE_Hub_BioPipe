# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from django.apps import apps
from django.utils import timezone

from executor.monitor import NextflowMonitor


pytestmark = pytest.mark.django_db


def _write_trace_file(trace_path: Path, rows: list[str]) -> None:
    header = (
        "task_id\thash\tprocess\ttag\tstatus\texit\tsubmit\tstart\tcomplete"
        "\tduration\trealtime\t%cpu\t%mem\trss\tvmem\n"
    )
    trace_path.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")


def _create_pipeline(tmp_path: Path):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    storage_path = tmp_path / f"pipeline-storage-{uuid4()}"
    storage_path.mkdir(parents=True, exist_ok=True)
    return pipeline_model.objects.create(
        pipeline_id=f"monitor-pipe-{uuid4().hex[:8]}",
        name="Monitor Pipeline",
        abbreviation="MON",
        version="1.0.0",
        storage_path=str(storage_path),
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "local", "params": {}},
    )


def _create_batch(tmp_path: Path, *, status: str = "running", total_samples: int = 0, output_dir: Path | None = None):
    user_model = apps.get_model("accounts", "CustomUser")
    batch_model = apps.get_model("analysis", "Batch")
    pipeline = _create_pipeline(tmp_path)
    user = user_model.objects.create_user(email=f"monitor-{uuid4()}@example.com", password="StrongPass123!")
    run_dir = output_dir or (tmp_path / f"batch-{uuid4()}")
    run_dir.mkdir(parents=True, exist_ok=True)

    return batch_model.objects.create(
        batch_id=f"MON{uuid4().hex[:10]}",
        pipeline=pipeline,
        status=status,
        output_dir=str(run_dir),
        work_sh_path=str(run_dir / "work.sh"),
        log_path=str(run_dir / "nextflow.log"),
        total_samples=total_samples,
        parameters={"profile": "local"},
        created_by=user,
    )


def _create_sample(batch, sample_id: str, status: str = "pending"):
    sample_model = apps.get_model("analysis", "Sample")
    return sample_model.objects.create(
        batch=batch,
        sample_id=sample_id,
        fastq_1=f"{sample_id}_R1.fastq.gz",
        fastq_2=f"{sample_id}_R2.fastq.gz",
        status=status,
    )


def test_parse_trace_file_tolerates_missing_and_empty(tmp_path):
    monitor = NextflowMonitor()
    missing = tmp_path / "missing-trace.txt"
    empty = tmp_path / "empty-trace.txt"
    empty.write_text("", encoding="utf-8")

    assert monitor.parse_trace_file(missing) == []
    assert monitor.parse_trace_file(empty) == []


def test_parse_trace_file_parses_records(tmp_path):
    monitor = NextflowMonitor()
    trace = tmp_path / "trace.txt"
    _write_trace_file(
        trace,
        [
            "1\tabc\tP1\tS01\tCOMPLETED\t0\t-\t-\t-\t1s\t1s\t10\t20\t1MB\t2MB",
            "2\tdef\tP2\tS02\tFAILED\t1\t-\t-\t-\t1s\t1s\t10\t20\t1MB\t2MB",
        ],
    )

    records = monitor.parse_trace_file(trace)
    assert len(records) == 2
    assert records[0].tag == "S01"
    assert records[0].status == "COMPLETED"
    assert records[1].tag == "S02"
    assert records[1].status == "FAILED"


def test_check_marker_files_detects_pipeline_and_sample_markers(tmp_path):
    monitor = NextflowMonitor()
    batch_dir = tmp_path / "batch"
    results = batch_dir / "results"
    (results / "S01").mkdir(parents=True, exist_ok=True)
    (results / "S02").mkdir(parents=True, exist_ok=True)
    (batch_dir / "PIPELINE_COMPLETED").write_text("ok", encoding="utf-8")
    (results / "S01" / "COMPLETION.MARKER").write_text("done", encoding="utf-8")
    (results / "S02" / "COMPLETION.MARKER").write_text("done", encoding="utf-8")

    markers = monitor.check_marker_files(batch_dir)
    assert markers["pipeline_completed"] is True
    assert markers["pipeline_failed"] is False
    assert markers["completed_sample_ids"] == {"S01", "S02"}


def test_update_batch_status_updates_samples_and_deducts_license_once(tmp_path, monkeypatch):
    monitor = NextflowMonitor()
    batch_dir = tmp_path / "batch_update"
    results_dir = batch_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    trace_path = batch_dir / "trace.txt"
    _write_trace_file(
        trace_path,
        [
            "1\tabc\tP1\tS01\tCOMPLETED\t0\t-\t-\t-\t1s\t1s\t10\t20\t1MB\t2MB",
            "2\tdef\tP2\tS02\tRUNNING\t0\t-\t-\t-\t1s\t1s\t10\t20\t1MB\t2MB",
        ],
    )

    batch = _create_batch(tmp_path, status="running", total_samples=2, output_dir=batch_dir)
    sample_1 = _create_sample(batch, "S01", status="pending")
    sample_2 = _create_sample(batch, "S02", status="pending")

    license_balance_model = apps.get_model("licensing", "LicenseBalance")
    license_balance_model.objects.create(
        pipeline=batch.pipeline,
        balance=5,
        total_granted=5,
        total_consumed=0,
    )

    calls = {"count": 0}

    def _fake_deduct(self, pipeline_id, count=1):
        calls["count"] += 1
        balance = license_balance_model.objects.get(pipeline=batch.pipeline)
        balance.balance -= count
        balance.total_consumed += count
        balance.save(update_fields=["balance", "total_consumed"])
        return balance

    monkeypatch.setattr("executor.monitor.LicenseService.deduct", _fake_deduct)

    monitor.update_batch_status(batch)
    sample_1.refresh_from_db()
    sample_2.refresh_from_db()
    batch.refresh_from_db()

    assert sample_1.status == "completed"
    assert sample_1.license_deducted is True
    assert sample_2.status == "running"
    assert batch.status == "running"
    assert batch.completed_samples == 1
    assert batch.failed_samples == 0
    assert calls["count"] == 1

    monitor.update_batch_status(batch)
    sample_1.refresh_from_db()
    assert sample_1.license_deducted is True
    assert calls["count"] == 1


def test_update_batch_status_marks_batch_failed_from_marker(tmp_path):
    monitor = NextflowMonitor()
    batch_dir = tmp_path / "batch_failed_marker"
    batch_dir.mkdir(parents=True, exist_ok=True)
    (batch_dir / "PIPELINE_FAILED").write_text("failed", encoding="utf-8")

    batch = _create_batch(tmp_path, status="running", total_samples=1, output_dir=batch_dir)
    _create_sample(batch, "S01", status="running")

    monitor.update_batch_status(batch)
    batch.refresh_from_db()
    assert batch.status == "failed"
    assert batch.completed_at is not None


def test_check_heartbeat_timeout_marks_failed_when_trace_is_stale(tmp_path):
    monitor = NextflowMonitor()
    batch_dir = tmp_path / "batch_timeout"
    batch_dir.mkdir(parents=True, exist_ok=True)
    trace_path = batch_dir / "trace.txt"
    trace_path.write_text("task_id\tstatus\n", encoding="utf-8")

    stale_time = timezone.now() - timedelta(minutes=45)
    epoch = stale_time.timestamp()
    trace_path.touch()
    import os

    os.utime(trace_path, (epoch, epoch))

    batch = _create_batch(tmp_path, status="running", output_dir=batch_dir)
    batch.last_heartbeat = timezone.now() - timedelta(minutes=45)
    batch.save(update_fields=["last_heartbeat"])

    timed_out = monitor.check_heartbeat_timeout(batch, timeout_minutes=30)
    batch.refresh_from_db()

    assert timed_out is True
    assert batch.status == "failed"
    assert batch.completed_at is not None


def test_check_heartbeat_timeout_ignores_when_completion_marker_exists(tmp_path):
    monitor = NextflowMonitor()
    batch_dir = tmp_path / "batch_completed"
    batch_dir.mkdir(parents=True, exist_ok=True)
    (batch_dir / "PIPELINE_COMPLETED").write_text("done", encoding="utf-8")

    batch = _create_batch(tmp_path, status="running", output_dir=batch_dir)
    batch.last_heartbeat = timezone.now() - timedelta(minutes=60)
    batch.save(update_fields=["last_heartbeat"])

    timed_out = monitor.check_heartbeat_timeout(batch, timeout_minutes=30)
    batch.refresh_from_db()

    assert timed_out is False
    assert batch.status == "running"
