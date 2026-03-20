# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportAssignmentType=false, reportArgumentType=false, reportCallIssue=false, reportGeneralTypeIssues=false

from __future__ import annotations

import os
import shutil
import signal
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, cast

from django.db import transaction
from django.utils import timezone as dj_timezone

from analysis.models import Batch, Sample


class BatchOperationService:
    def pause_batch(self, batch: Batch) -> Batch:
        self._send_signal_if_pid_exists(batch.pid, signal.SIGTERM)
        batch.status = "paused"
        batch.last_heartbeat = dj_timezone.now()
        batch.save(update_fields=["status", "last_heartbeat"])
        return batch

    def resume_batch(self, batch: Batch) -> Batch:
        from .tasks import execute_nextflow_task

        if batch.started_at is None:
            batch.started_at = dj_timezone.now()
        batch.status = "running"
        batch.last_heartbeat = dj_timezone.now()
        batch.save(update_fields=["status", "started_at", "last_heartbeat"])
        cast(Any, execute_nextflow_task).delay(batch.batch_id)
        return batch

    def cancel_batch(self, batch: Batch) -> Batch:
        self._send_signal_if_pid_exists(batch.pid, signal.SIGKILL)
        batch.status = "canceled"
        now = dj_timezone.now()
        batch.completed_at = now
        batch.last_heartbeat = now
        batch.save(update_fields=["status", "completed_at", "last_heartbeat"])
        return batch

    def delete_batch(self, batch: Batch) -> None:
        if batch.status in {"running", "paused"}:
            self.cancel_batch(batch)

        output_dir = Path(batch.output_dir)
        if output_dir.exists():
            shutil.rmtree(output_dir, ignore_errors=True)
        batch.delete()

    def rerun_samples(self, batch: Batch, sample_ids: Iterable[str]) -> Batch:
        selected_ids = {str(item).strip() for item in sample_ids if str(item).strip()}
        if not selected_ids:
            raise ValueError("sample_ids must contain at least one sample ID.")

        selected_samples = list(batch.samples.filter(sample_id__in=selected_ids).order_by("sample_id"))
        if not selected_samples:
            raise ValueError("No samples matched the requested sample_ids.")

        new_batch_id = self._generate_rerun_batch_id(batch)
        parent_dir = Path(batch.output_dir).parent
        new_output_dir = parent_dir / new_batch_id
        new_output_dir.mkdir(parents=True, exist_ok=False)

        new_sample_tsv_path = new_output_dir / "sample.tsv"
        new_work_sh_path = new_output_dir / "work.sh"
        new_log_path = new_output_dir / "nextflow.log"

        self._write_rerun_sample_tsv(new_sample_tsv_path, selected_samples)
        self._write_rerun_work_script(
            source_work_sh=Path(batch.work_sh_path),
            target_work_sh=new_work_sh_path,
            old_output_dir=Path(batch.output_dir),
            new_output_dir=new_output_dir,
        )

        with cast(Any, transaction.atomic)():
            new_batch = cast(Any, Batch).objects.create(
                batch_id=new_batch_id,
                pipeline=batch.pipeline,
                project=batch.project,
                status="pending",
                output_dir=str(new_output_dir),
                sif_path=batch.sif_path,
                work_sh_path=str(new_work_sh_path),
                log_path=str(new_log_path),
                parameters=batch.parameters,
                total_samples=len(selected_samples),
                created_by=batch.created_by,
            )

            cast(Any, Sample).objects.bulk_create(
                [
                    Sample(
                        batch=new_batch,
                        sample_id=item.sample_id,
                        fastq_1=item.fastq_1,
                        fastq_2=item.fastq_2,
                        status="pending",
                        license_deducted=False,
                    )
                    for item in selected_samples
                ]
            )

        from .tasks import execute_nextflow_task

        cast(Any, execute_nextflow_task).delay(new_batch.batch_id)
        return new_batch

    def _send_signal_if_pid_exists(self, pid: int | None, sig: signal.Signals) -> None:
        if pid is None:
            return
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            return

    def _generate_rerun_batch_id(self, batch: Batch) -> str:
        base = f"{batch.pipeline.abbreviation}{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}R"
        candidate = base
        suffix = 1
        while cast(Any, Batch).objects.filter(batch_id=candidate).exists():
            suffix += 1
            candidate = f"{base}{suffix}"
        return candidate

    def _write_rerun_sample_tsv(self, output_path: Path, selected_samples: list[Sample]) -> None:
        lines = ["sample_id\tfastq_1\tfastq_2"]
        for sample in selected_samples:
            fastq1_list = sample.get_fastq_1_list()
            fastq2_list = sample.get_fastq_2_list()
            if not fastq1_list:
                continue

            if not fastq2_list:
                expanded_fastq2 = [""] * len(fastq1_list)
            elif len(fastq2_list) == 1:
                expanded_fastq2 = fastq2_list * len(fastq1_list)
            else:
                expanded_fastq2 = fastq2_list

            for idx, fastq1 in enumerate(fastq1_list):
                fastq2 = expanded_fastq2[idx] if idx < len(expanded_fastq2) else ""
                lines.append(f"{sample.sample_id}\t{fastq1}\t{fastq2}")

        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _write_rerun_work_script(
        self,
        *,
        source_work_sh: Path,
        target_work_sh: Path,
        old_output_dir: Path,
        new_output_dir: Path,
    ) -> None:
        if source_work_sh.exists():
            content = source_work_sh.read_text(encoding="utf-8")
            content = content.replace(str(old_output_dir), str(new_output_dir))
            target_work_sh.write_text(content, encoding="utf-8")
            target_work_sh.chmod(0o755)
            return

        fallback = (
            "#!/bin/bash\n"
            "set -euo pipefail\n"
            f"echo $$ > {str(new_output_dir / 'pipeline.pid')}\n"
        )
        target_work_sh.write_text(fallback, encoding="utf-8")
        target_work_sh.chmod(0o755)
