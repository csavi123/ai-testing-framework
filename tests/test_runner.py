"""Tests for the runner (framework/runner.py).

No real server: httpx.MockTransport sends each request to a small Python function
that plays the application and returns whatever reply the test needs (200, 502, timeout...).
The runner is generic, so these tests use a tiny fake parse function, not the VivaPrep adapter.
"""

import httpx

from framework.runner import run_attempt

FAKE_TOKEN = "fake-token-for-tests-123"


def fake_parse(body):
    """A minimal app adapter: the answer is in body["answer"]."""
    return {"response": body["answer"], "cost_usd": body.get("cost_usd")}


def make_client(handler):
    """An httpx client whose requests go to `handler` instead of the network."""
    return httpx.Client(transport=httpx.MockTransport(handler))


def run_with(handler, parse_response=fake_parse):
    """Run one attempt against a fake app, with fixed traceability values."""
    with make_client(handler) as client:
        return run_attempt(
            client=client,
            url="http://testserver/ask",
            headers={"x-api-token": FAKE_TOKEN},
            payload={"question": "What is an LLM?"},
            input_text="What is an LLM?",
            parse_response=parse_response,
            case_id="c1",
            run_id="20261214-153000",
            attempt_number=1,
            is_final_attempt=True,
            suite="testsuite",
            endpoint="/ask",
            dataset="cases.jsonl@abc1234",
            framework_version="abc1234",
            run_config={"timeout_s": 30, "max_retries": 0},
        )


# --- Success ---


def test_200_gives_success_record():
    def app(request):
        return httpx.Response(200, json={"answer": "A next-token predictor.", "cost_usd": 0.0005})

    record = run_with(app)

    assert record.status == "success"
    assert record.response == "A next-token predictor."
    assert record.http_status == 200
    assert record.raw_response is None  # fake_parse doesn't set it; the VivaPrep adapter does
    assert record.latency_s >= 0
    assert record.completed_at >= record.started_at
    assert record.record_id == "20261214-153000-c1-a1"
    assert record.case_execution_id == "20261214-153000-c1"


# --- Each failure becomes a record (R3) ---


def test_502_gives_http_error_with_detail():
    def app(request):
        return httpx.Response(502, json={"detail": "The tutor couldn't answer right now."})

    record = run_with(app)

    assert record.status == "error"
    assert record.error_type == "http_error"
    assert record.http_status == 502
    assert record.error_message == "HTTP 502: The tutor couldn't answer right now."
    assert record.response is None


def test_timeout_gives_timeout_record():
    def app(request):
        raise httpx.ReadTimeout("timed out", request=request)

    record = run_with(app)

    assert record.status == "error"
    assert record.error_type == "timeout"
    assert record.http_status is None


def test_connection_refused_gives_connection_error():
    def app(request):
        raise httpx.ConnectError("Connection refused", request=request)

    record = run_with(app)

    assert record.status == "error"
    assert record.error_type == "connection_error"
    assert record.http_status is None


def test_non_json_200_gives_invalid_response():
    def app(request):
        return httpx.Response(200, text="<html>not the API</html>")

    record = run_with(app)

    assert record.error_type == "invalid_response"
    assert record.http_status == 200
    assert record.raw_response is None


def test_unparseable_body_gives_invalid_response_and_keeps_body():
    def app(request):
        return httpx.Response(200, json={"unexpected": "shape"})  # no "answer" -> KeyError

    record = run_with(app)

    assert record.error_type == "invalid_response"
    assert "KeyError" in record.error_message
    assert record.raw_response == {"unexpected": "shape"}  # kept for debugging


def test_invalid_values_give_invalid_response():
    def app(request):
        return httpx.Response(200, json={"answer": "ok", "cost_usd": -1})  # RunRecord requires cost >= 0

    record = run_with(app)

    assert record.status == "error"
    assert record.error_type == "invalid_response"
    assert record.cost_usd is None


# --- Security ---


def test_token_is_sent_but_never_recorded():
    received_headers = {}

    def app(request):
        received_headers.update(request.headers)
        return httpx.Response(502, json={"detail": "fail"})

    record = run_with(app)

    assert received_headers["x-api-token"] == FAKE_TOKEN  # the app did receive it
    assert FAKE_TOKEN not in record.model_dump_json()  # but the record doesn't contain it
