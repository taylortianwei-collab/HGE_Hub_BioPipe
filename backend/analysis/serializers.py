from __future__ import annotations

from pathlib import Path

from rest_framework import serializers


class AnalysisPreviewRequestSerializer(serializers.Serializer):
    pipeline_id = serializers.CharField(required=True)
    sample_file = serializers.FileField(required=True)
    params = serializers.JSONField(required=False, default=dict)

    SUPPORTED_SAMPLE_SUFFIXES = {".tsv", ".csv", ".json", ".xlsx"}

    def validate_sample_file(self, value):
        suffix = Path(value.name).suffix.lower()
        if suffix not in self.SUPPORTED_SAMPLE_SUFFIXES:
            allowed_formats = ", ".join(sorted(self.SUPPORTED_SAMPLE_SUFFIXES))
            raise serializers.ValidationError(
                f"Unsupported sample file format. Allowed formats: {allowed_formats}."
            )
        return value

    def validate_params(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("params must be a JSON object.")
        return value


class AnalysisPreviewResponseSerializer(serializers.Serializer):
    samples = serializers.ListField(child=serializers.DictField(), read_only=True)
    parameters = serializers.DictField(read_only=True)


class AnalysisTriggerRequestSerializer(serializers.Serializer):
    pipeline_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    sample_file = serializers.FileField(required=True)
    output_dir = serializers.CharField(required=True)
    sif_path = serializers.CharField(required=True)
    params = serializers.JSONField(required=False, default=dict)
    params_per_pipeline = serializers.JSONField(required=False, default=dict)

    SUPPORTED_SAMPLE_SUFFIXES = {".tsv", ".csv", ".json", ".xlsx"}

    def validate_sample_file(self, value):
        suffix = Path(value.name).suffix.lower()
        if suffix not in self.SUPPORTED_SAMPLE_SUFFIXES:
            allowed_formats = ", ".join(sorted(self.SUPPORTED_SAMPLE_SUFFIXES))
            raise serializers.ValidationError(
                f"Unsupported sample file format. Allowed formats: {allowed_formats}."
            )
        return value

    def validate_output_dir(self, value: str) -> str:
        normalized = str(value).strip()
        if not normalized:
            raise serializers.ValidationError("output_dir must not be empty.")
        return normalized

    def validate_sif_path(self, value: str) -> str:
        normalized = str(value).strip()
        if not normalized:
            raise serializers.ValidationError("sif_path must not be empty.")
        return normalized

    def validate_params(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("params must be a JSON object.")
        return value

    def validate_params_per_pipeline(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("params_per_pipeline must be a JSON object.")

        normalized: dict[str, dict] = {}
        for key, pipeline_params in value.items():
            pipeline_key = str(key).strip()
            if not pipeline_key:
                raise serializers.ValidationError("params_per_pipeline keys must not be empty.")
            if pipeline_params is None:
                normalized[pipeline_key] = {}
                continue
            if not isinstance(pipeline_params, dict):
                raise serializers.ValidationError(
                    "Each params_per_pipeline value must be a JSON object."
                )
            normalized[pipeline_key] = pipeline_params

        return normalized

    def validate(self, attrs):
        pipeline_id = str(attrs.get("pipeline_id") or "").strip()
        attrs["pipeline_id"] = pipeline_id
        return attrs


class AnalysisTriggerResponseSerializer(serializers.Serializer):
    batch_id = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    total_samples = serializers.IntegerField(read_only=True)
    output_dir = serializers.CharField(read_only=True)
    work_sh_path = serializers.CharField(read_only=True)
    log_path = serializers.CharField(read_only=True)
    parameters = serializers.DictField(read_only=True)


class AnalysisTriggerMultiResponseSerializer(serializers.Serializer):
    batches = AnalysisTriggerResponseSerializer(many=True, read_only=True)


class PipelineDefaultsResponseSerializer(serializers.Serializer):
    parameters = serializers.DictField(read_only=True)
