"""Tests for the report writer (framework/report_writer.py).

Uses the RunRecord fixtures and pytest's tmp_path, so nothing is written to the real reports/.
"""

import json
from pathlib import Path

from framework.report_writer import append_record, read_records
from framework.run_record import RunRecord

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_record(name):
    """Load a fixture file as a RunRecord."""
    with open(FIXTURES_DIR / name) as file:
        return RunRecord.model_validate(json.load(file))


def test_each_record_becomes_one_line(tmp_path):
    report = tmp_path / "run.jsonl"

    append_record(report, load_record("run_record_timeout.json"))
    append_record(report, load_record("run_record_success.json"))

    lines = report.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2


def test_records_read_back_identical_and_in_order(tmp_path):
    # What the runner saves is exactly what Evaluation will read.
    report = tmp_path / "run.jsonl"
    timeout_record = load_record("run_record_timeout.json")
    success_record = load_record("run_record_success.json")

    append_record(report, timeout_record)
    append_record(report, success_record)

    assert read_records(report) == [timeout_record, success_record]


def test_missing_folder_is_created(tmp_path):
    report = tmp_path / "reports" / "run.jsonl"  # "reports" doesn't exist yet

    append_record(report, load_record("run_record_success.json"))

    assert report.exists()
