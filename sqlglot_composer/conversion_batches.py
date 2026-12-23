"""Where a batch the convert Workflow made keeps its record, written.json, and reading it."""

from __future__ import annotations

import json
from pathlib import Path

# Each Workflow's folder in a Project.
WORKFLOWS_FOLDER = Path("admin") / "workflows"
# The batches' folder, the convert Workflow's, and a batch's record: the tables it made and each
# file it wrote, with its hash.
BATCHES = WORKFLOWS_FOLDER / "convert"
BATCH_RECORD = "written.json"
# A batch's folder once the compare step has compared every table it made, passed or not,
# which check names done.
FINISHED = "finished"


def batch_record_path(root: Path, name: str) -> Path | None:
    """Where the batch `name` keeps its record, written.json: in its folder in
    admin/workflows/convert/, or in finished/ once it is finished; None where it has none."""
    for folder in (root / BATCHES / name, root / BATCHES / FINISHED / name):
        if (folder / BATCH_RECORD).is_file():
            return folder / BATCH_RECORD
    return None


def batch_record(root: Path, name: str) -> dict[str, object]:
    """What the batch `name`'s written.json records, or nothing where it has none."""
    path = batch_record_path(root, name)
    if path is None:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
