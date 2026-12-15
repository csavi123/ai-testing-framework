"""Tests for the VivaPrep adapter (suites/vivaprep/adapter.py).

The adapter translates a VivaPrep /ask response body into RunRecord fields.
These tests use a trimmed copy of a real response (tests/fixtures/vivaprep_ask_response.json)
and never call VivaPrep.
"""

import json
from pathlib import Path

import pytest

from suites.vivaprep.adapter import parse_ask_response

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def ask_body():
    """A fresh copy of the trimmed real /ask response for each test, so tests can change it safely."""
    path = FIXTURES_DIR / "vivaprep_ask_response.json"
    with open(path) as file:
        return json.load(file)


def test_answer_maps_to_response(ask_body):
    fields = parse_ask_response(ask_body)

    assert fields["response"] == ask_body["answer"]["answer"]


def test_chunks_keep_text_and_get_rank_from_order(ask_body):
    # D002: chunk text is saved. D004 (A1): VivaPrep sends no rank, so rank = position in the list.
    fields = parse_ask_response(ask_body)
    chunks = fields["retrieved_contexts"]

    assert len(chunks) == 3
    assert [chunk.source_id for chunk in chunks] == ["s01-c001", "s01-c005", "s01-c003"]
    assert [chunk.rank for chunk in chunks] == [1, 2, 3]
    assert chunks[0].text == ask_body["chunks"][0]["text"]
    assert chunks[0].score == ask_body["chunks"][0]["score"]
    assert chunks[0].metadata == {
        "session": 1,
        "subtopic": "01 A model is a next-token predictor",
        "heading_path": "How LLMs actually work > 01 A model is a next-token predictor > The whole mechanism, stated once",
    }


def test_citation_block_maps_to_chunk_at_that_position(ask_body):
    # D004 (B2): block is the 1-based position in chunks, so block 3 is the 3rd chunk (s01-c003).
    fields = parse_ask_response(ask_body)
    citations = fields["citations"]

    assert len(citations) == 2
    assert citations[1].source_id == "s01-c003"
    assert citations[1].quote == "The quantity being computed is plausibility of continuation."


def test_citation_with_unknown_block_gets_no_source_id(ask_body):
    # A block that points past the last chunk can't be resolved: keep the quote, source_id is None.
    ask_body["answer"]["citations"][0]["block"] = 9

    fields = parse_ask_response(ask_body)
    first_citation = fields["citations"][0]

    assert first_citation.source_id is None
    assert first_citation.quote == ask_body["answer"]["citations"][0]["quote"]


def test_cost_latency_and_raw_response_are_kept(ask_body):
    fields = parse_ask_response(ask_body)

    assert fields["cost_usd"] == 0.0005348
    # VivaPrep's own timing goes to app_latency_s; latency_s is measured by the runner.
    assert fields["app_latency_s"] == 3.015936833980959
    assert fields["raw_response"] == ask_body
