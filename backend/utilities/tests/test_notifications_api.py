# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "notif.user@example.com", password: str = "StrongPass123!"):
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


def _create_notification(user, title: str, level: str = "info", is_read: bool = False, source: str = "system"):
    notification_model = apps.get_model("utilities", "Notification")
    return notification_model.objects.create(
        user=user,
        title=title,
        message=f"Message for {title}",
        level=level,
        source=source,
        is_read=is_read,
    )


class TestNotificationListAPI:
    def test_list_returns_user_notifications(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="list.user@example.com", password="pass")
        other_user = user_model.objects.create_user(email="other.user@example.com", password="pass")

        _create_notification(user, "User Notification 1")
        _create_notification(user, "User Notification 2")
        _create_notification(other_user, "Other User Notification")

        client = _auth_client(email="list.user@example.com")
        response = client.get("/api/v1/notifications/")

        assert response.status_code == 200
        assert len(response.data["results"]) == 2

    def test_list_filter_unread_only(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="filter.user@example.com", password="pass")

        _create_notification(user, "Read Notif", is_read=True)
        _create_notification(user, "Unread Notif 1", is_read=False)
        _create_notification(user, "Unread Notif 2", is_read=False)

        client = _auth_client(email="filter.user@example.com")
        response = client.get("/api/v1/notifications/?unread_only=true")

        assert response.status_code == 200
        assert len(response.data["results"]) == 2

    def test_list_filter_by_level(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="level.user@example.com", password="pass")

        _create_notification(user, "Info Notif", level="info")
        _create_notification(user, "Error Notif", level="error")

        client = _auth_client(email="level.user@example.com")
        response = client.get("/api/v1/notifications/?level=error")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["level"] == "error"

    def test_list_filter_by_source(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="source.user@example.com", password="pass")

        _create_notification(user, "System Notif", source="system")
        _create_notification(user, "Batch Notif", source="batch_monitor")

        client = _auth_client(email="source.user@example.com")
        response = client.get("/api/v1/notifications/?source=batch_monitor")

        assert response.status_code == 200
        assert len(response.data["results"]) == 1

    def test_list_requires_authentication(self):
        client = APIClient()
        response = client.get("/api/v1/notifications/")
        assert response.status_code == 401


class TestNotificationUnreadCountAPI:
    def test_unread_count_returns_correct_number(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="count.user@example.com", password="pass")

        _create_notification(user, "Read Notif", is_read=True)
        _create_notification(user, "Unread 1", is_read=False)
        _create_notification(user, "Unread 2", is_read=False)
        _create_notification(user, "Unread 3", is_read=False)

        client = _auth_client(email="count.user@example.com")
        response = client.get("/api/v1/notifications/unread-count/")

        assert response.status_code == 200
        assert response.data["count"] == 3


class TestNotificationReadAPI:
    def test_read_marks_notification_as_read(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="read.user@example.com", password="pass")
        notification = _create_notification(user, "To Read", is_read=False)

        client = _auth_client(email="read.user@example.com")
        response = client.post(f"/api/v1/notifications/{notification.id}/read/")

        assert response.status_code == 200
        assert response.data["is_read"] is True

        notification.refresh_from_db()
        assert notification.is_read is True

    def test_read_other_user_notification_returns_404(self):
        user_model = get_user_model()
        other_user = user_model.objects.create_user(email="other.owner@example.com", password="pass")
        notification = _create_notification(other_user, "Other User Notif")

        client = _auth_client(email="read.other.auth@example.com")
        response = client.post(f"/api/v1/notifications/{notification.id}/read/")

        assert response.status_code == 404


class TestNotificationReadAllAPI:
    def test_read_all_marks_all_unread_as_read(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="readall.user@example.com", password="pass")

        _create_notification(user, "Read 1", is_read=True)
        _create_notification(user, "Unread 1", is_read=False)
        _create_notification(user, "Unread 2", is_read=False)

        client = _auth_client(email="readall.user@example.com")
        response = client.post("/api/v1/notifications/read-all/")

        assert response.status_code == 200
        assert response.data["marked_read"] == 2


class TestNotificationDeleteAPI:
    def test_delete_removes_notification(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="delete.user@example.com", password="pass")
        notification = _create_notification(user, "To Delete")

        client = _auth_client(email="delete.user@example.com")
        response = client.delete(f"/api/v1/notifications/{notification.id}/")

        assert response.status_code == 204

        notification_model = apps.get_model("utilities", "Notification")
        assert not notification_model.objects.filter(pk=notification.id).exists()

    def test_delete_other_user_notification_returns_404(self):
        user_model = get_user_model()
        other_user = user_model.objects.create_user(email="other.delete@example.com", password="pass")
        notification = _create_notification(other_user, "Other User Notif")

        client = _auth_client(email="delete.other.auth@example.com")
        response = client.delete(f"/api/v1/notifications/{notification.id}/")

        assert response.status_code == 404
