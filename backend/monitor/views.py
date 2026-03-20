# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
from __future__ import annotations

from typing import Any, cast

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend

from analysis.models import Batch, Sample
from executor.services import BatchOperationService
from utilities.models import TaskMonitorSetting

from .filters import BatchFilter
from .serializers import (
    BatchDetailSerializer,
    BatchListSerializer,
    BatchStatusSerializer,
    DeleteSampleRequestSerializer,
    RerunRequestSerializer,
    SampleSerializer,
    TaskMonitorSettingSerializer,
)


class BatchPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class BatchListView(APIView):
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = BatchFilter
    pagination_class = BatchPagination

    def get(self, request):
        queryset = Batch.objects.select_related(
            "pipeline", "created_by", "project"
        ).all()

        filterset = BatchFilter(request.query_params, queryset=queryset)
        queryset = filterset.qs

        ordering = request.query_params.get("ordering", "-created_at")
        if ordering:
            queryset = queryset.order_by(ordering)

        paginator = BatchPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        data = [
            {
                "batch_id": batch.batch_id,
                "pipeline_abbreviation": batch.pipeline.abbreviation,
                "created_by": batch.created_by.email if batch.created_by else "",
                "project_id": batch.project_id,
                "status": batch.status,
                "completed_samples": batch.completed_samples,
                "failed_samples": batch.failed_samples,
                "total_samples": batch.total_samples,
                "progress_percentage": batch.progress_percentage,
                "created_at": batch.created_at,
                "started_at": batch.started_at,
                "completed_at": batch.completed_at,
                "run_time_seconds": batch.run_time_seconds,
            }
            for batch in page
        ]

        serializer = BatchListSerializer(data, many=True)
        return paginator.get_paginated_response(serializer.data)


class BatchDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, batch_id: str):
        batch = get_object_or_404(
            Batch.objects.select_related("pipeline", "created_by", "project"),
            batch_id=batch_id
        )

        data = {
            "batch_id": batch.batch_id,
            "pipeline_id": batch.pipeline.pipeline_id,
            "pipeline_abbreviation": batch.pipeline.abbreviation,
            "pipeline_name": batch.pipeline.name,
            "created_by": batch.created_by.email if batch.created_by else "",
            "project_id": batch.project_id,
            "project_name": batch.project.name if batch.project else None,
            "status": batch.status,
            "output_dir": batch.output_dir,
            "sif_path": batch.sif_path,
            "work_sh_path": batch.work_sh_path,
            "log_path": batch.log_path,
            "parameters": batch.parameters,
            "pid": batch.pid,
            "celery_task_id": batch.celery_task_id,
            "completed_samples": batch.completed_samples,
            "failed_samples": batch.failed_samples,
            "total_samples": batch.total_samples,
            "progress_percentage": batch.progress_percentage,
            "created_at": batch.created_at,
            "started_at": batch.started_at,
            "completed_at": batch.completed_at,
            "last_heartbeat": batch.last_heartbeat,
            "run_time_seconds": batch.run_time_seconds,
        }

        serializer = BatchDetailSerializer(data)
        return Response(serializer.data)

    def delete(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        service = BatchOperationService()
        service.delete_batch(batch)

        return Response(status=status.HTTP_204_NO_CONTENT)


class BatchStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        data = {
            "batch_id": batch.batch_id,
            "status": batch.status,
            "completed_samples": batch.completed_samples,
            "failed_samples": batch.failed_samples,
            "total_samples": batch.total_samples,
            "progress_percentage": batch.progress_percentage,
            "started_at": batch.started_at,
            "completed_at": batch.completed_at,
            "last_heartbeat": batch.last_heartbeat,
        }

        serializer = BatchStatusSerializer(data)
        return Response(serializer.data)


class BatchSamplesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)
        samples = batch.samples.all().order_by("sample_id")

        data = [
            {
                "sample_id": sample.sample_id,
                "status": sample.status,
                "log_path": sample.log_path,
                "result_dir": sample.result_dir,
                "report_path": sample.report_path,
                "started_at": sample.started_at,
                "completed_at": sample.completed_at,
                "license_deducted": sample.license_deducted,
            }
            for sample in samples
        ]

        serializer = SampleSerializer(data, many=True)
        return Response(serializer.data)

    def delete(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        serializer = DeleteSampleRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sample_ids = serializer.validated_data["sample_ids"]

        samples_to_delete = batch.samples.filter(sample_id__in=sample_ids)
        deleted_count = samples_to_delete.count()

        if deleted_count > 0:
            completed_to_remove = samples_to_delete.filter(status="completed").count()
            failed_to_remove = samples_to_delete.filter(status="failed").count()

            samples_to_delete.delete()

            batch.total_samples -= deleted_count
            batch.completed_samples -= completed_to_remove
            batch.failed_samples -= failed_to_remove
            batch.save(update_fields=["total_samples", "completed_samples", "failed_samples"])

        return Response({"deleted": deleted_count}, status=status.HTTP_200_OK)


class BatchPauseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        if batch.status not in ("running", "pending"):
            return Response(
                {"detail": "Can only pause running or pending batches."},
                status=status.HTTP_400_BAD_REQUEST
            )

        service = BatchOperationService()
        batch = service.pause_batch(batch)

        return Response({"status": batch.status, "batch_id": batch.batch_id})


class BatchResumeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        if batch.status != "paused":
            return Response(
                {"detail": "Can only resume paused batches."},
                status=status.HTTP_400_BAD_REQUEST
            )

        service = BatchOperationService()
        batch = service.resume_batch(batch)

        return Response({"status": batch.status, "batch_id": batch.batch_id})


class BatchRerunView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, batch_id: str):
        batch = get_object_or_404(Batch, batch_id=batch_id)

        serializer = RerunRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sample_ids = serializer.validated_data["sample_ids"]

        service = BatchOperationService()
        try:
            new_batch = service.rerun_samples(batch, sample_ids)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "batch_id": new_batch.batch_id,
                "status": new_batch.status,
                "total_samples": new_batch.total_samples,
            },
            status=status.HTTP_201_CREATED
        )


class MonitorSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    DEFAULT_VISIBLE_COLUMNS = [
        "batch_id",
        "pipeline_abbreviation",
        "status",
        "progress_percentage",
        "created_at",
        "run_time_seconds",
    ]

    DEFAULT_COLUMN_LABELS = {
        "batch_id": "Batch ID",
        "pipeline_abbreviation": "Pipeline",
        "created_by": "Created By",
        "project_id": "Project",
        "status": "Status",
        "completed_samples": "Completed",
        "failed_samples": "Failed",
        "total_samples": "Total",
        "progress_percentage": "Progress",
        "created_at": "Created",
        "started_at": "Started",
        "completed_at": "Completed",
        "run_time_seconds": "Run Time",
    }

    DEFAULT_COLUMN_ORDER = [
        "batch_id",
        "pipeline_abbreviation",
        "status",
        "progress_percentage",
        "created_at",
        "run_time_seconds",
    ]

    def get(self, request):
        settings, created = TaskMonitorSetting.objects.get_or_create(
            user=request.user,
            defaults={
                "visible_columns": self.DEFAULT_VISIBLE_COLUMNS,
                "column_labels": self.DEFAULT_COLUMN_LABELS,
                "column_order": self.DEFAULT_COLUMN_ORDER,
                "default_page_size": 20,
            }
        )

        serializer = TaskMonitorSettingSerializer({
            "visible_columns": settings.visible_columns,
            "column_labels": settings.column_labels,
            "column_order": settings.column_order,
            "default_page_size": settings.default_page_size,
        })
        return Response(serializer.data)

    def put(self, request):
        settings, _ = TaskMonitorSetting.objects.get_or_create(
            user=request.user,
            defaults={
                "visible_columns": self.DEFAULT_VISIBLE_COLUMNS,
                "column_labels": self.DEFAULT_COLUMN_LABELS,
                "column_order": self.DEFAULT_COLUMN_ORDER,
                "default_page_size": 20,
            }
        )

        serializer = TaskMonitorSettingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = cast(dict[str, Any], serializer.validated_data)

        if "visible_columns" in data:
            settings.visible_columns = data["visible_columns"]
        if "column_labels" in data:
            settings.column_labels = data["column_labels"]
        if "column_order" in data:
            settings.column_order = data["column_order"]
        if "default_page_size" in data:
            settings.default_page_size = data["default_page_size"]

        settings.save()

        return Response(TaskMonitorSettingSerializer({
            "visible_columns": settings.visible_columns,
            "column_labels": settings.column_labels,
            "column_order": settings.column_order,
            "default_page_size": settings.default_page_size,
        }).data)


# Health check endpoint (existing)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from django.http import JsonResponse
from django.db import connections
from django.conf import settings as django_settings
import os


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    """Health check endpoint that verifies database, Redis, and Celery connectivity."""
    db_status = "connected"
    db_error = None
    try:
        conn = connections["default"]
        conn.ensure_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as e:
        db_status = "unhealthy"
        db_error = str(e)

    redis_status = "connected"
    redis_error = None
    try:
        import redis
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        r = redis.from_url(redis_url)
        if not r.ping():
            raise Exception("Redis ping returned False")
    except Exception as e:
        redis_status = "unhealthy"
        redis_error = str(e)

    celery_status = "active"
    celery_error = None
    try:
        from celery_app import app as celery_app
        if not celery_app.conf.broker_url:
            raise Exception("Celery broker URL not configured")
        if getattr(django_settings, 'CELERY_TASK_ALWAYS_EAGER', False):
            from core.tasks import healthcheck_task
            result = healthcheck_task.apply()
            if result.get()['status'] != 'healthy':
                raise Exception("Celery healthcheck returned unhealthy")
    except Exception as e:
        celery_status = "unhealthy"
        celery_error = str(e)

    overall = "ok" if all([
        db_status == "connected",
        redis_status == "connected",
        celery_status == "active"
    ]) else "unhealthy"

    return JsonResponse({
        "status": overall,
        "db": db_status,
        "redis": redis_status,
        "celery": celery_status,
    })
