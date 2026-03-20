import shutil
from pathlib import Path

from django.http import FileResponse, Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from pipelines.models import Pipeline
from pipelines.serializers import PipelineImportSerializer, PipelineListSerializer, PipelineSerializer
from pipelines.services import PipelineImportError, PipelineImportService


class PipelineViewSet(viewsets.ModelViewSet):
    queryset = Pipeline.objects.all().prefetch_related("license_balance")
    lookup_field = "pipeline_id"

    def get_serializer_class(self):
        if self.action == "list":
            return PipelineListSerializer
        if self.action == "import_pipeline":
            return PipelineImportSerializer
        return PipelineSerializer

    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_pipeline(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = PipelineImportService()
        try:
            pipeline = service.import_pipeline(serializer.validated_data["file"])
        except PipelineImportError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        response_serializer = PipelineSerializer(pipeline, context=self.get_serializer_context())
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="icon")
    def icon(self, request, pipeline_id=None):
        pipeline = self.get_object()
        if not pipeline.icon:
            raise Http404

        pipeline.icon.open("rb")
        return FileResponse(pipeline.icon.file, content_type="image/png")

    @action(detail=True, methods=["get"], url_path="defaults")
    def defaults(self, request, pipeline_id=None):
        pipeline = self.get_object()
        return Response(pipeline.default_params, status=status.HTTP_200_OK)

    def perform_destroy(self, instance):
        storage_path = instance.storage_path
        if instance.icon:
            instance.icon.delete(save=False)
        super().perform_destroy(instance)

        if storage_path:
            path = Path(storage_path)
            if path.exists() and path.is_dir():
                shutil.rmtree(path)
