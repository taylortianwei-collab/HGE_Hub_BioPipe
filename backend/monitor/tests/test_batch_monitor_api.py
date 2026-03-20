# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import os
import signal
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "monitor.user@example.com"):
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


def _create_pipeline(pipeline_id: str, abbreviation: str = "MON"):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    return pipeline_model.objects.create(
        pipeline_id=pipeline_id,
        name=f"Pipeline {pipeline_id}",
        abbreviation=abbreviation,
        version="1.0.0",
        storage_path="/tmp/pipeline",
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "docker"},
    )


def _create_project(name: str, user):
    project_model = apps.get_model("projects", "Project")
    return project_model.objects.create(
        name=name,
        created_by=user,
    )


def _create_batch(
    batch_id: str,
    pipeline,
    user,
    status: str = "pending",
    output_dir: str = "/tmp/batch",
    total_samples: int = 0,
    completed_samples: int = 0,
    failed_samples: int = 0,
    started_at=None,
    completed_at=None,
    sif_path: str = "",
    work_sh_path: str = "",
    log_path: str = "",
    parameters: dict | None = None,
    pid: int | None = None,
    project=None,
):
    batch_model = apps.get_model("analysis", "Batch")
    return batch_model.objects.create(
        batch_id=batch_id,
        pipeline=pipeline,
        created_by=user,
        status=status,
        output_dir=output_dir,
        total_samples=total_samples,
        completed_samples=completed_samples,
        failed_samples=failed_samples,
        started_at=started_at,
        completed_at=completed_at,
        sif_path=sif_path,
        work_sh_path=work_sh_path,
        log_path=log_path,
        parameters=parameters or {},
        pid=pid,
        project=project,
    )


def _create_sample(batch, sample_id: str, status: str = "pending", license_deducted: bool = False):
    sample_model = apps.get_model("analysis", "Sample")
    return sample_model.objects.create(
        batch=batch,
        sample_id=sample_id,
        fastq_1="R1.fastq.gz",
        fastq_2="R2.fastq.gz",
        status=status,
        license_deducted=license_deducted,
    )


class TestBatchListAPI:
    def test_list_returns_paginated_batches(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.user@example.com", password="pass")
        pipeline = _create_pipeline("list_pipe", abbreviation="LP")
        for i in range(25):
            _create_batch(f"LP{i:06d}", pipeline, user, total_samples=i)

        client = _auth_client(email="list.auth@example.com")
        response = client.get("/api/v1/batches/")

        assert response.status_code == 200
        assert "results" in response.data
        assert len(response.data["results"]) == 20
        assert response.data["count"] == 25

    def test_list_default_ordering_is_created_at_desc(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="order.user@example.com", password="pass")
        pipeline = _create_pipeline("order_pipe", abbreviation="OD")

        batch1 = _create_batch("OD000001", pipeline, user)
        batch1.created_at = timezone.now() - timedelta(hours=1)
        batch1.save()

        batch2 = _create_batch("OD000002", pipeline, user)
        batch2.created_at = timezone.now()
        batch2.save()

        client = _auth_client(email="order.auth@example.com")
        response = client.get("/api/v1/batches/")

        assert response.status_code == 200
        assert response.data["results"][0]["batch_id"] == "OD000002"
        assert response.data["results"][1]["batch_id"] == "OD000001"

    def test_list_filter_by_status(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="filter.user@example.com", password="pass")
        pipeline = _create_pipeline("filter_pipe", abbreviation="FL")

        _create_batch("FL_RUNNING", pipeline, user, status="running")
        _create_batch("FL_PENDING", pipeline, user, status="pending")
        _create_batch("FL_COMPLETED", pipeline, user, status="completed")

        client = _auth_client(email="filter.auth@example.com")
        response = client.get("/api/v1/batches/?status=running")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["batch_id"] == "FL_RUNNING"

    def test_list_filter_by_pipeline(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="filter.pipe@example.com", password="pass")
        pipeline_a = _create_pipeline("filter_pipe_a", abbreviation="PA")
        pipeline_b = _create_pipeline("filter_pipe_b", abbreviation="PB")

        _create_batch("PA000001", pipeline_a, user)
        _create_batch("PB000001", pipeline_b, user)

        client = _auth_client(email="filter.pipe.auth@example.com")
        response = client.get(f"/api/v1/batches/?pipeline={pipeline_a.pipeline_id}")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["batch_id"] == "PA000001"

    def test_list_search_by_batch_id(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="search.user@example.com", password="pass")
        pipeline = _create_pipeline("search_pipe", abbreviation="SR")

        _create_batch("SR_SEARCHME", pipeline, user)
        _create_batch("SR_OTHER", pipeline, user)

        client = _auth_client(email="search.auth@example.com")
        response = client.get("/api/v1/batches/?search=SEARCHME")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["batch_id"] == "SR_SEARCHME"

    def test_list_search_by_pipeline_abbreviation(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="search.abbr@example.com", password="pass")
        pipeline = _create_pipeline("search_abbr_pipe", abbreviation="FINDME")
        other_pipeline = _create_pipeline("search_other_pipe", abbreviation="OTHER")

        _create_batch("FM000001", pipeline, user)
        _create_batch("OT000001", other_pipeline, user)

        client = _auth_client(email="search.abbr.auth@example.com")
        response = client.get("/api/v1/batches/?search=FINDME")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["batch_id"] == "FM000001"

    def test_list_custom_ordering(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="custom.order@example.com", password="pass")
        pipeline = _create_pipeline("custom_order_pipe", abbreviation="CO")

        _create_batch("CO_ZZZ", pipeline, user, total_samples=100)
        _create_batch("CO_AAA", pipeline, user, total_samples=1)

        client = _auth_client(email="custom.order.auth@example.com")
        response = client.get("/api/v1/batches/?ordering=batch_id")

        assert response.status_code == 200
        assert response.data["results"][0]["batch_id"] == "CO_AAA"
        assert response.data["results"][1]["batch_id"] == "CO_ZZZ"

    def test_list_includes_progress_fields(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="progress.user@example.com", password="pass")
        pipeline = _create_pipeline("progress_pipe", abbreviation="PR")

        batch = _create_batch(
            "PR000001",
            pipeline,
            user,
            total_samples=10,
            completed_samples=7,
            failed_samples=2,
        )

        client = _auth_client(email="progress.auth@example.com")
        response = client.get("/api/v1/batches/")

        assert response.status_code == 200
        result = response.data["results"][0]
        assert result["batch_id"] == "PR000001"
        assert result["total_samples"] == 10
        assert result["completed_samples"] == 7
        assert result["failed_samples"] == 2
        assert result["progress_percentage"] == 90.0

    def test_list_requires_authentication(self):
        client = APIClient()
        response = client.get("/api/v1/batches/")
        assert response.status_code == 401

    def test_list_includes_project_id_when_batch_has_project(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.project.user@example.com", password="pass")
        pipeline = _create_pipeline("list_project_pipe", abbreviation="LPP")
        project = _create_project("Test Project Alpha", user)

        batch = _create_batch("LPP000001", pipeline, user, project=project)

        client = _auth_client(email="list.project.auth@example.com")
        response = client.get("/api/v1/batches/")

        assert response.status_code == 200
        result = response.data["results"][0]
        assert result["batch_id"] == "LPP000001"
        assert result["project_id"] == project.id

    def test_list_shows_null_project_id_when_no_project(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.no.project@example.com", password="pass")
        pipeline = _create_pipeline("list_no_project_pipe", abbreviation="LNP")

        batch = _create_batch("LNP000001", pipeline, user)

        client = _auth_client(email="list.no.project.auth@example.com")
        response = client.get("/api/v1/batches/")

        assert response.status_code == 200
        result = response.data["results"][0]
        assert result["batch_id"] == "LNP000001"
        assert result["project_id"] is None


class TestBatchDetailAPI:
    def test_detail_returns_batch_info(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.user@example.com", password="pass")
        pipeline = _create_pipeline("detail_pipe", abbreviation="DT")
        batch = _create_batch(
            "DT000001",
            pipeline,
            user,
            output_dir="/data/batches/DT000001",
            sif_path="/data/images/app.sif",
            work_sh_path="/data/batches/DT000001/work.sh",
            log_path="/data/batches/DT000001/nextflow.log",
            parameters={"profile": "docker", "threads": 8},
        )

        client = _auth_client(email="detail.auth@example.com")
        response = client.get(f"/api/v1/batches/{batch.batch_id}/")

        assert response.status_code == 200
        assert response.data["batch_id"] == "DT000001"
        assert response.data["pipeline_id"] == "detail_pipe"
        assert response.data["pipeline_abbreviation"] == "DT"
        assert response.data["pipeline_name"] == "Pipeline detail_pipe"
        assert response.data["created_by"] == "detail.user@example.com"
        assert response.data["output_dir"] == "/data/batches/DT000001"
        assert response.data["sif_path"] == "/data/images/app.sif"
        assert response.data["parameters"] == {"profile": "docker", "threads": 8}

    def test_detail_returns_404_for_unknown_batch(self):
        client = _auth_client(email="detail.404@example.com")
        response = client.get("/api/v1/batches/UNKNOWN/")
        assert response.status_code == 404

    def test_detail_includes_project_id_and_name_when_batch_has_project(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.project.user@example.com", password="pass")
        pipeline = _create_pipeline("detail_project_pipe", abbreviation="DPP")
        project = _create_project("Detail Test Project", user)

        batch = _create_batch("DPP000001", pipeline, user, project=project)

        client = _auth_client(email="detail.project.auth@example.com")
        response = client.get(f"/api/v1/batches/{batch.batch_id}/")

        assert response.status_code == 200
        assert response.data["batch_id"] == "DPP000001"
        assert response.data["project_id"] == project.id
        assert response.data["project_name"] == "Detail Test Project"

    def test_detail_shows_null_project_fields_when_no_project(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.no.project@example.com", password="pass")
        pipeline = _create_pipeline("detail_no_project_pipe", abbreviation="DNP")

        batch = _create_batch("DNP000001", pipeline, user)

        client = _auth_client(email="detail.no.project.auth@example.com")
        response = client.get(f"/api/v1/batches/{batch.batch_id}/")

        assert response.status_code == 200
        assert response.data["batch_id"] == "DNP000001"
        assert response.data["project_id"] is None
        assert response.data["project_name"] is None


class TestBatchStatusAPI:
    def test_status_returns_lightweight_fields(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="status.user@example.com", password="pass")
        pipeline = _create_pipeline("status_pipe", abbreviation="ST")
        started = timezone.now() - timedelta(hours=1)
        batch = _create_batch(
            "ST000001",
            pipeline,
            user,
            status="running",
            total_samples=5,
            completed_samples=3,
            failed_samples=0,
            started_at=started,
        )

        client = _auth_client(email="status.auth@example.com")
        response = client.get(f"/api/v1/batches/{batch.batch_id}/status/")

        assert response.status_code == 200
        data = response.data
        assert set(data.keys()) == {
            "batch_id",
            "status",
            "completed_samples",
            "failed_samples",
            "total_samples",
            "progress_percentage",
            "started_at",
            "completed_at",
            "last_heartbeat",
        }
        assert data["batch_id"] == "ST000001"
        assert data["status"] == "running"
        assert data["total_samples"] == 5
        assert data["completed_samples"] == 3
        assert data["progress_percentage"] == 60.0


class TestBatchSamplesAPI:
    def test_samples_returns_list(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="samples.user@example.com", password="pass")
        pipeline = _create_pipeline("samples_pipe", abbreviation="SM")
        batch = _create_batch("SM000001", pipeline, user)

        sample1 = _create_sample(batch, "S1", status="completed", license_deducted=True)
        sample2 = _create_sample(batch, "S2", status="running", license_deducted=False)

        sample1.result_dir = "/results/SM000001/S1"
        sample1.report_path = "/results/SM000001/S1/report.html"
        sample1.save()

        client = _auth_client(email="samples.auth@example.com")
        response = client.get(f"/api/v1/batches/{batch.batch_id}/samples/")

        assert response.status_code == 200
        assert len(response.data) == 2
        assert response.data[0]["sample_id"] == "S1"
        assert response.data[0]["status"] == "completed"
        assert response.data[0]["license_deducted"] is True
        assert response.data[1]["sample_id"] == "S2"
        assert response.data[1]["license_deducted"] is False


class TestBatchPauseAPI:
    def test_pause_running_batch(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="pause.user@example.com", password="pass")
        pipeline = _create_pipeline("pause_pipe", abbreviation="PS")
        batch = _create_batch("PS000001", pipeline, user, status="running", pid=12345)

        with mock.patch("os.kill") as mock_kill:
            client = _auth_client(email="pause.auth@example.com")
            response = client.post(f"/api/v1/batches/{batch.batch_id}/pause/")

        assert response.status_code == 200
        assert response.data["status"] == "paused"
        assert response.data["batch_id"] == "PS000001"

        batch.refresh_from_db()
        assert batch.status == "paused"

    def test_pause_pending_batch(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="pause.pending@example.com", password="pass")
        pipeline = _create_pipeline("pause_pending_pipe", abbreviation="PP")
        batch = _create_batch("PP000001", pipeline, user, status="pending")

        client = _auth_client(email="pause.pending.auth@example.com")
        response = client.post(f"/api/v1/batches/{batch.batch_id}/pause/")

        assert response.status_code == 200
        batch.refresh_from_db()
        assert batch.status == "paused"

    def test_pause_completed_batch_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="pause.completed@example.com", password="pass")
        pipeline = _create_pipeline("pause_completed_pipe", abbreviation="PC")
        batch = _create_batch("PC000001", pipeline, user, status="completed")

        client = _auth_client(email="pause.completed.auth@example.com")
        response = client.post(f"/api/v1/batches/{batch.batch_id}/pause/")

        assert response.status_code == 400
        assert "Can only pause" in response.data["detail"]


class TestBatchResumeAPI:
    def test_resume_paused_batch(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="resume.user@example.com", password="pass")
        pipeline = _create_pipeline("resume_pipe", abbreviation="RS")
        batch = _create_batch("RS000001", pipeline, user, status="paused")

        with mock.patch("executor.tasks.execute_nextflow_task.delay") as mock_delay:
            client = _auth_client(email="resume.auth@example.com")
            response = client.post(f"/api/v1/batches/{batch.batch_id}/resume/")

        assert response.status_code == 200
        assert response.data["status"] == "running"
        mock_delay.assert_called_once_with("RS000001")

        batch.refresh_from_db()
        assert batch.status == "running"

    def test_resume_running_batch_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="resume.running@example.com", password="pass")
        pipeline = _create_pipeline("resume_running_pipe", abbreviation="RR")
        batch = _create_batch("RR000001", pipeline, user, status="running")

        client = _auth_client(email="resume.running.auth@example.com")
        response = client.post(f"/api/v1/batches/{batch.batch_id}/resume/")

        assert response.status_code == 400
        assert "Can only resume paused" in response.data["detail"]


class TestBatchRerunAPI:
    def test_rerun_creates_new_batch_with_selected_samples(self, tmp_path):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="rerun.user@example.com", password="pass")
        pipeline = _create_pipeline("rerun_pipe", abbreviation="RR")

        output_dir = tmp_path / "RR000001"
        output_dir.mkdir()
        work_sh = output_dir / "work.sh"
        work_sh.write_text("#!/bin/bash\necho test\n", encoding="utf-8")

        batch = _create_batch(
            "RR000001",
            pipeline,
            user,
            status="completed",
            output_dir=str(output_dir),
            work_sh_path=str(work_sh),
        )
        _create_sample(batch, "S1", status="failed")
        _create_sample(batch, "S2", status="completed")
        _create_sample(batch, "S3", status="failed")

        with mock.patch("executor.tasks.execute_nextflow_task.delay") as mock_delay:
            client = _auth_client(email="rerun.auth@example.com")
            response = client.post(
                f"/api/v1/batches/{batch.batch_id}/rerun/",
                {"sample_ids": ["S1", "S3"]},
                format="json",
            )

        assert response.status_code == 201
        assert response.data["batch_id"].startswith("RR")
        assert response.data["batch_id"] != "RR000001"
        assert response.data["total_samples"] == 2
        mock_delay.assert_called_once()

        batch_model = apps.get_model("analysis", "Batch")
        new_batch = batch_model.objects.get(batch_id=response.data["batch_id"])
        assert new_batch.status == "pending"
        assert new_batch.total_samples == 2

    def test_rerun_returns_400_for_empty_sample_ids(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="rerun.empty@example.com", password="pass")
        pipeline = _create_pipeline("rerun_empty_pipe", abbreviation="RE")
        batch = _create_batch("RE000001", pipeline, user, status="completed")

        client = _auth_client(email="rerun.empty.auth@example.com")
        response = client.post(
            f"/api/v1/batches/{batch.batch_id}/rerun/",
            {"sample_ids": []},
            format="json",
        )

        assert response.status_code == 400

    def test_rerun_returns_400_for_unknown_sample_ids(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="rerun.unknown@example.com", password="pass")
        pipeline = _create_pipeline("rerun_unknown_pipe", abbreviation="RU")
        batch = _create_batch("RU000001", pipeline, user, status="completed")
        _create_sample(batch, "S1", status="completed")

        client = _auth_client(email="rerun.unknown.auth@example.com")
        response = client.post(
            f"/api/v1/batches/{batch.batch_id}/rerun/",
            {"sample_ids": ["UNKNOWN"]},
            format="json",
        )

        assert response.status_code == 400
        assert "No samples matched" in response.data["detail"]


class TestBatchDeleteAPI:
    def test_delete_removes_batch_and_output_dir(self, tmp_path):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.user@example.com", password="pass")
        pipeline = _create_pipeline("delete_pipe", abbreviation="DL")

        output_dir = tmp_path / "DL000001"
        output_dir.mkdir()
        (output_dir / "sample.tsv").write_text("test", encoding="utf-8")

        batch = _create_batch("DL000001", pipeline, user, status="completed", output_dir=str(output_dir))
        _create_sample(batch, "S1")

        client = _auth_client(email="delete.auth@example.com")
        response = client.delete(f"/api/v1/batches/{batch.batch_id}/")

        assert response.status_code == 204

        batch_model = apps.get_model("analysis", "Batch")
        assert not batch_model.objects.filter(batch_id="DL000001").exists()
        assert not output_dir.exists()

    def test_delete_running_batch_cancels_first(self, tmp_path):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.running@example.com", password="pass")
        pipeline = _create_pipeline("delete_running_pipe", abbreviation="DR")

        output_dir = tmp_path / "DR000001"
        output_dir.mkdir()

        batch = _create_batch("DR000001", pipeline, user, status="running", output_dir=str(output_dir), pid=12345)

        with mock.patch("os.kill") as mock_kill:
            client = _auth_client(email="delete.running.auth@example.com")
            response = client.delete(f"/api/v1/batches/{batch.batch_id}/")

        assert response.status_code == 204
        mock_kill.assert_called()

        batch_model = apps.get_model("analysis", "Batch")
        assert not batch_model.objects.filter(batch_id="DR000001").exists()
