# pyright: reportAttributeAccessIssue=false
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


pytestmark = pytest.mark.django_db


def test_register_success_returns_user_payload():
    client = APIClient()

    response = client.post(
        "/api/v1/auth/register/",
        {
            "email": "new.user@example.com",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["email"] == "new.user@example.com"
    assert "password" not in response.data


def test_register_duplicate_email_returns_400_with_english_message():
    user_model = get_user_model()
    user_model.objects.create_user(email="duplicate@example.com", password="StrongPass123!")

    client = APIClient()
    response = client.post(
        "/api/v1/auth/register/",
        {
            "email": "duplicate@example.com",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
        },
        format="json",
    )

    assert response.status_code == 400
    assert "already exists" in response.data["email"][0]


def test_login_success_returns_access_and_refresh_tokens():
    user_model = get_user_model()
    user_model.objects.create_user(email="login.user@example.com", password="StrongPass123!")

    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/",
        {
            "email": "login.user@example.com",
            "password": "StrongPass123!",
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data.get("access")
    assert response.data.get("refresh")


def test_login_bad_credentials_returns_401():
    user_model = get_user_model()
    user_model.objects.create_user(email="wrong.password@example.com", password="StrongPass123!")

    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/",
        {
            "email": "wrong.password@example.com",
            "password": "BadPass123!",
        },
        format="json",
    )

    assert response.status_code == 401
    assert response.data["detail"] == "Invalid email or password."


def test_refresh_returns_new_access_token():
    user_model = get_user_model()
    user_model.objects.create_user(email="refresh.user@example.com", password="StrongPass123!")

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {
            "email": "refresh.user@example.com",
            "password": "StrongPass123!",
        },
        format="json",
    )
    refresh_token = login_response.data["refresh"]

    response = client.post("/api/v1/auth/refresh/", {"refresh": refresh_token}, format="json")

    assert response.status_code == 200
    assert response.data.get("access")


def test_refresh_invalid_token_returns_401():
    client = APIClient()
    response = client.post("/api/v1/auth/refresh/", {"refresh": "invalid-token"}, format="json")

    assert response.status_code == 401


def test_profile_requires_bearer_token_returns_401():
    client = APIClient()
    response = client.get("/api/v1/auth/profile/")

    assert response.status_code == 401


def test_profile_returns_current_user_with_valid_token():
    user_model = get_user_model()
    user_model.objects.create_user(email="profile.user@example.com", password="StrongPass123!")

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {
            "email": "profile.user@example.com",
            "password": "StrongPass123!",
        },
        format="json",
    )

    access_token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    response = client.get("/api/v1/auth/profile/")

    assert response.status_code == 200
    assert response.data["email"] == "profile.user@example.com"


def test_profile_with_invalid_token_returns_401():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer invalid-token")

    response = client.get("/api/v1/auth/profile/")

    assert response.status_code == 401
