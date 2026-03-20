# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "audit.user@example.com", password: str = "StrongPass123!"):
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


def _create_audit_log(user, action: str, target_type: str = "TestModel", target_id: str = "1"):
    audit_log_model = apps.get_model("utilities", "AuditLog")
    return audit_log_model.objects.create(
        user=user,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details={"test": "data"},
        ip_address="127.0.0.1",
    )


class TestAuditLogListAPI:
    def test_list_returns_paginated_audit_logs(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.audit@example.com", password="pass")

        for i in range(25):
            _create_audit_log(user, f"action_{i}")

        client = _auth_client(email="list.audit.auth@example.com")
        response = client.get("/api/v1/audit-logs/")

        assert response.status_code == 200
        assert "results" in response.data
        assert len(response.data["results"]) == 20
        assert response.data["count"] >= 25

    def test_list_filter_by_action(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="filter.audit@example.com", password="pass")

        _create_audit_log(user, "pipeline_import")
        _create_audit_log(user, "batch_create")
        _create_audit_log(user, "batch_create")

        client = _auth_client(email="filter.audit.auth@example.com")
        response = client.get("/api/v1/audit-logs/?action=batch_create")

        assert response.status_code == 200
        assert len(response.data["results"]) == 2

    def test_list_filter_by_user(self):
        user_model = get_user_model()
        user1 = user_model.objects.create_user(email="user1.audit@example.com", password="pass")
        user2 = user_model.objects.create_user(email="user2.audit@example.com", password="pass")

        _create_audit_log(user1, "action1")
        _create_audit_log(user2, "action2")

        client = _auth_client(email="filter.user.audit@example.com")
        response = client.get(f"/api/v1/audit-logs/?user={user1.id}")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1

    def test_list_filter_by_date_range(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="date.audit@example.com", password="pass")

        from datetime import date
        today = date.today().isoformat()

        _create_audit_log(user, "today_action")

        client = _auth_client(email="date.audit@example.com")
        response = client.get(f"/api/v1/audit-logs/?date_from={today}&date_to={today}")

        assert response.status_code == 200
        assert len(response.data["results"]) >= 1

    def test_list_includes_user_email(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="email.audit@example.com", password="pass")
        _create_audit_log(user, "test_action")

        client = _auth_client(email="email.audit@example.com")
        response = client.get("/api/v1/audit-logs/")

        assert response.status_code == 200
        user_logs = [log for log in response.data["results"] if log["user_email"] == "email.audit@example.com"]
        assert len(user_logs) >= 1

    def test_list_requires_authentication(self):
        client = APIClient()
        response = client.get("/api/v1/audit-logs/")
        assert response.status_code == 401
