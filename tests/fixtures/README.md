# Test fixtures

Example data used by the framework's own tests. Tests never call VivaPrep.

| File | Represents |
|---|---|
| `run_record_success.json` | A successful single-turn `/ask` attempt |
| `run_record_timeout.json` | A timed-out attempt: still a valid record, with `status = "error"` |
| `vivaprep_ask_response.json` | A trimmed copy of a real VivaPrep `/ask` response (2026-12-14): 3 of 5 chunks, 2 of 4 citations, texts shortened to real excerpts. Structure, IDs, scores, cost and latency are unchanged. Used by the VivaPrep adapter tests. |

In the two `run_record_*` files, values (chunk IDs, scores, tokens, cost, answer text) are illustrative, not real VivaPrep output.

**`raw_response` is a placeholder.** Its structure is not a real VivaPrep API response; it will be
replaced once a real response is captured in Part 3 (Execution). Tests must not rely on its
internal structure.
