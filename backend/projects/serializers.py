# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Project, ProjectSample, ProjectDelivery


class ProjectListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    created_by_email = serializers.EmailField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    closed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    delivered_at = serializers.DateTimeField(read_only=True, allow_null=True)
    batch_count = serializers.IntegerField(read_only=True)
    sample_count = serializers.IntegerField(read_only=True)


class ProjectDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    created_by_email = serializers.EmailField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    closed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    delivered_at = serializers.DateTimeField(read_only=True, allow_null=True)
    batch_count = serializers.IntegerField(read_only=True)
    samples = serializers.ListField(read_only=True)
    deliveries = serializers.ListField(read_only=True)


class ProjectCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new project."""

    class Meta:
        model = Project
        fields = ['name', 'description']

    def validate_name(self, value: str) -> str:
        if Project.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("A project with this name already exists.")
        return value


class ProjectUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating a project."""

    class Meta:
        model = Project
        fields = ['name', 'description']

    def validate_name(self, value: str) -> str:
        instance = self.instance
        if instance and Project.objects.filter(name__iexact=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("A project with this name already exists.")
        return value


class ProjectSampleAttachSerializer(serializers.Serializer):
    """Serializer for attaching a sample to a project."""
    sample_id = serializers.CharField(max_length=255)
    batch_id = serializers.CharField(max_length=50, required=False, allow_blank=True)

    def validate_sample_id(self, value: str) -> str:
        return value.strip()


class ProjectSampleDetachSerializer(serializers.Serializer):
    """Serializer for detaching a sample from a project."""
    sample_id = serializers.CharField(max_length=255)


class ProjectDeliverySerializer(serializers.ModelSerializer):
    """Serializer for project delivery creation."""
    initiated_by_email = serializers.EmailField(source='initiated_by.email', read_only=True)

    class Meta:
        model = ProjectDelivery
        fields = [
            'id',
            'delivery_type',
            'destination',
            'config',
            'include_patterns',
            'exclude_patterns',
            'status',
            'error_message',
            'total_files',
            'transferred_files',
            'total_size_bytes',
            'progress_percentage',
            'initiated_by_email',
            'initiated_at',
            'completed_at',
        ]
        read_only_fields = [
            'id',
            'status',
            'error_message',
            'total_files',
            'transferred_files',
            'total_size_bytes',
            'progress_percentage',
            'initiated_at',
            'completed_at',
        ]


class ProjectDeliveryCreateSerializer(serializers.Serializer):
    """Serializer for creating a project delivery."""
    delivery_type = serializers.ChoiceField(choices=ProjectDelivery.DELIVERY_TYPE_CHOICES)
    destination = serializers.CharField(max_length=1000)
    config = serializers.DictField(required=False, default=dict)
    include_patterns = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
        help_text="File patterns to include (e.g., ['*.html', '*.tsv'])"
    )
    exclude_patterns = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
        help_text="File patterns to exclude (e.g., ['work/', '*.log'])"
    )


class DeliveryStatusSerializer(serializers.Serializer):
    """Lightweight serializer for delivery status polling."""
    id = serializers.IntegerField(read_only=True)
    delivery_type = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    error_message = serializers.CharField(read_only=True)
    total_files = serializers.IntegerField(read_only=True)
    transferred_files = serializers.IntegerField(read_only=True)
    total_size_bytes = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.FloatField(read_only=True)
    initiated_at = serializers.DateTimeField(read_only=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
