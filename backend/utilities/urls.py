# pyright: reportMissingImports=false
from django.urls import path

from .views import (
    AuditLogListView,
    BarcodeTsvGenerateView,
    LimsApiConfigDetailView,
    LimsApiConfigListView,
    LimsApiSyncView,
    LimsApiTestView,
    LimsSyncView,
    MergeExpressionView,
    MergeVcfView,
    NotificationDeleteView,
    NotificationListView,
    NotificationReadAllView,
    NotificationReadView,
    NotificationUnreadCountView,
    TsvTemplateView,
)


urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/unread-count/", NotificationUnreadCountView.as_view(), name="notification-unread-count"),
    path("notifications/<int:pk>/read/", NotificationReadView.as_view(), name="notification-read"),
    path("notifications/read-all/", NotificationReadAllView.as_view(), name="notification-read-all"),
    path("notifications/<int:pk>/", NotificationDeleteView.as_view(), name="notification-delete"),
    path("audit-logs/", AuditLogListView.as_view(), name="audit-log-list"),
    path("lims-configs/", LimsApiConfigListView.as_view(), name="lims-config-list"),
    path("lims-configs/<int:pk>/", LimsApiConfigDetailView.as_view(), name="lims-config-detail"),
    path("lims-configs/<int:pk>/test/", LimsApiTestView.as_view(), name="lims-config-test"),
    path("lims-configs/<int:pk>/sync/", LimsApiSyncView.as_view(), name="lims-config-sync"),
    path("tools/tsv-template/<str:pipeline_id>/", TsvTemplateView.as_view(), name="tools-tsv-template"),
    path("tools/barcode-tsv-generate/", BarcodeTsvGenerateView.as_view(), name="tools-barcode-tsv-generate"),
    path("tools/merge-expression/", MergeExpressionView.as_view(), name="tools-merge-expression"),
    path("tools/merge-vcf/", MergeVcfView.as_view(), name="tools-merge-vcf"),
]


lims_urlpatterns = [
    path("configs/", LimsApiConfigListView.as_view(), name="lims-config-list-plan"),
    path("configs/<int:pk>/", LimsApiConfigDetailView.as_view(), name="lims-config-detail-plan"),
    path("configs/<int:pk>/test/", LimsApiTestView.as_view(), name="lims-config-test-plan"),
    path("configs/<int:pk>/sync/", LimsApiSyncView.as_view(), name="lims-config-sync-plan"),
    path("sync/", LimsSyncView.as_view(), name="lims-sync-plan"),
]
