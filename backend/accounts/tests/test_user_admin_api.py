# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "admin.user@example.com", is_superuser: bool = False):
    user_model = get_user_model()
    user = user_model.objects.create_user(
        email=email,
        password="StrongPass123!",
        is_superuser=is_superuser,
    )

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": "StrongPass123!"},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


class TestUserListAPI:
    def test_list_users_as_superuser(self):
        user_model = get_user_model()
        user_model.objects.create_user(email="user1@example.com", password="pass")
        user_model.objects.create_user(email="user2@example.com", password="pass")

        client = _auth_client(email="super.admin@example.com", is_superuser=True)
        response = client.get("/api/v1/users/")

        assert response.status_code == 200
        assert "results" in response.data
        assert response.data["count"] >= 3

    def test_list_users_non_superuser_returns_403(self):
        client = _auth_client(email="normal.user@example.com", is_superuser=False)
        response = client.get("/api/v1/users/")

        assert response.status_code == 403
        assert "Only superusers" in response.data["detail"]

    def test_list_users_filter_by_active(self):
        user_model = get_user_model()
        user_model.objects.create_user(email="active@example.com", password="pass", is_active=True)
        user_model.objects.create_user(email="inactive@example.com", password="pass", is_active=False)

        client = _auth_client(email="filter.admin@example.com", is_superuser=True)
        response = client.get("/api/v1/users/?is_active=true")

        assert response.status_code == 200
        for user in response.data["results"]:
            if user["email"] != "filter.admin@example.com":
                assert user["is_active"] is True

    def test_list_users_search_by_email(self):
        user_model = get_user_model()
        user_model.objects.create_user(email="searchable@example.com", password="pass")
        user_model.objects.create_user(email="other@example.com", password="pass")

        client = _auth_client(email="search.admin@example.com", is_superuser=True)
        response = client.get("/api/v1/users/?search=searchable")

        assert response.status_code == 200
        assert any(u["email"] == "searchable@example.com" for u in response.data["results"])


class TestUserDetailAPI:
    def test_get_user_detail_as_superuser(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.user@example.com", password="pass")

        client = _auth_client(email="detail.admin@example.com", is_superuser=True)
        response = client.get(f"/api/v1/users/{user.id}/")

        assert response.status_code == 200
        assert response.data["email"] == "detail.user@example.com"

    def test_get_user_detail_non_superuser_returns_403(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="detail.target@example.com", password="pass")

        client = _auth_client(email="detail.normal@example.com", is_superuser=False)
        response = client.get(f"/api/v1/users/{user.id}/")

        assert response.status_code == 403

    def test_get_user_detail_unknown_returns_404(self):
        client = _auth_client(email="detail.404.admin@example.com", is_superuser=True)
        response = client.get("/api/v1/users/99999/")

        assert response.status_code == 404

    def test_update_user_as_superuser(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            email="update.user@example.com",
            password="pass",
            first_name="Old",
            last_name="Name",
        )

        client = _auth_client(email="update.admin@example.com", is_superuser=True)
        response = client.put(
            f"/api/v1/users/{user.id}/",
            {"first_name": "New", "last_name": "Name"},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["first_name"] == "New"

        user.refresh_from_db()
        assert user.first_name == "New"

    def test_update_user_non_superuser_returns_403(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="update.target@example.com", password="pass")

        client = _auth_client(email="update.normal@example.com", is_superuser=False)
        response = client.put(
            f"/api/v1/users/{user.id}/",
            {"first_name": "New"},
            format="json",
        )

        assert response.status_code == 403


class TestUserToggleActiveAPI:
    def test_toggle_active_deactivates_user(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            email="toggle.user@example.com",
            password="pass",
            is_active=True,
        )

        client = _auth_client(email="toggle.admin@example.com", is_superuser=True)
        response = client.post(f"/api/v1/users/{user.id}/toggle-active/")

        assert response.status_code == 200
        assert response.data["is_active"] is False

        user.refresh_from_db()
        assert user.is_active is False

    def test_toggle_active_reactivates_user(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            email="reactivate.user@example.com",
            password="pass",
            is_active=False,
        )

        client = _auth_client(email="reactivate.admin@example.com", is_superuser=True)
        response = client.post(f"/api/v1/users/{user.id}/toggle-active/")

        assert response.status_code == 200
        assert response.data["is_active"] is True

    def test_toggle_active_non_superuser_returns_403(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="toggle.target@example.com", password="pass")

        client = _auth_client(email="toggle.normal@example.com", is_superuser=False)
        response = client.post(f"/api/v1/users/{user.id}/toggle-active/")

        assert response.status_code == 403

    def test_toggle_active_self_returns_400(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            email="self.toggle@example.com",
            password="pass",
            is_superuser=True,
        )

        client = APIClient()
        login_response = client.post(
            "/api/v1/auth/login/",
            {"email": "self.toggle@example.com", "password": "pass"},
            format="json",
        )
        token = login_response.data["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = client.post(f"/api/v1/users/{user.id}/toggle-active/")

        assert response.status_code == 400
        assert "Cannot deactivate your own account" in response.data["detail"]
