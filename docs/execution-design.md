# Execution design (Part 3)

Execution calls the application for each test case and saves what happened as Run Records.
It never judges answer quality.

## What the runner does, per case
```
start clock → POST /ask {question} (header x-api-token) → stop clock
   success → adapter turns the JSON into fields → RunRecord(status="success")
   failure → classify it                        → RunRecord(status="error", error_type=...)
→ append the record to reports/<run_id>.jsonl immediately → next case
```
A failure never stops the run: it becomes a record, and the runner moves on.

## Pieces
| Piece | File | Status |
|---|---|---|
| Dataset loader | `framework/dataset.py` | ✅ |
| Config (URL, token as `SecretStr`) | `suites/vivaprep/config.py` | ✅ |
| Adapter (VivaPrep JSON → RunRecord fields) | `suites/vivaprep/adapter.py` | ✅ |
| Runner (call, time, classify, build RunRecord) | `framework/runner.py` | ⏳ |
| Report writer (one JSON line per record) | `framework/report_writer.py` | ⏳ |
| VivaPrep run script (`python -m suites.vivaprep.run_ask`) | `suites/vivaprep/run_ask.py` | ⏳ |

## Decisions (agreed 2026-12-14)

**R1. HTTP library: `httpx`.**
Explicit timeouts, and built-in `MockTransport` lets tests fake any reply (200, 502, timeout)
with no server and no extra test package. Alternatives: `urllib` (stdlib, clumsy errors and
timeouts), `requests` (familiar, but tests need another package).

**R2. Synchronous, one call at a time.**
25 calls × ~3 s ≈ 75 s. Async adds concepts for no gain now; revisit if runs get slow.

**R3. Failure → `error_type`** (vocabulary from Q5)
| What happened | `error_type` | Other fields |
|---|---|---|
| No reply within the timeout | `timeout` | `http_status = None` |
| Can't connect (e.g. API not running) | `connection_error` | `http_status = None` |
| Reply with status ≠ 200 (e.g. 502) | `http_error` | `http_status`; `error_message` = body's `detail` if present |
| 200, but not JSON or the adapter can't parse it | `invalid_response` | `raw_response` kept if it was JSON |
| `application_error` | Not used for VivaPrep | VivaPrep reports its failures as 502 → `http_error` |

Safety: `error_message` and `request_payload` never contain headers, so the token can't reach a record.

**R4. Timeout 30 s; `max_retries = 0` for the first runs.**
Every attempt is still its own record (`attempt_number`, `is_final_attempt`), so retries can be
switched on later. When on: retry only `timeout`, `connection_error` and 5xx; never 4xx or
`invalid_response` (retrying the same bad request gives the same result).

**R5. Readable IDs.**
`run_id` = UTC start time (`20261214-153000`); `case_execution_id` = `<run_id>-<case_id>`;
`record_id` = `<case_execution_id>-a<attempt>`. Easy to read and grep; unique enough for local runs.

**R6. `framework_version` = git short commit**, plus `-dirty` if there are uncommitted changes
or new files in `framework/` or `suites/` (files elsewhere, e.g. personal notes, don't count),
so a record never claims a commit that doesn't match the code that ran.

**R7. Where code lives.**
- `framework/runner.py` is generic: POST JSON to a URL with headers, time it, classify failures,
  build the RunRecord. It receives the app's parse function and never imports an application.
- `suites/vivaprep/run_ask.py` is VivaPrep-specific: `/ask` URL, `x-api-token` header, request body,
  `parse_ask_response`, and the loop over the dataset.

**R8. Request body: question only (no `"session"`) for now.**
Recorded in `run_config`, so it's traceable.
**Open:** before calling a run a baseline reproduction, check whether the original ai-compass
evaluation sent `session`; it changes retrieval.

## Tests (VivaPrep never called)
Using `httpx.MockTransport`:
- 200 → success record
- 502 → `http_error` with its `detail`
- timeout → `timeout` record
- connection refused → `connection_error`
- 200 with non-JSON → `invalid_response`
- the token never appears in any record
- the report has one JSON line per record

## Done when
One command runs all 25 golden questions and writes ≥ 25 valid Run Records to `reports/`;
failures are records too; chunk text is saved; the token appears nowhere; tests pass without VivaPrep.
