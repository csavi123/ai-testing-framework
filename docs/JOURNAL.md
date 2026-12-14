# Journal

## 2026-12-05: Repo setup + golden set
- **Problem:** Needed a clean, app-independent home for the framework, plus the exact baseline test data.
- **Decision:** New repo with working rules in CLAUDE.md; golden set (25 cases) versioned read-only with a SHA-256 fingerprint (D001).
- **Result:** Copy byte-identical to source; 25 unique IDs; PR #1 merged.
- **Learning:** The source dataset was git-ignored and had no history: provenance has to be recorded deliberately. Data-flow order ≠ build order: the Run Record contract comes before Execution.
- **Next:** Design the Run Record fields (Part 2).

## 2026-12-07: Part 2, Run Record
- **Problem:** Evaluation needs saved evidence of each execution (answer, chunk text, tool calls, errors) without re-running the app.
- **Decision:** Framework-owned Pydantic RunRecord: one record per attempt; `status` success/error + controlled `error_type`; None ≠ [] ≠ 0; every retry kept; expected answers stay in the dataset (D002, D003).
- **Result:** Model + 2 fixtures + 10 passing tests; merged as PR #2.
- **Learning:** "Required" and "may be empty" are separate questions; defaults silently hide adapter bugs; pytest imports need `tests/__init__.py`; rules across records (one final attempt per turn) can't live in the model.
- **Next:** Part 3, Execution: capture a real `/ask` response, then adapter + runner.
