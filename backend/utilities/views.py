# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
from __future__ import annotations

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from pipelines.models import Pipeline
from .models import AuditLog, Notification, LimsApiConfig
from .serializers import (
    AuditLogSerializer,
    BarcodeTsvGenerateRequestSerializer,
    LimsApiConfigCreateSerializer,
    LimsApiConfigSerializer,
    LimsApiConfigUpdateSerializer,
    MergeExpressionRequestSerializer,
    MergeVcfRequestSerializer,
    NotificationListSerializer,
    UnreadCountSerializer,
)
from .tools.barcode_tsv import generate_barcode_tsv
from .tools.expression_merger import merge_expression_files
from .tools.vcf_merger import merge_vcf_files


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Notification.objects.filter(user=request.user)

        unread_only = request.query_params.get("unread_only")
        if unread_only and unread_only.lower() in ("true", "1", "yes"):
            queryset = queryset.filter(is_read=False)

        level = request.query_params.get("level")
        if level:
            queryset = queryset.filter(level=level)

        source = request.query_params.get("source")
        if source:
            queryset = queryset.filter(source=source)

        queryset = queryset.order_by("-created_at")

        paginator = NotificationPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        serializer = NotificationListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(
            user=request.user, is_read=False
        ).count()

        serializer = UnreadCountSerializer({"count": count})
        return Response(serializer.data)


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        notification = get_object_or_404(
            Notification, pk=pk, user=request.user
        )
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        return Response({"id": notification.id, "is_read": True})


class NotificationReadAllView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(
            user=request.user, is_read=False
        ).update(is_read=True)
        return Response({"marked_read": updated})


class NotificationDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk: int):
        notification = get_object_or_404(
            Notification, pk=pk, user=request.user
        )
        notification.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuditLogListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = AuditLog.objects.select_related("user").all()

        action = request.query_params.get("action")
        if action:
            queryset = queryset.filter(action=action)

        user_id = request.query_params.get("user")
        if user_id:
            queryset = queryset.filter(user_id=user_id)

        date_from = request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)

        date_to = request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)

        queryset = queryset.order_by("-created_at")

        paginator = NotificationPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        serializer = AuditLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class LimsApiConfigListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        configs = LimsApiConfig.objects.select_related("created_by").all()
        serializer = LimsApiConfigSerializer(configs, many=True)
        return Response(serializer.data)

    def post(self, request):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can create LIMS configurations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = LimsApiConfigCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        config = LimsApiConfig.objects.create(
            name=serializer.validated_data["name"],
            base_url=serializer.validated_data["base_url"],
            auth_type=serializer.validated_data.get("auth_type", "basic"),
            credentials=serializer.validated_data.get("credentials", {}),
            is_active=serializer.validated_data.get("is_active", True),
            created_by=request.user,
        )

        return Response(
            LimsApiConfigSerializer(config).data,
            status=status.HTTP_201_CREATED,
        )


class LimsApiConfigDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        config = get_object_or_404(LimsApiConfig, pk=pk)
        serializer = LimsApiConfigSerializer(config)
        return Response(serializer.data)

    def put(self, request, pk: int):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can update LIMS configurations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = get_object_or_404(LimsApiConfig, pk=pk)
        serializer = LimsApiConfigUpdateSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(LimsApiConfigSerializer(config).data)

    def delete(self, request, pk: int):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can delete LIMS configurations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        config = get_object_or_404(LimsApiConfig, pk=pk)
        config.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class LimsApiTestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        return Response(
            {"detail": "LIMS connection test is not implemented yet."},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class LimsApiSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int = None):
        return Response(
            {"detail": "LIMS synchronization is not implemented yet."},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class LimsSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        return Response(
            {"detail": "LIMS synchronization is not implemented yet."},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class TsvTemplateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pipeline_id: str):
        pipeline = get_object_or_404(Pipeline, pipeline_id=pipeline_id)

        content = "sample_id\tfastq_1\tfastq_2\n"
        filename = f"{pipeline.abbreviation}_template.tsv"

        response = HttpResponse(content, content_type="text/tab-separated-values")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class BarcodeTsvGenerateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = BarcodeTsvGenerateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        mapping_file = request.FILES.get('mapping_file')
        if not mapping_file:
            return Response(
                {"detail": "mapping_file is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_content = mapping_file.read()
        filename = mapping_file.name

        sample_id_column = serializer.validated_data['sample_id_column']
        barcode_column = serializer.validated_data['barcode_column']
        fastq_pattern = serializer.validated_data['fastq_pattern']
        flowcell_id = serializer.validated_data['flowcell_id']
        lane_ids = serializer.validated_data['lane_ids']
        read_suffixes = serializer.validated_data.get('read_suffixes')

        try:
            result = generate_barcode_tsv(
                file_content=file_content,
                filename=filename,
                sample_id_column=sample_id_column,
                barcode_column=barcode_column,
                fastq_pattern=fastq_pattern,
                flowcell_id=flowcell_id,
                lane_ids=lane_ids,
                read_suffixes=read_suffixes,
            )
        except ValueError as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        response = HttpResponse(
            result["content"],
            content_type="text/tab-separated-values",
        )
        response["Content-Disposition"] = 'attachment; filename="barcode_sample.tsv"'
        response["X-Preview"] = str(result["preview"])
        return response


class MergeExpressionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MergeExpressionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        files = request.FILES.getlist('files')
        if not files:
            return Response(
                {"detail": "files are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        files_data = [(f.read(), f.name) for f in files]
        id_column = serializer.validated_data['id_column']
        value_column = serializer.validated_data['value_column']

        try:
            result = merge_expression_files(
                files_data=files_data,
                id_column=id_column,
                value_column=value_column,
            )
        except ValueError as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        response = HttpResponse(
            result["content"],
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{result["filename"]}"'
        return response


class MergeVcfView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MergeVcfRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        files = request.FILES.getlist('files')
        if not files:
            return Response(
                {"detail": "files are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        files_data = [(f.read(), f.name) for f in files]

        result = merge_vcf_files(files_data=files_data)

        response = HttpResponse(
            result["content"],
            content_type="text/plain",
        )
        response["Content-Disposition"] = f'attachment; filename="{result["filename"]}"'
        return response
