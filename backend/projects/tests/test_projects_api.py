# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "project.user@example.com", password: str = "StrongPass123!"):
    user_model = get_user_model()
    user, _ = user_model.objects.get_or_create(
        email=email,
        defaults={"password": "dummy"}
    )
    user.set_password(password)
    user.save()

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": password},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def _create_pipeline(pipeline_id: str, abbreviation: str = "PRJ"):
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


def _create_project(name: str, user, status: str = "active"):
    project_model = apps.get_model("projects", "Project")
    return project_model.objects.create(
        name=name,
        description=f"Description for {name}",
        status=status,
        created_by=user,
    )


def _create_batch(batch_id: str, pipeline, user, output_dir: str = "/tmp/batch", project=None):
    batch_model = apps.get_model("analysis", "Batch")
    return batch_model.objects.create(
        batch_id=batch_id,
        pipeline=pipeline,
        created_by=user,
        output_dir=output_dir,
        project=project,
    )


def _create_sample(batch, sample_id: str):
    sample_model = apps.get_model("analysis", "Sample")
    return sample_model.objects.create(
        batch=batch,
        sample_id=sample_id,
        fastq_1="R1.fastq.gz",
        fastq_2="R2.fastq.gz",
    )


class TestProjectListAPI:
    def test_list_returns_paginated_projects(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.user@example.com", password="pass")
        for i in range(25):
            _create_project(f"Project {i}", user)

        client = _auth_client(email="list.auth@example.com")
        response = client.get("/api/v1/projects/")

        assert response.status_code == 200
        assert "results" in response.data
        assert len(response.data["results"]) == 20
        assert response.data["count"] == 25

    def test_list_filter_by_status(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="filter.user@example.com", password="pass")
        _create_project("Active Project", user, status="active")
        _create_project("Closed Project", user, status="closed")

        client = _auth_client(email="filter.auth@example.com")
        response = client.get("/api/v1/projects/?status=active")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["name"] == "Active Project"

    def test_list_search_by_name(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="search.user@example.com", password="pass")
        _create_project("Alpha Project", user)
        _create_project("Beta Project", user)
        _create_project("Gamma Research", user)

        client = _auth_client(email="search.auth@example.com")
        response = client.get("/api/v1/projects/?search=Project")

        assert response.status_code == 200
        assert len(response.data["results"]) == 2

    def test_list_requires_authentication(self):
        client = APIClient()
        response = client.get("/api/v1/projects/")
        assert response.status_code == 401


class TestProjectCreateAPI:
    def test_create_project_success(self):
        client = _auth_client(email="create.auth@example.com")

        response = client.post(
            "/api/v1/projects/",
            {"name": "New Project", "description": "A new project"},
            format="json",
        )

        assert response.status_code == 201
        assert response.data["name"] == "New Project"
        assert response.data["description"] == "A new project"
        assert response.data["status"] == "active"

    def test_create_duplicate_name_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="dup.user@example.com", password="pass")
        _create_project("Existing Project", user)

        client = _auth_client(email="dup.auth@example.com")
        response = client.post(
            "/api/v1/projects/",
            {"name": "Existing Project", "description": "Duplicate"},
            format="json",
        )

        assert response.status_code == 400
        assert "already exists" in str(response.data)


class TestProjectDetailAPI:
    def test_detail_returns_project_info(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.user@example.com", password="pass")
        project = _create_project("Detail Project", user)

        client = _auth_client(email="detail.auth@example.com")
        response = client.get(f"/api/v1/projects/{project.id}/")

        assert response.status_code == 200
        assert response.data["name"] == "Detail Project"
        assert response.data["status"] == "active"
        assert response.data["created_by_email"] == "detail.user@example.com"

    def test_detail_returns_404_for_unknown_project(self):
        client = _auth_client(email="detail.404@example.com")
        response = client.get("/api/v1/projects/99999/")
        assert response.status_code == 404

    def test_detail_includes_samples_and_deliveries(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.full@example.com", password="pass")
        pipeline = _create_pipeline("detail_pipe", abbreviation="DP")
        project = _create_project("Full Project", user)
        batch = _create_batch("DP000001", pipeline, user, project=project)
        sample = _create_sample(batch, "S1")

        project_sample_model = apps.get_model("projects", "ProjectSample")
        project_sample_model.objects.create(project=project, sample=sample)

        client = _auth_client(email="detail.full.auth@example.com")
        response = client.get(f"/api/v1/projects/{project.id}/")

        assert response.status_code == 200
        assert len(response.data["samples"]) == 1
        assert response.data["samples"][0]["sample_id"] == "S1"


class TestProjectUpdateAPI:
    def test_update_project_success(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="update.user@example.com", password="pass")
        project = _create_project("Original Name", user)

        client = _auth_client(email="update.auth@example.com")
        response = client.put(
            f"/api/v1/projects/{project.id}/",
            {"name": "Updated Name", "description": "Updated description"},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["name"] == "Updated Name"

    def test_update_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="update.closed@example.com", password="pass")
        project = _create_project("Closed Project", user, status="closed")

        client = _auth_client(email="update.closed.auth@example.com")
        response = client.put(
            f"/api/v1/projects/{project.id}/",
            {"name": "New Name"},
            format="json",
        )

        assert response.status_code == 400
        assert "Cannot update a closed project" in response.data["detail"]


class TestProjectDeleteAPI:
    def test_delete_project_success(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.user@example.com", password="pass")
        project = _create_project("To Delete", user)

        client = _auth_client(email="delete.auth@example.com")
        response = client.delete(f"/api/v1/projects/{project.id}/")

        assert response.status_code == 204

        project_model = apps.get_model("projects", "Project")
        assert not project_model.objects.filter(pk=project.id).exists()

    def test_delete_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.closed@example.com", password="pass")
        project = _create_project("Closed Project", user, status="closed")

        client = _auth_client(email="delete.closed.auth@example.com")
        response = client.delete(f"/api/v1/projects/{project.id}/")

        assert response.status_code == 400
        assert "Cannot delete a closed project" in response.data["detail"]


class TestProjectCloseAPI:
    def test_close_project_success(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="close.user@example.com", password="pass")
        project = _create_project("To Close", user)

        client = _auth_client(email="close.auth@example.com")
        response = client.post(f"/api/v1/projects/{project.id}/close/")

        assert response.status_code == 200
        assert response.data["status"] == "closed"
        assert response.data["closed_at"] is not None

        project.refresh_from_db()
        assert project.status == "closed"

    def test_close_already_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="close.closed@example.com", password="pass")
        project = _create_project("Already Closed", user, status="closed")

        client = _auth_client(email="close.closed.auth@example.com")
        response = client.post(f"/api/v1/projects/{project.id}/close/")

        assert response.status_code == 400
        assert "already closed" in response.data["detail"]


class TestProjectSamplesAPI:
    def test_attach_sample_success(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="attach.user@example.com", password="pass")
        pipeline = _create_pipeline("attach_pipe", abbreviation="AT")
        project = _create_project("Attach Project", user)
        batch = _create_batch("AT000001", pipeline, user)
        sample = _create_sample(batch, "S1")

        client = _auth_client(email="attach.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/samples/",
            {"sample_id": "S1", "batch_id": "AT000001"},
            format="json",
        )

        assert response.status_code == 201
        assert response.data["sample_id"] == "S1"
        assert response.data["batch_id"] == "AT000001"

    def test_attach_sample_without_batch_id(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="attach.no_batch@example.com", password="pass")
        pipeline = _create_pipeline("attach_no_batch_pipe", abbreviation="ANB")
        project = _create_project("Attach No Batch Project", user)
        batch = _create_batch("ANB000001", pipeline, user)
        sample = _create_sample(batch, "S_UNIQUE")

        client = _auth_client(email="attach.no_batch.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/samples/",
            {"sample_id": "S_UNIQUE"},
            format="json",
        )

        assert response.status_code == 201
        assert response.data["sample_id"] == "S_UNIQUE"

    def test_attach_sample_to_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="attach.closed@example.com", password="pass")
        pipeline = _create_pipeline("attach_closed_pipe", abbreviation="AC")
        project = _create_project("Closed Project", user, status="closed")
        batch = _create_batch("AC000001", pipeline, user)
        sample = _create_sample(batch, "S1")

        client = _auth_client(email="attach.closed.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/samples/",
            {"sample_id": "S1"},
            format="json",
        )

        assert response.status_code == 400
        assert "Cannot attach samples to a closed project" in response.data["detail"]

    def test_attach_duplicate_sample_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="attach.dup@example.com", password="pass")
        pipeline = _create_pipeline("attach_dup_pipe", abbreviation="AD")
        project = _create_project("Dup Project", user)
        batch = _create_batch("AD000001", pipeline, user)
        sample = _create_sample(batch, "S1")

        project_sample_model = apps.get_model("projects", "ProjectSample")
        project_sample_model.objects.create(project=project, sample=sample)

        client = _auth_client(email="attach.dup.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/samples/",
            {"sample_id": "S1"},
            format="json",
        )

        assert response.status_code == 400
        assert "already attached" in response.data["detail"]

    def test_detach_sample_success(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detach.user@example.com", password="pass")
        pipeline = _create_pipeline("detach_pipe", abbreviation="DT")
        project = _create_project("Detach Project", user)
        batch = _create_batch("DT000001", pipeline, user)
        sample = _create_sample(batch, "S1")

        project_sample_model = apps.get_model("projects", "ProjectSample")
        project_sample_model.objects.create(project=project, sample=sample)

        client = _auth_client(email="detach.auth@example.com")
        response = client.delete(f"/api/v1/projects/{project.id}/samples/S1/")

        assert response.status_code == 204

        assert not project_sample_model.objects.filter(
            project=project, sample=sample
        ).exists()

    def test_detach_sample_from_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detach.closed@example.com", password="pass")
        pipeline = _create_pipeline("detach_closed_pipe", abbreviation="DC")
        project = _create_project("Closed Project", user, status="closed")
        batch = _create_batch("DC000001", pipeline, user)
        sample = _create_sample(batch, "S1")

        client = _auth_client(email="detach.closed.auth@example.com")
        response = client.delete(f"/api/v1/projects/{project.id}/samples/S1/")

        assert response.status_code == 400
        assert "Cannot detach samples from a closed project" in response.data["detail"]
