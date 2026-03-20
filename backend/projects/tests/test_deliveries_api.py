# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from pathlib import Path
from unittest import mock
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "delivery.user@example.com", password: str = "StrongPass123!"):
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


def _create_pipeline(pipeline_id: str, abbreviation: str = "DLV"):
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


def _create_batch(batch_id: str, pipeline, user, output_dir: str, project=None):
    batch_model = apps.get_model("analysis", "Batch")
    return batch_model.objects.create(
        batch_id=batch_id,
        pipeline=pipeline,
        created_by=user,
        output_dir=output_dir,
        project=project,
    )


class TestProjectDeliverAPI:
    def test_deliver_external_storage_creates_delivery(self, tmp_path):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="deliver.user@example.com", password="pass")
        pipeline = _create_pipeline("deliver_pipe", abbreviation="DLV")
        project = _create_project("Deliver Project", user)

        batch_dir = tmp_path / "DLV000001"
        batch_dir.mkdir()
        (batch_dir / "results.html").write_text("<html>results</html>", encoding="utf-8")
        (batch_dir / "sample.tsv").write_text("sample_id\tfastq_1", encoding="utf-8")

        batch = _create_batch("DLV000001", pipeline, user, str(batch_dir), project=project)

        dest_dir = tmp_path / "delivery"
        client = _auth_client(email="deliver.auth@example.com")

        with mock.patch("celery_app.app.send_task") as mock_send:
            response = client.post(
                f"/api/v1/projects/{project.id}/deliver/",
                {
                    "delivery_type": "external_storage",
                    "destination": str(dest_dir),
                    "include_patterns": ["*.html", "*.tsv"],
                    "exclude_patterns": ["work/"],
                },
                format="json",
            )

        assert response.status_code == 201
        assert response.data["delivery_type"] == "external_storage"
        assert response.data["status"] == "in_progress"
        mock_send.assert_called_once()

    def test_deliver_cloud_returns_501(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="deliver.cloud@example.com", password="pass")
        project = _create_project("Cloud Project", user)

        client = _auth_client(email="deliver.cloud.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/deliver/",
            {
                "delivery_type": "cloud",
                "destination": "s3://bucket/path",
            },
            format="json",
        )

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()

    def test_deliver_server_returns_501(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="deliver.server@example.com", password="pass")
        project = _create_project("Server Project", user)

        client = _auth_client(email="deliver.server.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/deliver/",
            {
                "delivery_type": "server",
                "destination": "user@server:/path",
            },
            format="json",
        )

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()

    def test_deliver_closed_project_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="deliver.closed@example.com", password="pass")
        project = _create_project("Closed Project", user, status="closed")

        client = _auth_client(email="deliver.closed.auth@example.com")
        response = client.post(
            f"/api/v1/projects/{project.id}/deliver/",
            {
                "delivery_type": "external_storage",
                "destination": "/tmp/delivery",
            },
            format="json",
        )

        assert response.status_code == 400
        assert "Cannot deliver a closed project" in response.data["detail"]


class TestProjectDeliveriesListAPI:
    def test_list_deliveries_for_project(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.deliveries@example.com", password="pass")
        project = _create_project("List Deliveries Project", user)

        delivery_model = apps.get_model("projects", "ProjectDelivery")
        delivery_model.objects.create(
            project=project,
            delivery_type="external_storage",
            destination="/tmp/delivery1",
            initiated_by=user,
        )
        delivery_model.objects.create(
            project=project,
            delivery_type="email",
            destination="user@example.com",
            initiated_by=user,
        )

        client = _auth_client(email="list.deliveries.auth@example.com")
        response = client.get(f"/api/v1/projects/{project.id}/deliveries/")

        assert response.status_code == 200
        assert len(response.data) == 2


class TestDeliveryStatusAPI:
    def test_status_returns_delivery_progress(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="status.user@example.com", password="pass")
        project = _create_project("Status Project", user)

        delivery_model = apps.get_model("projects", "ProjectDelivery")
        delivery = delivery_model.objects.create(
            project=project,
            delivery_type="external_storage",
            destination="/tmp/delivery",
            status="in_progress",
            total_files=10,
            transferred_files=5,
            total_size_bytes=1024000,
            initiated_by=user,
        )

        client = _auth_client(email="status.auth@example.com")
        response = client.get(f"/api/v1/projects/deliveries/{delivery.id}/status/")

        assert response.status_code == 200
        assert response.data["id"] == delivery.id
        assert response.data["status"] == "in_progress"
        assert response.data["total_files"] == 10
        assert response.data["transferred_files"] == 5
        assert response.data["progress_percentage"] == 50.0

    def test_status_returns_404_for_unknown_delivery(self):
        client = _auth_client(email="status.404@example.com")
        response = client.get("/api/v1/projects/deliveries/99999/status/")
        assert response.status_code == 404

    def test_status_plan_route_returns_delivery_progress(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="status.plan@example.com", password="pass")
        project = _create_project("Status Plan Project", user)

        delivery_model = apps.get_model("projects", "ProjectDelivery")
        delivery = delivery_model.objects.create(
            project=project,
            delivery_type="external_storage",
            destination="/tmp/delivery",
            status="in_progress",
            total_files=10,
            transferred_files=5,
            total_size_bytes=1024000,
            initiated_by=user,
        )

        client = _auth_client(email="status.plan.auth@example.com")
        response = client.get(f"/api/v1/deliveries/{delivery.id}/status/")

        assert response.status_code == 200
        assert response.data["id"] == delivery.id
        assert response.data["status"] == "in_progress"


class TestDeliveryTaskExecution:
    def test_external_storage_delivery_copies_files(self, tmp_path):
        from executor.tasks import deliver_project_task

        user_model = get_user_model()
        user = user_model.objects.create_user(email="task.user@example.com", password="pass")
        pipeline = _create_pipeline("task_pipe", abbreviation="TSK")
        project = _create_project("Task Project", user)

        batch_dir = tmp_path / "TSK000001"
        batch_dir.mkdir()
        (batch_dir / "results.html").write_text("<html>results</html>", encoding="utf-8")
        (batch_dir / "sample.tsv").write_text("sample_id\tfastq_1", encoding="utf-8")
        work_dir = batch_dir / "work"
        work_dir.mkdir()
        (work_dir / "temp.log").write_text("log content", encoding="utf-8")

        batch = _create_batch("TSK000001", pipeline, user, str(batch_dir), project=project)

        dest_dir = tmp_path / "delivery_output"

        delivery_model = apps.get_model("projects", "ProjectDelivery")
        delivery = delivery_model.objects.create(
            project=project,
            delivery_type="external_storage",
            destination=str(dest_dir),
            include_patterns=["*.html", "*.tsv"],
            exclude_patterns=["work/"],
            initiated_by=user,
        )

        result = deliver_project_task.apply(args=[delivery.id]).get()

        assert result["status"] == "completed"
        assert result["total_files"] == 2
        assert result["transferred_files"] == 2

        delivery.refresh_from_db()
        assert delivery.status == "completed"
        assert (dest_dir / "TSK000001" / "results.html").exists()
        assert (dest_dir / "TSK000001" / "sample.tsv").exists()
        assert not (dest_dir / "TSK000001" / "work").exists()

    def test_email_delivery_sends_email(self, tmp_path):
        from executor.tasks import deliver_project_task

        user_model = get_user_model()
        user = user_model.objects.create_user(email="email.user@example.com", password="pass")
        pipeline = _create_pipeline("email_pipe", abbreviation="EML")
        project = _create_project("Email Project", user)

        batch_dir = tmp_path / "EML000001"
        batch_dir.mkdir()
        (batch_dir / "report.html").write_text("<html>report</html>", encoding="utf-8")
        (batch_dir / "data.tsv").write_text("sample_id\tfastq_1", encoding="utf-8")

        batch = _create_batch("EML000001", pipeline, user, str(batch_dir), project=project)

        delivery_model = apps.get_model("projects", "ProjectDelivery")
        delivery = delivery_model.objects.create(
            project=project,
            delivery_type="email",
            destination="recipient@example.com",
            include_patterns=["*.html", "*.tsv"],
            initiated_by=user,
        )

        result = deliver_project_task.apply(args=[delivery.id]).get()

        assert result["status"] == "completed"

        delivery.refresh_from_db()
        assert delivery.status == "completed"

        assert len(mail.outbox) == 1
        assert "Project Delivery" in mail.outbox[0].subject
        assert "recipient@example.com" in mail.outbox[0].to
