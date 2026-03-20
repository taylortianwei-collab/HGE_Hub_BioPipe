# pyright: reportMissingImports=false
from __future__ import annotations

import json
import shutil
import tempfile
from collections import OrderedDict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from django.db import transaction

from licensing.services import LicenseService
from pipelines.models import Pipeline

from .models import Batch, Sample
from .parsers import SampleParser


class AnalysisServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


class AnalysisService:
    SUPPORTED_SAMPLE_SUFFIXES = {".tsv", ".csv", ".json", ".xlsx"}
    FALLBACK_COLUMNS = ["sample_id", "fastq_1", "fastq_2"]
    MULTI_PIPELINE_REQUIRED_COLUMNS = ["pipeline_id", "sample_id", "fastq_1"]

    @classmethod
    def preview_analysis(
        cls,
        pipeline_id: str,
        sample_file,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pipeline = cls._get_pipeline_or_404(pipeline_id)
        expected_columns = cls._get_expected_columns(pipeline)

        try:
            merged_samples = cls._parse_and_merge_uploaded_samples(sample_file, expected_columns)
        except ValueError as exc:
            raise AnalysisServiceError(str(exc), status_code=400) from exc

        parameters = cls._deep_merge_dicts(
            cast(dict[str, Any], pipeline.default_params or {}),
            params or {},
        )
        return {
            "samples": merged_samples,
            "parameters": parameters,
        }

    @classmethod
    def trigger_analysis(
        cls,
        pipeline_id: str,
        sample_file,
        output_dir: str,
        sif_path: str,
        params: dict[str, Any] | None,
        user,
    ) -> dict[str, Any]:
        pipeline = cls._get_pipeline_or_404(pipeline_id)
        expected_columns = cls._get_expected_columns(pipeline)

        try:
            merged_samples = cls._parse_and_merge_uploaded_samples(sample_file, expected_columns)
        except ValueError as exc:
            raise AnalysisServiceError(str(exc), status_code=400) from exc

        return cls._trigger_analysis_from_merged_samples(
            pipeline=pipeline,
            merged_samples=merged_samples,
            output_dir=output_dir,
            sif_path=sif_path,
            params=params,
            user=user,
            check_license=True,
        )

    @classmethod
    def trigger_multi_pipeline_analysis(
        cls,
        sample_file,
        output_dir: str,
        sif_path: str,
        params: dict[str, Any] | None,
        params_per_pipeline: dict[str, dict[str, Any]] | None,
        user,
    ) -> dict[str, Any]:
        try:
            parsed_rows = cls._parse_uploaded_samples(
                sample_file,
                expected_columns=cls.MULTI_PIPELINE_REQUIRED_COLUMNS,
            )
        except ValueError as exc:
            raise AnalysisServiceError(str(exc), status_code=400) from exc

        rows_by_pipeline_id = cls._group_rows_by_pipeline_id(parsed_rows)
        pipeline_ids = list(rows_by_pipeline_id.keys())
        pipelines_by_id = cls._get_pipelines_for_multi_or_400(pipeline_ids)

        prepared_batches: list[dict[str, Any]] = []
        for pid, pipeline_rows in rows_by_pipeline_id.items():
            pipeline = pipelines_by_id[pid]
            merged_samples = SampleParser.merge_multi_lane_samples(pipeline_rows)
            pipeline_overrides = (params_per_pipeline or {}).get(pid) or {}
            merged_override_params = cls._deep_merge_dicts(params or {}, pipeline_overrides)
            prepared_batches.append(
                {
                    "pipeline": pipeline,
                    "merged_samples": merged_samples,
                    "params": merged_override_params,
                }
            )

        for prepared in prepared_batches:
            pipeline = cast(Pipeline, prepared["pipeline"])
            merged_samples = cast(list[dict[str, str]], prepared["merged_samples"])
            required_samples = len(cls._normalize_samples_for_db(merged_samples))
            cls._check_license_balance(pipeline, required_samples)

        created_batch_dirs: list[Path] = []
        created_batches: list[dict[str, Any]] = []
        try:
            with cast(Any, transaction.atomic)():
                for prepared in prepared_batches:
                    batch_data = cls._trigger_analysis_from_merged_samples(
                        pipeline=cast(Pipeline, prepared["pipeline"]),
                        merged_samples=cast(list[dict[str, str]], prepared["merged_samples"]),
                        output_dir=output_dir,
                        sif_path=sif_path,
                        params=cast(dict[str, Any], prepared["params"]),
                        user=user,
                        check_license=False,
                    )
                    created_batches.append(batch_data)
                    created_batch_dirs.append(Path(batch_data["output_dir"]))
        except Exception:
            for batch_dir in created_batch_dirs:
                shutil.rmtree(batch_dir, ignore_errors=True)
            raise

        return {"batches": created_batches}

    @classmethod
    def _trigger_analysis_from_merged_samples(
        cls,
        pipeline: Pipeline,
        merged_samples: list[dict[str, str]],
        output_dir: str,
        sif_path: str,
        params: dict[str, Any] | None,
        user,
        *,
        check_license: bool,
    ) -> dict[str, Any]:

        parameters = cls._deep_merge_dicts(
            cast(dict[str, Any], pipeline.default_params or {}),
            params or {},
        )
        profile = str(parameters.get("profile") or "local").strip()
        if not profile:
            raise AnalysisServiceError("profile must not be empty.", status_code=400)

        runtime_params = parameters.get("params") or {}
        if not isinstance(runtime_params, dict):
            raise AnalysisServiceError("parameters.params must be an object.", status_code=400)

        normalized_samples = cls._normalize_samples_for_db(merged_samples)
        required_samples = len(normalized_samples)

        if check_license:
            cls._check_license_balance(pipeline, required_samples)

        batch_id = cls._generate_batch_id(pipeline)
        batch_dir = Path(output_dir) / batch_id
        sample_tsv_path = batch_dir / "sample.tsv"
        work_sh_path = batch_dir / "work.sh"
        log_path = batch_dir / "nextflow.log"
        pid_path = batch_dir / "pipeline.pid"

        try:
            batch_dir.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise AnalysisServiceError("Generated batch directory already exists.", status_code=409) from exc
        except OSError as exc:
            raise AnalysisServiceError(f"Failed to create batch directory: {exc}", status_code=500) from exc

        try:
            cls._write_sample_tsv(sample_tsv_path, normalized_samples)
            pipeline_run_dir = cls._resolve_pipeline_run_dir(str(pipeline.storage_path))
            cls._write_work_sh(
                work_sh_path=work_sh_path,
                pipeline_run_dir=pipeline_run_dir,
                profile=profile,
                sample_tsv_path=sample_tsv_path,
                sif_path=sif_path,
                runtime_params=runtime_params,
                report_path=batch_dir / "report.html",
                trace_path=batch_dir / "trace.txt",
                results_path=batch_dir / "results",
                work_dir_path=batch_dir / "work",
                log_path=log_path,
                pid_path=pid_path,
            )

            with cast(Any, transaction.atomic)():
                batch = cast(Any, Batch).objects.create(
                    batch_id=batch_id,
                    pipeline=pipeline,
                    status="pending",
                    output_dir=str(batch_dir),
                    sif_path=sif_path,
                    parameters=parameters,
                    work_sh_path=str(work_sh_path),
                    log_path=str(log_path),
                    total_samples=required_samples,
                    created_by=user,
                )

                cast(Any, Sample).objects.bulk_create(
                    [
                        Sample(
                            batch=batch,
                            sample_id=sample_row["sample_id"],
                            fastq_1=",".join(sample_row["fastq_1_items"]),
                            fastq_2=",".join(sample_row["fastq_2_items"]),
                            status="pending",
                        )
                        for sample_row in normalized_samples
                    ]
                )
        except Exception:
            shutil.rmtree(batch_dir, ignore_errors=True)
            raise

        return {
            "batch_id": batch.batch_id,
            "status": batch.status,
            "total_samples": batch.total_samples,
            "output_dir": batch.output_dir,
            "work_sh_path": batch.work_sh_path,
            "log_path": batch.log_path,
            "parameters": parameters,
        }

    @classmethod
    def _check_license_balance(cls, pipeline: Pipeline, required_samples: int) -> None:
        license_balance = LicenseService().get_balance(str(pipeline.pipeline_id))
        if license_balance.balance < required_samples:
            raise AnalysisServiceError(
                (
                    "Insufficient license balance. "
                    f"Available: {license_balance.balance}, required: {required_samples}."
                ),
                status_code=402,
            )

    @classmethod
    def _get_pipelines_for_multi_or_400(cls, pipeline_ids: list[str]) -> dict[str, Pipeline]:
        pipelines = cast(Any, Pipeline).objects.filter(pipeline_id__in=pipeline_ids)
        pipelines_by_id = {str(pipeline.pipeline_id): cast(Pipeline, pipeline) for pipeline in pipelines}
        if len(pipelines_by_id) != len(set(pipeline_ids)):
            missing_ids = sorted(set(pipeline_ids) - set(pipelines_by_id.keys()))
            raise AnalysisServiceError(
                f"Invalid pipeline_id values in sample file: {', '.join(missing_ids)}.",
                status_code=400,
            )
        return pipelines_by_id

    @classmethod
    def _get_pipeline_or_404(cls, pipeline_id: str) -> Pipeline:
        try:
            return cast(Pipeline, cast(Any, Pipeline).objects.get(pipeline_id=pipeline_id))
        except cast(Any, Pipeline).DoesNotExist as exc:
            raise AnalysisServiceError("Pipeline not found.", status_code=404) from exc

    @classmethod
    def _parse_and_merge_uploaded_samples(
        cls,
        sample_file,
        expected_columns: list[str],
    ) -> list[dict[str, str]]:
        parsed_rows = cls._parse_uploaded_samples(sample_file, expected_columns)
        return SampleParser.merge_multi_lane_samples(parsed_rows)

    @classmethod
    def _parse_uploaded_samples(
        cls,
        sample_file,
        expected_columns: list[str],
    ) -> list[dict[str, str]]:
        suffix = Path(getattr(sample_file, "name", "")).suffix.lower()
        if suffix not in cls.SUPPORTED_SAMPLE_SUFFIXES:
            allowed_formats = ", ".join(sorted(cls.SUPPORTED_SAMPLE_SUFFIXES))
            raise AnalysisServiceError(
                f"Unsupported sample file format. Allowed formats: {allowed_formats}.",
                status_code=400,
            )

        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_file:
                tmp_path = Path(tmp_file.name)
                if hasattr(sample_file, "chunks"):
                    for chunk in sample_file.chunks():
                        tmp_file.write(chunk)
                else:
                    tmp_file.write(sample_file.read())

            return SampleParser.parse_sample_file(tmp_path, expected_columns=expected_columns)
        finally:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink()

    @classmethod
    def _group_rows_by_pipeline_id(
        cls,
        parsed_rows: list[dict[str, str]],
    ) -> OrderedDict[str, list[dict[str, str]]]:
        grouped: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
        for row in parsed_rows:
            pipeline_id = str(row.get("pipeline_id", "")).strip()
            if not pipeline_id:
                raise AnalysisServiceError("pipeline_id is required for each sample row.", status_code=400)

            grouped.setdefault(pipeline_id, []).append(
                {
                    **row,
                    "pipeline_id": pipeline_id,
                }
            )

        if not grouped:
            raise AnalysisServiceError("No sample rows found in uploaded file.", status_code=400)
        return grouped

    @classmethod
    def _generate_batch_id(cls, pipeline: Pipeline) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        batch_id = f"{pipeline.abbreviation}{timestamp}"
        if cast(Any, Batch).objects.filter(batch_id=batch_id).exists():
            raise AnalysisServiceError("Generated batch ID already exists. Please retry.", status_code=409)
        return batch_id

    @classmethod
    def _normalize_samples_for_db(
        cls,
        merged_samples: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for sample in merged_samples:
            sample_id = str(sample.get("sample_id", "")).strip()
            if not sample_id:
                raise AnalysisServiceError("sample_id is required for each sample row.", status_code=400)

            fastq_1_items = SampleParser._split_fastq_field(sample.get("fastq_1"))
            if not fastq_1_items:
                raise AnalysisServiceError(
                    f"Sample '{sample_id}' must include at least one fastq_1 file.",
                    status_code=400,
                )

            fastq_2_items = SampleParser._split_fastq_field(sample.get("fastq_2"))
            fastq_2_raw = str(sample.get("fastq_2", "")).strip()
            normalized.append(
                {
                    "sample_id": sample_id,
                    "fastq_1_items": fastq_1_items,
                    "fastq_2_items": fastq_2_items,
                    "fastq_2_has_comma": "," in fastq_2_raw,
                }
            )

        return normalized

    @classmethod
    def _write_sample_tsv(
        cls,
        sample_tsv_path: Path,
        sample_rows_for_db: list[dict[str, Any]],
    ) -> None:
        lines = ["sample_id\tfastq_1\tfastq_2"]

        for sample_row in sample_rows_for_db:
            sample_id = sample_row["sample_id"]
            fastq_1_items = sample_row["fastq_1_items"]
            fastq_2_items = sample_row["fastq_2_items"]
            fastq_2_has_comma = sample_row["fastq_2_has_comma"]

            if not fastq_2_items:
                expanded_fastq_2 = [""] * len(fastq_1_items)
            elif fastq_2_has_comma:
                if len(fastq_2_items) != len(fastq_1_items):
                    raise AnalysisServiceError(
                        (
                            f"Sample '{sample_id}' has {len(fastq_1_items)} fastq_1 entries "
                            f"but {len(fastq_2_items)} fastq_2 entries."
                        ),
                        status_code=400,
                    )
                expanded_fastq_2 = fastq_2_items
            elif len(fastq_2_items) == 1:
                expanded_fastq_2 = fastq_2_items * len(fastq_1_items)
            elif len(fastq_2_items) == len(fastq_1_items):
                expanded_fastq_2 = fastq_2_items
            else:
                raise AnalysisServiceError(
                    (
                        f"Sample '{sample_id}' has {len(fastq_1_items)} fastq_1 entries "
                        f"but {len(fastq_2_items)} fastq_2 entries."
                    ),
                    status_code=400,
                )

            for index, fastq_1_item in enumerate(fastq_1_items):
                lines.append(f"{sample_id}\t{fastq_1_item}\t{expanded_fastq_2[index]}")

        sample_tsv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    @classmethod
    def _resolve_pipeline_run_dir(cls, storage_path: str) -> Path:
        root = Path(storage_path)
        if not root.exists() or not root.is_dir():
            raise AnalysisServiceError("Pipeline storage path does not exist.", status_code=400)

        root_resolved = root.resolve()
        candidates: list[Path] = []

        direct_candidate = root / "pipeline"
        if (direct_candidate / "main.nf").is_file() and (direct_candidate / "nextflow").is_file():
            candidates.append(direct_candidate.resolve())

        for candidate in root.rglob("pipeline"):
            if not candidate.is_dir():
                continue
            if (candidate / "main.nf").is_file() and (candidate / "nextflow").is_file():
                candidates.append(candidate.resolve())

        if not candidates:
            raise AnalysisServiceError(
                "Unable to locate a pipeline directory containing main.nf and nextflow.",
                status_code=400,
            )

        unique_candidates = sorted(set(candidates), key=lambda p: str(p))
        return min(
            unique_candidates,
            key=lambda candidate: (
                len(candidate.relative_to(root_resolved).parts)
                if candidate.is_relative_to(root_resolved)
                else 10_000,
                str(candidate),
            ),
        )

    @classmethod
    def _write_work_sh(
        cls,
        *,
        work_sh_path: Path,
        pipeline_run_dir: Path,
        profile: str,
        sample_tsv_path: Path,
        sif_path: str,
        runtime_params: dict[str, Any],
        report_path: Path,
        trace_path: Path,
        results_path: Path,
        work_dir_path: Path,
        log_path: Path,
        pid_path: Path,
    ) -> None:
        runner_path = pipeline_run_dir / "nextflow"
        entry_path = pipeline_run_dir / "main.nf"

        command_parts = [
            f"{json.dumps(str(runner_path))} run {json.dumps(str(entry_path))}",
            f"-profile {json.dumps(profile)}",
            "-resume",
            f"-with-report {json.dumps(str(report_path))}",
            f"-with-trace {json.dumps(str(trace_path))}",
            "-bg",
            f"--outdir {json.dumps(str(results_path))}",
            f"-work-dir {json.dumps(str(work_dir_path))}",
            f"--sif {json.dumps(sif_path)}",
            f"--samplesheet {json.dumps(str(sample_tsv_path))}",
        ]

        for key in sorted(runtime_params.keys(), key=lambda item: str(item)):
            value = runtime_params[key]
            param_name = str(key).strip()
            if not param_name:
                continue

            command_parts.append(
                f"--{param_name} {json.dumps(cls._render_runtime_param_value(value))}"
            )

        command_body = " \\\n    ".join(command_parts)
        script_content = (
            "#!/bin/bash\n"
            "set -euo pipefail\n\n"
            f"{command_body} > {json.dumps(str(log_path))} 2>&1 &\n"
            f"echo $! > {json.dumps(str(pid_path))}\n"
        )

        work_sh_path.write_text(script_content, encoding="utf-8")
        work_sh_path.chmod(0o755)

    @classmethod
    def _get_expected_columns(cls, pipeline: Pipeline) -> list[str]:
        if isinstance(pipeline.tsv_columns, list) and pipeline.tsv_columns:
            return [str(column).strip() for column in pipeline.tsv_columns if str(column).strip()]
        return cls.FALLBACK_COLUMNS

    @classmethod
    def _deep_merge_dicts(cls, base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = cls._deep_merge_dicts(merged[key], value)
            else:
                merged[key] = deepcopy(value)
        return merged

    @classmethod
    def _render_runtime_param_value(cls, value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value, sort_keys=True, separators=(",", ":"))
        if value is None:
            return ""
        return str(value)
