"""promote in 9 (toolbox-9-build ticket 11, B12 and B14; spec story 16).

`job_days.promote()` copies a Saved table's file from its Dev Database's folder to its Prod
Database's, `tables/mart_dev/job_days.py` to `tables/mart_prod/job_days.py`, the Database names
swapped and its location placed under PROD's "location_root" in `admin/databases.py`. Each
Building block it reads, and each one that block reads, gets a prod copy in
`building_blocks/prod/`, which the prod copies import in its place (8.5). It records the Lineage
state for the prod file, and prints each file it wrote and, for each Scheduled run that imports
the dev file, the import line to change, editing no Scheduled run.

The tests write a Project on disk, import each table's file as Python does, call promote and
read back the files written, what is printed, and the prod table's Hive.
"""

from __future__ import annotations

import csv
import importlib
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import add_byte_order_mark

from sqlglot_composer import to_hive
from sqlglot_composer.project import Project
from sqlglot_composer.project_log import log_action
from sqlglot_composer.project_shared import NOT_RECORDED
from sqlglot_composer.saved_tables import SavedTable, forget_written_modules

DATABASES_FILE = '''"""databases - the settings of the two Databases you own."""

DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}
PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}
'''

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "event_type": "string",
             "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

JOB_DAYS_FILE = '''"""mart_dev.job_days - one row per job and day: its events and minutes."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Statement, count_rows,
    create_table, equals, statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "events": "bigint", "minutes": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/team/dev/mart_dev.db/job_days",
)

KIND = "rebuilt"
WRITE = None

DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return statement(
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(job_days),
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )
'''

# A Saved table reading another dev table, mart_dev.job_days.
JOB_TOTALS_FILE = '''"""mart_dev.job_totals - one row per job: its minutes on every day."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, Statement, create_table, statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.mart_dev.job_days import job_days

job_totals = SavedTable(
    "mart_dev.job_totals",
    columns={"job_id": "bigint", "minutes": "bigint"},
    key=["job_id"],
    location="/data/team/dev/mart_dev.db/job_totals",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_totals, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_days.job_id, AS(sum_of(job_days.minutes), "minutes")),
                     FROM(job_days, reads_all_partitions=True), GROUP_BY(job_days.job_id))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_totals),
                     SELECT(job_days.job_id, AS(sum_of(job_days.minutes), "minutes")),
                     FROM(job_days, reads_all_partitions=True), GROUP_BY(job_days.job_id))
'''

# A Saved table whose logic is a Building block, which reads another Building block.
JOB_MINUTES_FILE = '''"""mart_dev.job_minutes - one row per job and day: its minutes."""
from sqlglot_composer import INSERT_OVERWRITE, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
from building_blocks.minutes_per_job import minutes_per_job

job_minutes = SavedTable(
    "mart_dev.job_minutes",
    columns={"job_id": "bigint", "minutes": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    location="/data/team/dev/mart_dev.db/job_minutes",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_minutes, may_exist=True)


def preview() -> Statement:
    return statement(*minutes_per_job())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_minutes), *minutes_per_job())
'''

MINUTES_PER_JOB_FILE = '''"""minutes_per_job - each job's minutes on the day the_day gives."""
from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, Clause, equals, sum_of
from building_blocks.the_day import THE_DAY
from tables.ops.job_events import job_events


def minutes_per_job() -> list[Clause]:
    return [
        SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, THE_DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    ]
'''

THE_DAY_FILE = '''"""the_day - the day the minutes are read for."""
THE_DAY = "2026-09-24"
'''

# A Saved table whose Database is neither DEV's nor PROD's.
OTHER_TABLE_FILE = '''"""mart_other.job_copy - each event again."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, statement
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_copy = SavedTable(
    "mart_other.job_copy",
    columns={"event_id": "bigint"},
    location="/data/team/other/mart_other.db/job_copy",
)


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_copy), SELECT(job_events.event_id), FROM(job_events))
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder on Python's path, as a notebook in it has it, with its Dev and Prod
    Databases filled in and its source table; its `tables` and `building_blocks` packages
    forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _write(tmp_path, "admin/databases.py", DATABASES_FILE)
    _write(tmp_path, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    yield tmp_path
    _forget_the_modules()


def _forget_the_modules() -> None:
    for name in [each for each in sys.modules
                 if each.split(".")[0] in ("tables", "building_blocks")]:
        del sys.modules[name]
    importlib.invalidate_caches()


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _to_prod(text: str) -> str:
    """The text with DEV's Database and location_root swapped for PROD's."""
    return text.replace("mart_dev", "mart_prod").replace("/data/team/dev", "/data/team/prod")


def _table(name: str) -> SavedTable:
    """The table named `name`, imported from its file as the Project imports it."""
    importlib.invalidate_caches()
    table = Project(Path.cwd()).table(name)
    assert isinstance(table, SavedTable)
    return table


def _write_hive(name: str) -> str:
    """The Hive of the write the table's own file gives."""
    return to_hive(sys.modules[f"tables.{name}"].write())


def _job_days(project: Path) -> SavedTable:
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    return _table("mart_dev.job_days")


def _scheduled_run(project: Path, name: str, *code_cells: str) -> Path:
    """A Scheduled run's notebook, scheduled_runs/<name>/<name>.ipynb, holding these cells."""
    notebook = {
        "cells": [{"cell_type": "code", "execution_count": None, "id": f"cell{n}",
                   "metadata": {}, "outputs": [], "source": cell.splitlines(keepends=True)}
                  for n, cell in enumerate(code_cells)],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    }
    return _write(project, f"scheduled_runs/{name}/{name}.ipynb",
                  json.dumps(notebook, indent=1) + "\n")


def _files(project: Path) -> list[str]:
    return sorted(path.relative_to(project).as_posix() for path in project.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


# --- The prod file ----------------------------------------------------------------------------


def test_promote_writes_the_tables_file_in_the_prod_databases_folder(project: Path) -> None:
    job_days = _job_days(project)

    job_days.promote()

    assert (project / "tables" / "mart_prod" / "job_days.py").is_file()


def test_the_prod_file_is_the_dev_file_with_the_database_and_location_swapped(
        project: Path) -> None:
    job_days = _job_days(project)

    job_days.promote()

    prod_text = (project / "tables" / "mart_prod" / "job_days.py").read_text(encoding="utf-8")
    assert prod_text == _to_prod(JOB_DAYS_FILE)


def test_promote_leaves_the_dev_file_as_it_was(project: Path) -> None:
    job_days = _job_days(project)
    dev_file = project / "tables" / "mart_dev" / "job_days.py"
    before = dev_file.read_bytes()

    job_days.promote()

    assert dev_file.read_bytes() == before


def test_the_prod_table_writes_the_dev_tables_hive_into_the_prod_database(
        project: Path) -> None:
    job_days = _job_days(project)
    dev_hive = _write_hive("mart_dev.job_days")

    job_days.promote()

    _table("mart_prod.job_days")
    prod_hive = _write_hive("mart_prod.job_days")
    assert prod_hive == _to_prod(dev_hive)
    assert "ops.job_events" in prod_hive


def test_a_prod_table_reads_the_prod_copy_of_a_dev_table_it_reads(project: Path) -> None:
    job_days = _job_days(project)
    _write(project, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE)
    job_totals = _table("mart_dev.job_totals")
    dev_hive = _write_hive("mart_dev.job_totals")

    job_days.promote()
    job_totals.promote()

    _table("mart_prod.job_totals")
    prod_hive = _write_hive("mart_prod.job_totals")
    assert prod_hive == _to_prod(dev_hive)
    assert "mart_dev" not in prod_hive


def test_a_location_outside_devs_location_root_is_placed_under_prods(project: Path) -> None:
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace(
        '"/data/team/dev/mart_dev.db/job_days"', '"/elsewhere/job_days"'))
    job_days = _table("mart_dev.job_days")

    job_days.promote()

    prod_text = (project / "tables" / "mart_prod" / "job_days.py").read_text(encoding="utf-8")
    assert 'location="/data/team/prod/mart_prod.db/job_days"' in prod_text
    assert "/elsewhere" not in prod_text


# --- Building blocks --------------------------------------------------------------------------


def _job_minutes(project: Path) -> SavedTable:
    _write(project, "building_blocks/the_day.py", THE_DAY_FILE)
    _write(project, "building_blocks/minutes_per_job.py", MINUTES_PER_JOB_FILE)
    _write(project, "tables/mart_dev/job_minutes.py", JOB_MINUTES_FILE)
    return _table("mart_dev.job_minutes")


def test_each_building_block_the_table_reads_gets_a_prod_copy(project: Path) -> None:
    job_minutes = _job_minutes(project)

    job_minutes.promote()

    prod_blocks = project / "building_blocks" / "prod"
    assert (prod_blocks / "minutes_per_job.py").is_file()
    assert (prod_blocks / "the_day.py").read_text(encoding="utf-8") == THE_DAY_FILE


def test_the_prod_copies_import_the_prod_building_blocks(project: Path) -> None:
    job_minutes = _job_minutes(project)

    job_minutes.promote()

    prod_table = (project / "tables" / "mart_prod" / "job_minutes.py").read_text(
        encoding="utf-8")
    prod_block = (project / "building_blocks" / "prod" / "minutes_per_job.py").read_text(
        encoding="utf-8")
    assert "from building_blocks.prod.minutes_per_job import minutes_per_job" in prod_table
    assert "from building_blocks.minutes_per_job import" not in prod_table
    assert "from building_blocks.prod.the_day import THE_DAY" in prod_block
    assert "from building_blocks.the_day import" not in prod_block


def test_the_dev_building_blocks_are_left_as_they_were(project: Path) -> None:
    job_minutes = _job_minutes(project)

    job_minutes.promote()

    blocks = project / "building_blocks"
    assert (blocks / "minutes_per_job.py").read_text(encoding="utf-8") == MINUTES_PER_JOB_FILE
    assert (blocks / "the_day.py").read_text(encoding="utf-8") == THE_DAY_FILE


def test_the_prod_table_built_on_building_blocks_writes_the_dev_tables_hive(
        project: Path) -> None:
    job_minutes = _job_minutes(project)
    dev_hive = _write_hive("mart_dev.job_minutes")

    job_minutes.promote()

    _table("mart_prod.job_minutes")
    assert _write_hive("mart_prod.job_minutes") == _to_prod(dev_hive)


# --- What promote prints, and the Scheduled runs it edits none of ---------------------------


def test_promote_prints_each_file_it_wrote(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_minutes = _job_minutes(project)
    capsys.readouterr()

    job_minutes.promote()

    out = capsys.readouterr().out
    assert "tables/mart_prod/job_minutes.py" in out
    assert "building_blocks/prod/minutes_per_job.py" in out
    assert "building_blocks/prod/the_day.py" in out


def test_promote_prints_the_import_line_to_change_in_each_scheduled_run_reading_the_dev_file(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    _scheduled_run(project, "daily_team",
                   "from warehouse import connect\n",
                   "from tables.mart_dev.job_days import job_days\n"
                   "job_days.write(execute)\n")
    capsys.readouterr()

    job_days.promote()

    out = capsys.readouterr().out
    assert "scheduled_runs/daily_team/daily_team.ipynb" in out
    assert "from tables.mart_dev.job_days import job_days" in out
    assert "from tables.mart_prod.job_days import job_days" in out


def test_a_scheduled_run_not_reading_the_dev_file_is_not_named(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    _scheduled_run(project, "weekly_other",
                   "from tables.ops.job_events import job_events\n")
    capsys.readouterr()

    job_days.promote()

    # Its notebook has no # scheduled cell, so the Lineage state's own line names it.
    about_promotion = [line for line in capsys.readouterr().out.splitlines()
                       if not line.startswith("Not recorded, its rows from before kept: ")]
    assert about_promotion
    assert "weekly_other" not in "\n".join(about_promotion)


def _promote_beside_a_run(project: Path, capsys: pytest.CaptureFixture[str],
                          *cells: str) -> list[str]:
    """Promote mart_dev.job_days in a Project whose Scheduled run holds these cells, and give
    each line promote prints that names both the run's notebook and the table."""
    job_days = _job_days(project)
    _scheduled_run(project, "daily_team", *cells)
    capsys.readouterr()

    job_days.promote()

    said = capsys.readouterr().out
    assert "No Scheduled run imports" not in said
    # The Lineage state's own line, that the run isn't recorded, starts otherwise.
    return [line for line in said.splitlines()
            if line.startswith("scheduled_runs/daily_team/daily_team.ipynb")
            and "mart_dev.job_days" in line]


@pytest.mark.parametrize("cell", [
    "from tables.mart_dev import job_days",
    "from tables.mart_dev import (\n    job_days as days,\n)",
    "%matplotlib inline\nfrom tables.mart_dev import job_days",
], ids=["module", "module_over_two_lines", "module_after_a_magic"])
def test_promote_names_a_scheduled_run_that_imports_the_dev_file_from_its_folder(
        project: Path, capsys: pytest.CaptureFixture[str], cell: str) -> None:
    assert _promote_beside_a_run(project, capsys, cell)


@pytest.mark.parametrize("cell", [
    'run_execute(project.load("mart_dev.job_days").write(), execute)',
    "%time run_execute(project.load('mart_dev.job_days').write(), execute)",
    'for name in ["ops.job_events", "mart_dev.job_days"]:\n'
    "    run_execute(project.load(name).write(), execute)",
], ids=["load", "in_single_quotes_after_a_magic", "a_list_of_names"])
def test_promote_names_a_scheduled_run_made_before_9_that_loads_the_dev_table_by_name(
        project: Path, capsys: pytest.CaptureFixture[str], cell: str) -> None:
    """Such a run calls project.load with the table's name in place of an import (ADR 0022)."""
    assert _promote_beside_a_run(
        project, capsys, "from sqlglot_composer import project, run_execute", cell)


def test_promote_finds_an_import_over_two_lines_in_a_cell_with_a_magic(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _promote_beside_a_run(
        project, capsys,
        "%matplotlib inline\nfrom tables.mart_dev.job_days import (\n    job_days,\n)")


@pytest.mark.parametrize("cell", [
    'run_execute(project.load("mart_dev.job_days").write(), execute)',
    'print("mart_dev.job_days")',
    "from tables.mart_dev.job_days import job_days",
], ids=["load", "name_in_a_print", "import_of_the_file"])
def test_promote_names_an_import_from_the_folder_beside_a_line_it_shows(
        project: Path, capsys: pytest.CaptureFixture[str], cell: str) -> None:
    """Changing only the line it shows would leave a run that still writes the dev table."""
    shown, by_folder = _promote_beside_a_run(
        project, capsys, "from tables.mart_dev import job_days as days", cell)

    assert "change its line" in shown
    assert "import tables/mart_prod/job_days.py in its place" in by_folder


def test_promote_says_no_more_once_it_shows_each_line_that_imports_the_dev_file(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    [shown] = _promote_beside_a_run(
        project, capsys, "from tables.mart_dev import job_minutes\n"
                         "from tables.mart_dev.job_days import (\n    job_days,\n)")

    assert "change its line" in shown


@pytest.mark.parametrize(("code", "line_to_write"), [
    ("from tables.mart_dev.job_days import job_days\n",
     "from tables.mart_prod.job_days import job_days"),
    ("from tables.mart_dev import job_days\n",
     "from tables.mart_prod.job_days import job_days"),
    ('from sqlglot_composer import project\n\njob_days = project.load("mart_dev.job_days")\n',
     'job_days = project.load("mart_prod.job_days")'),
], ids=["import_of_the_file", "import_from_its_folder", "load_by_name"])
def test_promote_names_a_helper_beside_a_run_that_uses_the_dev_table(
        project: Path, capsys: pytest.CaptureFixture[str], code: str, line_to_write: str
        ) -> None:
    """The run's notebook has the table from its helper, and names no table itself."""
    job_days = _job_days(project)
    _scheduled_run(project, "daily_team", "from helper import *\njob_days.write(execute)")
    helper = _write(project, "scheduled_runs/daily_team/helper.py", code)
    capsys.readouterr()

    job_days.promote()

    said = capsys.readouterr().out
    assert "No Scheduled run imports" not in said
    assert [line for line in said.splitlines()
            if line.startswith("scheduled_runs/daily_team/helper.py")
            and "mart_dev.job_days" in line]
    assert line_to_write in said
    assert helper.read_text(encoding="utf-8") == code


def test_promote_edits_no_scheduled_run(project: Path) -> None:
    job_days = _job_days(project)
    reading = _scheduled_run(project, "daily_team",
                             "from tables.mart_dev.job_days import job_days\n"
                             "job_days.write(execute)\n")
    other = _scheduled_run(project, "weekly_other",
                           "from tables.ops.job_events import job_events\n")
    before = {path: path.read_bytes() for path in (reading, other)}

    job_days.promote()

    assert {path: path.read_bytes() for path in (reading, other)} == before
    assert [name for name in _files(project) if name.startswith("scheduled_runs/")] == [
        "scheduled_runs/daily_team/daily_team.ipynb",
        "scheduled_runs/weekly_other/weekly_other.ipynb"]


# --- The Lineage state ------------------------------------------------------------------------


def test_promote_records_the_lineage_state_of_the_prod_file(project: Path) -> None:
    job_days = _job_days(project)

    job_days.promote()

    state = project / "admin" / "lineage" / "lineage_state.csv"
    assert state.exists()
    with state.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    recorded = {row["column"] for row in rows if row["table"] == "mart_prod.job_days"}
    assert recorded >= {"job_id", "events", "minutes", "dt"}


# --- What promote refuses ---------------------------------------------------------------------


def test_a_table_not_in_the_dev_database_is_refused_and_nothing_written(project: Path) -> None:
    _write(project, "tables/mart_other/job_copy.py", OTHER_TABLE_FILE)
    job_copy = _table("mart_other.job_copy")
    before = _files(project)

    with pytest.raises(ValueError, match="mart_dev"):
        job_copy.promote()

    assert _files(project) == before


@pytest.mark.parametrize("prod_database", ["<PROD_DATABASE>", "mart_dev"])
def test_a_prod_database_unfilled_or_devs_is_refused_and_nothing_written(
        project: Path, prod_database: str) -> None:
    _write(project, "admin/databases.py",
           DATABASES_FILE.replace('"mart_prod"', f'"{prod_database}"'))
    job_days = _job_days(project)
    before = _files(project)

    with pytest.raises(ValueError, match="PROD"):
        job_days.promote()

    assert _files(project) == before


# --- The log, and a prod copy that is there already (B14, H2) --------------------------------

PROD_FILE = "tables/mart_prod/job_days.py"
BY_HAND = "\n# changed by hand\n"


def _start_the_log(project: Path) -> None:
    _write(project, "admin/log.csv", "when,kind,table,what\n")


def _edit_by_hand(project: Path, relative: str) -> str:
    """Add a line to a prod copy, as its owner might, and give its text back."""
    edited = (project / relative).read_text(encoding="utf-8") + BY_HAND
    _write(project, relative, edited)
    return edited


def _removed(project: Path) -> list[Path]:
    return sorted(path for path in (project / "admin" / "removed").rglob("*") if path.is_file())


def _lines_by_hand(project: Path) -> list[str]:
    return [line for line in Project(project).check().lines if "by hand" in line.lower()]


def test_promote_logs_its_action_naming_each_file_it_wrote(project: Path) -> None:
    _start_the_log(project)

    _job_minutes(project).promote()

    with (project / "admin" / "log.csv").open(encoding="utf-8", newline="") as log:
        [row] = list(csv.DictReader(log))
    assert (row["kind"], row["table"]) == ("action", "mart_prod.job_minutes")
    assert row["what"].startswith("promote: ")
    assert "tables/mart_prod/job_minutes.py" in row["what"]
    assert "building_blocks/prod/minutes_per_job.py" in row["what"]


def test_promoting_again_keeps_the_prod_copy_edited_by_hand_in_admin_removed(
        project: Path) -> None:
    _start_the_log(project)
    job_days = _job_days(project)
    job_days.promote()
    edited = _edit_by_hand(project, PROD_FILE)

    job_days.promote()

    [kept] = _removed(project)
    assert kept.read_text(encoding="utf-8") == edited
    assert (project / PROD_FILE).read_text(encoding="utf-8") == _to_prod(JOB_DAYS_FILE)


@pytest.mark.parametrize(("by_hand", "is_kept"), [
    ("/data/shared/team/job_days", True),
    ("/data/team/dev/mart_dev.db/other_days", False),  # a folder of the dev tables
    ("<LOCATION>", False),
])
def test_promoting_again_keeps_a_prod_location_set_by_hand_and_says_so(
        project: Path, capsys: pytest.CaptureFixture[str], by_hand: str,
        is_kept: bool) -> None:
    _start_the_log(project)
    job_days = _job_days(project)
    job_days.promote()
    prod_file = project / PROD_FILE
    promoted = prod_file.read_text(encoding="utf-8")
    [location] = re.findall(r'location="([^"]+)"', promoted)
    prod_file.write_text(promoted.replace(location, by_hand), encoding="utf-8")
    capsys.readouterr()

    job_days.promote()

    given = by_hand if is_kept else location
    assert f'location="{given}"' in prod_file.read_text(encoding="utf-8")
    kept_line = f"Kept mart_prod.job_days's location, {by_hand}, as its file has it."
    assert (kept_line in capsys.readouterr().out) == is_kept


def test_promoting_again_moves_only_the_building_block_that_differs(project: Path) -> None:
    _start_the_log(project)
    job_minutes = _job_minutes(project)
    job_minutes.promote()
    edited = _edit_by_hand(project, "building_blocks/prod/the_day.py")

    job_minutes.promote()

    [kept] = _removed(project)
    assert kept.read_text(encoding="utf-8") == edited
    prod_block = project / "building_blocks" / "prod" / "the_day.py"
    assert prod_block.read_text(encoding="utf-8") == THE_DAY_FILE


def test_promote_says_which_prod_copy_it_moved_and_where(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _start_the_log(project)
    job_days = _job_days(project)
    job_days.promote()
    _edit_by_hand(project, PROD_FILE)
    capsys.readouterr()

    job_days.promote()

    assert any(PROD_FILE in line and "admin/removed/" in line
               for line in capsys.readouterr().out.splitlines())


def test_check_names_a_prod_copy_edited_by_hand(project: Path) -> None:
    _start_the_log(project)
    _job_days(project).promote()
    before = _lines_by_hand(project)
    _edit_by_hand(project, PROD_FILE)

    [line] = _lines_by_hand(project)

    assert before == []
    assert PROD_FILE in line


def test_check_names_the_prod_building_block_edited_and_no_copy_only_behind_its_dev_file(
        project: Path) -> None:
    _start_the_log(project)
    _job_minutes(project).promote()
    _write(project, "tables/mart_dev/job_minutes.py", JOB_MINUTES_FILE + "\n# a later idea\n")
    _edit_by_hand(project, "building_blocks/prod/minutes_per_job.py")

    [line] = _lines_by_hand(project)

    assert "building_blocks/prod/minutes_per_job.py" in line
    assert "tables/mart_prod/job_minutes.py" not in line


def _add_fails_to_prod(project: Path) -> None:
    """Add a column to the prod table with its change()."""
    importlib.invalidate_caches()
    Project(project).table("mart_prod.job_days").change(lambda hive: None,
                                                        add_columns={"fails": "bigint"})


def test_check_does_not_call_a_change_of_the_prod_table_an_edit_by_hand(project: Path) -> None:
    _start_the_log(project)
    _job_days(project).promote()

    _add_fails_to_prod(project)

    assert "fails" in (project / PROD_FILE).read_text(encoding="utf-8")
    assert _lines_by_hand(project) == []


def test_check_still_names_a_prod_copy_edited_by_hand_before_its_change(project: Path) -> None:
    _start_the_log(project)
    _job_days(project).promote()
    _edit_by_hand(project, PROD_FILE)

    _add_fails_to_prod(project)

    [line] = _lines_by_hand(project)
    assert PROD_FILE in line


def test_check_does_not_call_a_change_column_an_edit_by_hand(project: Path) -> None:
    _start_the_log(project)
    _job_days(project).promote()
    _edit_by_hand(project, PROD_FILE)

    log_action(project, "change_column", PROD_FILE, f"edited {PROD_FILE}")

    assert _lines_by_hand(project) == []


def test_a_promote_that_fails_keeps_what_another_run_logged_meanwhile(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _start_the_log(project)
    job_days = _job_days(project)

    def fail_after_another_run(root: Path, *line: str) -> None:
        log_action(root, "refresh", "", "from another run")
        raise OSError("the disk is full")

    monkeypatch.setattr("sqlglot_composer.saved_tables._log_action", fail_after_another_run)
    with pytest.raises(OSError, match="the disk is full"):
        job_days.promote()

    assert "from another run" in (project / "admin" / "log.csv").read_text(encoding="utf-8")
    assert not (project / PROD_FILE).exists()


# --- Never a dev folder or a dev Building block (ticket 44, A2 and A3) -----------------------

SHARED_ROOT = DATABASES_FILE.replace("/data/team/dev", "/data/team").replace(
    "/data/team/prod", "/data/team")


@pytest.mark.parametrize(("databases", "location"), [
    pytest.param('DEV = "mart_dev"\nPROD = "mart_prod"\n', "/data/x/job_days",
                 id="no_location_root"),
    pytest.param(DATABASES_FILE.replace("/data/team/prod", "<PROD_LOCATION_ROOT>"),
                 "/data/team/dev/mart_dev.db/job_days", id="left_to_fill_in"),
    pytest.param(DATABASES_FILE.replace("/data/team/prod", ""),
                 "/data/team/dev/mart_dev.db/job_days", id="empty"),
    pytest.param(SHARED_ROOT, "/data/team/job_days", id="the_dev_tables_own_folder"),
])
def test_a_prod_location_root_that_gives_no_folder_of_prods_is_refused_and_nothing_written(
        project: Path, databases: str, location: str) -> None:
    _write(project, "admin/databases.py", databases)
    _write(project, "tables/mart_dev/job_days.py",
           JOB_DAYS_FILE.replace("/data/team/dev/mart_dev.db/job_days", location))
    job_days = _table("mart_dev.job_days")
    before = _files(project)

    with pytest.raises(ValueError, match="location_root") as refused:
        job_days.promote()

    assert "admin/databases.py" in str(refused.value)
    assert _files(project) == before


@pytest.mark.parametrize("root", ["/elsewhere", "/data/team/dev"])
def test_a_location_built_from_a_name_gives_the_prod_copy_a_folder_of_prods(
        project: Path, root: str) -> None:
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace(
        '"/data/team/dev/mart_dev.db/job_days"', 'ROOT + "/mart_dev.db/job_days"').replace(
        "job_days = SavedTable(", f'ROOT = "{root}"\njob_days = SavedTable('))

    _table("mart_dev.job_days").promote()

    assert _table("mart_prod.job_days")._location == "/data/team/prod/mart_prod.db/job_days"


def test_a_prod_root_inside_devs_is_written_into_the_location_once(project: Path) -> None:
    _write(project, "admin/databases.py",
           DATABASES_FILE.replace("/data/team/dev", "/data/team"))
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace(
        '"/data/team/dev/mart_dev.db/job_days"', '"/elsewhere/job_days"'))

    _table("mart_dev.job_days").promote()

    assert _table("mart_prod.job_days")._location == "/data/team/prod/mart_prod.db/job_days"


def test_a_location_outside_the_tables_call_is_refused_and_nothing_written(
        project: Path) -> None:
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace(
        'location="/data/team/dev/mart_dev.db/job_days"', "**OPTIONS").replace(
        "job_days = SavedTable(",
        'OPTIONS = {"location": "/elsewhere/job_days"}\njob_days = SavedTable('))
    job_days = _table("mart_dev.job_days")
    before = _files(project)

    with pytest.raises(ValueError, match="tables/mart_dev/job_days.py"):
        job_days.promote()

    assert _files(project) == before


def _prod_hive_after_the_dev_day_changes(project: Path) -> str:
    """The prod table's write, its files read afresh, once dev's the_day.py gives another
    day."""
    _write(project, "building_blocks/the_day.py", THE_DAY_FILE.replace("09-24", "09-01"))
    forget_written_modules(project.rglob("*.py"))
    # The package too: it holds each block Python read before, as `from building_blocks import
    # the_day` finds it.
    _forget_the_modules()
    _table("mart_prod.job_minutes")
    return _write_hive("mart_prod.job_minutes")


@pytest.mark.parametrize(("line", "day"), [
    ("from building_blocks import the_day", "the_day.THE_DAY"),
    ("from building_blocks import the_day as day", "day.THE_DAY"),
    ("from building_blocks import (\n    minutes_per_job, the_day,\n)", "the_day.THE_DAY"),
], ids=["module", "module_as", "two_on_two_lines"])
def test_a_prod_table_keeps_its_own_block_however_the_file_imports_it(
        project: Path, line: str, day: str) -> None:
    _write(project, "building_blocks/the_day.py", THE_DAY_FILE)
    _write(project, "building_blocks/minutes_per_job.py", MINUTES_PER_JOB_FILE)
    text = JOB_DAYS_FILE.replace("job_days", "job_minutes").replace(
        "from tables.ops", f"{line}\nfrom tables.ops").replace(
        'DAY = "2026-09-24"', f"DAY = {day}")
    _write(project, "tables/mart_dev/job_minutes.py", text)

    _table("mart_dev.job_minutes").promote()

    assert "2026-09-24" in _prod_hive_after_the_dev_day_changes(project)


@pytest.mark.parametrize(("line", "day"), [
    ("from building_blocks import the_day", "the_day.THE_DAY"),
    ("from .the_day import THE_DAY", "THE_DAY"),
    ("from . import the_day", "the_day.THE_DAY"),
], ids=["module", "relative_name", "relative_module"])
def test_a_prod_block_keeps_its_own_block_however_the_block_imports_it(
        project: Path, line: str, day: str) -> None:
    _write(project, "building_blocks/the_day.py", THE_DAY_FILE)
    _write(project, "building_blocks/minutes_per_job.py", MINUTES_PER_JOB_FILE.replace(
        "from building_blocks.the_day import THE_DAY", line).replace(
        "job_events.dt, THE_DAY", f"job_events.dt, {day}"))
    _write(project, "tables/mart_dev/job_minutes.py", JOB_MINUTES_FILE)

    _table("mart_dev.job_minutes").promote()

    assert "2026-09-24" in _prod_hive_after_the_dev_day_changes(project)


def test_promote_names_an_open_decision_line_and_promotes(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace(
        'KIND = "rebuilt"', "KIND = None  # Decision: rebuilt or history"))
    job_days = _table("mart_dev.job_days")
    capsys.readouterr()

    job_days.promote()

    said = capsys.readouterr().out
    assert (project / PROD_FILE).is_file()
    [line] = [line for line in said.splitlines() if "KIND" in line]
    assert "job_days.py" in line


def test_promote_with_the_state_locked_never_says_to_export_the_table(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    # A folder of its name can't be written as a file, whoever runs the test.
    (project / "admin/lineage/lineage_state.csv").mkdir(parents=True)
    capsys.readouterr()

    job_days.promote()

    said = capsys.readouterr().out
    assert (project / PROD_FILE).is_file()
    assert NOT_RECORDED in said
    assert "Export the table again" not in said


# --- Promoting more than once, and in what order (ticket 47) ---------------------------------


def test_promoting_a_table_before_the_dev_table_it_reads_writes_it_and_says_so(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _job_days(project)
    _write(project, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE)
    job_totals = _table("mart_dev.job_totals")
    capsys.readouterr()

    job_totals.promote()

    assert (project / "tables/mart_prod/job_totals.py").is_file()
    assert not (project / PROD_FILE).exists()
    said = " ".join(capsys.readouterr().out.split())
    assert "mart_prod.job_days" in said and "promote that table's dev file first" in said


def test_promoting_a_table_that_loads_a_dev_table_by_name_says_to_promote_that_one_too(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # A load in a function stays through the Upgrade, and stops only once the copy is written.
    _job_days(project)
    text = JOB_DAYS_FILE.replace("job_days", "job_kinds")
    _write(project, "tables/mart_dev/job_kinds.py", (
        f"{text}\n\ndef days():\n    from sqlglot_composer import project\n"
        '    return project.load("mart_dev.job_days").write()\n'))
    job_kinds = _table("mart_dev.job_kinds")
    capsys.readouterr()

    job_kinds.promote()

    said = capsys.readouterr().out
    line = ("tables/mart_prod/job_kinds.py loads mart_prod.job_days, which has no file yet, so "
            "its write() would stop there: promote that table's dev file")
    assert line in said
    _table("mart_dev.job_days").promote()
    capsys.readouterr()
    job_kinds.promote()
    assert "has no file yet" not in capsys.readouterr().out


def test_check_never_says_a_prod_copy_taken_out_with_remove_was_edited_by_hand(
        project: Path) -> None:
    _start_the_log(project)
    _job_days(project).promote()

    _table("mart_prod.job_days").remove()

    assert not (project / PROD_FILE).exists()
    assert _lines_by_hand(project) == []


def test_a_building_block_changed_in_dev_reaches_prod_only_when_promoted_again(
        project: Path) -> None:
    _start_the_log(project)
    _job_minutes(project).promote()
    prod_block = project / "building_blocks/prod/the_day.py"

    assert "2026-09-24" in _prod_hive_after_the_dev_day_changes(project)
    assert prod_block.read_text(encoding="utf-8") == THE_DAY_FILE
    _forget_the_modules()
    _table("mart_dev.job_minutes").promote()

    _forget_the_modules()
    _table("mart_prod.job_minutes")
    assert "2026-09-01" in _write_hive("mart_prod.job_minutes")
    [kept] = _removed(project)
    assert kept.read_text(encoding="utf-8") == THE_DAY_FILE


# --- A file with a byte order mark, or in another encoding (ticket 80) ------------------------


@pytest.mark.parametrize(("has_the_mark", "newline"), [
    (True, "\n"), (True, "\r\n"), (False, "\r\n"),
], ids=["mark", "mark_and_windows_lines", "windows_lines"])
def test_promote_copies_a_file_without_its_byte_order_mark_and_every_other_byte_kept(
        project: Path, has_the_mark: bool, newline: str) -> None:
    text = JOB_DAYS_FILE.replace("\n", newline)
    dev_file = _write(project, "tables/mart_dev/job_days.py", "")
    dev_file.write_bytes(text.encode("utf-8"))
    if has_the_mark:
        add_byte_order_mark(dev_file)
    before = dev_file.read_bytes()

    _table("mart_dev.job_days").promote()

    assert (project / PROD_FILE).read_bytes() == _to_prod(text).encode("utf-8")
    assert dev_file.read_bytes() == before


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["unix_lines", "windows_lines"])
@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_promote_writes_the_prod_copy_of_a_building_block_in_utf_8_alone(
        project: Path, encoding: str, newline: str) -> None:
    job_minutes = _job_minutes(project)
    # The comment naming the encoding would have Python read the UTF-8 copy in cp1252.
    first_line = "# -*- coding: cp1252 -*-\n" if encoding == "cp1252" else ""
    text = f"# Les minutes de Zoé\n{MINUTES_PER_JOB_FILE}"
    dev_block = project / "building_blocks/minutes_per_job.py"
    dev_block.write_bytes(f"{first_line}{text}".replace("\n", newline).encode(encoding))
    before = dev_block.read_bytes()

    job_minutes.promote()

    in_prod = text.replace("building_blocks.the_day", "building_blocks.prod.the_day")
    prod_block = project / "building_blocks/prod/minutes_per_job.py"
    assert prod_block.read_bytes() == in_prod.replace("\n", newline).encode("utf-8")
    assert dev_block.read_bytes() == before
