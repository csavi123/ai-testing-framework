# Journal

## 2026-12-05: Repo setup + golden set
- **Problem:** Needed a clean, app-independent home for the framework, plus the exact baseline test data.
- **Decision:** New repo with working rules in CLAUDE.md; golden set (25 cases) versioned read-only with a SHA-256 fingerprint (D001).
- **Result:** Copy byte-identical to source; 25 unique IDs; PR #1 merged.
- **Learning:** The source dataset was git-ignored and had no history: provenance has to be recorded deliberately. Data-flow order ≠ build order: the Run Record contract comes before Execution.
- **Next:** Design the Run Record fields (Part 2).
