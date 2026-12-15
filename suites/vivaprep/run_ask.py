"""Run the VivaPrep golden set through POST /ask and save one Run Record per attempt.

Usage (from the repo root, with the VivaPrep API running):
    python -m suites.vivaprep.run_ask

Output: reports/<run_id>.jsonl (git-ignored). Nothing is scored here: that's Evaluation (Part 4).
Design: docs/execution-design.md.
"""

from pathlib import Path

import httpx

from framework.dataset import dataset_fingerprint, load_cases
from framework.report_writer import append_record
from framework.runner import get_framework_version, make_run_id, run_attempt
from suites.vivaprep.adapter import parse_ask_response
from suites.vivaprep.config import load_config

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[1]
DATASET_PATH = SUITE_DIR / "datasets" / "session01.jsonl"
REPORTS_DIR = REPO_ROOT / "reports"

SUITE = "vivaprep"
ENDPOINT = "/ask"
TIMEOUT_S = 30  # R4
MAX_RETRIES = 0  # R4: every attempt is final for now
SEND_SESSION = False  # R8: question only; open question for the baseline


def main():
    # Fail fast, before any HTTP call: bad config or bad data stops here.
    config = load_config()
    cases = load_cases(DATASET_PATH)

    dataset = f"{DATASET_PATH.name}@{dataset_fingerprint(DATASET_PATH)[:7]}"
    run_id = make_run_id()
    framework_version = get_framework_version()
    run_config = {"timeout_s": TIMEOUT_S, "max_retries": MAX_RETRIES, "send_session": SEND_SESSION}
    report_path = REPORTS_DIR / f"{run_id}.jsonl"

    url = config.api_url + ENDPOINT
    # The only place the real token is read. Headers are sent, never saved.
    headers = {"x-api-token": config.api_token.get_secret_value()}

    print(f"Run {run_id}: {len(cases)} cases from {dataset} -> {url}")
    print(f"Framework version: {framework_version}")
    if framework_version.endswith("-dirty"):
        print("Warning: uncommitted changes; this run can't be traced to an exact commit.")

    success_count = 0
    error_count = 0

    with httpx.Client(timeout=TIMEOUT_S) as client:
        for case in cases:
            payload = {"question": case["question"]}

            record = run_attempt(
                client=client,
                url=url,
                headers=headers,
                payload=payload,
                input_text=case["question"],
                parse_response=parse_ask_response,
                case_id=case["id"],
                run_id=run_id,
                attempt_number=1,
                is_final_attempt=True,
                suite=SUITE,
                endpoint=ENDPOINT,
                dataset=dataset,
                framework_version=framework_version,
                run_config=run_config,
            )
            append_record(report_path, record)

            if record.status == "success":
                success_count += 1
                print(f"  {case['id']:<6} success  {record.latency_s:5.1f}s")
            else:
                error_count += 1
                print(f"  {case['id']:<6} error    {record.error_type}: {record.error_message}")

    total = success_count + error_count
    print(f"Done: {total} attempts, {success_count} success, {error_count} error -> {report_path}")


if __name__ == "__main__":
    main()
