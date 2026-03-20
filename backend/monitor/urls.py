# pyright: reportMissingImports=false
from django.urls import path

from .views import (
    BatchDetailView,
    BatchListView,
    BatchPauseView,
    BatchResumeView,
    BatchRerunView,
    BatchSamplesView,
    BatchStatusView,
    MonitorSettingsView,
    health,
)


urlpatterns = [
    path("health/", health, name="health"),
    path("batches/", BatchListView.as_view(), name="batch-list"),
    path("batches/<str:batch_id>/", BatchDetailView.as_view(), name="batch-detail"),
    path("batches/<str:batch_id>/status/", BatchStatusView.as_view(), name="batch-status"),
    path("batches/<str:batch_id>/samples/", BatchSamplesView.as_view(), name="batch-samples"),
    path("batches/<str:batch_id>/pause/", BatchPauseView.as_view(), name="batch-pause"),
    path("batches/<str:batch_id>/resume/", BatchResumeView.as_view(), name="batch-resume"),
    path("batches/<str:batch_id>/rerun/", BatchRerunView.as_view(), name="batch-rerun"),
    path("monitor/settings/", MonitorSettingsView.as_view(), name="monitor-settings"),
]
