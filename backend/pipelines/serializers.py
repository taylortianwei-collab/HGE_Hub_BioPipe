from rest_framework import serializers

from pipelines.models import Pipeline


class PipelineListSerializer(serializers.ModelSerializer):
    license_balance = serializers.IntegerField(source="license_balance.balance", read_only=True)

    class Meta:
        model = Pipeline
        fields = [
            "pipeline_id",
            "name",
            "abbreviation",
            "version",
            "category",
            "is_active",
            "license_balance",
            "created_at",
        ]
        read_only_fields = fields


class PipelineSerializer(serializers.ModelSerializer):
    license_balance = serializers.IntegerField(source="license_balance.balance", read_only=True)

    class Meta:
        model = Pipeline
        fields = [
            "pipeline_id",
            "name",
            "abbreviation",
            "version",
            "description",
            "category",
            "vendor",
            "homepage",
            "contact_name",
            "contact_email",
            "engine_type",
            "engine_entry",
            "compute_runtime",
            "compute_image",
            "compute_image_size_mb",
            "icon",
            "readme_content",
            "storage_path",
            "tsv_columns",
            "default_params",
            "capabilities",
            "compatibility_os",
            "compatibility_arch",
            "is_active",
            "license_balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PipelineImportSerializer(serializers.Serializer):
    file = serializers.FileField(required=True)
