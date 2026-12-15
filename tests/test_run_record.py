"""Tests for the RunRecord model (framework/run_record.py).

These tests use hand-written fixtures in tests/fixtures/ and never call VivaPrep.
Note: `raw_response` in the fixtures is a placeholder (see tests/fixtures/README.md),
so no test relies on its internal structure.
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from framework.run_record import RunRecord

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name):
    """Read a fixture file and return it as a Python dict."""
    path = FIXTURES_DIR / name
    with open(path) as file:
        return json.load(file)


@pytest.fixture
def success_data():
    """A fresh copy of the success fixture for each test, so tests can change it safely."""
    return load_fixture("run_record_success.json")


@pytest.fixture
def timeout_data():
    """A fresh copy of the timeout fixture for each test."""
    return load_fixture("run_record_timeout.json")


# --- Valid records load ---


def test_success_record_is_valid(success_data):
    record = RunRecord.model_validate(success_data)

    assert record.status == "success"
    assert record.error_type is None
    assert record.response is not None
    assert len(record.retrieved_contexts) == 2


def test_timeout_record_is_valid(timeout_data):
    # A failed attempt is still a record, not a missing row.
    record = RunRecord.model_validate(timeout_data)

    assert record.status == "error"
    assert record.error_type == "timeout"
    assert record.response is None
    assert record.http_status is None


# --- Required fields and controlled values ---


def test_missing_case_id_is_rejected(success_data):
    del success_data["case_id"]

    with pytest.raises(ValidationError):
        RunRecord.model_validate(success_data)


def test_unknown_status_is_rejected(timeout_data):
    # status only allows "success" or "error" (Q5).
    timeout_data["status"] = "timeout"

    with pytest.raises(ValidationError):
        RunRecord.model_validate(timeout_data)


def test_unknown_field_is_rejected(success_data):
    # extra="forbid": a typo must fail instead of being silently dropped.
    success_data["stauts"] = "success"

    with pytest.raises(ValidationError):
        RunRecord.model_validate(success_data)


# --- Cross-field rules ---


def test_error_without_error_type_is_rejected(timeout_data):
    timeout_data["error_type"] = None

    with pytest.raises(ValidationError):
        RunRecord.model_validate(timeout_data)


def test_completed_before_started_is_rejected(timeout_data):
    timeout_data["completed_at"] = "2026-12-06T10:15:00Z"  # before started_at (10:15:02)

    with pytest.raises(ValidationError):
        RunRecord.model_validate(timeout_data)


def test_success_with_error_type_is_rejected(success_data):
    success_data["error_type"] = "timeout"

    with pytest.raises(ValidationError):
        RunRecord.model_validate(success_data)


# --- None vs [] ---


def test_retrieved_contexts_none_and_empty_list_stay_distinct(success_data):
    # None = the app didn't report retrieval; [] = retrieval found nothing.
    success_data["retrieved_contexts"] = None
    not_reported = RunRecord.model_validate(success_data)

    success_data["retrieved_contexts"] = []
    found_nothing = RunRecord.model_validate(success_data)

    assert not_reported.retrieved_contexts is None
    assert found_nothing.retrieved_contexts == []


# --- Saving and loading ---


def test_json_round_trip_gives_identical_record(success_data):
    # What is written to reports/ must read back exactly.
    original = RunRecord.model_validate(success_data)

    saved_text = original.model_dump_json()
    loaded = RunRecord.model_validate_json(saved_text)

    assert loaded == original


def test_citation_as_plain_string_is_rejected(success_data):
    #citations must be objects {source_id, quote};plain IDs would lose the quote.
    success_data["citations"] = ["chunk-s1-forward-pass-01"]

    with pytest.raises(ValidationError):
        RunRecord.model_validate(success_data)
        