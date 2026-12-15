"""Save Run Records as JSONL (one JSON object per line) and read them back.

Each record is appended as soon as it exists, so a crash mid-run keeps the finished work.
Reports go in reports/, which is git-ignored (they can contain course text).
"""

from pathlib import Path

from framework.run_record import RunRecord


def append_record(path, record):
    """Append one RunRecord as one JSON line. Creates the folder if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # "a" = append: earlier lines are never overwritten.
    with open(path, "a", encoding="utf-8") as file:
        file.write(record.model_dump_json() + "\n")


def read_records(path):
    """Read a JSONL report back into a list of validated RunRecords. Blank lines are skipped."""
    records = []
    with open(path, encoding="utf-8") as file:
        for line in file:
            if line.strip() == "":
                continue
            records.append(RunRecord.model_validate_json(line))
    return records
