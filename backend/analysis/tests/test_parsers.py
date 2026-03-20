import json

import pytest
from openpyxl import Workbook

from ..parsers import SampleParser


def test_parse_tsv_file_with_expected_columns(tmp_path):
    sample_file = tmp_path / "samples.tsv"
    sample_file.write_text(
        "sample_id\tfastq_1\tfastq_2\n"
        "S1\tS1_R1.fastq.gz\tS1_R2.fastq.gz\n"
        "S2\tS2_R1.fastq.gz\t\n",
        encoding="utf-8",
    )

    rows = SampleParser.parse_sample_file(
        sample_file,
        expected_columns=["sample_id", "fastq_1", "fastq_2"],
    )

    assert rows == [
        {"sample_id": "S1", "fastq_1": "S1_R1.fastq.gz", "fastq_2": "S1_R2.fastq.gz"},
        {"sample_id": "S2", "fastq_1": "S2_R1.fastq.gz", "fastq_2": ""},
    ]


def test_parse_csv_file(tmp_path):
    sample_file = tmp_path / "samples.csv"
    sample_file.write_text(
        "sample_id,fastq_1,fastq_2\n"
        "A1,A1_R1.fastq.gz,A1_R2.fastq.gz\n",
        encoding="utf-8",
    )

    rows = SampleParser.parse_sample_file(sample_file)

    assert rows == [{"sample_id": "A1", "fastq_1": "A1_R1.fastq.gz", "fastq_2": "A1_R2.fastq.gz"}]


def test_parse_json_list_of_objects(tmp_path):
    sample_file = tmp_path / "samples.json"
    sample_file.write_text(
        json.dumps(
            [
                {"sample_id": "J1", "fastq_1": "J1_R1.fastq.gz", "fastq_2": "J1_R2.fastq.gz"},
                {"sample_id": "J2", "fastq_1": "J2_R1.fastq.gz", "fastq_2": ""},
            ]
        ),
        encoding="utf-8",
    )

    rows = SampleParser.parse_sample_file(
        sample_file,
        expected_columns=["sample_id", "fastq_1", "fastq_2"],
    )

    assert rows[0]["sample_id"] == "J1"
    assert rows[1]["sample_id"] == "J2"


def test_parse_xlsx_first_sheet(tmp_path):
    sample_file = tmp_path / "samples.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "Samples"
    sheet.append(["sample_id", "fastq_1", "fastq_2"])
    sheet.append(["X1", "X1_R1.fastq.gz", "X1_R2.fastq.gz"])
    workbook.save(sample_file)

    rows = SampleParser.parse_sample_file(
        sample_file,
        expected_columns=["sample_id", "fastq_1", "fastq_2"],
    )

    assert rows == [{"sample_id": "X1", "fastq_1": "X1_R1.fastq.gz", "fastq_2": "X1_R2.fastq.gz"}]


def test_parse_sample_file_raises_for_missing_required_columns(tmp_path):
    sample_file = tmp_path / "samples.tsv"
    sample_file.write_text("sample_id\tfastq_1\nS1\tS1_R1.fastq.gz\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Missing required columns"):
        SampleParser.parse_sample_file(sample_file, expected_columns=["sample_id", "fastq_1", "fastq_2"])


def test_merge_multi_lane_samples_preserves_order_and_ignores_empty_strings():
    merged = SampleParser.merge_multi_lane_samples(
        [
            {"sample_id": "S1", "fastq_1": "S1_L001_R1.fastq.gz", "fastq_2": "S1_L001_R2.fastq.gz"},
            {"sample_id": "S1", "fastq_1": "", "fastq_2": ""},
            {"sample_id": "S1", "fastq_1": "S1_L002_R1.fastq.gz", "fastq_2": "S1_L002_R2.fastq.gz"},
            {"sample_id": "S2", "fastq_1": "S2_L001_R1.fastq.gz", "fastq_2": ""},
            {
                "sample_id": "S2",
                "fastq_1": "S2_L002_R1.fastq.gz,S2_L003_R1.fastq.gz",
                "fastq_2": ",S2_L002_R2.fastq.gz,,S2_L003_R2.fastq.gz,",
            },
        ]
    )

    assert merged == [
        {
            "sample_id": "S1",
            "fastq_1": "S1_L001_R1.fastq.gz,S1_L002_R1.fastq.gz",
            "fastq_2": "S1_L001_R2.fastq.gz,S1_L002_R2.fastq.gz",
        },
        {
            "sample_id": "S2",
            "fastq_1": "S2_L001_R1.fastq.gz,S2_L002_R1.fastq.gz,S2_L003_R1.fastq.gz",
            "fastq_2": "S2_L002_R2.fastq.gz,S2_L003_R2.fastq.gz",
        },
    ]


def test_merge_multi_lane_samples_requires_sample_id():
    with pytest.raises(ValueError, match="sample_id is required"):
        SampleParser.merge_multi_lane_samples([{"sample_id": "", "fastq_1": "R1.fastq.gz", "fastq_2": "R2.fastq.gz"}])
