# pyright: reportMissingImports=false
from django.urls import path

from .views import (
    LoginView,
    RegisterView,
    TokenRefreshView,
    UserDetailView,
    UserListView,
    UserProfileView,
    UserToggleActiveView,
)


urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("profile/", UserProfileView.as_view(), name="auth-profile"),
]


user_admin_urlpatterns = [
    path("", UserListView.as_view(), name="user-list"),
    path("<int:pk>/", UserDetailView.as_view(), name="user-detail"),
    path("<int:pk>/toggle-active/", UserToggleActiveView.as_view(), name="user-toggle-active"),
]
