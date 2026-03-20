# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

import pytest

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "samples.user@example.com"):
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


def _create_pipeline(pipeline_id: str, abbreviation: str = "SM"):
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


def _create_batch(batch_id: str, pipeline, user, total_samples: int = 0):
    batch_model = apps.get_model("analysis", "Batch")
    return batch_model.objects.create(
        batch_id=batch_id,
        pipeline=pipeline,
        created_by=user,
        status="pending",
        output_dir=f"/tmp/{batch_id}",
        total_samples=total_samples,
    )


def _create_sample(batch, sample_id: str, status: str = "pending"):
    sample_model = apps.get_model("analysis", "Sample")
    return sample_model.objects.create(
        batch=batch,
        sample_id=sample_id,
        fastq_1="R1.fastq.gz",
        fastq_2="R2.fastq.gz",
        status=status,
    )


class TestBatchSamplesDeleteAPI:
    def test_delete_samples_removes_selected_samples(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.samples@example.com", password="pass")
        pipeline = _create_pipeline("delete_samples_pipe", abbreviation="DS")
        batch = _create_batch("DS000001", pipeline, user, total_samples=2)

        _create_sample(batch, "S1", status="pending")
        _create_sample(batch, "S2", status="pending")

        client = _auth_client(email="delete.samples.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch.batch_id}/samples/",
            {"sample_ids": ["S1"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["deleted"] == 1

        batch.refresh_from_db()
        assert batch.total_samples == 1

        sample_model = apps.get_model("analysis", "Sample")
        assert sample_model.objects.filter(batch=batch, sample_id="S1").count() == 0
        assert sample_model.objects.filter(batch=batch, sample_id="S2").count() == 1

    def test_delete_samples_updates_completed_and_failed_counts(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.counts@example.com", password="pass")
        pipeline = _create_pipeline("delete_counts_pipe", abbreviation="DC")
        batch = _create_batch("DC000001", pipeline, user, total_samples=3)
        batch.completed_samples = 1
        batch.failed_samples = 1
        batch.save()

        _create_sample(batch, "S1", status="completed")
        _create_sample(batch, "S2", status="failed")
        _create_sample(batch, "S3", status="pending")

        client = _auth_client(email="delete.counts.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch.batch_id}/samples/",
            {"sample_ids": ["S1", "S2"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["deleted"] == 2

        batch.refresh_from_db()
        assert batch.total_samples == 1
        assert batch.completed_samples == 0
        assert batch.failed_samples == 0

    def test_delete_samples_returns_400_for_empty_sample_ids(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.empty@example.com", password="pass")
        pipeline = _create_pipeline("delete_empty_pipe", abbreviation="DE")
        batch = _create_batch("DE000001", pipeline, user)

        client = _auth_client(email="delete.empty.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch.batch_id}/samples/",
            {"sample_ids": []},
            format="json",
        )

        assert response.status_code == 400

    def test_delete_samples_returns_400_for_missing_sample_ids(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.missing@example.com", password="pass")
        pipeline = _create_pipeline("delete_missing_pipe", abbreviation="DM")
        batch = _create_batch("DM000001", pipeline, user)

        client = _auth_client(email="delete.missing.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch.batch_id}/samples/",
            {},
            format="json",
        )

        assert response.status_code == 400

    def test_delete_unknown_sample_ids_returns_200_with_zero_deleted(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.unknown@example.com", password="pass")
        pipeline = _create_pipeline("delete_unknown_pipe", abbreviation="DU")
        batch = _create_batch("DU000001", pipeline, user, total_samples=1)

        _create_sample(batch, "S1", status="pending")

        client = _auth_client(email="delete.unknown.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch.batch_id}/samples/",
            {"sample_ids": ["UNKNOWN"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["deleted"] == 0

        batch.refresh_from_db()
        assert batch.total_samples == 1

    def test_delete_samples_does_not_affect_other_batches(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.other@example.com", password="pass")
        pipeline = _create_pipeline("delete_other_pipe", abbreviation="DO")

        batch1 = _create_batch("DO000001", pipeline, user, total_samples=1)
        batch2 = _create_batch("DO000002", pipeline, user, total_samples=1)

        _create_sample(batch1, "S1", status="pending")
        _create_sample(batch2, "S1", status="pending")

        client = _auth_client(email="delete.other.auth@example.com")
        response = client.delete(
            f"/api/v1/batches/{batch1.batch_id}/samples/",
            {"sample_ids": ["S1"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["deleted"] == 1

        sample_model = apps.get_model("analysis", "Sample")
        assert sample_model.objects.filter(batch=batch1).count() == 0
        assert sample_model.objects.filter(batch=batch2).count() == 1

    def test_delete_samples_requires_authentication(self):
        client = APIClient()
        response = client.delete(
            "/api/v1/batches/UNKNOWN/samples/",
            {"sample_ids": ["S1"]},
            format="json",
        )
        assert response.status_code == 401

    def test_delete_samples_returns_404_for_unknown_batch(self):
        client = _auth_client(email="delete.404@example.com")
        response = client.delete(
            "/api/v1/batches/UNKNOWN/samples/",
            {"sample_ids": ["S1"]},
            format="json",
        )
        assert response.status_code == 404
