# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, cast
from unittest import mock

from django.apps import apps
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from analysis.models import Batch, Sample
from projects.models import Project, ProjectSample, ProjectDelivery

from .serializers import (
    DeliveryStatusSerializer,
    ProjectCreateSerializer,
    ProjectDeliveryCreateSerializer,
    ProjectDeliverySerializer,
    ProjectDetailSerializer,
    ProjectListSerializer,
    ProjectSampleAttachSerializer,
    ProjectUpdateSerializer,
)


class ProjectPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class ProjectListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Project.objects.select_related("created_by").annotate(
            batch_count=Count("batches")
        ).all()

        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)

        ordering = request.query_params.get("ordering", "-created_at")
        if ordering:
            queryset = queryset.order_by(ordering)

        paginator = ProjectPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        data = [
            {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "status": project.status,
                "created_by_email": project.created_by.email if project.created_by else "",
                "created_at": project.created_at,
                "closed_at": project.closed_at,
                "delivered_at": project.delivered_at,
                "batch_count": project.batch_count,
                "sample_count": project.project_samples.count(),
            }
            for project in page
        ]

        serializer = ProjectListSerializer(data, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = ProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        project = Project.objects.create(
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
            created_by=request.user,
        )

        return Response(
            {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "status": project.status,
                "created_by_email": request.user.email,
                "created_at": project.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        project = get_object_or_404(
            Project.objects.select_related("created_by").annotate(
                batch_count=Count("batches")
            ),
            pk=pk
        )

        data = {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "status": project.status,
            "created_by_email": project.created_by.email if project.created_by else "",
            "created_at": project.created_at,
            "closed_at": project.closed_at,
            "delivered_at": project.delivered_at,
            "batch_count": project.batch_count,
            "samples": self._get_samples(project),
            "deliveries": self._get_deliveries(project),
        }

        serializer = ProjectDetailSerializer(data)
        return Response(serializer.data)

    def _get_samples(self, project: Project) -> list[dict[str, Any]]:
        project_samples = project.project_samples.select_related(
            "sample", "sample__batch"
        ).all()
        return [
            {
                "sample_id": ps.sample.sample_id,
                "batch_id": ps.sample.batch.batch_id,
                "added_at": ps.added_at,
            }
            for ps in project_samples
        ]

    def _get_deliveries(self, project: Project) -> list[dict[str, Any]]:
        deliveries = project.deliveries.all()
        return [
            {
                "id": d.id,
                "delivery_type": d.delivery_type,
                "destination": d.destination,
                "status": d.status,
                "progress_percentage": d.progress_percentage,
                "initiated_at": d.initiated_at,
                "completed_at": d.completed_at,
            }
            for d in deliveries
        ]

    def put(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Cannot update a closed project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProjectUpdateSerializer(project, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "status": project.status,
            }
        )

    def delete(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Cannot delete a closed project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        project.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Project is already closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        project.status = "closed"
        project.closed_at = timezone.now()
        project.save()

        return Response(
            {
                "id": project.id,
                "status": project.status,
                "closed_at": project.closed_at,
            }
        )


class ProjectSamplesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Cannot attach samples to a closed project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProjectSampleAttachSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        sample_id = serializer.validated_data["sample_id"]
        batch_id = serializer.validated_data.get("batch_id")

        sample_model = apps.get_model("analysis", "Sample")
        batch_model = apps.get_model("analysis", "Batch")

        if batch_id:
            try:
                batch = batch_model.objects.get(batch_id=batch_id)
                sample = sample_model.objects.get(sample_id=sample_id, batch=batch)
            except (batch_model.DoesNotExist, sample_model.DoesNotExist):
                return Response(
                    {"detail": f"Sample '{sample_id}' not found in batch '{batch_id}'."},
                    status=status.HTTP_404_NOT_FOUND,
                )
        else:
            samples = sample_model.objects.filter(sample_id=sample_id)
            if not samples.exists():
                return Response(
                    {"detail": f"Sample '{sample_id}' not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if samples.count() > 1:
                return Response(
                    {"detail": f"Multiple samples found with ID '{sample_id}'. Please specify batch_id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            sample = samples.first()

        if ProjectSample.objects.filter(project=project, sample=sample).exists():
            return Response(
                {"detail": f"Sample '{sample_id}' is already attached to this project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        project_sample = ProjectSample.objects.create(project=project, sample=sample)

        return Response(
            {
                "sample_id": sample.sample_id,
                "batch_id": sample.batch.batch_id,
                "added_at": project_sample.added_at,
            },
            status=status.HTTP_201_CREATED,
        )


class ProjectSampleDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk: int, sample_id: str):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Cannot detach samples from a closed project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sample_model = apps.get_model("analysis", "Sample")
        try:
            sample = sample_model.objects.get(sample_id=sample_id)
            project_sample = ProjectSample.objects.get(project=project, sample=sample)
        except (sample_model.DoesNotExist, ProjectSample.DoesNotExist):
            return Response(
                {"detail": f"Sample '{sample_id}' is not attached to this project."},
                status=status.HTTP_404_NOT_FOUND,
            )

        project_sample.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectDeliverView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)

        if project.status == "closed":
            return Response(
                {"detail": "Cannot deliver a closed project."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProjectDeliveryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        delivery_type = serializer.validated_data["delivery_type"]

        if delivery_type in ("cloud", "server"):
            return Response(
                {"detail": f"Delivery type '{delivery_type}' is not implemented yet."},
                status=status.HTTP_501_NOT_IMPLEMENTED,
            )

        delivery = ProjectDelivery.objects.create(
            project=project,
            delivery_type=delivery_type,
            destination=serializer.validated_data["destination"],
            config=serializer.validated_data.get("config", {}),
            include_patterns=serializer.validated_data.get("include_patterns", []),
            exclude_patterns=serializer.validated_data.get("exclude_patterns", []),
            initiated_by=request.user,
        )

        from celery_app import app as celery_app
        celery_app.send_task(
            "executor.deliver_project",
            args=[delivery.id],
        )
        delivery.status = "in_progress"
        delivery.save()

        return Response(
            {
                "id": delivery.id,
                "delivery_type": delivery.delivery_type,
                "status": delivery.status,
                "destination": delivery.destination,
                "initiated_at": delivery.initiated_at,
            },
            status=status.HTTP_201_CREATED,
        )


class ProjectDeliveriesListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        project = get_object_or_404(Project, pk=pk)
        deliveries = project.deliveries.all()

        data = [
            {
                "id": d.id,
                "delivery_type": d.delivery_type,
                "destination": d.destination,
                "status": d.status,
                "error_message": d.error_message,
                "total_files": d.total_files,
                "transferred_files": d.transferred_files,
                "progress_percentage": d.progress_percentage,
                "initiated_at": d.initiated_at,
                "completed_at": d.completed_at,
            }
            for d in deliveries
        ]

        serializer = ProjectDeliverySerializer(data, many=True)
        return Response(serializer.data)


class DeliveryStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, delivery_id: int):
        delivery = get_object_or_404(ProjectDelivery, pk=delivery_id)

        data = {
            "id": delivery.id,
            "delivery_type": delivery.delivery_type,
            "status": delivery.status,
            "error_message": delivery.error_message,
            "total_files": delivery.total_files,
            "transferred_files": delivery.transferred_files,
            "total_size_bytes": delivery.total_size_bytes,
            "progress_percentage": delivery.progress_percentage,
            "initiated_at": delivery.initiated_at,
            "completed_at": delivery.completed_at,
        }

        serializer = DeliveryStatusSerializer(data)
        return Response(serializer.data)
