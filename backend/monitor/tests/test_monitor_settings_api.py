# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "settings.user@example.com"):
    user_model = get_user_model()
    try:
        user = user_model.objects.get(email=email)
    except user_model.DoesNotExist:
        user = user_model.objects.create_user(email=email, password="StrongPass123!")
    else:
        user.set_password("StrongPass123!")
        user.save()

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": "StrongPass123!"},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


class TestMonitorSettingsGetAPI:
    def test_get_creates_default_settings_on_first_request(self):
        client = _auth_client(email="settings.first@example.com")

        TaskMonitorSetting = apps.get_model("utilities", "TaskMonitorSetting")
        assert TaskMonitorSetting.objects.count() == 0

        response = client.get("/api/v1/monitor/settings/")

        assert response.status_code == 200
        assert TaskMonitorSetting.objects.count() == 1

        setting = TaskMonitorSetting.objects.first()
        assert setting.visible_columns == [
            "batch_id",
            "pipeline_abbreviation",
            "status",
            "progress_percentage",
            "created_at",
            "run_time_seconds",
        ]
        assert setting.column_labels["batch_id"] == "Batch ID"
        assert setting.column_labels["status"] == "Status"
        assert setting.default_page_size == 20

    def test_get_returns_existing_settings(self):
        user_model = get_user_model()
        user, _ = user_model.objects.get_or_create(
            email="settings.existing.get@example.com",
            defaults={"password": "pass"}
        )

        TaskMonitorSetting = apps.get_model("utilities", "TaskMonitorSetting")
        TaskMonitorSetting.objects.create(
            user=user,
            visible_columns=["batch_id", "status"],
            column_labels={"batch_id": "My Batch", "status": "State"},
            column_order=["status", "batch_id"],
            default_page_size=50,
        )

        client = _auth_client(email="settings.existing.get@example.com")
        response = client.get("/api/v1/monitor/settings/")

        assert response.status_code == 200
        assert response.data["visible_columns"] == ["batch_id", "status"]
        assert response.data["column_labels"]["batch_id"] == "My Batch"
        assert response.data["column_order"] == ["status", "batch_id"]
        assert response.data["default_page_size"] == 50

    def test_get_returns_english_default_labels(self):
        client = _auth_client(email="settings.labels@example.com")
        response = client.get("/api/v1/monitor/settings/")

        assert response.status_code == 200
        labels = response.data["column_labels"]

        for key, value in labels.items():
            assert all(ord(c) < 128 for c in value), f"Label for {key} contains non-ASCII: {value}"

    def test_get_requires_authentication(self):
        client = APIClient()
        response = client.get("/api/v1/monitor/settings/")
        assert response.status_code == 401


class TestMonitorSettingsPutAPI:
    def test_put_updates_visible_columns(self):
        client = _auth_client(email="settings.cols.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"visible_columns": ["batch_id", "status", "created_at"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["visible_columns"] == ["batch_id", "status", "created_at"]

    def test_put_updates_column_labels(self):
        client = _auth_client(email="settings.labels.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"column_labels": {"batch_id": "ID", "status": "State"}},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["column_labels"]["batch_id"] == "ID"
        assert response.data["column_labels"]["status"] == "State"

    def test_put_updates_column_order(self):
        client = _auth_client(email="settings.order.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"column_order": ["status", "batch_id", "created_at"]},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["column_order"] == ["status", "batch_id", "created_at"]

    def test_put_updates_default_page_size(self):
        client = _auth_client(email="settings.page.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"default_page_size": 50},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["default_page_size"] == 50

    def test_put_validates_page_size_range(self):
        client = _auth_client(email="settings.page.range.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"default_page_size": 200},
            format="json",
        )

        assert response.status_code == 400

    def test_put_validates_visible_columns(self):
        client = _auth_client(email="settings.cols.valid.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"visible_columns": ["batch_id", "invalid_column"]},
            format="json",
        )

        assert response.status_code == 400
        assert "Invalid column" in str(response.data)

    def test_put_validates_column_order(self):
        client = _auth_client(email="settings.order.valid.put@example.com")
        client.get("/api/v1/monitor/settings/")

        response = client.put(
            "/api/v1/monitor/settings/",
            {"column_order": ["batch_id", "fake_column"]},
            format="json",
        )

        assert response.status_code == 400
        assert "Invalid column" in str(response.data)

    def test_put_roundtrip_preserves_data(self):
        client = _auth_client(email="settings.roundtrip.put@example.com")

        initial = client.get("/api/v1/monitor/settings/").data

        updated = client.put(
            "/api/v1/monitor/settings/",
            {
                "visible_columns": ["batch_id", "status"],
                "column_labels": {"batch_id": "Code", "status": "State"},
                "column_order": ["status", "batch_id"],
                "default_page_size": 30,
            },
            format="json",
        ).data

        final = client.get("/api/v1/monitor/settings/").data

        assert final["visible_columns"] == ["batch_id", "status"]
        assert final["column_labels"]["batch_id"] == "Code"
        assert final["column_order"] == ["status", "batch_id"]
        assert final["default_page_size"] == 30

    def test_put_requires_authentication(self):
        client = APIClient()
        response = client.put(
            "/api/v1/monitor/settings/",
            {"default_page_size": 30},
            format="json",
        )
        assert response.status_code == 401
