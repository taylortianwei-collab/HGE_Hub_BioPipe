import fnmatch
import os
import shutil
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, BinaryIO, cast

import yaml
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction

from licensing.models import LicenseBalance
from pipelines.models import Pipeline


class PipelineImportError(Exception):
    status_code = 400

    def __init__(self, message, status_code=None):
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code


class PipelineConflictError(PipelineImportError):
    status_code = 409


class PipelinePayloadTooLargeError(PipelineImportError):
    status_code = 413


class PipelineImportService:
    REQUIRED_FILES = {"manifest.yaml", "pipeline/main.nf", "pipeline/nextflow"}
    BACKUP_PATTERNS = ("*_bakup", "*~", "*~~")

    MAX_ARCHIVE_SIZE = 2 * 1024 * 1024 * 1024
    MAX_MEMBER_SIZE = 512 * 1024 * 1024
    MAX_TOTAL_EXTRACTED_SIZE = 2 * 1024 * 1024 * 1024

    def import_pipeline(self, uploaded_file):
        self._validate_archive_size(uploaded_file)

        with TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)
            archive_path = temp_dir_path / "upload.tar.gz"
            self._persist_upload(uploaded_file, archive_path)

            if not tarfile.is_tarfile(archive_path):
                raise PipelineImportError("Invalid archive. Please upload a valid .tar.gz file.")

            extract_root = temp_dir_path / "extracted"
            extract_root.mkdir(parents=True, exist_ok=True)

            manifest_data, icon_bytes = self._extract_and_validate_archive(archive_path, extract_root)
            pipeline = self._create_pipeline_records(manifest_data, extract_root, icon_bytes)

        return pipeline

    def _validate_archive_size(self, uploaded_file):
        size = getattr(uploaded_file, "size", None)
        if size is not None and size > self.MAX_ARCHIVE_SIZE:
            raise PipelinePayloadTooLargeError("Archive is too large.")

    def _persist_upload(self, uploaded_file, archive_path: Path):
        uploaded_file.seek(0)
        with archive_path.open("wb") as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

    def _extract_and_validate_archive(self, archive_path: Path, extract_root: Path):
        with tarfile.open(archive_path, mode="r:gz") as tar:
            members = tar.getmembers()
            if not members:
                raise PipelineImportError("Archive is empty.")

            root_prefix = self._detect_common_root_prefix(members)
            normalized_members = set()
            total_size = 0

            for member in members:
                normalized = self._normalize_member_name(member.name)
                if not normalized:
                    continue

                self._validate_member_path(normalized)

                if member.islnk() or member.issym():
                    raise PipelineImportError("Archive contains links, which are not allowed.")

                if member.isdir():
                    normalized_members.add(normalized)
                    continue

                if not member.isfile():
                    raise PipelineImportError("Archive contains unsupported entry types.")

                if member.size > self.MAX_MEMBER_SIZE:
                    raise PipelinePayloadTooLargeError("A file in the archive exceeds size limits.")

                total_size += member.size
                if total_size > self.MAX_TOTAL_EXTRACTED_SIZE:
                    raise PipelinePayloadTooLargeError("Archive extracted contents exceed size limits.")

                file_name = Path(normalized).name
                if self._is_backup_file(file_name):
                    continue

                self._safe_extract_file(tar, member, extract_root, normalized)
                normalized_members.add(normalized)

        manifest_rel_path = self._resolve_required_path("manifest.yaml", normalized_members, root_prefix)
        pipeline_main_rel_path = self._resolve_required_path("pipeline/main.nf", normalized_members, root_prefix)
        pipeline_nf_rel_path = self._resolve_required_path("pipeline/nextflow", normalized_members, root_prefix)

        if not manifest_rel_path or not pipeline_main_rel_path or not pipeline_nf_rel_path:
            raise PipelineImportError(
                "Archive is missing required files: manifest.yaml, pipeline/main.nf, pipeline/nextflow."
            )

        manifest_data = self._load_manifest(extract_root / manifest_rel_path)
        icon_bytes = self._read_optional_icon(extract_root, normalized_members, root_prefix)
        return manifest_data, icon_bytes

    def _safe_extract_file(self, tar, member, extract_root: Path, normalized: str):
        destination_path = extract_root / normalized
        destination_path.parent.mkdir(parents=True, exist_ok=True)

        source = tar.extractfile(member)
        if source is None:
            raise PipelineImportError("Failed to extract archive contents.")

        tar_source = cast(BinaryIO, source)
        try:
            with destination_path.open("wb") as destination:
                shutil.copyfileobj(tar_source, destination)
        finally:
            tar_source.close()

    def _load_manifest(self, manifest_path: Path):
        try:
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise PipelineImportError("manifest.yaml is invalid YAML.") from exc
        except UnicodeDecodeError as exc:
            raise PipelineImportError("manifest.yaml must be UTF-8 text.") from exc

        if not isinstance(manifest, dict):
            raise PipelineImportError("manifest.yaml must define a YAML object.")

        required_fields = ["id", "name", "abbreviation", "version"]
        missing_fields = [field for field in required_fields if not str(manifest.get(field, "")).strip()]
        if missing_fields:
            raise PipelineImportError(
                f"manifest.yaml is missing required fields: {', '.join(missing_fields)}."
            )

        return manifest

    def _create_pipeline_records(self, manifest: dict, extract_root: Path, icon_bytes: bytes | None):
        pipeline_id = str(manifest.get("id", "")).strip()
        version = str(manifest.get("version", "")).strip()

        existing = Pipeline.objects.filter(pipeline_id=pipeline_id).first()
        if existing and existing.version == version:
            raise PipelineConflictError("A pipeline with the same pipeline_id and version already exists.")
        if existing:
            raise PipelineConflictError("A pipeline with the same pipeline_id already exists.")

        destination_dir = Path(settings.MEDIA_ROOT) / "pipelines" / f"{pipeline_id}_v{version}"
        if destination_dir.exists():
            raise PipelineConflictError("Pipeline storage path already exists for this pipeline version.")

        with cast(Any, transaction.atomic)():
            shutil.copytree(extract_root, destination_dir)

            pipeline = Pipeline.objects.create(
                pipeline_id=pipeline_id,
                name=str(manifest.get("name", "")).strip(),
                abbreviation=str(manifest.get("abbreviation", "")).strip(),
                version=version,
                description=str(manifest.get("description", "") or "").strip(),
                category=str(manifest.get("category", "") or "").strip(),
                vendor=str(manifest.get("vendor", "") or "").strip(),
                homepage=str(manifest.get("homepage", "") or "").strip(),
                contact_name=str((manifest.get("contact") or {}).get("name", "") or "").strip(),
                contact_email=str((manifest.get("contact") or {}).get("email", "") or "").strip(),
                engine_type=str((manifest.get("engine") or {}).get("type", "nextflow") or "nextflow").strip(),
                engine_entry=str((manifest.get("engine") or {}).get("entry", "pipeline/main.nf") or "pipeline/main.nf").strip(),
                compute_runtime=str((manifest.get("compute") or {}).get("runtime", "apptainer") or "apptainer").strip(),
                compute_image=str((manifest.get("compute") or {}).get("image", "") or "").strip(),
                compute_image_size_mb=int((manifest.get("compute") or {}).get("image_size_mb", 0) or 0),
                readme_content=str(manifest.get("readme", "") or ""),
                storage_path=str(destination_dir),
                tsv_columns=self._manifest_tsv_columns(manifest),
                default_params=self._manifest_default_params(manifest),
                capabilities=self._manifest_list_field(manifest.get("capabilities")),
                compatibility_os=self._manifest_list_field((manifest.get("compatibility") or {}).get("os")),
                compatibility_arch=self._manifest_list_field((manifest.get("compatibility") or {}).get("arch")),
                is_active=True,
            )

            if icon_bytes is not None:
                pipeline.icon.save(f"{pipeline_id}_v{version}.png", ContentFile(icon_bytes), save=True)

            initial_grant = int((manifest.get("license") or {}).get("initiate", 0) or 0)
            LicenseBalance.objects.create(
                pipeline=pipeline,
                balance=initial_grant,
                total_granted=initial_grant,
                total_consumed=0,
            )

        return pipeline

    def _detect_common_root_prefix(self, members):
        top_levels = set()
        for member in members:
            normalized = self._normalize_member_name(member.name)
            if not normalized:
                continue
            top_levels.add(normalized.split("/", 1)[0])

        if len(top_levels) == 1:
            return next(iter(top_levels))
        return ""

    def _resolve_required_path(self, required: str, normalized_members: set[str], root_prefix: str):
        if required in normalized_members:
            return required

        if root_prefix:
            prefixed = f"{root_prefix}/{required}"
            if prefixed in normalized_members:
                return prefixed

        return None

    def _read_optional_icon(self, extract_root: Path, normalized_members: set[str], root_prefix: str):
        candidates = ["icon.png", "icon.jpg", "icon.jpeg"]
        if root_prefix:
            candidates.extend([f"{root_prefix}/icon.png", f"{root_prefix}/icon.jpg", f"{root_prefix}/icon.jpeg"])

        for candidate in candidates:
            if candidate in normalized_members:
                return (extract_root / candidate).read_bytes()
        return None

    def _normalize_member_name(self, name: str):
        normalized = name.replace("\\", "/").strip("/")
        if normalized in {"", "."}:
            return ""
        return os.path.normpath(normalized).replace("\\", "/")

    def _validate_member_path(self, normalized_name: str):
        if normalized_name.startswith("/"):
            raise PipelineImportError("Archive contains absolute paths, which are not allowed.")
        if normalized_name == ".." or normalized_name.startswith("../"):
            raise PipelineImportError("Archive contains path traversal entries.")
        if "/../" in normalized_name:
            raise PipelineImportError("Archive contains path traversal entries.")

    def _is_backup_file(self, file_name: str):
        return any(fnmatch.fnmatch(file_name, pattern) for pattern in self.BACKUP_PATTERNS)

    def _manifest_tsv_columns(self, manifest: dict):
        raw = manifest.get("TSV")
        if raw is None:
            raw = manifest.get("tsv")
        return self._manifest_list_field(raw)

    def _manifest_default_params(self, manifest: dict):
        raw = manifest.get("defaults")
        if isinstance(raw, dict):
            return raw
        return {}

    def _manifest_list_field(self, value):
        if isinstance(value, list):
            return value
        return []
