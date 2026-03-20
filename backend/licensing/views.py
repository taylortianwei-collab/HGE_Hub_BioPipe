from typing import Any, cast

from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .email import send_topup_request
from .serializers import LicenseBalanceSerializer, LicenseImportSerializer, TopupRequestSerializer
from .services import LicenseService, LicenseServiceError


class LicenseImportView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = LicenseImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = cast(dict[str, Any], serializer.validated_data)

        service = LicenseService()
        try:
            imported, balance = service.import_license(
                validated_data["file"],
                imported_by=request.user,
            )
        except LicenseServiceError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        return Response(
            {
                "detail": "License imported successfully.",
                "pipeline_id": imported.pipeline.pipeline_id,
                "lic_id": str(imported.lic_id),
                "amount": imported.amount,
                "balance": balance.balance,
            },
            status=status.HTTP_201_CREATED,
        )


class PipelineLicenseBalanceView(APIView):
    def get(self, request, pipeline_id: str):
        service = LicenseService()
        try:
            balance = service.get_balance(pipeline_id)
        except LicenseServiceError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        serializer = LicenseBalanceSerializer(
            {
                "pipeline_id": pipeline_id,
                "balance": balance.balance,
                "total_granted": balance.total_granted,
                "total_consumed": balance.total_consumed,
            }
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class PipelineLicenseTopupRequestView(APIView):
    def post(self, request, pipeline_id: str):
        serializer = TopupRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = cast(dict[str, Any], serializer.validated_data)

        service = LicenseService()
        try:
            balance = service.get_balance(pipeline_id)
        except LicenseServiceError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        send_topup_request(
            pipeline_id=pipeline_id,
            requester_email=request.user.email,
            balance=int(cast(Any, balance).balance),
            message=str(validated_data.get("message", "")),
        )

        return Response(
            {"detail": "Top-up request sent successfully."},
            status=status.HTTP_202_ACCEPTED,
        )
