# pyright: reportMissingImports=false
from django.urls import path

from .views import (
    DeliveryStatusView,
    ProjectCloseView,
    ProjectDetailView,
    ProjectDeliverView,
    ProjectDeliveriesListView,
    ProjectListView,
    ProjectSampleDetailView,
    ProjectSamplesView,
)


urlpatterns = [
    path("", ProjectListView.as_view(), name="project-list"),
    path("<int:pk>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<int:pk>/close/", ProjectCloseView.as_view(), name="project-close"),
    path("<int:pk>/samples/", ProjectSamplesView.as_view(), name="project-samples"),
    path("<int:pk>/samples/<str:sample_id>/", ProjectSampleDetailView.as_view(), name="project-sample-detail"),
    path("<int:pk>/deliver/", ProjectDeliverView.as_view(), name="project-deliver"),
    path("<int:pk>/deliveries/", ProjectDeliveriesListView.as_view(), name="project-deliveries"),
    path("deliveries/<int:delivery_id>/status/", DeliveryStatusView.as_view(), name="delivery-status"),
]
