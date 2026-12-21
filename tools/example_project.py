"""Write an Example project: a Project made for the Example database, as a user makes one.

An Example project, such as `example_projects/starter/` or `example_projects/intermediate/`, is
a Project: admin/, references/, building_blocks/, a Table folder per Saved table it builds, and
warehouse.py. Every file of it is written by this tool, the way a user makes their own:

    python tools/example_project.py --project intermediate
    python tools/example_project.py --project starter --into <folder>

The first writes `example_projects/intermediate/` again, whole (the starter project when
--project is left out). The second writes the project into a folder that is new or empty, and
refuses one that holds anything. A test fails while a committed file differs from what this
writes.

For each project, in a Python of its own, started in an empty folder, it:

- runs project.start(), and project.add_references(...) on the Example database, then fills in
  each Table reference's TODO lines, and any Aliases, from FILLED_IN, as a user fills them in;
- runs project.new_block(...) for each Building block the project shares, then fills it in
  from the hand-written sources in `tools/example_project_sources/<project>/building_blocks/`;
- runs project.new_table(...) for each Saved table the project builds, then fills in its Table
  reference and its notebook from the same sources: `references/`, and
  `tables/<db>__<table>.py`, a notebook as its Template is written, in `# %%` cells;
- fills in DEV, its Dev Database, in admin/databases.py, then runs project.convert(...) on
  each Conversion's Hive, in `conversions/`, renaming the table it writes to the Saved table's
  name, deletes its `# CONVERSION:` marks, keeping the opt-outs, as a user who decided
  them, makes its Decisions by filling in its Table reference from `references/`, writes its
  checklist again with project.write_decisions, and compares it with its original, which
  finishes the batch, its folder moved to `admin/workflows/convert/finished/`;
- saves each Conversion of an Excel workbook beside the convert notebook, the workbook built
  by dev's Formula workbook tool (`job_hours_workbook`), runs project.convert(...) on it,
  answers its Decisions with project.write_decisions(...), as the convert notebook's
  decisions cell gives them, deletes its `# CONVERSION:` marks, fills in its Table
  reference's TODO lines and compares it with its query, which finishes the batch;
- names each Scheduled run in the schedule Workflow's names cell, `NAME`, and runs it with
  project.run_workflow("schedule"), which calls project.new_scheduled_run(...), then fills in
  the cells its Template left from `scheduled_runs/<name>.py`, each code cell written over the
  notebook's with the same first line, such as # parameters;
- copies the source's README.md, refreshes the Reference sheet, and exports each table's
  lineage from its Table folder, as the notebook's lineage cell does, from each notebook's
  write(), then its Hive, beside its notebook, as the notebook's Hive cell does;
- exports each Scheduled run's Hive and lineage into its folder, as the cells of
  admin/scheduled_runs.ipynb do, connected to the Example database;
- for a project LATER_CHANGES names, an hour later, changes one Building block to its source in
  `changed/building_blocks/`, runs the Table notebook's cell 5 that records the change, writes
  that table once, and runs admin/lineage.ipynb's cells, which write the Lineage difference.

The time, the commit and the calling script are pinned, as if a notebook ran everything on
PINNED_TIME, and the later change at CHANGED_TIME, in a folder that isn't in git, so the files
are the same on every computer. The version is the Toolbox's own, so raising TOOLBOX_VERSION
makes the committed lineage stale until this is run again. It reads only what add_references
sends through the Example database's query: DESCRIBE, SHOW PARTITIONS, and the count and
check_key that propose each Key; the SHOW PARTITIONS a Scheduled run's Run value sends as it
is built; and the later change's one write.
"""

from __future__ import annotations

import argparse
import datetime
import io
import os
import re
import shutil
import subprocess
import sys
import textwrap
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from unittest import mock
from types import FrameType, ModuleType

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_PROJECTS = ROOT / "example_projects"
SOURCES = ROOT / "tools" / "example_project_sources"
# The time every Project action and lineage is made at, and the commit it names.
PINNED_TIME = datetime.datetime(2026, 9, 25, 6, 0)
PINNED_COMMIT = "nogit"  # what scripts_commit gives for a folder that isn't in git
# When the later change is made, an hour after, and when the table it changes is next written:
# both before 09:00, the time the how-tos are pinned to, which copy this project as it ends.
CHANGED_TIME = PINNED_TIME + datetime.timedelta(hours=1)
WRITTEN_TIME = CHANGED_TIME + datetime.timedelta(hours=1)
# For each Example project made with one, the Building block changed an hour later, from
# `changed/building_blocks/` in its sources, and the Saved table whose notebook's cell 5
# records it and which is written once after (Toolbox 8.8, ticket 08).
LATER_CHANGES = {"intermediate": ("events_per_job", "mart.job_day_facts")}

# What a user fills in by hand after add_references: each table's one-line description, its
# key, or None for a table with none, the columns that don't add up, with what each is, and
# the Aliases written below it, with what they call, for each Example project.
FILLED_IN = {
    "starter": {
        "ops.jobs": {
            "one_row": "one row per job: its name, the team that owns it and its region.",
            "key": ["job_id"],
            "does_not_add_up": {},
        },
        "ops.job_runs": {
            "one_row": "one row per run of a job, on the day it ran.",
            "key": ["run_id"],
            "does_not_add_up": {"avg_retry_secs": "an average"},
            "aliases": ["minutes = job_runs.duration_mins",
                        'failed = equals(job_runs.status, "FAILED")'],
            "calls": ["equals"],
        },
        "ops.run_alerts": {
            "one_row": "one row per alert a run raised.",
            "key": ["alert_id"],
            "does_not_add_up": {},
            "aliases": ['high = equals(run_alerts.severity, "high")'],
            "calls": ["equals"],
        },
    },
    "intermediate": {
        "ops.job_events": {
            "one_row": "one row per event of a run: start, retry, finish or fail.",
            "key": ["event_id"],
            "does_not_add_up": {},
            "aliases": ['ends_a_run = is_in(job_events.event_type, ["finish", "fail"])'],
            "calls": ["is_in"],
        },
        "ops.job_owners": {
            "one_row": "one row per job per day: the team and owner it had that day.",
            "key": ["job_id", "dt"],
            "does_not_add_up": {},
        },
        "ops.region_costs": {
            "one_row": "one row per job, region and day: its cost there, in cents.",
            "key": ["job_id", "region", "dt"],
            "does_not_add_up": {},
        },
        "ops.region_budgets": {
            "one_row": "one row per job and region: its budget for a day's cost.",
            "key": ["job_id", "region"],
            "does_not_add_up": {},
        },
        "ops.team_notes": {
            "one_row": "one row per note a team wrote about its jobs.",
            "key": None,
            "does_not_add_up": {},
        },
    },
}
# The Example projects, by the name of their folder in example_projects/.
PROJECTS = tuple(FILLED_IN)
# Each project's Saved tables, in the order a user makes them, each with its Template.
SAVED_TABLES = {
    "starter": [("mart.alerts_per_severity", "saved_table"),
                ("mart.daily_job_runs", "saved_table"), ("mart.alerts_per_job", "saved_table"),
                ("mart.team_day", "saved_table")],
    "intermediate": [("mart.job_day_costs", "saved_table"),
                     ("mart.job_day_facts", "saved_table"),
                     ("mart.team_days", "saved_table"),
                     ("mart.job_events_checks", "quality_checks"),
                     ("mart.budget_overruns", "saved_table"),
                     ("mart.job_notes", "saved_table")],
}
# Each project's Dev Database, which its admin/databases.py names: mart, where its tables are.
DEV_DATABASE = "mart"
# Each project's finished Conversions: the batch's name, the table its Hive writes, and the
# Saved table it became in DEV_DATABASE, made from the Hive in `conversions/<name>.hql` of its
# sources, as a user makes one from Hive someone else wrote, its Decisions made in its Table
# reference, filled in from `references/`.
CONVERSIONS = {
    "starter": [],
    "intermediate": [("team_failures", "ops_reports.team_failures", "mart.team_failures")],
}
# Each project's finished Conversions of an Excel workbook (Toolbox 8.9), as how-to "Convert an
# Excel workbook" makes one: the batch's name, the workbook, which `job_hours_workbook` builds
# and which is saved beside the convert notebook as a user saves one, the Saved table it
# became, and the answers a user gives in the convert notebook's decisions cell, by the name
# convert proposed for the table; then the table's one-line description, filled in by hand.
WORKBOOK_CONVERSIONS = {
    "starter": [],
    "intermediate": [("job_hours", "job_hours.xlsx", "mart.job_hours", {
        "mart.teams_pivot": {"name": "job_hours", "location": "/data/mart.db/job_hours",
                             "sources": {"ops.job_events": "proposed",
                                         "ops.job_owners": "proposed"},
                             "pivot_filters": {"team": "fold"}, "kind": "proposed"}},
        "one row per job and team: the hours its runs took.")],
}
# Each project's Scheduled runs (Toolbox 8.6), each made with the schedule Workflow (8.7), then
# its cells filled in from `scheduled_runs/<name>.py` of its sources: each of its code cells
# written over the notebook's cell with the same first line, such as # parameters, as a user
# fills in the cells the Template left for them.
SCHEDULED_RUNS = {
    "starter": [],
    "intermediate": ["weekly_team", "daily_team"],
}
# The tables whose lineage cell draws other tables too, through their notebooks' logic: each
# table's lineage reads these tables' writes, then its own.
LINEAGE_ACROSS = {
    "mart.team_day": ["mart.daily_job_runs"],
    "mart.team_days": ["mart.job_day_costs", "mart.job_day_facts"],
}

# The docstring every generated Table reference is given, after its first line.
WHY = (
    "Why: the project's notebooks read the table through this file, so each column they name, "
    "and the key each join and count relies on, where it has one, is checked as the Statement "
    "is built."
)
HOW = (
    "project.add_references wrote this file from the table's DESCRIBE, its partition columns, "
    "if any, among it. Its three TODO lines were then filled in by hand: this docstring's "
    "first line, the key, and does_not_add_up."
)
# How a workbook's converted table's Table reference was written, as its docstring says.
CONVERTED_HOW = (
    "project.convert wrote this file from the workbook's PivotTable, its columns from the "
    "Hive the workbook gave; the convert Workflow's decisions cell then answered its name, its "
    "location and its Pivot filter, and accepted its proposed kind and Key. Its two TODO lines "
    "were then filled in by hand: this docstring's first line and does_not_add_up."
)
# The comment on each line filled in where write_table_reference left a TODO.
BY_HAND = "# filled in by hand"
# Each notebook's line connect(...), as the Example projects fill it in: the Example database
# is their connection (Toolbox 8.6), imported from beside the Toolbox, dev's alone (8.7).
EXAMPLE_CONNECTION = "import example_database\nconnect(example_database)"


def saved_and_converted_tables(name: str) -> list[str]:
    """Each Saved table of the project `name` that has a Table folder: its SAVED_TABLES, in
    the order a user makes them, then the tables its CONVERSIONS and WORKBOOK_CONVERSIONS
    became."""
    tables = [table for table, _ in SAVED_TABLES[name]]
    return (tables + [table for _, _, table in CONVERSIONS[name]]
            + [table for _, _, table, _, _ in WORKBOOK_CONVERSIONS[name]])


class TodoMissing(RuntimeError):
    """A TODO line FILLED_IN fills in isn't in the file add_references wrote, or a cell a
    Scheduled run's source fills in isn't in the notebook new_scheduled_run wrote."""


def project_files(folder: Path) -> list[str]:
    """Every file of a project, as paths inside its folder, leaving out Python's caches."""
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


def filled_in(text: str, table: str,
              filling: dict[str, str | list[str] | dict[str, str] | None]) -> str:
    """A Table reference with its TODO lines replaced by what a user writes there, and the
    Aliases a user adds below it."""
    # Each line add_references left a TODO, or proposed (Toolbox 8.5), by how it starts.
    replacements = [
        (f'"""{table} - ',
         f'"""{table} - {filling["one_row"]}\n\n{_wrapped(WHY)}\n\n{_wrapped(HOW)}\n"""'),
        ("    key=None,  # TODO: ", _key_line(filling["key"])),
        ("    does_not_add_up=", _does_not_add_up_line(filling["does_not_add_up"])),
    ]
    if filling.get("calls"):
        calls = ", ".join(filling["calls"])
        replacements.append(("from sqlglot_composer import Table",
                             f"from sqlglot_composer import Table, {calls}"))
    lines = text.split("\n")
    for todo, written in replacements:
        found = [index for index, line in enumerate(lines) if line.startswith(todo)]
        if len(found) != 1:
            raise TodoMissing(
                f"The Table reference of {table} has {len(found)} lines starting {todo!r}, "
                "where FILLED_IN fills in one. write_table_reference must have changed what it "
                "writes: change FILLED_IN's replacements in tools/example_project.py to match."
            )
        lines[found[0]] = written
    text = "\n".join(lines)
    if filling.get("aliases"):
        text += "\n" + "\n".join(filling["aliases"]) + "\n"
    return text


def _key_line(key: list[str] | None) -> str:
    """The key line: the Key's columns, or None for a table with no Key."""
    if key is None:
        return f"    key=None,  {BY_HAND}: nothing names one row"
    return f"    key={_python_list(key)},  {BY_HAND}"


def _wrapped(text: str) -> str:
    return textwrap.fill(text, width=96)


def _python_list(names: Iterable[str]) -> str:
    return "[" + ", ".join(f'"{name}"' for name in names) + "]"


def _does_not_add_up_line(columns: dict[str, str]) -> str:
    """The does_not_add_up line, under a comment saying why it holds what it holds."""
    if not columns:
        why = "none of the columns is an average, a ratio or a distinct count"
    else:
        what = " and ".join(f"{column} is {kind}" for column, kind in columns.items())
        why = f"summing these gives a wrong total, since {what}"
    return f"    {BY_HAND}: {why}\n    does_not_add_up={_python_list(columns)},"


# The files of a project that aren't text: a workbook, which a test compares byte by byte.
BINARY_SUFFIXES = (".xlsx",)


# --- In the second Python, whose folder is the new project's ----------------------------------


def pin(sqlglot_composer: ModuleType) -> None:
    """Pin what would differ between computers: the time, today, the commit, the calling
    script (a notebook, as a user runs it) and the version the lineage names."""
    from sqlglot_composer import unchecked
    from sqlglot_composer.lineage import graph as lineage
    from sqlglot_composer.core import conditions

    def pinned_now() -> datetime.datetime:
        return PINNED_TIME

    def pinned_utc_now() -> datetime.datetime:
        # today() and today_in() read it, as a Scheduled run's Days cell and Run values do.
        return PINNED_TIME.replace(tzinfo=datetime.timezone.utc)

    def pinned_commit(_folder: Path) -> str:
        return PINNED_COMMIT

    def no_calling_file(_frame: FrameType) -> None:
        return None

    def pinned_version() -> str:
        return f"sqlglot Composer {sqlglot_composer.TOOLBOX_VERSION}"

    unchecked.now = pinned_now
    conditions.utc_now = pinned_utc_now
    lineage.scripts_commit = pinned_commit
    lineage.calling_file = no_calling_file
    lineage._version = pinned_version


def write_here(name: str) -> None:
    """Make the project in the empty folder this Python runs in, as a user makes it."""
    folder = Path.cwd()
    sys.path[:0] = [str(folder), str(ROOT)]
    import sqlglot_composer
    from sqlglot_composer import project

    pin(sqlglot_composer)
    project.start()
    _add_references(name, folder)
    _add_building_blocks(name, folder)
    _add_saved_tables(name, folder)
    _add_conversions(name, folder)
    _add_workbook_conversions(name, folder)
    _add_scheduled_runs(name, folder)
    _connect_each_notebook(folder)
    project.refresh_reference_sheet()
    _export_lineage(name, folder)
    _export_hive(name, folder)
    _export_scheduled_runs(name)
    _change_later(name, folder)
    _tidy(folder)


def _add_references(name: str, folder: Path) -> None:
    """Write the Example database's Table references, then fill in their TODO lines."""
    import example_database
    from sqlglot_composer import project

    project.add_references(list(FILLED_IN[name]), query=example_database.query)
    for table, filling in FILLED_IN[name].items():
        path = folder / "references" / f"{project.table_stem(table)}.py"
        path.write_text(filled_in(path.read_text(encoding="utf-8"), table, filling),
                        encoding="utf-8")


def _add_building_blocks(name: str, folder: Path) -> None:
    """Make each Building block with new_block, then fill it in from the project's hand-written
    source, as a user fills in the file new_block wrote."""
    from sqlglot_composer import project

    for block in sorted((SOURCES / name / "building_blocks").glob("*.py")):
        project.new_block(block.stem)
        shutil.copyfile(block, folder / "building_blocks" / block.name)


def _add_saved_tables(name: str, folder: Path) -> None:
    """Make each Saved table's Table folder, then fill in its Table reference and its notebook
    from the project's hand-written sources."""
    # The notebook reader and writer, which isn't for a user, since a user fills a notebook in
    # by hand in Jupyter, where this tool writes the source's cells over the Template's in one
    # go.
    from sqlglot_composer import notebooks, project

    source = SOURCES / name
    for table, template in SAVED_TABLES[name]:
        project.new_table(table, template=template)
        stem = project.table_stem(table)
        shutil.copyfile(source / "references" / f"{stem}.py",
                        folder / "references" / f"{stem}.py")
        notebook = (source / "tables" / f"{stem}.py").read_text(encoding="utf-8")
        notebooks.write_notebook(folder / "tables" / stem / f"{stem}.ipynb",
                                 notebooks.template_cells(notebook))
    shutil.copyfile(source / "README.md", folder / "README.md")


def _add_conversions(name: str, folder: Path) -> None:
    """Convert each Conversion's Hive and finish it: its marks decided by keeping each
    opt-out, its Table reference filled in from the project's hand-written source, which makes
    each Decision."""
    import example_database
    from sqlglot_composer import project

    source = SOURCES / name
    databases = folder / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8").replace(
        '"<DEV_DATABASE>"', f'"{DEV_DATABASE}"'), encoding="utf-8")
    for conversion, original, table in CONVERSIONS[name]:
        # Saved beside the convert notebook, as a user saves a script, so batch.md names it
        # by its place in the Project, which reads it where it is (Toolbox 8.5).
        script = folder / "admin" / "workflows" / "convert" / f"{conversion}.hql"
        shutil.copyfile(source / "conversions" / f"{conversion}.hql", script)
        project.convert(conversion, file=str(script), query=example_database.query,
                        database="ops", rename={original: table.split(".")[1]})
        stem = project.table_stem(table)
        _delete_conversion_marks(folder / "tables" / stem / f"{stem}.ipynb")
        shutil.copyfile(source / "references" / f"{stem}.py",
                        folder / "references" / f"{stem}.py")
        # Its Decisions are made in the file now, its proposed Key accepted as a user accepts
        # it: its checklist, a view of them, says so.
        project.write_decisions({table: {"key": "proposed"}})
        # Compared with its original, which at work is the table it copies, the batch is
        # finished, so the Project's check names no step of it. The Example database holds no
        # Dev Database: both are read as the rows the converted query gives.
        report = project.compare_batch(conversion, query=_same_rows(table, original))
        if "finished" not in repr(report):
            raise SystemExit(f"{conversion} didn't pass its compare:\n{report!r}")


def _delete_conversion_marks(notebook: Path) -> None:
    """Delete each `# CONVERSION:` mark line of a converted table's notebook, keeping the
    opt-out each marks, as a user who decided each does."""
    from sqlglot_composer import converting, notebooks

    cells = []
    for kind, text in notebooks.read_cells(notebook):
        kept = [line for line in text.split("\n")
                if not converting.CONVERSION_MARK_LINE.search(line)]
        cells.append((kind, "\n".join(kept)))
    notebooks.write_notebook(notebook, cells)


def job_hours_workbook() -> bytes:
    """The workbook of the batch job_hours, as Excel saves it, built by dev's Formula workbook
    tool: a Table of ops.job_events' rows with a formula column, hours; a Table of
    ops.job_owners' rows; a Power Query, typed on its Power Query sheet, keeping each run's
    finish event and joining it to the team that owned its job that day, loaded into a Table,
    run_hours; and a PivotTable over run_hours, the hours of each job, keeping Excel's default
    name PivotTable1, with a slicer on team keeping data. Its stored values are worked out
    from the Example database's rows, and its time is pinned, so it is the same file on every
    computer."""
    # Importing formula_workbook puts the repo's own folder first on sys.path, ahead of the
    # Project's copy of the Toolbox that write_here put first: the path is put back after, so
    # the Project's code goes on importing its own copy.
    path_before = list(sys.path)
    try:
        from formula_workbook import ExcelTable, FormulaWorkbook, saved
        from pivot_tables import Pivot, Slicer, Value
    finally:
        sys.path[:] = path_before
    events = ("event_id", "job_id", "event_type", "minutes", "dt")
    owners = ("job_id", "team", "owner", "dt")
    query = """let
    Source = Excel.CurrentWorkbook(){[Name="job_events"]}[Content],
    Owners = Excel.CurrentWorkbook(){[Name="job_owners"]}[Content],
    Finished = Table.SelectRows(Source, each [event_type] = "finish"),
    Joined = Table.NestedJoin(Finished, {"job_id", "dt"}, Owners, {"job_id", "dt"}, "owner",
        JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined, "owner", {"team"}),
    Kept = Table.SelectColumns(Expanded, {"job_id", "team", "hours", "dt"})
in
    Kept"""
    described = FormulaWorkbook(
        (ExcelTable("job_events", (*events, "hours"),
                    f"SELECT {', '.join(events)} FROM ops.job_events ORDER BY event_id",
                    {"hours": "=[@minutes]/60"}),
         ExcelTable("job_owners", owners,
                    f"SELECT {', '.join(owners)} FROM ops.job_owners ORDER BY dt, job_id"),
         ExcelTable("run_hours", ("job_id", "team", "hours", "dt"),
                    "SELECT e.job_id, o.team, e.minutes / 60 AS hours, e.dt FROM "
                    "ops.job_events e LEFT JOIN ops.job_owners o ON e.job_id = o.job_id AND "
                    "e.dt = o.dt WHERE e.event_type = 'finish' ORDER BY e.event_id",
                    loaded_by="run_hours")),
        queries=(("run_hours", query),), queries_on_sheet=True,
        pivots=(Pivot("run_hours", ("job_id",), (Value("hours"),), sheet="Teams",
                      grand_total_row=False),),
        slicers=(Slicer("team", ("PivotTable1",), ("data",)),))
    return pinned_workbook(saved(described))


# The part of a workbook that holds when it was made and last saved, which pinned_workbook
# pins.
TIMES_PART = "docProps/core.xml"


def pinned_workbook(workbook: bytes) -> bytes:
    """The workbook with every time it holds pinned to PINNED_TIME, and each part stored as on
    every computer, so the same workbook gives the same bytes wherever it is built."""
    stamp = PINNED_TIME.strftime("%Y-%m-%dT%H:%M:%SZ").encode("ascii")
    held = io.BytesIO()
    with (zipfile.ZipFile(io.BytesIO(workbook)) as parts,
          zipfile.ZipFile(held, "w", zipfile.ZIP_DEFLATED) as pinned):
        for name in parts.namelist():
            data = parts.read(name)
            if name == TIMES_PART:
                data = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*",
                              rb"\g<1>" + stamp, data)
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 0
            pinned.writestr(entry, data, zipfile.ZIP_DEFLATED)
    return held.getvalue()


def _add_workbook_conversions(name: str, folder: Path) -> None:
    """Convert each Conversion of a workbook and finish it, as a user does with the convert
    Workflow: the workbook saved beside the convert notebook, converted, its Decisions answered
    in the decisions cell, its proposed Key accepted, its marks decided by keeping each
    opt-out, its Table reference's TODO lines filled in by hand, and its table compared with
    its query, which finishes the batch."""
    import example_database
    from sqlglot_composer import project

    convert = folder / "admin" / "workflows" / "convert"
    for conversion, workbook, table, answers, one_row in WORKBOOK_CONVERSIONS[name]:
        (convert / workbook).write_bytes(job_hours_workbook())
        os.chdir(convert)
        project.convert(conversion, files=[workbook], query=example_database.query,
                        database="ops")
        os.chdir(folder)
        project.write_decisions(answers, tables=project.batch_tables(conversion))
        project.write_decisions({table: {"key": "proposed"}})
        stem = project.table_stem(table)
        _delete_conversion_marks(folder / "tables" / stem / f"{stem}.ipynb")
        reference = folder / "references" / f"{stem}.py"
        text = reference.read_text(encoding="utf-8")
        text = text.replace(f'"""{table} - TODO: say in one line what one row is."""',
                            f'"""{table} - {one_row}\n\n{_wrapped(WHY)}\n\n'
                            f'{_wrapped(CONVERTED_HOW)}\n"""', 1)
        text = text.replace(
            "    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct "
            "counts", _does_not_add_up_line({}), 1)
        reference.write_text(text, encoding="utf-8")
        report = project.compare_batch(conversion, query=_same_rows(table, None))
        if "finished" not in repr(report):
            raise SystemExit(f"{conversion} didn't pass its compare:\n{report!r}")


def _add_scheduled_runs(name: str, folder: Path) -> None:
    """Make each Scheduled run with the schedule Workflow, named in its notebook's names cell
    and run as its last cell runs it, then fill in its cells from the project's hand-written
    source, as a user fills in the cells its Template left them."""
    from sqlglot_composer import notebooks, project

    runs = SCHEDULED_RUNS[name]
    if not runs:
        return
    schedule = folder / "admin" / "workflows" / "schedule" / "schedule.ipynb"
    named = runs[0] if len(runs) == 1 else runs
    notebooks.write_notebook(schedule, [
        (kind, text.replace("NAME = ''", f"NAME = {named!r}", 1))
        for kind, text in notebooks.read_cells(schedule)])
    report = repr(project.run_workflow("schedule"))
    if "every step is done" not in report:
        raise SystemExit(f"The schedule Workflow didn't make {runs}:\n{report}")
    for run in runs:
        notebook = folder / "scheduled_runs" / run / f"{run}.ipynb"
        cells = notebooks.read_cells(notebook)
        for first_line, text in scheduled_run_cells(name, run).items():
            cells[cell_starting(cells, first_line)] = ("code", text)
        notebooks.write_notebook(notebook, cells)


def scheduled_run_cells(name: str, run: str) -> dict[str, str]:
    """The cells a user fills in of the project `name`'s Scheduled run `run`, from its
    hand-written source, each code cell's text by its first line, such as # parameters."""
    from sqlglot_composer import notebooks

    source = (SOURCES / name / "scheduled_runs" / f"{run}.py").read_text(encoding="utf-8")
    return {notebooks.first_line(text): text
            for kind, text in notebooks.template_cells(source) if kind == "code"}


def cell_starting(cells: list[tuple[str, str]], first_line: str) -> int:
    """The index of the one code cell of `cells` whose first line is `first_line`."""
    from sqlglot_composer import notebooks

    found = [index for index, (kind, text) in enumerate(cells)
             if kind == "code" and notebooks.first_line(text) == first_line]
    if len(found) != 1:
        raise TodoMissing(
            f"The Scheduled run's notebook has {len(found)} code cells starting "
            f"{first_line!r}, where its source fills in one. The scheduled_run Template must "
            "have changed its cells: change the source in tools/example_project_sources/ to "
            "match.")
    return found[0]


def _connect_each_notebook(folder: Path) -> None:
    """Fill in the line connect(...) of each notebook that has one with the Example database,
    as a user fills in theirs with their connection, so each notebook of the Example project
    connects at its top. The Templates are left as start() writes them, so an Upgrade finds
    them unchanged."""
    from sqlglot_composer import notebooks
    from sqlglot_composer.project_templates import CONNECT_PLACEHOLDER

    for notebook in sorted(folder.rglob("*.ipynb")):
        cells = notebooks.read_cells(notebook)
        connected = [(kind, connected_text(text, CONNECT_PLACEHOLDER)) for kind, text in cells]
        if connected != cells:
            notebooks.write_notebook(notebook, connected)


def connected_text(text: str, placeholder: str) -> str:
    """A setup cell's text, its line `placeholder` filled in with the Example database."""
    lines = text.split("\n")
    filled = [EXAMPLE_CONNECTION if line == placeholder else line for line in lines]
    return "\n".join(filled)


def _same_rows(table: str, original: str | None) -> Callable[[str], pd.DataFrame]:
    """A query reading the Example database, a converted table and its original, if it has
    one, each read as the rows its converted query gives, and SHOW PARTITIONS answered with
    the day it writes."""
    import example_database
    from sqlglot_composer import project, to_hive

    rows = to_hive(project.load(table).preview())

    def query(hive: str) -> pd.DataFrame:
        if hive.startswith("SHOW PARTITIONS"):
            return pd.DataFrame({"partition": ["dt=2026-09-24"]})
        for name in (table, original):
            if name:
                hive = hive.replace(name, f"({rows})")
        return example_database.query(hive)
    return query


def _export_lineage(name: str, folder: Path) -> None:
    """Export each Saved table's lineage from its Table folder, as its notebook's lineage cell
    does, from each notebook's write(), drawing the tables in LINEAGE_ACROSS first.

    Each write is named as a Table notebook's cell 4 names it, in a variable of its own:
    write_ and the table's name, such as write_team_day, and a number after it for each of a
    write() that gives several, such as write_budget_overruns_1."""
    from sqlglot_composer import export_lineage, project
    from sqlglot_composer.lineage import graph as lineage

    for table in saved_and_converted_tables(name):
        os.chdir(folder / "tables" / project.table_stem(table))
        writes, names = [], []
        for drawn in [*LINEAGE_ACROSS.get(table, []), table]:
            written = project.load(drawn).write()
            several = written if isinstance(written, list) else [written]
            writes += several
            named = f"write_{drawn.split('.', 1)[1]}"
            if len(several) == 1:
                names.append(named)
            else:
                names += [f"{named}_{number}" for number in range(1, len(several) + 1)]
        # This tool holds no variable per write, so the names a notebook's would give are
        # pinned for this export, as pin() pins the time.
        with mock.patch.object(lineage, "statement_names", return_value=names):
            export_lineage(*writes)
        os.chdir(folder)


def _export_hive(name: str, folder: Path) -> None:
    """Write each Saved table's Hive beside its notebook, <db>__<table>.hql, as its notebook's
    Hive cell does, export_hive() run in its Table folder."""
    from sqlglot_composer import export_hive, project

    for table in saved_and_converted_tables(name):
        os.chdir(folder / "tables" / project.table_stem(table))
        export_hive()
        os.chdir(folder)


def _export_scheduled_runs(name: str) -> None:
    """Write each Scheduled run's built Hive, <name>.hql, and its lineage into its folder, as
    admin/scheduled_runs.ipynb's cells do, by hand: connected first, as its cell under the
    Project's path connects, since a Run value of the run reads the warehouse to build."""
    import example_database
    from sqlglot_composer import project
    from warehouse import connect

    runs = SCHEDULED_RUNS[name]
    if not runs:
        return
    connect(example_database)
    project.export_run_hive(runs)
    project.export_run_lineage(runs)


def _change_later(name: str, folder: Path) -> None:
    """An hour later, change the Building block LATER_CHANGES names to its changed source, run
    its table's cell 5, export_hive(), which records the change in the Lineage state, write
    that table once, and run admin/lineage.ipynb's cells, as a user runs them, so the Lineage
    difference shows the change, what it reached and when it was written."""
    if name not in LATER_CHANGES:
        return
    import example_database
    from sqlglot_composer import export_hive, project, run_execute, unchecked
    from warehouse import connect, execute

    def changed_now() -> datetime.datetime:
        return CHANGED_TIME

    def written_now() -> datetime.datetime:
        return WRITTEN_TIME

    block, table = LATER_CHANGES[name]
    unchecked.now = changed_now
    shutil.copyfile(SOURCES / name / "changed" / "building_blocks" / f"{block}.py",
                    folder / "building_blocks" / f"{block}.py")
    # The Building block was imported as it was: a new kernel imports it as it is now.
    for module in [module for module in sys.modules if module.startswith("building_blocks")]:
        del sys.modules[module]
    os.chdir(folder / "tables" / project.table_stem(table))
    export_hive()
    unchecked.now = written_now
    connect(example_database)
    run_execute(project.load(table).write(), execute)
    os.chdir(folder / "admin")
    project.record_lineage_state()
    project.export_lineage_difference(since=None, tables=None)
    os.chdir(folder)


def _tidy(folder: Path) -> None:
    """Give every file of text \\n line endings, and remove Python's caches."""
    for path in folder.rglob("*"):
        if (path.is_file() and "__pycache__" not in path.parts
                and path.suffix not in BINARY_SUFFIXES):
            _write_with_unix_endings(path)
    for cache in folder.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def _write_with_unix_endings(path: Path) -> None:
    """Rewrite a file with \\n line endings, the same on every computer."""
    text = path.read_text(encoding="utf-8")
    path.write_text(text, encoding="utf-8", newline="\n")


# --- In the Python you run -------------------------------------------------------------------


def make(project: str, into: Path) -> int:
    """Write the whole project into `into`, an empty folder."""
    into.mkdir(parents=True, exist_ok=True)
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--write-here", "--project", project],
        cwd=into, env=environment, check=False,
    ).returncode


def arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Write an Example project.")
    parser.add_argument("--project", choices=PROJECTS, default=PROJECTS[0])
    parser.add_argument("--into", type=Path,
                        help="a new or empty folder to write the whole project into; leave it "
                        "out to write example_projects/<project>/ again")
    parser.add_argument("--write-here", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    given = arguments(argv)
    if given.write_here:
        write_here(given.project)
        return 0
    into = given.into
    if into is None:
        into = EXAMPLE_PROJECTS / given.project
        shutil.rmtree(into, ignore_errors=True)
    elif into.exists() and (not into.is_dir() or any(into.iterdir())):
        print(f"{into} isn't an empty folder: name a new or empty one with --into, so no "
              "file of yours is written over.", file=sys.stderr)
        return 2
    if make(given.project, into) != 0:
        print(f"The {given.project} Example project wasn't all written: see the error above.",
              file=sys.stderr)
        return 1
    print(f"Wrote the {given.project} Example project in {into}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
