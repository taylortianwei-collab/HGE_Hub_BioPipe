# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from django.apps import apps

from executor.services import BatchOperationService
from executor.tasks import execute_nextflow_task, monitor_batch_task


pytestmark = pytest.mark.django_db


def _create_pipeline(tmp_path: Path):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    storage_path = tmp_path / f"task-pipeline-storage-{uuid4()}"
    storage_path.mkdir(parents=True, exist_ok=True)
    return pipeline_model.objects.create(
        pipeline_id=f"task-pipeline-{uuid4().hex[:8]}",
        name="Task Pipeline",
        abbreviation="TSK",
        version="1.0.0",
        storage_path=str(storage_path),
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "local", "params": {}},
    )


def _create_batch(tmp_path: Path, *, status: str = "pending", output_dir: Path | None = None, work_sh_path: Path | None = None, pid=None, total_samples: int = 0):
    user_model = apps.get_model("accounts", "CustomUser")
    batch_model = apps.get_model("analysis", "Batch")
    pipeline = _create_pipeline(tmp_path)
    user = user_model.objects.create_user(email=f"task-{uuid4()}@example.com", password="StrongPass123!")
    run_dir = output_dir or (tmp_path / f"task-batch-{uuid4()}")
    run_dir.mkdir(parents=True, exist_ok=True)
    work_script = work_sh_path or (run_dir / "work.sh")
    if not Path(work_script).exists():
        Path(work_script).write_text("#!/bin/bash\n", encoding="utf-8")

    return batch_model.objects.create(
        batch_id=f"TSK{uuid4().hex[:10]}",
        pipeline=pipeline,
        status=status,
        output_dir=str(run_dir),
        work_sh_path=str(work_script),
        log_path=str(run_dir / "nextflow.log"),
        parameters={"profile": "local"},
        total_samples=total_samples,
        pid=pid,
        created_by=user,
    )


def _create_sample(batch, sample_id: str, fastq_1: str, fastq_2: str = ""):
    sample_model = apps.get_model("analysis", "Sample")
    return sample_model.objects.create(
        batch=batch,
        sample_id=sample_id,
        fastq_1=fastq_1,
        fastq_2=fastq_2,
        status="pending",
    )


def test_execute_nextflow_task_runs_work_script_and_stores_pid(tmp_path, monkeypatch):
    batch_dir = tmp_path / "batch_exec"
    batch_dir.mkdir(parents=True, exist_ok=True)
    work_sh = batch_dir / "work.sh"
    work_sh.write_text("#!/bin/bash\n", encoding="utf-8")

    batch = _create_batch(tmp_path, status="pending", output_dir=batch_dir, work_sh_path=work_sh)

    called = {"value": False}

    def _fake_popen(args, cwd=None):
        called["value"] = True
        assert args == ["bash", str(work_sh)]
        assert cwd == str(batch_dir)
        (batch_dir / "pipeline.pid").write_text("4321\n", encoding="utf-8")

        class _Proc:
            pid = 4321

        return _Proc()

    monkeypatch.setattr("executor.tasks.subprocess.Popen", _fake_popen)

    result = execute_nextflow_task.apply(args=[batch.batch_id]).get()
    batch.refresh_from_db()

    assert called["value"] is True
    assert result["status"] == "running"
    assert batch.status == "running"
    assert batch.pid == 4321
    assert batch.started_at is not None
    assert batch.last_heartbeat is not None
    assert bool(batch.celery_task_id)


def test_monitor_batch_task_processes_only_running_batches(tmp_path, monkeypatch):
    running_batch = _create_batch(tmp_path, status="running")
    _create_batch(tmp_path, status="completed")

    calls = {"updated": 0, "timeout": 0}

    def _fake_update(self, batch):
        assert batch.pk == running_batch.pk
        calls["updated"] += 1

    def _fake_timeout(self, batch):
        assert batch.pk == running_batch.pk
        calls["timeout"] += 1
        return True

    monkeypatch.setattr("executor.tasks.NextflowMonitor.update_batch_status", _fake_update)
    monkeypatch.setattr("executor.tasks.NextflowMonitor.check_heartbeat_timeout", _fake_timeout)

    result = monitor_batch_task.apply().get()
    assert result == {"checked_batches": 1, "timed_out_batches": 1}
    assert calls == {"updated": 1, "timeout": 1}


def test_monitor_batch_task_notifies_system_error_on_exception(tmp_path, monkeypatch):
    batch = _create_batch(tmp_path, status="running")

    def _boom(self, _batch):
        raise RuntimeError("monitor broke")

    captured = {}

    def _fake_notify(title, message, user=None):
        captured["title"] = title
        captured["message"] = message
        captured["user"] = user

    monkeypatch.setattr("executor.tasks.NextflowMonitor.update_batch_status", _boom)
    monkeypatch.setattr("executor.tasks.notify_system_error", _fake_notify)

    result = monitor_batch_task.apply().get()

    assert result["checked_batches"] == 1
    assert captured["title"] == f"Batch monitor failed for {batch.batch_id}"
    assert captured["message"] == "monitor broke"
    assert captured["user"] == batch.created_by


def test_batch_operation_service_pause_resume_cancel_delete(tmp_path, monkeypatch):
    service = BatchOperationService()
    output_dir = tmp_path / "batch_ops"
    output_dir.mkdir(parents=True, exist_ok=True)
    work_sh = output_dir / "work.sh"
    work_sh.write_text("#!/bin/bash\n", encoding="utf-8")
    batch = _create_batch(
        tmp_path,
        status="running",
        output_dir=output_dir,
        work_sh_path=work_sh,
        pid=9876,
    )

    sent_signals = []

    def _fake_kill(pid, sig):
        sent_signals.append((pid, sig))

    enqueued = {"batch_id": None}

    class _DelayStub:
        def delay(self, batch_id):
            enqueued["batch_id"] = batch_id

    monkeypatch.setattr("executor.services.os.kill", _fake_kill)
    monkeypatch.setattr("executor.tasks.execute_nextflow_task", _DelayStub())

    service.pause_batch(batch)
    batch.refresh_from_db()
    assert batch.status == "paused"

    service.resume_batch(batch)
    batch.refresh_from_db()
    assert batch.status == "running"
    assert enqueued["batch_id"] == batch.batch_id

    service.cancel_batch(batch)
    batch.refresh_from_db()
    assert batch.status == "canceled"
    assert batch.completed_at is not None

    service.delete_batch(batch)
    assert not Path(str(output_dir)).exists()

    import signal

    assert (9876, signal.SIGTERM) in sent_signals
    assert (9876, signal.SIGKILL) in sent_signals


def test_batch_operation_service_rerun_samples_creates_new_batch_and_enqueues(tmp_path, monkeypatch):
    service = BatchOperationService()
    output_dir = tmp_path / "batch_rerun"
    output_dir.mkdir(parents=True, exist_ok=True)
    work_sh = output_dir / "work.sh"
    work_sh.write_text(
        "#!/bin/bash\n"
        f"echo test > {str(output_dir / 'nextflow.log')}\n"
        f"echo $$ > {str(output_dir / 'pipeline.pid')}\n",
        encoding="utf-8",
    )
    batch = _create_batch(
        tmp_path,
        status="completed",
        output_dir=output_dir,
        work_sh_path=work_sh,
        total_samples=2,
    )
    sample_keep = _create_sample(batch, sample_id="S01", fastq_1="a1.fastq.gz,a2.fastq.gz", fastq_2="")
    _create_sample(batch, sample_id="S02", fastq_1="b1.fastq.gz", fastq_2="")

    queued = {"batch_id": None}

    class _DelayStub:
        def delay(self, batch_id):
            queued["batch_id"] = batch_id

    monkeypatch.setattr("executor.tasks.execute_nextflow_task", _DelayStub())

    new_batch = service.rerun_samples(batch, [sample_keep.sample_id])

    assert new_batch.pk != batch.pk
    assert new_batch.status == "pending"
    assert new_batch.total_samples == 1
    assert queued["batch_id"] == new_batch.batch_id
    assert Path(str(new_batch.output_dir)).exists()
    assert Path(str(new_batch.work_sh_path)).exists()
    assert (Path(str(new_batch.output_dir)) / "sample.tsv").read_text(encoding="utf-8").splitlines() == [
        "sample_id\tfastq_1\tfastq_2",
        "S01\ta1.fastq.gz\t",
        "S01\ta2.fastq.gz\t",
    ]
