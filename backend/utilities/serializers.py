# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from __future__ import annotations

from rest_framework import serializers

from .models import AuditLog, Notification, LimsApiConfig


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'id',
            'level',
            'title',
            'message',
            'source',
            'related_type',
            'related_id',
            'is_read',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class NotificationListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'id',
            'level',
            'title',
            'message',
            'source',
            'is_read',
            'created_at',
        ]
        read_only_fields = fields


class UnreadCountSerializer(serializers.Serializer):
    count = serializers.IntegerField(read_only=True)


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True, allow_null=True)

    class Meta:
        model = AuditLog
        fields = [
            'id',
            'user',
            'user_email',
            'action',
            'target_type',
            'target_id',
            'details',
            'ip_address',
            'created_at',
        ]
        read_only_fields = fields


class LimsApiConfigSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(source='created_by.email', read_only=True)

    class Meta:
        model = LimsApiConfig
        fields = [
            'id',
            'name',
            'base_url',
            'auth_type',
            'credentials',
            'is_active',
            'created_by_email',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at', 'created_by_email']


class LimsApiConfigCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = LimsApiConfig
        fields = ['name', 'base_url', 'auth_type', 'credentials', 'is_active']

    def validate_name(self, value: str) -> str:
        if LimsApiConfig.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("A LIMS config with this name already exists.")
        return value


class LimsApiConfigUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = LimsApiConfig
        fields = ['name', 'base_url', 'auth_type', 'credentials', 'is_active']

    def validate_name(self, value: str) -> str:
        instance = self.instance
        if instance and LimsApiConfig.objects.filter(name__iexact=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("A LIMS config with this name already exists.")
        return value


class TsvTemplateSerializer(serializers.Serializer):
    pipeline_id = serializers.CharField(max_length=255)


class BarcodeTsvGenerateRequestSerializer(serializers.Serializer):
    sample_id_column = serializers.CharField(required=True)
    barcode_column = serializers.CharField(required=True)
    fastq_pattern = serializers.CharField(required=True)
    flowcell_id = serializers.CharField(required=True)
    lane_ids = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=False,
        required=True,
    )
    read_suffixes = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_null=True,
    )


class MergeExpressionRequestSerializer(serializers.Serializer):
    id_column = serializers.CharField(required=True)
    value_column = serializers.CharField(required=True)


class MergeVcfRequestSerializer(serializers.Serializer):
    pass
