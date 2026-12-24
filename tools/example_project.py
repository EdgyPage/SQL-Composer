"""Write an Example project: a Project made for the Example database, as a user makes one.

An Example project, such as `example_projects/starter/` or `example_projects/intermediate/`, is
a Project on Toolbox 9's layout: admin/, a file for each table in its Database's folder,
tables/ops/, tables/mart_dev/ and tables/mart_prod/, building_blocks/, scheduled_runs/ and
warehouse.py. Every file of it is written by this tool, the way a user makes their own:

    python tools/example_project.py --project intermediate
    python tools/example_project.py --project starter --into <folder>

The first writes `example_projects/intermediate/` again, whole (the starter project when
--project is left out). The second writes the project into a folder that is new or empty, and
refuses one that holds anything. A test fails while a committed file differs from what this
writes.

For each project, in a Python of its own, started in an empty folder, it:

- runs start(), and fills in DEV and PROD, its Dev and Prod Database, in admin/databases.py;
- runs onboarding.add_table(...) on the Example database for each ops table, then fills in
  what the warehouse doesn't say, and any Aliases, from FILLED_IN, as a user does by hand;
- runs project.new_block(...) for each Building block and onboarding.add_table(...) for each
  Saved table, then fills each in from the hand-written sources in
  `tools/example_project_sources/<project>/`, its `building_blocks/` and `tables/`;
- runs onboarding.convert(...) on each Conversion's Hive, in `conversions/`, and
  onboarding.convert_workbook(...) on the Formula workbook built by dev's own tool
  (`job_hours_workbook`), saved beside the onboarding notebook; answers their Decision lines,
  deletes their `# CONVERSION:` marks, keeping the opt-outs, as a user who decided them, then
  creates each table, writes it and compares it, in a stand-in for a Dev Database, as the
  Example database keeps no write;
- promotes the tables PROMOTED names, each after the ones it reads;
- runs project.new_scheduled_run(...), then fills in the cells its Template left from
  `scheduled_runs/<name>.py`, each code cell written over the notebook's of the same heading,
  such as # parameters;
- connects each notebook to the Example database, copies the source's README.md, refreshes the
  Reference sheet, writes each Saved table's lineage and Hive beside it, as the workbench's
  cells do, and the Project's own lineage into admin/lineage/;
- for a project LATER_CHANGES names, an hour later, changes one Building block to its source in
  `changed/building_blocks/`, exports the table it changes, which records the change, writes
  that table once, and writes the Lineage difference.

The time, the commit and the calling script are pinned, as if a notebook ran everything on
PINNED_TIME, and the later change at CHANGED_TIME, in a folder that isn't in git, so the files
are the same on every computer. The version is the Toolbox's own, so raising TOOLBOX_VERSION
makes the committed lineage stale until this is run again. It reads only what add_table sends
through the Example database's query, DESCRIBE and SHOW PARTITIONS, and what a comparison
reads from the stand-in.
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
from collections.abc import Iterable
from pathlib import Path
from types import FrameType, ModuleType, SimpleNamespace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlglot_composer import Project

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
# `changed/building_blocks/` in its sources, and the Saved table whose export() records it and
# which is written once after (Toolbox 8.8, ticket 08).
LATER_CHANGES = {"intermediate": ("events_per_job", "mart_dev.job_day_facts")}

# What a user fills in by hand after add_table: each table's one-line description, its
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
# The Dev and Prod Databases every project's admin/databases.py names: each placeholder start()
# leaves there, and what fills it in.
DATABASES = {
    "<DEV_DATABASE>": "mart_dev",
    "<DEV_LOCATION_ROOT>": "/data/your_team/dev",
    "<PROD_DATABASE>": "mart_prod",
    "<PROD_LOCATION_ROOT>": "/data/your_team/prod",
}
# Each project's Saved tables a user writes, in the order they are made: each is added as
# mart_dev.<name>, then filled in from `tables/<name>.py` of its sources.
SAVED_TABLES = {
    "starter": ["alerts_per_severity", "daily_job_runs", "alerts_per_job", "team_day"],
    "intermediate": ["job_day_costs", "job_day_facts", "team_days", "job_events_checks",
                     "budget_overruns", "job_notes"],
}
# Each project's Conversions of Hive someone else wrote: the Saved table it became, the table
# its Hive writes, that Hive being `conversions/<name>.hql` of its sources, what one row is,
# and the answers to its open Decision lines.
CONVERSIONS = {
    "starter": [],
    "intermediate": [("team_failures", "ops_reports.team_failures",
                      "one row per team and day: its events and its fails.",
                      {"KIND": "history"})],
}
# Each project's Conversions of a Formula workbook, which `job_hours_workbook` builds and which
# is saved beside the onboarding notebook: the Saved table it became, the workbook, what
# convert_workbook is told of it, what one row is, and the answers to its open Decision lines.
WORKBOOK_CONVERSIONS = {
    "starter": [],
    "intermediate": [("job_hours", "job_hours.xlsx",
                      {"rename": {"PivotTable1": "job_hours"},
                       "filters": {"PivotTable1": {"team": "fold"}}},
                      "one row per job and team: the hours its runs took.",
                      {"SOURCE_1": "keep", "SOURCE_2": "keep"})],
}
# The tables of each project copied to the Prod Database, each after the ones it reads.
PROMOTED = {
    "starter": ["daily_job_runs", "team_day"],
    "intermediate": ["job_day_costs", "job_day_facts", "team_days"],
}
# Each project's Scheduled runs, and the name its one SELECT's rows come back under. Its cells
# are filled in from `scheduled_runs/<name>.py` of its sources.
SCHEDULED_RUNS = {
    "starter": {},
    "intermediate": {"weekly_team": "week_totals", "daily_team": "team_day"},
}
# The Scheduled runs whose last Run day gives the whole answer, not each day its own.
LAST_DAY_IS_THE_TOTAL = ("weekly_team",)
# The table each project's workbench names: one whose preview() reads only ops tables, all the
# Example database holds.
WORKBENCH_TABLE = {"starter": "mart_dev.daily_job_runs",
                   "intermediate": "mart_dev.job_day_facts"}

# The docstring of every ops table's file, after its first line.
WHY = (
    "Why: every other file reads the table through this one, so each column they name, and the "
    "key each join and count relies on, where it has one, is checked as the Statement is built."
)
HOW = (
    "onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse "
    "doesn't say was then filled in by hand: this docstring, the key and does_not_add_up."
)
# The comment on each line a user fills in that add_table leaves out.
BY_HAND = "# filled in by hand"
# Each notebook's line connect(...), as the Example projects fill it in: the Example database
# is their connection (Toolbox 8.6), imported from beside the Toolbox, dev's alone (8.7).
EXAMPLE_CONNECTION = "import example_database\nconnect(example_database)"


def dev_tables(name: str) -> list[str]:
    """Each Saved table of the project `name` in the Dev Database, in the order it is made."""
    made = [*SAVED_TABLES[name], *(entry[0] for entry in CONVERSIONS[name]),
            *(entry[0] for entry in WORKBOOK_CONVERSIONS[name])]
    return [f"mart_dev.{table}" for table in made]


class TodoMissing(RuntimeError):
    """A line this tool fills in isn't in the file the Toolbox wrote, or a cell a Scheduled
    run's source fills in isn't in the notebook new_scheduled_run wrote."""


def project_files(folder: Path) -> list[str]:
    """Every file of a project, as paths inside its folder, leaving out Python's caches."""
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


def filled_in(text: str, table: str,
              filling: dict[str, str | list[str] | dict[str, str] | None]) -> str:
    """The file add_table wrote for an ops table, with what a user fills in: its docstring, its
    key, the columns that don't add up, and its Aliases below it."""
    # Each line a user writes over, by how it starts.
    replacements = [
        (f'"""{table}"""',
         f'"""{table} - {filling["one_row"]}\n\n{_wrapped(WHY)}\n\n{_wrapped(HOW)}\n"""'),
        (")", "\n".join([_key_line(filling["key"]),
                         _does_not_add_up_line(filling["does_not_add_up"]), ")"])),
    ]
    if filling.get("calls"):
        names = ", ".join(["Table", *filling["calls"]])
        replacements.append(("from sqlglot_composer import Table",
                             f"from sqlglot_composer import {names}"))
    lines = text.split("\n")
    for start, written in replacements:
        found = [index for index, line in enumerate(lines) if line.startswith(start)]
        if len(found) != 1:
            raise TodoMissing(
                f"The file of {table} has {len(found)} lines starting {start!r}, where "
                "FILLED_IN fills in one. add_table must have changed what it writes: change "
                "filled_in's replacements in tools/example_project.py to match."
            )
        lines[found[0]] = written
    text = "\n".join(lines)
    if filling.get("aliases"):
        text += "\n# Aliases: this table's own names for a column or a condition\n"
        text += "\n".join(filling["aliases"]) + "\n"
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
    from sqlglot_composer import project_log, saved_tables, unchecked
    from sqlglot_composer.lineage import graph as lineage, project_lineage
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

    def now_as_pinned() -> datetime.datetime:
        # Asked each time, as _change_later pins a later time.
        return unchecked.now()

    unchecked.now = pinned_now
    # The Admin log reads the clock through its own import of datetime.
    project_log.datetime = SimpleNamespace(datetime=SimpleNamespace(now=now_as_pinned))
    conditions.utc_now = pinned_utc_now
    # saved_tables and project_lineage hold names of their own for it.
    for module in (lineage, project_lineage, saved_tables):
        module.scripts_commit = pinned_commit
    lineage.calling_file = no_calling_file
    lineage._version = pinned_version


def write_here(name: str) -> None:
    """Make the project in the empty folder this Python runs in, as a user makes it."""
    folder = Path.cwd()
    sys.path[:0] = [str(folder), str(ROOT)]
    import sqlglot_composer

    pin(sqlglot_composer)
    sqlglot_composer.Project.start()
    _fill_in(folder / "admin" / "databases.py", DATABASES)
    _add_sources(name, folder)
    _add_building_blocks(name, folder)
    _add_saved_tables(name, folder)
    _add_conversions(name, folder)
    # promote() logs a hash of each copy, so what it copies ends its lines as committed.
    _tidy(folder)
    for table in PROMOTED[name]:
        _fresh_project(folder).table(f"mart_dev.{table}").promote()
    _add_scheduled_runs(name, folder)
    _set_up_each_notebook(name, folder)
    shutil.copyfile(SOURCES / name / "README.md", folder / "README.md")
    _export(name, folder)
    _change_later(name, folder)
    _tidy(folder)


def _fresh_project(folder: Path) -> Project:
    """The Project, its tables and Building blocks read from their files as they are now, as
    after a restart of the notebook's kernel."""
    from sqlglot_composer import Project

    for module in list(sys.modules):
        if module.split(".")[0] in ("tables", "building_blocks"):
            del sys.modules[module]
    return Project(folder)


def _fill_in(path: Path, answers: dict[str, str]) -> None:
    """Write each answer over the text it replaces, which the file holds exactly once."""
    text = path.read_text(encoding="utf-8")
    for old, new in answers.items():
        if text.count(old) != 1:
            raise TodoMissing(f"{path.name} holds {old!r} {text.count(old)} times, where this "
                              "tool fills in one. The Toolbox must have changed what it "
                              "writes: change tools/example_project.py to match.")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


def _add_sources(name: str, folder: Path) -> None:
    """Add each ops table from the Example database, then fill in what a user does by hand."""
    import example_database
    from sqlglot_composer import onboarding

    for table, filling in FILLED_IN[name].items():
        onboarding.add_table(table, example_database.query)
        path = folder / "tables" / f"{table.replace('.', '/')}.py"
        path.write_text(filled_in(path.read_text(encoding="utf-8"), table, filling),
                        encoding="utf-8")


def _add_building_blocks(name: str, folder: Path) -> None:
    """Make each Building block with new_block, then fill it in from the project's hand-written
    source, as a user fills in the file new_block wrote."""
    for block in sorted((SOURCES / name / "building_blocks").glob("*.py")):
        _fresh_project(folder).new_block(block.stem)
        shutil.copyfile(block, folder / "building_blocks" / block.name)


def _add_saved_tables(name: str, folder: Path) -> None:
    """Add each Saved table's file from the Template, then fill it in from the project's
    hand-written source."""
    from sqlglot_composer import onboarding

    for table in SAVED_TABLES[name]:
        onboarding.add_table(f"mart_dev.{table}")
        shutil.copyfile(SOURCES / name / "tables" / f"{table}.py",
                        folder / "tables" / "mart_dev" / f"{table}.py")


def _add_conversions(name: str, folder: Path) -> None:
    """Convert each Conversion's Hive and each Formula workbook, as the onboarding notebook's
    cells do, and finish each."""
    import example_database
    from sqlglot_composer import onboarding

    for table, original, one_row, answers in CONVERSIONS[name]:
        hive = (SOURCES / name / "conversions" / f"{table}.hql").read_text(encoding="utf-8")
        onboarding.convert(table, hive, query=example_database.query, database="ops",
                           rename={original: table})
        _finish_conversion(folder, table, one_row, answers, original, hive)
    for table, workbook, told, one_row, answers in WORKBOOK_CONVERSIONS[name]:
        (folder / "admin" / workbook).write_bytes(job_hours_workbook())
        os.chdir(folder / "admin")
        onboarding.convert_workbook(workbook, database="ops", **told)
        os.chdir(folder)
        _finish_conversion(folder, table, one_row, answers)


def _finish_conversion(folder: Path, table: str, one_row: str, answers: dict[str, str],
                       original: str = "", hive: str = "") -> None:
    """Finish a converted table as a user does: say what one row is, delete each `# CONVERSION:`
    mark, keeping the opt-out it marks, answer its open Decision lines, then create it, write
    it and compare it with its original: the table `original`, which its own Hive, `hive`,
    wrote at work, or with none, as for a workbook, the workbook's query. The warehouse is the
    stand-in, which keeps what is written."""
    from sqlglot_composer import hive_settings, onboarding, run_execute, to_hive
    from sqlglot_composer.sql_builder.core.shared import split_table_name
    from sqlglot_composer.onboarding import converting
    from workflow_warehouse import Warehouse

    dev_name = f"mart_dev.{table}"
    path = folder / "tables" / "mart_dev" / f"{table}.py"
    lines = path.read_text(encoding="utf-8").split("\n")
    if not lines[0].startswith(f'"{dev_name}, converted from '):
        raise TodoMissing(f"{path.name} starts {lines[0]!r}, not with the line convert writes: "
                          "change _finish_conversion in tools/example_project.py to match.")
    converted_from = lines[0].strip('"').removeprefix(f"{dev_name}, ")
    sentence = converted_from.replace("converted", "Converted", 1)
    lines[0] = f'"""{dev_name} - {one_row}\n\n{sentence}\n"""'
    mark = converting.CONVERSION_MARK.partition("{")[0]  # what each such line starts with
    kept = [line for line in lines if mark not in line]
    path.write_text("\n".join(kept), encoding="utf-8")
    for decision, answer in answers.items():
        _fresh_project(folder).write_decision(dev_name, decision, answer)

    converted = _fresh_project(folder).table(dev_name)
    warehouse = Warehouse(database="ops")
    if original:
        # The original has the same columns, in its own Database and folder.
        create = to_hive(converted.logic.create())
        original_database, _ = split_table_name(original)
        warehouse.execute(create.replace("mart_dev", original_database))
        run_execute(hive_settings("dynamic_partitions"), warehouse.execute)
        warehouse.execute(hive)
    converted.create(warehouse.execute)
    converted.write(warehouse.execute)
    onboarding.compare(converted, query=warehouse.query)


def _export(name: str, folder: Path) -> None:
    """Refresh the Reference sheet, write each Saved table's lineage and Hive beside it, as the
    workbench's cells do, and the Project's lineage into admin/lineage/."""
    from sqlglot_composer import lineage

    project = _fresh_project(folder)
    project.refresh_reference_sheet()
    for table in dev_tables(name):
        project.table(table).lineage()
        project.table(table).export()
    lineage.export_project_lineage(folder)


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


def _add_scheduled_runs(name: str, folder: Path) -> None:
    """Make each Scheduled run with new_scheduled_run, then fill in its cells from the
    project's hand-written source, as a user fills in the cells its Template left them, and
    name its SELECT in the Loop cell's comments."""
    from sqlglot_composer import notebooks

    for run, result in SCHEDULED_RUNS[name].items():
        _fresh_project(folder).new_scheduled_run(run)
        notebook = folder / "scheduled_runs" / run / f"{run}.ipynb"
        cells = notebooks.read_cells(notebook)
        source = (SOURCES / name / "scheduled_runs" / f"{run}.py").read_text(encoding="utf-8")
        cells[0] = notebooks.template_cells(source)[0]  # what the run is for
        for first_line, text in scheduled_run_cells(name, run).items():
            cells[cell_starting(cells, first_line)] = ("code", text)
        loop = cell_starting(cells, "# Loop")
        text = cells[loop][1].replace('["runs"]', f'["{result}"]')
        if run in LAST_DAY_IS_THE_TOTAL:
            text = text.replace("If the first day", "If the last day").replace(
                "results[days[0]]", "results[days[-1]]")
        cells[loop] = ("code", text)
        notebooks.write_notebook(notebook, cells)


def scheduled_run_cells(name: str, run: str) -> dict[str, str]:
    """The cells a user fills in of the project `name`'s Scheduled run `run`, from its
    hand-written source, each code cell's text by its first line, such as # parameters."""
    from sqlglot_composer import notebooks

    source = (SOURCES / name / "scheduled_runs" / f"{run}.py").read_text(encoding="utf-8")
    return {notebooks.first_line(text): text
            for kind, text in notebooks.template_cells(source) if kind == "code"}


def cell_starting(cells: list[tuple[str, str]], first_line: str) -> int:
    """The index of the one code cell of `cells` with the heading of `first_line`, what comes
    before any colon: "# Days: today alone" finds the cell "# Days: include both dates"."""
    from sqlglot_composer import notebooks

    def heading(line: str) -> str:
        return line.split(":")[0]

    found = [index for index, (kind, text) in enumerate(cells)
             if kind == "code" and heading(notebooks.first_line(text)) == heading(first_line)]
    if len(found) != 1:
        raise TodoMissing(
            f"The Scheduled run's notebook has {len(found)} code cells headed "
            f"{heading(first_line)!r}, where its source fills in one. The scheduled_run "
            "Template must have changed its cells: change the source in "
            "tools/example_project_sources/ to match.")
    return found[0]


def _set_up_each_notebook(name: str, folder: Path) -> None:
    """Fill in the line connect(...) of each notebook that has one with the Example database,
    as a user fills in theirs with their connection, and name a table of the project in the
    workbench. The Templates are left as start() writes them."""
    from sqlglot_composer import notebooks
    from sqlglot_composer.project_templates import CONNECT_PLACEHOLDER

    for notebook in sorted(folder.rglob("*.ipynb")):
        cells = notebooks.read_cells(notebook)
        filled = [(kind, connected_text(text, CONNECT_PLACEHOLDER)) for kind, text in cells]
        if notebook.name == "workbench.ipynb":
            filled = [(kind, re.sub(r'(?m)^table = project\.table\(".*"\)$',
                                    f'table = project.table("{WORKBENCH_TABLE[name]}")', text))
                      for kind, text in filled]
        if filled != cells:
            notebooks.write_notebook(notebook, filled)


def connected_text(text: str, placeholder: str) -> str:
    """A setup cell's text, its line `placeholder` filled in with the Example database."""
    lines = text.split("\n")
    filled = [EXAMPLE_CONNECTION if line == placeholder else line for line in lines]
    return "\n".join(filled)


def _change_later(name: str, folder: Path) -> None:
    """An hour later, change the Building block LATER_CHANGES names to its changed source,
    export its table, which records the change in the Lineage state, write that table once,
    and write the Lineage difference, so it shows the change, what it reached and when it was
    written."""
    if name not in LATER_CHANGES:
        return
    import example_database
    from sqlglot_composer import lineage, unchecked

    def changed_now() -> datetime.datetime:
        return CHANGED_TIME

    def written_now() -> datetime.datetime:
        return WRITTEN_TIME

    block, table = LATER_CHANGES[name]
    unchecked.now = changed_now
    shutil.copyfile(SOURCES / name / "changed" / "building_blocks" / f"{block}.py",
                    folder / "building_blocks" / f"{block}.py")
    changed = _fresh_project(folder).table(table)
    changed.export()
    unchecked.now = written_now
    changed.write(example_database.execute)
    lineage.export_lineage_difference(folder)


def _tidy(folder: Path) -> None:
    """Give every file of text \\n line endings, and remove Python's caches. Each .hql is
    written last, as project.check() names one older than its table's file."""
    for path in sorted(folder.rglob("*"), key=lambda path: path.suffix == ".hql"):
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
