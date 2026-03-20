from django.urls import path

from .views import LicenseImportView, PipelineLicenseBalanceView, PipelineLicenseTopupRequestView


urlpatterns = [
    path("licenses/import/", LicenseImportView.as_view(), name="license-import"),
    path("pipelines/<str:pipeline_id>/license/", PipelineLicenseBalanceView.as_view(), name="pipeline-license-balance"),
    path(
        "pipelines/<str:pipeline_id>/license/topup-request/",
        PipelineLicenseTopupRequestView.as_view(),
        name="pipeline-license-topup-request",
    ),
]
