"""Tests for the dataset loader (framework/dataset.py).

The "bad data" tests write small JSONL files into pytest's tmp_path:
a fresh temporary folder per test, so no junk files end up in the repo.
"""

from pathlib import Path

import pytest

from framework.dataset import dataset_fingerprint, load_cases

GOLDEN_SET = Path(__file__).parent.parent / "suites" / "vivaprep" / "datasets" / "session01.jsonl"

# Recorded in suites/vivaprep/README.md when the golden set was versioned (D001).
GOLDEN_SET_SHA256 = "9714f986dbf05aae35ad8529eeb54a2d535b4dbe7bcd3b4808dbe5b28ac635df"


def write_jsonl(folder, text):
    """Write `text` to a dataset file in `folder` and return its path."""
    path = folder / "cases.jsonl"
    path.write_text(text, encoding="utf-8")
    return path


# --- The real golden set ---


def test_golden_set_loads_25_cases():
    cases = load_cases(GOLDEN_SET)

    assert len(cases) == 25
    assert len({case["id"] for case in cases}) == 25
    assert all(case["question"] for case in cases)


def test_fingerprint_matches_recorded_value():
    # Proves the golden set is byte-for-byte the version recorded in D001.
    assert dataset_fingerprint(GOLDEN_SET) == GOLDEN_SET_SHA256


# --- Bad data fails loudly, before any HTTP call ---


def test_duplicate_id_is_rejected(tmp_path):
    path = write_jsonl(tmp_path, '{"id": "c1", "question": "Q1?"}\n{"id": "c1", "question": "Q2?"}\n')

    with pytest.raises(ValueError, match="duplicate id 'c1'"):
        load_cases(path)


def test_missing_question_is_rejected(tmp_path):
    path = write_jsonl(tmp_path, '{"id": "c1"}\n')

    with pytest.raises(ValueError, match="question"):
        load_cases(path)


def test_invalid_json_line_reports_line_number(tmp_path):
    path = write_jsonl(tmp_path, '{"id": "c1", "question": "Q1?"}\n{"id": "c2", "question": \n')

    with pytest.raises(ValueError, match="line 2"):
        load_cases(path)


def test_blank_lines_are_skipped(tmp_path):
    path = write_jsonl(tmp_path, '{"id": "c1", "question": "Q1?"}\n\n{"id": "c2", "question": "Q2?"}\n\n')

    cases = load_cases(path)

    assert [case["id"] for case in cases] == ["c1", "c2"]
