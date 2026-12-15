"""Load test cases from a JSONL dataset, and fingerprint the dataset file.

A dataset has one JSON object per line. Every case needs a unique "id" and a "question".
Other fields (expected_answer, key_concepts, ...) are kept as they are, for Evaluation.
"""

import hashlib
import json
from pathlib import Path


def load_cases(path):
    """Read a JSONL dataset and return its cases as a list of dicts.

    Raises ValueError (with the line number) for invalid JSON, a missing or empty
    "id" or "question", or a duplicate "id". Blank lines are skipped.
    """
    cases = []
    seen_ids = set()

    with open(path, encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if line.strip() == "":
                continue

            try:
                case = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}, line {line_number}: invalid JSON ({error})") from error

            if not isinstance(case, dict):
                raise ValueError(f"{path}, line {line_number}: expected a JSON object")

            case_id = case.get("id")
            if not case_id:
                raise ValueError(f"{path}, line {line_number}: missing or empty 'id'")

            question = case.get("question")
            if not question:
                raise ValueError(f"{path}, line {line_number}: case '{case_id}' has a missing or empty 'question'")

            if case_id in seen_ids:
                raise ValueError(f"{path}, line {line_number}: duplicate id '{case_id}'")
            seen_ids.add(case_id)

            cases.append(case)

    return cases


def dataset_fingerprint(path):
    """Return the SHA-256 of the file's bytes, so a run records exactly which dataset it used."""
    file_bytes = Path(path).read_bytes()
    return hashlib.sha256(file_bytes).hexdigest()
