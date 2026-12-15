# Decisions

## D001: Version the golden set in this repo, read-only (2026-12-05)
- **Decision:** Keep `session01.jsonl` (25 cases) in `suites/vivaprep/datasets/`, unchanged, with a SHA-256 fingerprint. Changes create a new file (`_v2`), never edits.
- **Why:** Reproducing a baseline requires identical test data.
- **Alternatives:** Reference an external path, which isn't reproducible from a fresh clone. Rewrite into a new format, which makes scores no longer comparable.
- **Trade-off:** Copies can drift; the fingerprint detects it.

## D002: Run Record field names: framework-independent, borrowing familiar conventions (2026-12-06)
- **Decision:** Own field names, borrowing from Ragas, DeepEval and OpenTelemetry where they agree (`input`, `response`, `retrieved_contexts`, `input_tokens`, `error_type`). Keep the richer `RetrievedChunk` (`text`, `source_id`, `rank`, `score`, `metadata`). Expected answers stay in the dataset, linked by `case_id`.
- **Why:** The three disagree (tool arguments alone: `args`, `input_parameters`, `gen_ai.tool.call.arguments`), so no single schema is "standard". Familiar names help readers without adding a dependency.
- **Alternatives:** Adopt Ragas names (ties the record to one library); purely own names (less familiar). Put expected answers in the record, as Ragas/DeepEval do (re-scoring with a corrected answer key would need re-runs).
- **Trade-off:** Converting to Ragas/DeepEval formats needs a small converter at evaluation time.

## D003: Dependencies in requirements.txt with exact pins (2026-12-06)
- **Decision:** List direct dependencies only (`pydantic`, `pytest`) in `requirements.txt`, pinned with `==`.
- **Why:** Reproducible installs with the simplest, most familiar format; nothing in the project needs packaging yet.
- **Alternatives:** `pyproject.toml` (modern standard, needed if `framework/` becomes installable; more concepts now); full lock file via `pip freeze` (pins transitive packages too; more noise).
- **Trade-off:** Transitive dependencies aren't pinned and may drift; add a lock file if that ever causes a failure.

## D004: Citations keep their quote; rank from list order (2026-12-14)
- **Decision:** `citations` becomes `list[Citation]` (`source_id`, `quote`), replacing `list[str]`. The adapter maps the app's reference to a chunk `source_id` (VivaPrep: `block` = 1-based position in `chunks`). If the app sends no rank, the adapter sets `rank` from list order.
- **Why:** The first real `/ask` response showed citations as `{block, quote}` and chunks sorted by score but with no rank. Plain IDs would lose the quote, which citation-faithfulness checks need.
- **Alternatives:** Keep `list[str]` of chunk IDs (simpler; loses quotes; duplicates when one chunk is cited twice); a list of quote strings (loses which chunk); `rank = None` (strictly "not reported"; loses order).
- **Trade-off:** A schema change after Part 2 (fixture + 1 new test). The `block` → chunk mapping is inferred from one sample (4/4 quotes matched) and must be re-checked on the full run.

## D005: Runner design: httpx, generic runner, app specifics in the suite (2026-12-14)
- **Decision:** Call apps with `httpx`, synchronously, one call at a time. `framework/runner.py` posts, times, classifies failures and builds the RunRecord; it receives the app's parse function. VivaPrep's URL, header and body live in `suites/vivaprep/run_ask.py`. Details: `docs/execution-design.md`.
- **Why:** `httpx.MockTransport` fakes any reply (200, 502, timeout) in tests with no server or extra package. Keeping app specifics in the suite preserves the black-box rule.
- **Alternatives:** `urllib` (no dependency; clumsy errors and timeouts); `requests` (familiar; tests need another package); async (faster for many calls; more concepts, no need at 25 calls); all runner code in the suite (simpler now; harder to reuse for a second app).
- **Trade-off:** One more dependency, and passing a function as a parameter is a small abstraction, justified by keeping `framework/` app-independent.
