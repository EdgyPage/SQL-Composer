"""What Toolbox 9 keeps from the 8.13 admin folder and its two logs.

Read the old files as data. Only sent.csv names the tables written. The Admin log also
names tables read, and records failed calls, so its entries belong with actions.
"""

from __future__ import annotations

import csv
import datetime
import io
import re
from pathlib import Path
from typing import NoReturn

from . import project_9, project_files, project_templates, unchecked
from .core.refusals import refuse
from .core.shared import in_words
from .project_files import project_log
from .upgrade_files import (
    BATCH_LIST, CHECKLIST, COMPARED, CONVERSION, IN_DEV, PIVOT_FILTER_RECORD, PROMOTED,
    SCAN_REPORT, SENT_HEADER, STATEMENT, batch_folders,
)
from .upgrade_notebooks import ADMIN_NOTEBOOKS, notebook_path
from .upgrade_workflows import CONVERT, NEW_TABLE, WORKFLOWS


def retired_files(root: Path) -> list[str]:
    """The 8.13 files replaced or retired, including edited copies, by their old paths."""
    admin = root / "admin"
    files = [root / project_files.REGISTRY, root / PROMOTED,
             root / unchecked.SENT, project_log(root)]
    files += [admin / f"{name}.ipynb" for name in ADMIN_NOTEBOOKS]
    files += [admin / "templates" / f"{name}.py" for name in project_templates.TEMPLATES]
    files += [notebook_path(root, flow) for flow in WORKFLOWS]
    files += _conversion_files(root)
    references = root / project_files.REFERENCE.folder
    files += [path for path in sorted(references.glob("*.py"))
              if project_files.is_database_module(path)]
    return [path.relative_to(root).as_posix() for path in files if path.is_file()]


def _conversion_files(root: Path) -> list[Path]:
    """The batches and the scripts and workbooks they read beside a Workflow notebook.

    The first paragraph of batch.md lists the inputs by path. Look for files already in
    those two folders, never follow a path from the text to another part of the Project.
    """
    files = []
    sources = []
    for batch in batch_folders(root, include_stopped=True):
        files += sorted(batch.rglob("*"))
        index = batch / BATCH_LIST
        if index.is_file():
            text = index.read_text(encoding="utf-8", errors="replace")
            sources.append(text.partition("\n## ")[0])
    descriptions = "\n".join(sources)
    for flow in (CONVERT, NEW_TABLE):
        folder = notebook_path(root, flow).parent
        for path in sorted(folder.glob("*")):
            if not path.is_file():
                continue
            relative = re.escape(path.relative_to(root).as_posix())
            if re.search(rf"(?<!\S){relative}(?=[,.;] | and |$)", descriptions):
                files.append(path)
    return files


def table_outputs(root: Path, folder: Path) -> list[str]:
    """The conversion files and Lineage pages 8.13 wrote in a Table folder."""
    names = (STATEMENT, IN_DEV, SCAN_REPORT, CHECKLIST,
             COMPARED, unchecked.RUN_VALUES_WRITTEN, PIVOT_FILTER_RECORD)
    files = [folder / CONVERSION / name for name in names]
    # An export of the Saved table names the table. Other exports, such as a
    # preview, name the commit, calling file and Statements (graph.default_path).
    stamp = r"[0-9]{8}-[0-9]{6}"
    table = rf"{stamp}-{re.escape(folder.name)}"
    preview = rf"{stamp}_(nogit|nocommits|[0-9a-f]{{7}})_lineage_[A-Za-z0-9_-]+_[A-Za-z0-9_-]+"
    for page in sorted((folder / "lineage").glob("*")):
        if page.suffix in (".html", ".md") and re.fullmatch(f"{table}|{preview}", page.stem):
            files.append(page)
    return [path.relative_to(root).as_posix() for path in files if path.is_file()]


def _refuse_damaged_log(path: Path, problem: str) -> NoReturn:
    refuse(what=f"project.upgrade() could not read admin/{path.name}.",
           why=problem,
           fix="If this is an unrelated file, move it to an unused path. If it is a Toolbox "
           "log, compare it with a backup and repair it. Then run the Upgrade again.",
           error=ValueError)


def _check_log_time(path: Path, when: str) -> None:
    problem = f"The time {when!r} needs a local day and time, like 2026-09-25 08:00:00."
    try:
        stamp = datetime.datetime.fromisoformat(when)
    except ValueError:
        _refuse_damaged_log(path, problem)
    if stamp.tzinfo is not None or when[10:11] not in (" ", "T"):
        _refuse_damaged_log(path, problem)


def _read_csv_log(path: Path, columns: list[str]) -> list[list[str]]:
    """Check the heading and every row before retiring an old log or merging a current one."""
    if not path.is_file():
        return []
    try:
        with project_files.open_csv_log(path) as log:
            rows = csv.reader(log, strict=True)
            if next(rows) != columns:
                heading = f"The log's first row must list {in_words(columns)} in that order."
                _refuse_damaged_log(path, heading)
            log_rows = []
            for row in rows:
                if len(row) != len(columns) or not row[1] or not row[3]:
                    _refuse_damaged_log(path, f"The row at line {rows.line_num} is incomplete.")
                _check_log_time(path, row[0])
                log_rows.append(row)
            return log_rows
    except (StopIteration, UnicodeError, csv.Error):
        _refuse_damaged_log(path, "The file needs a heading and complete rows of CSV text.")


def _action_row(path: Path, lines: list[str]) -> list[str]:
    """One Admin log entry, its heading, details and Hive together in the what column."""
    when, comma, kind = lines[0][3:].partition(", ")
    _check_log_time(path, when)
    if not comma or not kind:
        _refuse_damaged_log(path, f"The heading at {when} needs a comma and the kind of "
                            "entry, such as Project action.")
    if len(lines) < 3 or not lines[2].startswith("- Call: "):
        _refuse_damaged_log(path, f"The entry at {when} needs a Call line two lines below "
                            "its heading.")
    tables = ""
    if len(lines) > 3 and lines[3].startswith("- Tables named: "):
        tables = lines[3].removeprefix("- Tables named: ").replace(", ", ";")
    for n, line in enumerate(lines):
        if line.startswith("- Script: "):
            if n + 1 >= len(lines) or not lines[n + 1].startswith("- Result: "):
                _refuse_damaged_log(path, f"The entry at {when} needs a Result line just "
                                    "below the Script line.")
            break
    else:
        _refuse_damaged_log(path, f"After the Call, the entry at {when} needs a Script "
                            "line followed by a Result line.")
    return [when, project_9.ACTION, tables, "\n".join(lines).rstrip("\n")]


def _admin_entries(path: Path, text: str) -> list[list[str]]:
    """Read headings only outside Hive. A fence is longer than any backticks in the Hive."""
    entries: list[list[str]] = []
    fence = ""
    for line in text.split("\n"):
        if fence:
            if line == fence:
                fence = ""
        elif re.fullmatch(r"`{3,}sql", line):
            fence = line.removesuffix("sql")
        elif line.startswith("## "):
            entries.append([])
        if entries:
            entries[-1].append(line)
    if fence:
        _refuse_damaged_log(path, "The code block in the log has no closing line. The log "
                            f"needs {fence} on a line of its own after the Hive.")
    return entries


def _read_admin_log(path: Path) -> list[list[str]]:
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeError:
        _refuse_damaged_log(path, "The file needs to be UTF-8 text.")
    if not text.startswith("# Admin log\n"):
        _refuse_damaged_log(path, "The file needs the heading # Admin log.")
    entries = _admin_entries(path, text)
    return [_action_row(path, entry) for entry in entries]


def _rows_of_8(root: Path) -> list[list[str]]:
    """The entries of admin_log.md and sent.csv, as rows of admin/log.csv."""
    rows = _read_admin_log(project_log(root))
    sends = _read_csv_log(root / unchecked.SENT, SENT_HEADER.strip().split(","))
    for when, kind, tables, script in sends:
        rows.append([when, project_9.SENT, tables, f"{kind}: {script}"])
    return rows


def _rows_as_written(log: bytes) -> list[list[str]]:
    """Each whole row of an admin/log.csv, passing over one a kill cut short."""
    text = log.decode("utf-8-sig", errors="replace")
    rows = []
    try:
        for row in csv.reader(io.StringIO(text, newline="")):
            if len(row) == len(project_9.LOG_COLUMNS) and row[1] and row[3]:
                rows.append(row)
    except csv.Error:
        pass  # what was read before the damage still counts
    return [row for row in rows if _is_a_time(row[0])]


def _is_a_time(when: str) -> bool:
    try:
        return datetime.datetime.fromisoformat(when).tzinfo is None
    except ValueError:
        return False


def log_with_sends_since(root: Path, before: bytes | None, now: bytes) -> bytes | None:
    """admin/log.csv as it was `before` an Upgrade that was killed, None for no log, with each
    row added since that isn't the Upgrade's own: a Scheduled run may have sent Statements
    after the kill. The 8.x logs in the Project tell which rows the Upgrade copied in."""
    known = _rows_of_8(root) + _rows_as_written(before or b"")
    since = []
    for when, kind, table, what in _rows_as_written(now):
        copied = any(row[:3] == [when, kind, table] and row[3].startswith(what)
                     for row in known)
        upgraded = kind == project_9.ACTION and what.startswith("upgrade: ")
        if not copied and not upgraded:
            since.append([when, kind, table, what])
    if not since:
        return before
    added = io.StringIO(newline="")
    if before is None:
        csv.writer(added).writerow(project_9.LOG_COLUMNS)
    csv.writer(added).writerows(since)
    return (before or b"") + added.getvalue().encode("utf-8")


def merged_log(root: Path) -> list[list[str]]:
    """Every entry, oldest first. A stable sort keeps repeated calls in the same second."""
    rows = _rows_of_8(root)
    current = _read_csv_log(root / project_9.LOG, project_9.LOG_COLUMNS)
    if not rows:
        return []  # Leave an existing log.csv exactly as it is.
    rows += current
    rows.sort(key=lambda row: datetime.datetime.fromisoformat(row[0]))
    return rows
