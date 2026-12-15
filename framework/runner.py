"""Runner: make one HTTP call to an application and turn it into one RunRecord.

Generic: knows nothing about any specific application. The caller (a suite, e.g.
suites/vivaprep/run_ask.py) passes the URL, headers, payload and the app's parse function.
Design: docs/execution-design.md (R1-R7), D005.
"""

import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from pydantic import ValidationError

from framework.run_record import RunRecord

REPO_ROOT = Path(__file__).resolve().parents[1]


def make_run_id():
    """A readable run ID from the current UTC time, e.g. '20261214-153000' (R5)."""
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def get_framework_version():
    """The git short commit, plus '-dirty' if tracked files have uncommitted changes (R6)."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        # Only code that runs counts: changed OR new (untracked) files in framework/ or suites/.
        # Files elsewhere (e.g. personal notes) don't make a run "dirty".
        changes = subprocess.run(
            ["git", "status", "--porcelain", "--", "framework", "suites"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"

    if changes:
        return f"{commit}-dirty"
    return commit


def error_fields(error_type, error_message, http_status=None, raw_response=None):
    """The RunRecord fields for a failed attempt."""
    return {
        "status": "error",
        "error_type": error_type,
        "error_message": error_message,
        "http_status": http_status,
        "raw_response": raw_response,
    }


def classify_response(response, parse_response):
    """Turn an HTTP response into RunRecord fields: success, http_error or invalid_response (R3)."""
    status_code = response.status_code

    # Try to read the body as JSON. Not JSON -> body is None.
    try:
        body = response.json()
    except ValueError:
        body = None

    # Only a JSON object (dict) can be kept as raw_response.
    raw_response = body if isinstance(body, dict) else None

    if status_code != 200:
        message = f"HTTP {status_code}"
        if raw_response is not None and "detail" in raw_response:
            message = f"HTTP {status_code}: {raw_response['detail']}"
        return error_fields("http_error", message, http_status=status_code, raw_response=raw_response)

    if raw_response is None:
        return error_fields("invalid_response", "Response body is not a JSON object", http_status=200)

    try:
        fields = parse_response(raw_response)
    except (KeyError, TypeError, IndexError, ValidationError) as error:
        message = f"Could not parse response: {type(error).__name__}: {error}"
        return error_fields("invalid_response", message, http_status=200, raw_response=raw_response)

    success_fields = {"status": "success", "http_status": 200}
    success_fields.update(fields)
    return success_fields


def run_attempt(
    *,
    client,
    url,
    headers,
    payload,
    input_text,
    parse_response,
    case_id,
    run_id,
    attempt_number,
    is_final_attempt,
    suite,
    endpoint,
    dataset,
    framework_version,
    run_config,
):
    """Make one HTTP call and return one validated RunRecord. Never raises for app failures.

    `client` is passed in so tests can use a fake (httpx.MockTransport) and real runs a real one.
    `headers` may contain secrets: they are sent, but never copied into the record.
    """
    case_execution_id = f"{run_id}-{case_id}"
    record_fields = {
        "record_id": f"{case_execution_id}-a{attempt_number}",
        "case_id": case_id,
        "run_id": run_id,
        "case_execution_id": case_execution_id,
        "attempt_number": attempt_number,
        "is_final_attempt": is_final_attempt,
        "suite": suite,
        "endpoint": endpoint,
        "dataset": dataset,
        "input": input_text,
        "request_payload": payload,
        "framework_version": framework_version,
        "run_config": run_config,
    }

    # Wall clock for when it happened; monotonic clock for how long it took (Q4).
    started_at = datetime.now(timezone.utc)
    timer_start = time.monotonic()

    response = None
    try:
        response = client.post(url, headers=headers, json=payload)
    # TimeoutException is a kind of TransportError, so it must be caught first.
    except httpx.TimeoutException as error:
        outcome = error_fields("timeout", f"No response within the timeout ({type(error).__name__})")
    except httpx.TransportError as error:
        outcome = error_fields("connection_error", f"{type(error).__name__}: {error}")

    latency_s = time.monotonic() - timer_start
    completed_at = datetime.now(timezone.utc)

    if response is not None:
        outcome = classify_response(response, parse_response)

    record_fields["started_at"] = started_at
    record_fields["completed_at"] = completed_at
    record_fields["latency_s"] = latency_s
    record_fields.update(outcome)

    try:
        return RunRecord(**record_fields)
    except ValidationError as error:
        # The app replied, but with values the RunRecord rejects (e.g. a negative cost).
        # Record that as invalid_response instead of crashing the whole run.
        if record_fields["status"] != "success":
            raise
        for field_name in ("response", "citations", "retrieved_contexts", "tool_calls",
                           "cost_usd", "app_latency_s", "input_tokens", "output_tokens",
                           "model_calls", "app_version", "model"):
            record_fields.pop(field_name, None)
        record_fields.update(error_fields(
            "invalid_response",
            f"Response values failed RunRecord validation: {error.error_count()} error(s)",
            http_status=200,
            raw_response=record_fields.get("raw_response"),
        ))
        return RunRecord(**record_fields)
