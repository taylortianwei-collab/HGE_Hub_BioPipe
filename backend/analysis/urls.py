# pyright: reportMissingImports=false
from django.urls import path

from .views import AnalysisPreviewView, AnalysisTriggerView, PipelineDefaultsView


urlpatterns = [
    path("analysis/preview/", AnalysisPreviewView.as_view(), name="analysis-preview"),
    path("analysis/trigger/", AnalysisTriggerView.as_view(), name="analysis-trigger"),
    path(
        "analysis/pipelines/<str:pipeline_id>/defaults/",
        PipelineDefaultsView.as_view(),
        name="analysis-pipeline-defaults",
    ),
]
