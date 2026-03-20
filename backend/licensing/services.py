import uuid
from typing import Any, cast

from django.db import IntegrityError, transaction
from django.db.models import F
from django.apps import apps

from .lic_parser import parse_lic_file, validate_lic
from .models import LicenseBalance, LicenseImport, RSAKeyPair


class LicenseServiceError(Exception):
    status_code = 400

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code


class LicenseConflictError(LicenseServiceError):
    status_code = 409


class LicenseNotFoundError(LicenseServiceError):
    status_code = 404


class InsufficientLicenseBalanceError(LicenseServiceError):
    status_code = 409


class LicenseService:
    def import_license(self, uploaded_file, imported_by=None):
        file_content = self._read_upload_text(uploaded_file)

        try:
            lic_data = parse_lic_file(file_content)
        except ValueError as exc:
            raise LicenseServiceError(str(exc)) from exc

        pipeline_model = cast(Any, apps.get_model("pipelines", "Pipeline"))
        pipeline = pipeline_model.objects.filter(pipeline_id=lic_data.pipeline_id).first()
        if pipeline is None:
            raise LicenseNotFoundError("Pipeline not found for this license.")

        amount = self._validate_amount(lic_data.amount)
        lic_id = self._validate_lic_id(lic_data.lic_id)
        public_key = self._get_active_public_key()

        is_valid, error_message = validate_lic(lic_data, public_key)
        if not is_valid:
            raise LicenseServiceError(error_message or "License validation failed.")

        with cast(Any, transaction.atomic)():
            balance = self._get_balance_for_update(pipeline)

            if cast(Any, LicenseImport).objects.filter(lic_id=lic_id).exists():
                raise LicenseConflictError("License ID has already been imported.")

            cast(Any, LicenseBalance).objects.filter(pk=balance.pk).update(
                balance=F("balance") + amount,
                total_granted=F("total_granted") + amount,
            )

            try:
                imported = cast(Any, LicenseImport).objects.create(
                    pipeline=pipeline,
                    lic_id=lic_id,
                    amount=amount,
                    machine_id=lic_data.machine_id,
                    imported_by=imported_by,
                    is_initial=False,
                )
            except IntegrityError as exc:
                raise LicenseConflictError("License ID has already been imported.") from exc

            balance.refresh_from_db(fields=["balance", "total_granted", "total_consumed"])

        return imported, balance

    def get_balance(self, pipeline_id: str) -> LicenseBalance:
        pipeline_model = cast(Any, apps.get_model("pipelines", "Pipeline"))
        pipeline = pipeline_model.objects.filter(pipeline_id=pipeline_id).first()
        if pipeline is None:
            raise LicenseNotFoundError("Pipeline not found.")

        balance, _ = cast(Any, LicenseBalance).objects.get_or_create(
            pipeline=pipeline,
            defaults={"balance": 0, "total_granted": 0, "total_consumed": 0},
        )
        return balance

    def deduct(self, pipeline_id: str, count: int = 1) -> LicenseBalance:
        if count <= 0:
            raise LicenseServiceError("Deduction count must be greater than zero.")

        pipeline_model = cast(Any, apps.get_model("pipelines", "Pipeline"))
        pipeline = pipeline_model.objects.filter(pipeline_id=pipeline_id).first()
        if pipeline is None:
            raise LicenseNotFoundError("Pipeline not found.")

        cast(Any, LicenseBalance).objects.get_or_create(
            pipeline=pipeline,
            defaults={"balance": 0, "total_granted": 0, "total_consumed": 0},
        )

        with cast(Any, transaction.atomic)():
            updated = cast(Any, LicenseBalance).objects.filter(
                pipeline=pipeline,
                balance__gte=count,
            ).update(
                balance=F("balance") - count,
                total_consumed=F("total_consumed") + count,
            )

            if updated == 0:
                current_balance = cast(Any, LicenseBalance).objects.only("balance").get(pipeline=pipeline)
                raise InsufficientLicenseBalanceError(
                    f"Insufficient license balance. Available: {current_balance.balance}, requested: {count}."
                )

        return cast(Any, LicenseBalance).objects.get(pipeline=pipeline)

    def _get_active_public_key(self) -> str:
        key_pair = cast(Any, RSAKeyPair).objects.filter(is_active=True).order_by("-created_at").first()
        if key_pair is None:
            raise LicenseServiceError("No active RSA public key is configured for license validation.")
        return key_pair.public_key

    def _validate_lic_id(self, lic_id_value) -> uuid.UUID:
        try:
            return uuid.UUID(str(lic_id_value))
        except (TypeError, ValueError) as exc:
            raise LicenseServiceError("License ID is invalid.") from exc

    def _validate_amount(self, amount_value) -> int:
        try:
            amount = int(amount_value)
        except (TypeError, ValueError) as exc:
            raise LicenseServiceError("License amount must be an integer.") from exc

        if amount <= 0:
            raise LicenseServiceError("License amount must be greater than zero.")

        return amount

    def _read_upload_text(self, uploaded_file) -> str:
        file_name = getattr(uploaded_file, "name", "") or ""
        if file_name and not file_name.lower().endswith(".lic"):
            raise LicenseServiceError("Only .lic files are supported.")

        uploaded_file.seek(0)
        raw = uploaded_file.read()
        if isinstance(raw, str):
            return raw

        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise LicenseServiceError("License file must be UTF-8 encoded text.") from exc

    def _get_balance_for_update(self, pipeline) -> LicenseBalance:
        balance = cast(Any, LicenseBalance).objects.select_for_update().filter(pipeline=pipeline).first()
        if balance is not None:
            return balance

        return cast(Any, LicenseBalance).objects.create(
            pipeline=pipeline,
            balance=0,
            total_granted=0,
            total_consumed=0,
        )
