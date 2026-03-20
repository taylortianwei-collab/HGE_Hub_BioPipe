# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from __future__ import annotations

from typing import Any

from rest_framework import serializers


class BatchListSerializer(serializers.Serializer):
    """Serializer for batch list endpoint."""
    batch_id = serializers.CharField(read_only=True)
    pipeline_abbreviation = serializers.CharField(read_only=True)
    created_by = serializers.EmailField(read_only=True)
    project_id = serializers.IntegerField(read_only=True, allow_null=True)
    status = serializers.CharField(read_only=True)
    completed_samples = serializers.IntegerField(read_only=True)
    failed_samples = serializers.IntegerField(read_only=True)
    total_samples = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.FloatField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True, allow_null=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    run_time_seconds = serializers.FloatField(read_only=True)


class BatchDetailSerializer(serializers.Serializer):
    """Serializer for batch detail endpoint."""
    batch_id = serializers.CharField(read_only=True)
    pipeline_id = serializers.CharField(read_only=True)
    pipeline_abbreviation = serializers.CharField(read_only=True)
    pipeline_name = serializers.CharField(read_only=True)
    created_by = serializers.EmailField(read_only=True)
    project_id = serializers.IntegerField(read_only=True, allow_null=True)
    project_name = serializers.CharField(read_only=True, allow_null=True)
    status = serializers.CharField(read_only=True)
    output_dir = serializers.CharField(read_only=True)
    sif_path = serializers.CharField(read_only=True)
    work_sh_path = serializers.CharField(read_only=True)
    log_path = serializers.CharField(read_only=True)
    parameters = serializers.DictField(read_only=True)
    pid = serializers.IntegerField(read_only=True, allow_null=True)
    celery_task_id = serializers.CharField(read_only=True, allow_null=True)
    completed_samples = serializers.IntegerField(read_only=True)
    failed_samples = serializers.IntegerField(read_only=True)
    total_samples = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.FloatField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True, allow_null=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_heartbeat = serializers.DateTimeField(read_only=True, allow_null=True)
    run_time_seconds = serializers.FloatField(read_only=True)


class BatchStatusSerializer(serializers.Serializer):
    """Lightweight serializer for batch status polling."""
    batch_id = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    completed_samples = serializers.IntegerField(read_only=True)
    failed_samples = serializers.IntegerField(read_only=True)
    total_samples = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.FloatField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True, allow_null=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_heartbeat = serializers.DateTimeField(read_only=True, allow_null=True)


class SampleSerializer(serializers.Serializer):
    """Serializer for sample within a batch."""
    sample_id = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    log_path = serializers.CharField(read_only=True)
    result_dir = serializers.CharField(read_only=True)
    report_path = serializers.CharField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True, allow_null=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    license_deducted = serializers.BooleanField(read_only=True)


class RerunRequestSerializer(serializers.Serializer):
    """Serializer for rerun request body."""
    sample_ids = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=False,
        help_text="List of sample IDs to rerun."
    )

    def validate_sample_ids(self, value: list[str]) -> list[str]:
        if not value:
            raise serializers.ValidationError("sample_ids must contain at least one sample ID.")
        return [str(item).strip() for item in value if str(item).strip()]


class DeleteSampleRequestSerializer(serializers.Serializer):
    """Serializer for delete samples request body."""
    sample_ids = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=False,
        help_text="List of sample IDs to delete."
    )

    def validate_sample_ids(self, value: list[str]) -> list[str]:
        if not value:
            raise serializers.ValidationError("sample_ids must contain at least one sample ID.")
        return [str(item).strip() for item in value if str(item).strip()]


class TaskMonitorSettingSerializer(serializers.Serializer):
    """Serializer for user monitor settings."""
    visible_columns = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list
    )
    column_labels = serializers.DictField(
        child=serializers.CharField(),
        required=False,
        default=dict
    )
    column_order = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list
    )
    default_page_size = serializers.IntegerField(
        required=False,
        default=20,
        min_value=5,
        max_value=100
    )

    def validate_visible_columns(self, value: list[str]) -> list[str]:
        allowed_columns = {
            "batch_id", "pipeline_abbreviation", "created_by", "project_id",
            "status", "completed_samples", "failed_samples", "total_samples",
            "progress_percentage", "created_at", "started_at", "completed_at",
            "run_time_seconds"
        }
        for col in value:
            if col not in allowed_columns:
                raise serializers.ValidationError(
                    f"Invalid column '{col}'. Allowed columns: {', '.join(sorted(allowed_columns))}."
                )
        return value

    def validate_column_order(self, value: list[str]) -> list[str]:
        allowed_columns = {
            "batch_id", "pipeline_abbreviation", "created_by", "project_id",
            "status", "completed_samples", "failed_samples", "total_samples",
            "progress_percentage", "created_at", "started_at", "completed_at",
            "run_time_seconds"
        }
        for col in value:
            if col not in allowed_columns:
                raise serializers.ValidationError(
                    f"Invalid column '{col}' in order. Allowed columns: {', '.join(sorted(allowed_columns))}."
                )
        return value
