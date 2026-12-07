# Test fixtures

Hand-written `RunRecord` examples used by the framework's own tests. They never call VivaPrep.

| File | Represents |
|---|---|
| `run_record_success.json` | A successful single-turn `/ask` attempt |
| `run_record_timeout.json` | A timed-out attempt: still a valid record, with `status = "error"` |

Values (chunk IDs, scores, tokens, cost, answer text) are illustrative, not real VivaPrep output.

**`raw_response` is a placeholder.** Its structure is not a real VivaPrep API response; it will be
replaced once a real response is captured in Part 3 (Execution). Tests must not rely on its
internal structure.
