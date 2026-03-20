# pyright: reportMissingImports=false
from __future__ import annotations

from typing import Any, cast

from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from pipelines.models import Pipeline

from .serializers import (
    AnalysisPreviewRequestSerializer,
    AnalysisPreviewResponseSerializer,
    AnalysisTriggerMultiResponseSerializer,
    AnalysisTriggerRequestSerializer,
    AnalysisTriggerResponseSerializer,
    PipelineDefaultsResponseSerializer,
)
from .services import AnalysisService, AnalysisServiceError


class AnalysisPreviewView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = AnalysisPreviewRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = cast(dict[str, Any], serializer.validated_data)

        try:
            preview_data = AnalysisService.preview_analysis(
                pipeline_id=payload["pipeline_id"],
                sample_file=payload["sample_file"],
                params=payload.get("params") or {},
            )
        except AnalysisServiceError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        response_serializer = AnalysisPreviewResponseSerializer(preview_data)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class PipelineDefaultsView(APIView):
    def get(self, request, pipeline_id: str):
        try:
            pipeline = cast(Any, Pipeline).objects.get(pipeline_id=pipeline_id)
        except cast(Any, Pipeline).DoesNotExist:
            return Response({"detail": "Pipeline not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PipelineDefaultsResponseSerializer(
            {"parameters": pipeline.default_params or {}}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AnalysisTriggerView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = AnalysisTriggerRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = cast(dict[str, Any], serializer.validated_data)

        try:
            pipeline_id = str(payload.get("pipeline_id") or "").strip()
            if pipeline_id:
                trigger_data = AnalysisService.trigger_analysis(
                    pipeline_id=pipeline_id,
                    sample_file=payload["sample_file"],
                    output_dir=payload["output_dir"],
                    sif_path=payload["sif_path"],
                    params=payload.get("params") or {},
                    user=request.user,
                )
                response_serializer = AnalysisTriggerResponseSerializer(trigger_data)
            else:
                trigger_data = AnalysisService.trigger_multi_pipeline_analysis(
                    sample_file=payload["sample_file"],
                    output_dir=payload["output_dir"],
                    sif_path=payload["sif_path"],
                    params=payload.get("params") or {},
                    params_per_pipeline=payload.get("params_per_pipeline") or {},
                    user=request.user,
                )
                response_serializer = AnalysisTriggerMultiResponseSerializer(trigger_data)
        except AnalysisServiceError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
