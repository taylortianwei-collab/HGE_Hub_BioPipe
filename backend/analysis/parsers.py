from __future__ import annotations

import csv
import json
from collections import OrderedDict
from pathlib import Path
from typing import Any, Iterable, Sequence


class SampleParser:
    @classmethod
    def parse_sample_file(
        cls,
        file_path: str | Path,
        expected_columns: Sequence[str] | None = None,
    ) -> list[dict[str, str]]:
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".tsv":
            rows, header = cls._parse_delimited(path, delimiter="\t")
        elif suffix == ".csv":
            rows, header = cls._parse_delimited(path, delimiter=",")
        elif suffix == ".json":
            rows, header = cls._parse_json(path)
        elif suffix == ".xlsx":
            rows, header = cls._parse_xlsx(path)
        else:
            raise ValueError(f"Unsupported sample file format: {suffix or '<none>'}")

        if expected_columns:
            cls._validate_columns(header, expected_columns)

        return rows

    @staticmethod
    def merge_multi_lane_samples(samples: Iterable[dict[str, Any]]) -> list[dict[str, str]]:
        merged: OrderedDict[str, dict[str, Any]] = OrderedDict()

        for sample in samples:
            sample_id = str(sample.get("sample_id", "")).strip()
            if not sample_id:
                raise ValueError("sample_id is required for each sample row")

            if sample_id not in merged:
                merged[sample_id] = {
                    **{k: SampleParser._to_str(v) for k, v in sample.items()},
                    "sample_id": sample_id,
                    "_fastq_1_items": [],
                    "_fastq_2_items": [],
                }

            item = merged[sample_id]
            item["_fastq_1_items"].extend(SampleParser._split_fastq_field(sample.get("fastq_1")))
            item["_fastq_2_items"].extend(SampleParser._split_fastq_field(sample.get("fastq_2")))

            for key, value in sample.items():
                if key in {"sample_id", "fastq_1", "fastq_2"}:
                    continue
                string_value = SampleParser._to_str(value)
                if key not in item or not item[key]:
                    item[key] = string_value

        result: list[dict[str, str]] = []
        for sample_id, item in merged.items():
            row = {k: v for k, v in item.items() if not k.startswith("_")}
            row["sample_id"] = sample_id
            row["fastq_1"] = ",".join(item["_fastq_1_items"])
            row["fastq_2"] = ",".join(item["_fastq_2_items"])
            result.append(row)

        return result

    @staticmethod
    def _parse_delimited(path: Path, delimiter: str) -> tuple[list[dict[str, str]], list[str]]:
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=delimiter)
            header = [h.strip() for h in (reader.fieldnames or []) if h and h.strip()]
            if not header:
                raise ValueError(f"Sample file has no header row: {path}")

            rows: list[dict[str, str]] = []
            for row in reader:
                normalized = {
                    key.strip(): SampleParser._to_str(value)
                    for key, value in row.items()
                    if key and key.strip()
                }
                if any(normalized.values()):
                    rows.append(normalized)

        return rows, header

    @staticmethod
    def _parse_json(path: Path) -> tuple[list[dict[str, str]], list[str]]:
        with path.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)

        if not isinstance(payload, list):
            raise ValueError("JSON sample file must contain a list of objects")

        rows: list[dict[str, str]] = []
        header_order: OrderedDict[str, None] = OrderedDict()

        for item in payload:
            if not isinstance(item, dict):
                raise ValueError("JSON sample file must contain only objects")

            normalized = {str(k).strip(): SampleParser._to_str(v) for k, v in item.items() if str(k).strip()}
            if any(normalized.values()):
                rows.append(normalized)

            for key in normalized:
                header_order.setdefault(key, None)

        return rows, list(header_order.keys())

    @staticmethod
    def _parse_xlsx(path: Path) -> tuple[list[dict[str, str]], list[str]]:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise ValueError("XLSX parsing requires openpyxl") from exc

        workbook = load_workbook(filename=path, read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        iterator = sheet.iter_rows(values_only=True)

        try:
            raw_header = next(iterator)
        except StopIteration as exc:
            raise ValueError(f"Sample XLSX file is empty: {path}") from exc

        header = [SampleParser._to_str(cell) for cell in raw_header]
        if not any(header):
            raise ValueError(f"Sample XLSX file has an empty header row: {path}")

        rows: list[dict[str, str]] = []
        for raw_row in iterator:
            normalized: dict[str, str] = {}
            for index, column in enumerate(header):
                if not column:
                    continue
                value = raw_row[index] if index < len(raw_row) else ""
                normalized[column] = SampleParser._to_str(value)

            if any(normalized.values()):
                rows.append(normalized)

        return rows, [h for h in header if h]

    @staticmethod
    def _validate_columns(header: Sequence[str], expected_columns: Sequence[str]) -> None:
        missing = [column for column in expected_columns if column not in header]
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")

    @staticmethod
    def _to_str(value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @staticmethod
    def _split_fastq_field(value: Any) -> list[str]:
        raw = SampleParser._to_str(value)
        if not raw:
            return []
        return [item.strip() for item in raw.split(",") if item and item.strip()]
