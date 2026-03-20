from rest_framework import serializers


class LicenseImportSerializer(serializers.Serializer):
    file = serializers.FileField(required=True)

    def validate_file(self, value):
        file_name = (value.name or "").lower()
        if not file_name.endswith(".lic"):
            raise serializers.ValidationError("Only .lic files are supported.")
        return value


class LicenseBalanceSerializer(serializers.Serializer):
    pipeline_id = serializers.CharField(read_only=True)
    balance = serializers.IntegerField(read_only=True)
    total_granted = serializers.IntegerField(read_only=True)
    total_consumed = serializers.IntegerField(read_only=True)


class TopupRequestSerializer(serializers.Serializer):
    message = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
