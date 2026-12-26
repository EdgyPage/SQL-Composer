"""Where Toolbox 8.10 to 8.13 kept a Project's own files, and how they hashed the files convert
and promote recorded. The Upgrade reads them, to bring each record up to date and to archive
them.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .notebooks import read_cells_if_readable
from .project_files import REFERENCE, python_text, table_notebook, table_stem

# Each Workflow's folder in a Project.
WORKFLOWS_FOLDER = Path("admin") / "workflows"
# The batches' folder, the convert Workflow's, and a batch's record: the tables it made and each
# file it wrote, with its hash.
BATCHES = WORKFLOWS_FOLDER / "convert"
BATCH_RECORD = "written.json"
# A batch's folder once the compare step has compared every table it made, passed or not,
# which check names done.
FINISHED = "finished"

RUN_VALUE_MARK = "  # a Run value, for TAGS or SEED"
# A batch's index: what each statement became.
BATCH_LIST = "batch.md"
# Each table promote made in prod: its dev table, whether it reads itself, and each file of its
# prod Table folder, with its hash, to tell one edited by hand.
PROMOTED = WORKFLOWS_FOLDER / "promote" / "promoted.json"
# A converted table's compare with its original, in its conversion/ folder.
COMPARED = "compare.md"
# What each Run value gave when the table was last written.
RUN_VALUES_WRITTEN = "run_values.json"
# A converted table's own folder, in its Table folder, and its checklist there, a view of its
# open Decisions.
CONVERSION = "conversion"
CHECKLIST = "checklist.md"


def promoted_record(root: Path) -> dict[str, dict[str, object]]:
    """admin/workflows/promote/promoted.json: each prod table promote made, by its name; none
    before the first promote, nor from a file that is no longer such a record, as one with a
    Git conflict in it."""
    record = json_record(root / PROMOTED)
    return {prod: entry for prod, entry in (record or {}).items()
            if isinstance(entry, dict) and isinstance(entry.get("dev"), str)}


def json_record(path: Path) -> dict[str, object] | None:
    """What a record 8.x kept as JSON holds; None where it isn't there or can't be read."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def originals_converted(root: Path) -> dict[str, str]:
    """The table its script writes, such as ops.fails, for each table a batch made from one that
    writes a table, by its name in dev."""
    originals: dict[str, str] = {}
    for batch in batch_folders(root):
        found = (json_record(batch / BATCH_RECORD) or {}).get("originals")
        if isinstance(found, dict):
            originals.update({name: original for name, original in found.items()
                              if isinstance(original, str)})
    return originals


# admin/sent.csv: one row for each send to the Warehouse of a Project's notebook or script.
SENT_HEADER = "time,kind,tables,script\n"


def batch_folders(root: Path) -> list[Path]:
    """Each folder in convert/ or its finished/ holding batch.md or written.json,
    or, for a batch that stopped, stopped.json alone."""
    records = [BATCH_LIST, BATCH_RECORD, STOPPED_RECORD]
    found = []
    for folder in (root / BATCHES, root / BATCHES / FINISHED):
        if not folder.is_dir():
            continue
        for batch in sorted(folder.iterdir()):
            if batch.name != FINISHED and any((batch / name).is_file() for name in records):
                found.append(batch)
    return found


SCAN_REPORT = "scan.md"
# In a batch's folder, before 8.12: the fresh copy of each file it would have written over one
# you changed, which only the Upgrade still reads (Toolbox 8.12, ticket 01, map Q11 and Q23).
FRESH = "fresh"
# In a batch's folder: the files its last convert stopped on, which check() names (ticket 01).
STOPPED_RECORD = "stopped.json"
# In a converted table's own folder, conversion/, beside its checklist: the statement as its
# script wrote it, and the Hive in dev its logic was built from.
STATEMENT = "statement.hql"
IN_DEV = "in_dev.hql"


def content_hash(content: bytes) -> str:
    """A file's hash, to tell whether it is still as the batch wrote it: its lines' ends
    read alike, as an editor on Windows may save them either way."""
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


# What a table a Pivot filter's answers rewrote keeps in its conversion/: the table it was
# converted as, the Hive it was converted from, the value each "tables" answer holds it to,
# and the in_dev.hql the answers last wrote, which tells it from one convert wrote again.
PIVOT_FILTER_RECORD = "pivot_filters.json"


def dev_code_hash(root: Path, dev: str) -> str:
    """A dev table's code's hash: its Table reference and its notebook's code cells, which a
    run of the notebook leaves as they were."""
    reference = python_text(REFERENCE.path(root, table_stem(dev)))
    return content_hash(f"{reference}\n{logic_text(root, dev)}".encode())


def logic_text(root: Path, dev: str) -> str:
    """The code of a Table notebook, each code cell, joined; nothing for a table with no
    notebook Jupyter can open."""
    notebook = root / table_notebook(table_stem(dev))
    cells = read_cells_if_readable(notebook) if notebook.is_file() else None
    return "\n".join(text for kind, text in cells or [] if kind == "code")


def reference_hash(text: str) -> str:
    """A prod Table reference's hash, its location= and SEED lines left out, which are yours
    to answer, and each Run value's import, which an answer of promote's decisions cell writes
    above SEED."""
    left_out = re.sub(r"^(    location=|SEED = ).*$", "", text, flags=re.MULTILINE)
    left_out = re.sub(rf"^.*{re.escape(RUN_VALUE_MARK)}$", "", left_out,
                      flags=re.MULTILINE)
    return content_hash(left_out.encode("utf-8"))
