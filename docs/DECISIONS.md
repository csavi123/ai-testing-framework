# Decisions

## D001: Version the golden set in this repo, read-only (2026-12-05)
- **Decision:** Keep `session01.jsonl` (25 cases) in `suites/vivaprep/datasets/`, unchanged, with a SHA-256 fingerprint. Changes create a new file (`_v2`), never edits.
- **Why:** Reproducing a baseline requires identical test data.
- **Alternatives:** Reference an external path, which isn't reproducible from a fresh clone. Rewrite into a new format, which makes scores no longer comparable.
- **Trade-off:** Copies can drift; the fingerprint detects it.
