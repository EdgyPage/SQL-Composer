"""Where a batch the convert Workflow made kept its record, written.json, in 8.x."""

from __future__ import annotations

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
