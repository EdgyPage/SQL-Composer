"""What Toolbox 9 keeps from the 8.13 admin folder and its two logs.

Read the old files as data. Only sent.csv names the tables written. The Admin log also
names tables read, and records failed calls, so its entries belong with actions. No table and
no Scheduled run needs a log of 8.x: a row that can't be read is left out, and a box names it.
"""

from __future__ import annotations

import csv
import datetime
import io
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

from . import notebooks, project, project_files, unchecked
from .sql_builder.checks import git_hash
from .sql_builder.core.shared import (
    counted, in_words, shortened, split_table_name, without_comments,
)
from .project_files import project_log
from .upgrade_files import (
    BATCH_LIST, CHECKLIST, COMPARED, CONVERSION, IN_DEV, PIVOT_FILTER_RECORD, PROMOTED,
    RUN_VALUES_WRITTEN, SCAN_REPORT, SENT_HEADER, STATEMENT, batch_folders, content_hash,
    promoted_record, reference_hash,
)
from .upgrade_notebooks import ADMIN_NOTEBOOKS, notebook_path
from .upgrade_templates import TEMPLATES
from .upgrade_workflows import CONVERT, NEW_TABLE, WORKFLOWS


def retired_files(root: Path) -> list[str]:
    """The 8.13 files replaced or retired, including edited copies, by their old paths."""
    admin = root / "admin"
    files = [root / project_files.REGISTRY, root / PROMOTED,
             root / unchecked.SENT, project_log(root)]
    files += [admin / f"{name}.ipynb" for name in ADMIN_NOTEBOOKS]
    files += [admin / "templates" / f"{name}.py" for name in TEMPLATES]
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
    for batch in batch_folders(root):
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
             COMPARED, RUN_VALUES_WRITTEN, PIVOT_FILTER_RECORD)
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


def files_to_carry(root: Path, notebook: Path, target: str) -> dict[str, str]:
    """The files of a Table folder 9 keeps beside the table's file, `target`, each by its new
    path: its Hive and Hivevars, and for a converted table its script and compare's report."""
    conversion = notebook.parent / CONVERSION
    kept = {".hql": notebook.with_suffix(".hql"),
            ".hivevars": notebook.with_suffix(".hivevars"),
            ".original.hql": conversion / STATEMENT, ".compare.md": conversion / COMPARED}
    return {Path(target).with_suffix(ending).as_posix(): old.relative_to(root).as_posix()
            for ending, old in kept.items() if old.is_file()}


def original_text(statement: Path, name: str, tables: Iterable[str],
                  originals: dict[str, str]) -> bytes:
    """The script the table `name` was converted from, for its .original.hql: under a line that
    says which Database its names without one are in, as convert writes it, where one of
    `tables`, the Project's, or of `originals` tells. 8.x kept that Database nowhere."""
    script = statement.read_bytes().removeprefix(b"\xef\xbb\xbf")
    hive = _hive_words(script)
    in_dev = statement.with_name(IN_DEV)
    hive_in_dev = _hive_words(in_dev.read_bytes()) if in_dev.is_file() else ""
    named = [originals[name]] if name in originals else []
    named += [table for table in tables
              if table not in originals and _names_table(hive_in_dev, table)]
    for table in named:
        database, short = split_table_name(table)
        is_bare = re.search(rf"(?<![\w.]){re.escape(short)}(?![\w.])", hive, re.IGNORECASE)
        if is_bare and not _names_table(hive, table):
            return f"{project_files.ORIGINAL_DATABASE}{database}\n".encode() + script
    return script


def _hive_words(script: bytes) -> str:
    """A script's Hive without its comments and the backticks around its names."""
    return without_comments(script.decode("utf-8", errors="replace")).replace("`", "")


def _names_table(hive: str, table: str) -> bool:
    """Whether Hive names a table with its Database."""
    return re.search(rf"(?<![\w.]){re.escape(table)}(?!\w)", hive, re.IGNORECASE) is not None


# --- The prod copies promote made -------------------------------------------------------------


class ProdCopy(NamedTuple):
    """A prod table 8.x's promote made and the dev table it is a copy of. `files` gives each of
    its files, by its path in 9, the hash 8.x recorded where you changed it since, "" where you
    didn't."""

    table: str
    dev: str
    files: dict[str, str]


def prod_copies(root: Path) -> list[ProdCopy]:
    """Each prod copy promoted.json names that is still in the Project."""
    copies = []
    for prod, entry in promoted_record(root).items():
        reference = project_files.REFERENCE.path(root, project_files.table_stem(prod))
        if not reference.is_file():
            continue  # archived since
        written = {reference: entry.get("reference")}
        hashes = {reference: reference_hash(project_files.python_text(reference))}
        for relative, recorded in _hashes_of(entry, "files").items():
            path = root / relative
            written[path] = recorded
            hashes[path] = _hash_as_promoted(path)
            if hashes[path] != recorded and path.suffix == ".ipynb":
                hashes[path] = _hash_as_promoted(path, root / project_files.table_notebook(
                    project_files.table_stem(str(entry["dev"]))))
        edited = [str(written[path]) for path in written if hashes[path] != written[path]]
        files = {project.table_file_path(prod): edited[0] if edited else ""}
        for relative, recorded in _hashes_of(entry, "blocks").items():
            path = root / relative
            if path.is_file():
                is_as_written = content_hash(path.read_bytes()) == recorded
                files[relative] = "" if is_as_written else str(recorded)
        copies.append(ProdCopy(prod, str(entry["dev"]), files))
    return copies


def _hash_as_promoted(path: Path, connected_as: Path | None = None) -> str:
    """The hash promote would record for a prod copy's file as it is now, "" for none. It wrote
    a notebook from its cells' text alone, so one only run and saved since has the same; and,
    given its dev table's notebook, `connected_as`, so has one whose setup cell differs from
    that one's only in how it connects."""
    if not path.is_file():
        return ""
    cells = notebooks.read_cells_if_readable(path) if path.suffix == ".ipynb" else None
    if cells is None:
        return content_hash(path.read_bytes())
    in_dev = []
    if connected_as is not None and connected_as.is_file():
        in_dev = notebooks.read_cells_if_readable(connected_as) or []
    place, dev_place = _first_code_cell(cells), _first_code_cell(in_dev)
    if place is not None and dev_place is not None and (
            _lines_but_connecting(cells[place][1]) == _lines_but_connecting(
                in_dev[dev_place][1])):
        cells[place] = in_dev[dev_place]
    return content_hash(notebooks.notebook_bytes(cells))


def _first_code_cell(cells: list[tuple[str, str]]) -> int | None:
    for place, (kind, _) in enumerate(cells):
        if kind == "code":
            return place
    return None


# A line of a setup cell that connects, or that only serves one that does: connect(...), an
# import, a folder put on Python's path, a comment and a blank line.
_CONNECTING = re.compile(r"\s*(?:#|connect\(|import\b|from\b|sys\.path\b|$)")


def _lines_but_connecting(text: str) -> list[str]:
    return [line for line in text.splitlines() if not _CONNECTING.match(line)]


def _hashes_of(entry: dict[str, object], key: str) -> dict[str, object]:
    """The files an entry of promoted.json lists under `key`, each with its hash."""
    found = entry.get(key)
    return found if isinstance(found, dict) else {}


# What a line of the log says of each prod copy the Upgrade carried.
CARRIED = "project.upgrade() carried "


def log_prod_copies(root: Path, copies: list[ProdCopy]) -> None:
    """Log each prod copy's files as promote() does, so project.check() still names one edited
    by hand, before the Upgrade or after. For one edited before, the hash is the one 8.x
    recorded, which its file no longer gives."""
    for copy in copies:
        files = []
        for relative, recorded in copy.files.items():
            path = root / relative
            if path.is_file():
                digest = recorded or git_hash(path.read_bytes())
                files.append(f"{relative} (git hash {digest[:12]})")
        if files:
            project.log_action(root, "promote", copy.table, f"{CARRIED}{in_words(files)}, "
                               f"which 8.x's promote made from {copy.dev}")


def box_of_another_name(copy: ProdCopy) -> str | None:
    """What the checklist says of a prod copy promoted under another name than its dev table's;
    None for one with the same."""
    database, table = split_table_name(copy.table)
    dev_database, dev_table = split_table_name(copy.dev)
    if table == dev_table:
        return None
    return (f"{copy.table} is the prod copy of {copy.dev}, which 8.x's promote made under "
            f"another name. 9's promote() keeps the dev table's name, so {dev_table}.promote() "
            f"would make a second table, {database}.{dev_table}, and leave this one with the "
            "logic it has. Before you promote it again, name the dev table "
            f"{dev_database}.{table}: rename its file, and the name in it and in each import "
            "of it, and create and write it in dev.")


# --- The two logs of 8.x, and 9's -------------------------------------------------------------


class _LogRead(NamedTuple):
    """The rows a log holds, and each part of it that couldn't be read, as it is written."""

    rows: list[list[str]]
    unread: list[str]


def _csv_rows(lines: list[str]) -> Iterator[tuple[str, list[str] | None]]:
    """Each row of a CSV file's lines, after its first line; None for a line where the reader
    stopped, as at a quote with no end. It goes on at the next line."""
    start = 0
    while start < len(lines):
        reader = csv.reader(lines[start:], strict=True)
        first = start
        try:
            for row in reader:
                yield lines[first].strip(), row
                first = start + reader.line_num
            return
        except csv.Error:
            yield lines[first].strip(), None
            start = first + 1


def _read_csv_log(path: Path, columns: list[str]) -> _LogRead:
    """Each whole row of a log. A line Git or Excel changed, or a file that is no log, leaves
    parts that are none: `unread` holds them."""
    if not path.is_file():
        return _LogRead([], [])
    with project_files.open_csv_log(path, errors="replace") as log:
        found = list(_csv_rows(list(log)))
    rows = []
    unread = [] if any(row == columns for _, row in found) else ["its heading"]
    for line, row in found:
        if row == columns or row is not None and not any(row):
            continue
        if row is None or len(row) != len(columns) or not (
                row[1] and row[3] and _is_a_time(row[0])):
            unread.append(f"`{shortened(line, 80)}`")
        else:
            rows.append(row)
    return _LogRead(rows, unread)


def _action_row(lines: list[str]) -> list[str] | None:
    """One Admin log entry, its heading, details and Hive together in the what column; None for
    one 8.x didn't write, such as a note of yours."""
    when, _, kind = lines[0][3:].partition(", ")
    if not _is_a_time(when) or not kind:
        return None
    if len(lines) < 3 or not lines[2].startswith("- Call: "):
        return None
    tables = ""
    if len(lines) > 3 and lines[3].startswith("- Tables named: "):
        tables = lines[3].removeprefix("- Tables named: ").replace(", ", ";")
    scripts = [number for number, line in enumerate(lines) if line.startswith("- Script: ")]
    if not scripts or not "\n".join(lines[scripts[0] + 1:]).startswith("- Result: "):
        return None
    return [when, project.ACTION, tables, "\n".join(lines).rstrip("\n")]


def _admin_entries(lines: list[str]) -> tuple[list[list[str]], list[str]]:
    """The entries, their headings read only outside Hive, and the heading of each whose Hive
    has no end. A fence is longer than any backticks in the Hive; one with no end is no
    fence."""
    entries: list[list[str]] = []
    endless = []
    end_of_hive = 0
    for number, line in enumerate(lines):
        if number >= end_of_hive:
            if line.startswith("## "):
                entries.append([])
            if re.fullmatch(r"`{3,}sql", line):
                try:
                    end_of_hive = lines.index(line.removesuffix("sql"), number + 1) + 1
                except ValueError:
                    endless += [entry[0] for entry in entries[-1:]]
        if entries:
            entries[-1].append(line)
    return entries, endless


def _read_admin_log(path: Path) -> _LogRead:
    if not path.is_file():
        return _LogRead([], [])
    lines = path.read_text(encoding="utf-8-sig", errors="replace").split("\n")
    rows, unread = [], [] if lines[0] == "# Admin log" else ["its heading"]
    entries, endless = _admin_entries(lines)
    for entry in entries:
        row = _action_row(entry)
        if row is None:
            unread.append(f"`{shortened(entry[0], 80)}`")
        else:
            rows.append(row)
    unread += [f"the end of the Hive in `{shortened(heading, 80)}`" for heading in endless]
    return _LogRead(rows, unread)


def _rows_of_8(root: Path) -> list[list[str]]:
    """The entries of admin_log.md and sent.csv, as rows of admin/log.csv."""
    return _read_admin_log(project_log(root)).rows + _sent_rows(_read_sent(root))


def _read_sent(root: Path) -> _LogRead:
    return _read_csv_log(root / unchecked.SENT, SENT_HEADER.strip().split(","))


def _sent_rows(sent: _LogRead) -> list[list[str]]:
    return [[when, project.SENT, tables, f"{kind}: {script}"]
            for when, kind, tables, script in sent.rows]


def _rows_as_written(log: bytes) -> list[list[str]]:
    """Each whole row of an admin/log.csv, passing over one a kill cut short."""
    text = log.decode("utf-8-sig", errors="replace")
    rows = []
    try:
        for row in csv.reader(io.StringIO(text, newline="")):
            if len(row) == len(project.LOG_COLUMNS) and row[1] and row[3]:
                rows.append(row)
    except csv.Error:
        pass  # what was read before the damage still counts
    return [row for row in rows if _is_a_time(row[0])]


def _is_a_time(when: str) -> bool:
    """Whether a log's time is a local day and time, like 2026-09-25 08:00:00."""
    if when[10:11] not in (" ", "T"):
        return False
    try:
        return datetime.datetime.fromisoformat(when).tzinfo is None
    except ValueError:
        return False


def log_with_sends_since(root: Path, before: bytes | None, now: bytes) -> bytes | None:
    """admin/log.csv as it was `before` an Upgrade that was killed, None for no log, with each
    row added since that isn't the Upgrade's own: a Scheduled run may have sent Statements
    after the kill. The 8.x logs in the Project tell which rows the Upgrade copied in."""
    known: dict[tuple[str, ...], list[str]] = {}
    for *entry, what in _rows_of_8(root) + _rows_as_written(before or b""):
        known.setdefault(tuple(entry), []).append(what)
    since = []
    for when, kind, table, what in _rows_as_written(now):
        copied = any(each.startswith(what) for each in known.get((when, kind, table), []))
        upgraded = kind == project.ACTION and what.startswith(
            ("upgrade: ", f"promote: {CARRIED}"))
        if not copied and not upgraded:
            since.append([when, kind, table, what])
    if not since:
        return before
    added = io.StringIO(newline="")
    if before is None:
        csv.writer(added).writerow(project.LOG_COLUMNS)
    csv.writer(added).writerows(since)
    return (before or b"") + added.getvalue().encode("utf-8")


class MergedLog(NamedTuple):
    """Every entry of the logs, oldest first, or none where 9's own log stays as it is; and
    what the checklist says of each log that couldn't be read whole, by its path."""

    rows: list[list[str]]
    box_texts: dict[str, str]


def merged_log(root: Path) -> MergedLog:
    """Every entry, oldest first. A stable sort keeps repeated calls in the same second."""
    actions, sent = _read_admin_log(project_log(root)), _read_sent(root)
    current = _read_csv_log(root / project.LOG, project.LOG_COLUMNS)
    box_texts = {}
    for path, read in ((project_log(Path()), actions), (unchecked.SENT, sent),
                       (project.LOG, current)):
        if read.unread:
            box_texts[path.as_posix()] = _box_of_unread_parts(read.unread)
    rows = actions.rows + _sent_rows(sent)
    if not rows and not current.unread:
        return MergedLog([], box_texts)  # Leave an existing log.csv exactly as it is.
    rows += current.rows
    rows.sort(key=lambda row: datetime.datetime.fromisoformat(row[0]))
    return MergedLog(rows, box_texts)


def _box_of_unread_parts(unread: list[str]) -> str:
    """What the checklist says of a log with parts that can't be read, as they are written."""
    such_as = "such as " if len(unread) > 1 else ""
    return (f"The Upgrade couldn't read {counted(len(unread), 'part')} of it, {such_as}"
            f"{unread[0]}. Everything else is in admin/log.csv. The file is whole in "
            "admin/removed/, and no table needs it, so there is nothing to mend.")
