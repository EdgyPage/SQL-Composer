"""The Upgrade to 9 proves that each table gives the Hive it gave.

Toolbox 9's ticket 85. A Project a team has used for a year holds logic written every way: an
import under the constant it took the place of, a trial cell above the logic, a Building block
that hands on what it imports. The Upgrade makes one file of a table's Table reference and its
logic, so each of these could give a name another meaning, and the table other rows. Each test
makes a small Project in 8.10's layout, upgrades it and reads the Hive of its tables; the last
ones put a fault into the Upgrade itself, which must then stop.
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import warnings
from collections.abc import Callable
from pathlib import Path

import pytest
import test_upgrades as upgrading
from conftest import project_on_the_path, toolbox_module, tree_state

import sqlglot_composer
from sqlglot_composer import project, to_hive

notebooks = toolbox_module("notebooks")
upgrade_tables = toolbox_module("upgrade_tables")
upgrades = toolbox_module("upgrades")

PROJECT_MODULES = (*upgrading.PROJECT_MODULES, "my_helpers", "team_lib", "minutes_kept",
                   "shared_columns", "my_api")
JOB_DAY = "tables/mart__job_day/mart__job_day.ipynb"
TEAM_DAY = "tables/mart__team_day/mart__team_day.ipynb"
JOB_DAY_REFERENCE = "references/mart__job_day.py"
EVENTS_REFERENCE = "references/ops__job_events.py"
JOB_DAY_FILE = "tables/mart/job_day.py"
TEAM_DAY_FILE = "tables/mart/team_day.py"
FIRST_DAY = 'FIRST_DAY = "2026-09-20"\n'

WAREHOUSE = '''"""warehouse - connect, and its two calls."""

_connection = None
DEV_DATABASE = "mart"


def connect(connection):
    global _connection
    _connection = connection


def query(hive):
    return _connection.query(hive)


def execute(hive):
    _connection.execute(hive)


def log_rows(name):
    return _connection.query(f"SELECT COUNT(*) FROM {name}")
'''

REFERENCE = '''"""{name} - one row per {row}."""

from sqlglot_composer import Table

{table} = Table(
    "{name}",
    columns={columns},
    partitioned_by=["dt"],
    key={key},
    location="/data/team/{database}.db/{table}",
)
'''

SETUP = '''# 1. The Project and your query
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))

from sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive
from warehouse import connect, query

import my_api
conn = my_api.connect()
connect(conn)
'''

JOB_DAY_LOGIC = '''# logic
from sqlglot_composer import *
from references.mart__job_day import job_day
from references.ops__job_events import job_events

FIRST_DAY = "2026-09-20"


def create():
    return create_table(job_day, may_exist=True)


def rows():
    return [
        SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(at_least(job_events.dt, FIRST_DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    ]


def preview():
    return statement(*rows())


def write():
    return statement(INSERT_OVERWRITE(job_day), *rows())


def session_settings():
    return hive_settings("dynamic_partitions")
'''

TEAM_DAY_LOGIC = '''# logic
from sqlglot_composer import *
from references.mart__team_day import team_day
from references.mart__job_day import job_day

FIRST_DAY = "2026-09-20"


def create():
    return create_table(team_day, may_exist=True)


def rows():
    return [
        SELECT(AS(sum_of(job_day.minutes), "minutes"), job_day.dt),
        FROM(job_day),
        WHERE(at_least(job_day.dt, FIRST_DAY)),
        GROUP_BY(job_day.dt),
    ]


def write():
    return statement(INSERT_OVERWRITE(team_day), *rows())


def session_settings():
    return hive_settings("dynamic_partitions")


def totals():
    return statement(
        SELECT(AS(sum_of(team_day.minutes), "minutes")),
        FROM(team_day),
        WHERE(at_least(team_day.dt, FIRST_DAY)),
    )
'''


def write_file(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_reference(root: Path, name: str, row: str, columns: dict[str, str], key: list[str],
                    more: str = "") -> None:
    """A Table reference, as 8.10's Template gives one, then `more` of the user's."""
    database, table = name.split(".")
    write_file(root, f"references/{database}__{table}.py", REFERENCE.format(
        name=name, row=row, table=table, database=database, columns=columns, key=key) + more)


def write_table_notebook(root: Path, relative: str, logic: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    notebooks.write_notebook(path, [
        ("markdown", f"# {path.stem}"), ("code", SETUP), ("code", logic),
        ("code", "show_hive([create(), write()])\nrun_query(preview(), query)")])


@pytest.fixture
def small(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A small Project in 8.10's layout: a source table, mart.job_day, which reads it, and
    mart.team_day, which reads mart.job_day."""
    root = tmp_path / "small"
    write_file(root, "admin/project_version.txt",
               upgrades.PROJECT_VERSION_TEXT.format(version="8.10"))
    write_file(root, "admin/registry.csv", "kind,table,created_at,removed_at\n" + "".join(
        f"{kind},{table},2026-09-25 06:00:00,\n" for kind, table in (
            ("reference", "ops.job_events"), ("reference", "mart.job_day"),
            ("table_folder", "mart.job_day"), ("reference", "mart.team_day"),
            ("table_folder", "mart.team_day"))))
    write_file(root, "warehouse.py", WAREHOUSE)
    write_file(root, "my_api.py", "OPENED = []\n\n\ndef connect():\n    OPENED.append(1)\n"
               "    raise ConnectionError('a connection was opened')\n")
    (root / "building_blocks").mkdir()
    write_reference(root, "ops.job_events", "event", {
        "event_id": "bigint", "job_id": "bigint", "minutes": "bigint", "dt": "string"},
        ["event_id"])
    write_reference(root, "mart.job_day", "job and day", {
        "job_id": "bigint", "minutes": "bigint", "dt": "string"}, ["job_id", "dt"],
        'KIND = "history"\nWRITE = "replace_partition"\n')
    write_reference(root, "mart.team_day", "day", {"minutes": "bigint", "dt": "string"}, ["dt"],
                    'KIND = "history"\nWRITE = "replace_partition"\n')
    write_table_notebook(root, JOB_DAY, JOB_DAY_LOGIC)
    write_table_notebook(root, TEAM_DAY, TEAM_DAY_LOGIC)
    monkeypatch.chdir(root)
    return root


def change_cell(root: Path, relative: str, old: str, new: str) -> None:
    """Replace text in the one cell of a notebook that holds it."""
    cells = notebooks.read_cells(root / relative)
    numbers = [number for number, (_, text) in enumerate(cells, 1) if old in text]
    assert len(numbers) == 1, (old, numbers)
    text = cells[numbers[0] - 1][1]
    notebooks.write_cell_text(root / relative, numbers[0], text.replace(old, new))


def add_cell(root: Path, relative: str, text: str, *, above_the_logic: bool = True) -> None:
    """A code cell of the user's just above the logic cell, or just below it."""
    cells = notebooks.read_cells(root / relative)
    index = [text.startswith("# logic") for _, text in cells].index(True)
    cells.insert(index if above_the_logic else index + 1, ("code", text))
    notebooks.write_notebook(root / relative, cells)


def add_to_file(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def file_text(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


def upgrade(root: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    return upgrading._upgrade_with_9(root, monkeypatch)


def given_by(root: Path, name: str, function: str = "write") -> str:
    """The Hive a function of a table's new file gives."""
    with project_on_the_path(root, PROJECT_MODULES):
        table = project.Project(root).table(name)
        module = sys.modules[f"tables.{name}"]
        assert module.__dict__[name.split(".")[1]] is table
        return to_hive(getattr(module, function)())


def refused(root: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """What a refused Upgrade says, on one line, once every file is as it was."""
    before = files_of(root)
    with pytest.raises(ValueError, match=r"project\.upgrade\(\)") as error:
        upgrade(root, monkeypatch)
    assert files_of(root) == before
    return " ".join(str(error.value).split())


def files_of(root: Path) -> dict[str, str]:
    return {path: state for path, state in tree_state(root).items()
            if "__pycache__" not in path}


def checklist(root: Path) -> str:
    return file_text(root, "admin/upgrade_9.0.md")


# --- What a name means, by the order of the lines ---------------------------------------------


def test_the_small_project_upgrades_with_the_hive_it_gave(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said = upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")
    assert "dt >= '2026-09-20'" in given_by(small, "mart.team_day", "totals")
    assert "nothing to change by hand" in said.splitlines()[-2]
    assert "didn't work" not in said


def test_an_import_below_a_constant_of_its_name_still_takes_its_place(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", 'FIRST_DAY = "2026-09-23"\n')
    change_cell(small, JOB_DAY, FIRST_DAY,
                FIRST_DAY + "from building_blocks.dates import FIRST_DAY\n")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")


def test_an_import_below_a_constant_in_a_table_reference_still_takes_its_place(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", 'OPEN = "2026-09-23"\n')
    add_to_file(small, EVENTS_REFERENCE,
                '\nOPEN = "2026-09-01"\nfrom building_blocks.dates import OPEN\n')
    change_cell(small, JOB_DAY, "import job_events\n", "import OPEN, job_events\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, OPEN)")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")


@pytest.mark.parametrize("above_the_logic", [True, False])
def test_a_trial_cell_never_replaces_what_the_logic_star_imports(
        small: Path, monkeypatch: pytest.MonkeyPatch, above_the_logic: bool) -> None:
    write_file(small, "building_blocks/dates.py", 'FIRST_DAY = "2026-09-23"\n')
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.dates import *\n")
    add_cell(small, JOB_DAY, 'FIRST_DAY = "2026-09-24"  # trying one day',
             above_the_logic=above_the_logic)
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")
    assert "trying one day" not in file_text(small, JOB_DAY_FILE)


def test_a_star_import_through_another_block_gives_its_names_too(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", 'FIRST_DAY = "2026-09-23"\n')
    write_file(small, "building_blocks/shared.py", "from .dates import *\n")
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.shared import *\n")
    add_cell(small, JOB_DAY, 'FIRST_DAY = "2026-09-24"  # trying one day')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")


def test_a_references_constant_named_as_one_the_logic_star_imports_is_refused(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, '\nFIRST_DAY = "2026-01-01"  # the first it holds\n')
    write_file(small, "building_blocks/dates.py", 'FIRST_DAY = "2026-09-23"\n')
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.dates import *\n")
    said = refused(small, monkeypatch)
    assert "The name FIRST_DAY has two meanings" in said
    assert "mart.job_day" in said
    assert f"Rename FIRST_DAY in {JOB_DAY_REFERENCE}" in said
    # The step it gives works.
    path = small / JOB_DAY_REFERENCE
    path.write_text(path.read_text(encoding="utf-8").replace("FIRST_DAY", "HOLDS_FROM"),
                    encoding="utf-8")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")


@pytest.mark.parametrize("alias, stops", [("sum_of", True), ("month_start", False)])
def test_an_alias_named_as_a_toolbox_function_stops_only_where_the_logic_calls_it(
        small: Path, monkeypatch: pytest.MonkeyPatch, alias: str, stops: bool) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, f"\n{alias} = job_day.minutes  # an Alias\n")
    if stops:
        assert f"The name {alias} has two meanings" in refused(small, monkeypatch)
        return
    upgrade(small, monkeypatch)
    assert "SUM(job_events.minutes)" in given_by(small, "mart.job_day")


def test_star_importing_another_tables_reference_gives_what_the_reference_gave(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Its file now holds its logic too: its FIRST_DAY and its session_settings are not this
    # table's.
    add_to_file(small, JOB_DAY_REFERENCE, "\nminutes = job_day.minutes  # an Alias\n")
    write_file(small, "building_blocks/dates.py", 'FIRST_DAY = "2026-09-23"\n')
    change_cell(small, TEAM_DAY, "from references.mart__job_day import job_day\n",
                "from building_blocks.dates import *\nfrom references.mart__job_day import *\n")
    change_cell(small, TEAM_DAY, FIRST_DAY, "")
    change_cell(small, TEAM_DAY, "sum_of(job_day.minutes)", "sum_of(minutes)")
    change_cell(small, TEAM_DAY, '\n\ndef session_settings():\n'
                '    return hive_settings("dynamic_partitions")\n', "")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-23'" in given_by(small, "mart.team_day")
    assert "SUM(job_day.minutes)" in given_by(small, "mart.team_day")
    with project_on_the_path(small, PROJECT_MODULES):
        table = project.Project(small).table("mart.team_day")
        assert table.logic.session_settings is None


# --- Names 9's star import gives, and those it doesn't ----------------------------------------


DAYS = '''import datetime


def days_between(first, last):
    """Each day from first up to last, last left out."""
    start = datetime.date.fromisoformat(first)
    count = (datetime.date.fromisoformat(last) - start).days
    return [str(start + datetime.timedelta(days=n)) for n in range(count)]
'''


def test_your_function_keeps_its_name_beside_one_9s_star_import_gives(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", DAYS)
    change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                "from building_blocks.dates import days_between\n"
                "from sqlglot_composer import *\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                'is_in(job_events.dt, days_between("2026-09-22", "2026-09-24"))')
    upgrade(small, monkeypatch)
    hive = given_by(small, "mart.job_day")
    assert "'2026-09-23'" in hive
    assert "'2026-09-24'" not in hive


def test_your_source_table_keeps_its_name_beside_one_9s_star_import_gives(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_reference(small, "ops.run_log", "run", {"job_id": "bigint", "dt": "string"},
                    ["job_id"])
    change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                "from references.ops__run_log import run_log\nfrom sqlglot_composer import *\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                'at_least(job_events.dt, FIRST_DAY), less_than(job_events.job_id, run_log.key)'
                .replace("run_log.key", "len(run_log._columns)"))
    upgrade(small, monkeypatch)
    assert "job_events.job_id < 2" in given_by(small, "mart.job_day")


def test_your_own_scripts_star_import_that_takes_your_functions_place_is_marked(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", DAYS)
    write_file(small, "nightly.py", "from building_blocks.dates import days_between\n"
               "from sqlglot_composer import *\n\nprint(days_between)\n")
    upgrade(small, monkeypatch)
    mark, star = file_text(small, "nightly.py").splitlines()[1:3]
    assert star == "from sqlglot_composer import *"
    assert mark.startswith("# UPGRADE 9.0: ")
    assert "`from building_blocks.dates import days_between`" in mark


def test_a_building_blocks_function_keeps_its_name_beside_9s_star_import(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", DAYS)
    write_file(small, "building_blocks/recent.py",
               "from .dates import *\nfrom sqlglot_composer import *\n\n\ndef recent(column):\n"
               '    return is_in(column, days_between("2026-09-22", "2026-09-24"))\n')
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.recent import recent\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)", "recent(job_events.dt)")
    upgrade(small, monkeypatch)
    assert "'2026-09-24'" not in given_by(small, "mart.job_day")


# What a Scheduled run of 8.10 starts with, from its own folder.
ON_THE_PATH = ("import pathlib\nimport sys\n"
               "sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))\n")


def test_a_function_defined_above_the_star_import_is_refused_by_name(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/recent.py",
               "def days_between(first, last):\n    return [first]\n\n\n"
               "from sqlglot_composer import *\n\n\ndef recent(column):\n"
               '    return is_in(column, days_between("2026-09-22", "2026-09-24"))\n')
    # A table needs the block: one that nothing needs is left with a box (ticket 86).
    change_cell(small, JOB_DAY, FIRST_DAY,
                FIRST_DAY + "from building_blocks.recent import recent\n")
    said = refused(small, monkeypatch)
    assert "building_blocks/recent.py" in said
    assert "days_between" in said
    assert "Rename" in said


def test_a_scheduled_runs_function_keeps_its_name_beside_9s_star_import(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", DAYS)
    run = small / "scheduled_runs/daily/daily.ipynb"
    run.parent.mkdir(parents=True)
    notebooks.write_notebook(run, [
        ("code", ON_THE_PATH + "from building_blocks.dates import days_between"),
        ("code", "from sqlglot_composer import *"),
        ("code", 'days = days_between("2026-09-22", "2026-09-24")')])
    upgrade(small, monkeypatch)
    names = upgrading._run_cells_in_order(run, monkeypatch)
    assert names["days"] == ["2026-09-22", "2026-09-23"]


def test_a_scheduled_run_keeps_your_source_table_where_other_code_shares_the_line(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_reference(small, "ops.run_log", "run", {"job_id": "bigint", "dt": "string"},
                    ["job_id"])
    run = small / "scheduled_runs/daily/daily.ipynb"
    run.parent.mkdir(parents=True)
    notebooks.write_notebook(run, [
        ("code", ON_THE_PATH + "from references.ops__run_log import run_log; "
         "from sqlglot_composer import *; "
         "read = to_hive(statement(SELECT(run_log.job_id), FROM(run_log), "
         'WHERE(equals(run_log.dt, "2026-09-24"))))')])
    upgrade(small, monkeypatch)
    names = upgrading._run_cells_in_order(run, monkeypatch)
    assert "FROM ops.run_log" in names["read"]
    assert "scheduled_runs/" not in checklist(small).split("## For you to do")[1]


def test_a_scheduled_runs_helper_keeps_your_function_and_its_line_ends(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/dates.py", DAYS)
    helper = small / "scheduled_runs/daily/helper.py"
    helper.parent.mkdir(parents=True)
    helper.write_bytes(b"\xef\xbb\xbffrom building_blocks.dates import days_between\n"
                       b"from sqlglot_composer import *\nDAYS = days_between\n")
    upgrade(small, monkeypatch)
    assert helper.read_bytes() == (
        b"\xef\xbb\xbffrom building_blocks.dates import days_between\n"
        b"from sqlglot_composer import *\nfrom building_blocks.dates import days_between\n"
        b"DAYS = days_between\n")


def test_every_name_9_added_to_the_star_import_is_known_by_its_version() -> None:
    added = {name for names in upgrade_tables.NAMES_ADDED.values() for name in names}
    taken_out = set(upgrade_tables.NAMES_TAKEN_OUT)
    kept = set(upgrade_tables.names_given_in_8("8.10")) - taken_out
    assert added == set(sqlglot_composer.__all__) - kept - taken_out
    assert len(kept) == 115, "8.10 gave 118 names, and 9 took out 3"
    assert added & set(upgrade_tables.names_given_in_8("8.13")) == set(
        upgrade_tables.NAMES_ADDED["8.13"])


@pytest.mark.parametrize("by_name", [True, False])
def test_a_name_9s_star_import_no_longer_gives_is_marked_unless_it_is_imported_by_name(
        small: Path, monkeypatch: pytest.MonkeyPatch, by_name: bool) -> None:
    if by_name:
        change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                    "from sqlglot_composer import *\n"
                    "from sqlglot_composer import export_hive\n")
    change_cell(small, JOB_DAY, "def preview():",
                "def save():\n    export_hive(write())\n\n\ndef preview():")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")
    marks = [line for line in file_text(small, JOB_DAY_FILE).splitlines() if "UPGRADE" in line]
    assert len(marks) == (0 if by_name else 1)
    assert all("`from sqlglot_composer import export_hive`" in mark for mark in marks)


def test_a_name_from_the_setup_cells_import_brings_that_name_alone(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                "WHERE, at_least, create_table, hive_settings, statement, sum_of\n")
    change_cell(small, JOB_DAY, "def preview():",
                "def look():\n    show_hive([create(), write()])\n\n\ndef preview():")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    text = file_text(small, JOB_DAY_FILE)
    assert "import show_hive\n" in text
    assert "export_hive" not in text


@pytest.mark.parametrize("where", ["the logic", "a Building block"])
def test_an_import_from_a_file_9_moved_still_gives_its_name(
        small: Path, monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    line = "from sqlglot_composer.conditions import at_least\n"
    if where == "the logic":
        change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                    f"from sqlglot_composer import *\n{line}")
    else:
        write_file(small, "building_blocks/recent.py",
                   f"{line}\n\ndef recent(column):\n"
                   '    return at_least(column, "2026-09-20")\n')
        change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.recent import recent\n")
        change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                    "recent(job_events.dt)")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_an_import_of_the_toolboxs_own_insides_is_refused_by_name(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                "from sqlglot_composer import *\n"
                "from sqlglot_composer.shared import in_words\n")
    said = refused(small, monkeypatch)
    assert "`from sqlglot_composer.shared import in_words`" in said
    assert f"out of {JOB_DAY_REFERENCE} and {JOB_DAY}" in said
    assert "didn't work" not in said


# --- What a Building block hands on -----------------------------------------------------------


COMMON = '"""common - what every table imports."""\nfrom sqlglot_composer import *\n{}\n\n' + (
    FIRST_DAY)


def write_database(root: Path, database: str, tables: list[str]) -> None:
    """A Database's module in references/, as 8.10's Project actions write one."""
    imports = [f"from references.{database}__{table} import {table}" for table in tables]
    write_file(root, f"references/{database}.py", "\n".join([
        f'"""{database}{toolbox_module("project_files").DATABASE_TITLE}', '"""', "", *imports,
        "", f"__all__ = {tables!r}", ""]))


def import_common(root: Path) -> None:
    """Have each logic cell take every name from one Building block, through its Databases."""
    change_cell(root, JOB_DAY, JOB_DAY_LOGIC[:JOB_DAY_LOGIC.index("\n\ndef create")],
                "# logic\nfrom building_blocks.common import *\n")
    change_cell(root, TEAM_DAY, TEAM_DAY_LOGIC[:TEAM_DAY_LOGIC.index("\n\ndef create")],
                "# logic\nfrom building_blocks.common import *\n")


def name_databases(root: Path, relative: str) -> None:
    """Have a logic cell name each table through its Database, as mart.job_day."""
    cells = notebooks.read_cells(root / relative)
    number = [text.startswith("# logic") for _, text in cells].index(True) + 1
    text = cells[number - 1][1]
    for old, new in (("job_events.", "ops.job_events."), ("FROM(job_events)",
                                                          "FROM(ops.job_events)"),
                     ("(job_day", "(mart.job_day"), (" job_day.dt", " mart.job_day.dt"),
                     ("(team_day", "(mart.team_day")):
        text = text.replace(old, new)
    notebooks.write_cell_text(root / relative, number, text)


@pytest.mark.parametrize("import_line, through", [
    ("from references import mart, ops", "Databases"),
    ("from references.mart import *\nfrom references.ops import *", "star imports"),
])
def test_tables_a_building_block_hands_on_reach_each_logic_that_reads_them(
        small: Path, monkeypatch: pytest.MonkeyPatch, import_line: str, through: str) -> None:
    for database, tables in (("mart", ["job_day", "team_day"]), ("ops", ["job_events"])):
        write_database(small, database, tables)
    write_file(small, "building_blocks/common.py", COMMON.format(import_line))
    import_common(small)
    if through == "Databases":
        name_databases(small, JOB_DAY)
        name_databases(small, TEAM_DAY)
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    assert "FROM ops.job_events AS job_events" in given_by(small, "mart.job_day")
    assert "FROM mart.job_day AS job_day" in given_by(small, "mart.team_day")
    assert "references" not in file_text(small, "building_blocks/common.py")


def test_a_scheduled_run_that_gets_a_database_from_a_building_block_is_refused(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_database(small, "ops", ["job_events"])
    write_file(small, "building_blocks/common.py",
               COMMON.format("from references import ops"))
    run = small / "scheduled_runs/daily/daily.ipynb"
    run.parent.mkdir(parents=True)
    notebooks.write_notebook(run, [
        ("code", f"{ON_THE_PATH}from building_blocks.common import *"),
        ("code", "print(ops.job_events)")])
    said = refused(small, monkeypatch)
    assert "scheduled_runs/daily/daily.ipynb" in said
    assert "building_blocks/common.py" in said
    assert "`from references import ops`" in said
    # The step it gives works.
    notebooks.write_cell_text(run, 1, f"{ON_THE_PATH}from building_blocks.common import *\n"
                              "from references import ops")
    upgrade(small, monkeypatch)
    names = upgrading._run_cells_in_order(run, monkeypatch)
    assert names["ops"].job_events._name == "ops.job_events"


def test_a_saved_output_that_got_a_database_from_a_building_block_stops_nothing(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_database(small, "ops", ["job_events"])
    write_file(small, "building_blocks/common.py",
               COMMON.format("from references import ops"))
    saved = small / "scheduled_runs/daily/runs/2026-09-24.ipynb"
    saved.parent.mkdir(parents=True)
    notebooks.write_notebook(saved, [("code", "from building_blocks.common import *"),
                                     ("code", "print(ops.job_events)")])
    held = json.loads(saved.read_text(encoding="utf-8"))
    held["metadata"]["papermill"] = {"version": "2.6"}
    saved.write_text(json.dumps(held), encoding="utf-8")
    before = saved.read_bytes()
    upgrade(small, monkeypatch)
    assert saved.read_bytes() == before


def test_a_loop_through_a_building_block_says_what_to_do_with_its_import(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/common.py",
               COMMON.format("from references.mart__job_day import job_day"))
    change_cell(small, JOB_DAY, "from sqlglot_composer import *\n",
                "from sqlglot_composer import *\n"
                "from building_blocks.common import FIRST_DAY\n")
    change_cell(small, JOB_DAY, FIRST_DAY, "")
    said = refused(small, monkeypatch)
    assert "The imports form a loop" in said
    assert "building_blocks/common.py" in said
    assert "in the # logic cell of each table that reads it" in said


# --- What a new process finds -----------------------------------------------------------------


FIND_TEAM_LIB = '''import pathlib, sys
ROOT = pathlib.Path.cwd()
sys.path.insert(0, str(ROOT / "team_lib"))
'''


def test_an_import_below_a_sys_path_line_stays_below_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "team_lib/minutes_kept.py", 'FIRST_DAY = "2026-09-23"\n')
    change_cell(small, JOB_DAY, FIRST_DAY,
                FIND_TEAM_LIB + "from minutes_kept import FIRST_DAY\n")
    upgrade(small, monkeypatch)
    text = file_text(small, JOB_DAY_FILE)
    assert text.index("sys.path.insert") < text.index("from minutes_kept import")
    assert "dt >= '2026-09-23'" in given_by(small, "mart.job_day")


def test_a_reference_that_finds_a_folder_by_its_own_place_is_refused_with_a_step(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The old reference put team_lib on Python's path as it ran, so only a new process would
    # stop at its import.
    write_file(small, "team_lib/shared_columns.py", 'DT = {"dt": "string"}\n')
    text = file_text(small, EVENTS_REFERENCE)
    write_file(small, EVENTS_REFERENCE, text.replace(
        "from sqlglot_composer import Table\n",
        "import pathlib, sys\n"
        'sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "team_lib"))\n'
        "from shared_columns import DT\nfrom sqlglot_composer import Table\n").replace(
            "'dt': 'string'", "**DT"))
    path_before, modules_before = list(sys.path), set(sys.modules)
    said = refused(small, monkeypatch)
    assert "references/ops__job_events.py" in said
    assert "shared_columns" in said
    assert "building_blocks/" in said
    assert sys.path == path_before
    assert "shared_columns" not in set(sys.modules) - modules_before
    # The step it gives works.
    write_file(small, "building_blocks/shared_columns.py", 'DT = {"dt": "string"}\n')
    write_file(small, EVENTS_REFERENCE, text.replace(
        "from sqlglot_composer import Table\n",
        "from building_blocks.shared_columns import DT\nfrom sqlglot_composer import Table\n")
        .replace("'dt': 'string'", "**DT"))
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_the_upgrade_leaves_the_folder_python_works_in_as_it_was(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "team_lib/minutes_kept.py", "")
    change_cell(small, JOB_DAY, FIRST_DAY,
                f'{FIRST_DAY}import os\nos.chdir({str(small / "team_lib")!r})\n')
    upgrade(small, monkeypatch)
    assert Path(os.getcwd()) == small


@pytest.mark.parametrize("line", [
    'os.environ["RUN_DAY"] = "2026-09-24"', "set_load_limits(rows=5)"])
def test_what_one_tables_logic_sets_for_the_process_never_reaches_another(
        small: Path, monkeypatch: pytest.MonkeyPatch, line: str) -> None:
    # mart.team_day is built last of the old files, then again before mart.job_day's new one.
    change_cell(small, TEAM_DAY, FIRST_DAY, f"{FIRST_DAY}import os\n{line}\n")
    change_cell(small, JOB_DAY, FIRST_DAY, "import os\n"
                'FIRST_DAY = os.environ.get("RUN_DAY", "2026-09-20")\n')
    change_cell(small, JOB_DAY, "def preview():",
                "def newest():\n    return LATEST\n\n\ndef preview():")
    change_cell(small, JOB_DAY, "def create():", "LATEST = statement(\n"
                "    SELECT(job_events.job_id), FROM(job_events),\n"
                "    WHERE(at_least(job_events.dt, FIRST_DAY)))\n\n\ndef create():")
    said = upgrade(small, monkeypatch)
    assert upgrades.project_version(small) == "9.0"
    assert "wasn't" not in said
    assert "RUN_DAY" not in os.environ
    assert sqlglot_composer.set_load_limits() == {"rows": None}


# --- The Seed, the setup cell and Script tags -------------------------------------------------


def test_a_seed_the_logic_reads_stays_as_a_constant(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, 'SEED = {"dt": "2026-09-22"}\n')
    change_cell(small, JOB_DAY, "import job_day\n", "import SEED, job_day\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                'at_least(job_events.dt, SEED["dt"])')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-22'" in given_by(small, "mart.job_day")


@pytest.mark.parametrize("names", ["SEED, job_day", "*"])
def test_a_seed_another_tables_logic_reads_stays_too(
        small: Path, monkeypatch: pytest.MonkeyPatch, names: str) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, 'SEED = {"dt": "2026-09-22"}\n')
    change_cell(small, TEAM_DAY, "import job_day\n", f"import {names}\n")
    change_cell(small, TEAM_DAY, "at_least(job_day.dt, FIRST_DAY)",
                'at_least(job_day.dt, SEED["dt"])')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-22'" in given_by(small, "mart.team_day")


def test_a_seed_nothing_reads_goes(small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, "SEED = {}\n")
    upgrade(small, monkeypatch)
    assert "SEED" not in file_text(small, JOB_DAY_FILE)


def test_the_seed_an_older_convert_wrote_goes_with_its_imports(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, 'SEED = {"dt": {"from": "2026-09-01"}}\n')
    change_cell(small, JOB_DAY, "from references.mart__job_day import job_day\n",
                "from sqlglot_composer import UncheckedStatement, seed_copy  # for seed()\n"
                "from references.mart__job_day import job_day, SEED\n")
    change_cell(small, JOB_DAY, "def session_settings():",
                "def seed() -> UncheckedStatement:\n"
                '    """Copy the original\'s rows into this table once."""\n'
                '    return seed_copy(job_day, "old.job_day", SEED)\n\n\n'
                "def session_settings():")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    text = file_text(small, JOB_DAY_FILE)
    assert "seed" not in text.lower()
    assert "UncheckedStatement" not in text
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")
    kept = list((small / "admin/removed").rglob("mart__job_day.ipynb"))
    assert any("seed_copy" in path.read_text(encoding="utf-8") for path in kept)


def test_a_table_never_opens_the_connection_the_setup_cell_made(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # my_api.connect() raises, so a file that called it as it is imported would stop.
    change_cell(small, JOB_DAY, "def preview():",
                'def look(table):\n    return conn.query(f"SELECT * FROM {table}")\n\n\n'
                "def preview():")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    text = file_text(small, JOB_DAY_FILE)
    assert "my_api" not in text
    lines = text.splitlines()
    mark = lines[lines.index("def look(table):") - 1]
    assert mark.startswith("# UPGRADE 9.0:")
    assert "conn" in mark
    assert f"{JOB_DAY_FILE}, line" in checklist(small)


def test_a_function_or_a_value_written_out_in_the_setup_cell_still_comes_along(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, "connect(conn)\n",
                'connect(conn)\nEARLIEST = "2026-09-22"\n\n\n'
                "def earliest():\n    return EARLIEST\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, earliest())")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-22'" in given_by(small, "mart.job_day")
    assert "my_api" not in file_text(small, JOB_DAY_FILE)


@pytest.mark.parametrize("own_tags", ['{"owner": None, "tier": "gold"}', '["daily", "ops"]'])
def test_your_own_name_tags_in_the_logic_is_no_script_tags(
        small: Path, monkeypatch: pytest.MonkeyPatch, own_tags: str) -> None:
    change_cell(small, JOB_DAY, FIRST_DAY, f"{FIRST_DAY}TAGS = {own_tags}\n")
    upgrade(small, monkeypatch)
    text = file_text(small, JOB_DAY_FILE)
    assert f"TAGS = {own_tags}\n" in text
    assert "Decision" not in text


# --- Line ends --------------------------------------------------------------------------------


def test_a_logic_cell_with_windows_line_ends_upgrades(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cells = notebooks.read_cells(small / JOB_DAY)
    number = [text.startswith("# logic") for _, text in cells].index(True) + 1
    logic = cells[number - 1][1].replace(
        "def rows():", 'DAYS = 1 + \\\n    2\nNOTE = """one\ntwo"""\n\n\ndef rows():')
    notebooks.write_cell_text(small / JOB_DAY, number, logic.replace("\n", "\r\n"))
    upgrade(small, monkeypatch)
    text = (small / JOB_DAY_FILE).read_bytes().replace(b"\r\n", b"\n")
    assert b"\r" not in text
    assert b"DAYS = 1 + \\\n    2\nNOTE = \"\"\"one\ntwo\"\"\"\n" in text
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_pasted_line_separator_in_a_helper_cell_upgrades(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_cell(small, JOB_DAY,
             'def note():\n    """First\u2028then second."""\n    return 1\n\n\n'
             'DAY_ONE = "2026-09-21"\n\n\ndef first_day():\n    return DAY_ONE\n')
    change_cell(small, JOB_DAY, "def preview():",
                "def earliest():\n    return first_day()\n\n\ndef preview():")
    upgrade(small, monkeypatch)
    text = file_text(small, JOB_DAY_FILE)
    assert 'DAY_ONE = "2026-09-21"' in text
    assert "def first_day():\n    return DAY_ONE\n" in text


# --- What was broken before, and what 9 breaks ------------------------------------------------


THROUGH_THE_PROJECT = {
    "a load": 'JOB_DAY = project.load("mart.job_day")',
    "a load under another name": 'load = project.load\nJOB_DAY = load("mart.job_day")',
    "a load imported by name": 'from sqlglot_composer.project import load as read\n'
                               'JOB_DAY = read("mart.job_day")',
}


@pytest.mark.parametrize("where", ["the logic", "a Building block"])
@pytest.mark.parametrize("lines", THROUGH_THE_PROJECT.values(), ids=THROUGH_THE_PROJECT)
def test_a_table_that_loads_another_gives_what_it_gave_however_the_call_is_written(
        small: Path, monkeypatch: pytest.MonkeyPatch, lines: str, where: str) -> None:
    lines = "\n    ".join(["def first():", *lines.split("\n"), "return JOB_DAY.write()"])
    lines = ("from sqlglot_composer import project\n\n\n"
             'def jobs():\n    return project.table_reference("mart.job_day")\n\n\n'
             f"{lines}\n\n\n")
    if where == "a Building block":
        write_file(small, "building_blocks/loaded.py", lines)
        lines = "from building_blocks.loaded import first, jobs\n\n\n"
    change_cell(small, TEAM_DAY, "def write():", f"{lines}def write():")
    change_cell(small, TEAM_DAY, "FROM(job_day)", "FROM(jobs())")
    said = upgrade(small, monkeypatch)
    assert "didn't" not in said
    assert "wasn't" not in said
    assert "2 tables give the same Hive" in checklist(small)
    assert "FROM mart.job_day AS job_day" in given_by(small, "mart.team_day")
    assert "dt >= '2026-09-20'" in given_by(small, "mart.team_day", "first")


def test_a_project_action_9_has_no_function_for_is_refused_as_the_upgrades_own(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 8.10 had it, so the table worked before, whatever stops its old files on this Toolbox.
    change_cell(small, TEAM_DAY, "def rows():", "from sqlglot_composer import project\n"
                "GO_LIVE = project.promote\n\n\ndef rows():")
    said = refused(small, monkeypatch)
    assert "didn't work before" not in said
    assert "tables/mart/team_day.py" in said
    assert "Import the table from its file in tables/ and call its promote()" in said


@pytest.mark.parametrize("a_run_imports_it", [True, False])
def test_a_building_block_no_table_imports_stops_the_upgrade_only_where_a_run_does(
        small: Path, monkeypatch: pytest.MonkeyPatch, a_run_imports_it: bool) -> None:
    write_file(small, "building_blocks/reports.py", "import pathlib\n\n"
               "from sqlglot_composer import project\n\n"
               "GO_LIVE = project.promote\n")
    if a_run_imports_it:
        write_file(small, "scheduled_runs/daily/helper.py",
                   "from building_blocks.reports import GO_LIVE\n")
        said = refused(small, monkeypatch)
        assert "building_blocks/reports.py" in said
        assert "`GO_LIVE = project.promote`" in said
        return
    upgrade(small, monkeypatch)
    assert "Nothing names building_blocks/reports.py" in checklist(small)


def test_a_building_block_that_was_broken_before_stops_nothing(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/old.py", "import a_library_you_took_out\n")
    upgrade(small, monkeypatch)
    assert upgrades.project_version(small) == "9.0"


def test_a_building_block_may_import_your_own_names_from_warehouse_py(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/stamps.py",
               "from sqlglot_composer import at_least\n"
               "from warehouse import DEV_DATABASE, log_rows\n\n\n"
               'def recent(column):\n    day = "2026-09-20" if DEV_DATABASE == "mart" else ""\n'
               "    return at_least(column, day)\n\n\n"
               "def stamp(name):\n    return log_rows(name)\n")
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.stamps import recent\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)", "recent(job_events.dt)")
    said = upgrade(small, monkeypatch)
    assert "didn't work" not in said
    assert "wasn't" not in said
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_run_value_that_reads_the_warehouse_warns_of_nothing(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/run_days.py",
               "import datetime\n\nfrom sqlglot_composer import latest_partition\n"
               "from references.ops__job_events import job_events\n"
               "from warehouse import query\n"
               "\n\ndef run_day() -> datetime.date:\n"
               "    return latest_partition(job_events.dt, query)\n")
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.run_days import run_day\n"
                "RECENT = at_least(job_events.dt, run_value(run_day))\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)", "RECENT")
    with warnings.catch_warnings(record=True) as warned:
        warnings.simplefilter("always")
        said = upgrade(small, monkeypatch)
    assert [str(each.message) for each in warned if "run_day" in str(each.message)] == []
    assert "didn't work" not in said
    assert "wasn't" not in said


# --- The proof itself -------------------------------------------------------------------------


def with_a_fault(monkeypatch: pytest.MonkeyPatch, fault: Callable[[str], str]) -> None:
    """Have the Upgrade write mart.job_day's file with a fault in it, as one of its own."""
    write_table_text = upgrade_tables.table_text

    def faulty_text(reference: str, logic: str, name: str, *rest: object) -> str:
        text = write_table_text(reference, logic, name, *rest)
        return fault(text) if name == "mart.job_day" else text

    monkeypatch.setattr(upgrade_tables, "table_text", faulty_text)


def without_first_day(text: str) -> str:
    assert FIRST_DAY in text
    return text.replace(FIRST_DAY, "")


def with_two_lines_swapped(text: str) -> str:
    first, second = FIRST_DAY, 'FIRST_DAY = "2026-09-21"\n'
    assert first + second in text
    return text.replace(first + second, second + first)


def with_another_location(text: str) -> str:
    return text.replace("/data/team/mart.db/job_day", "/data/team/mart.db/job_days")


def without_session_settings(text: str) -> str:
    return text.replace("def session_settings():", "def other_settings():")


@pytest.mark.parametrize("fault, shown", [
    (without_first_day, ["write()", "FIRST_DAY"]),
    (with_two_lines_swapped, ["write()", "job_events.dt >= '2026-09-21'",
                              "job_events.dt >= '2026-09-20'"]),
    (with_another_location, ["create()", "/data/team/mart.db/job_days"]),
    (without_session_settings, ["session_settings()", "hive.exec.dynamic.partition"]),
])
def test_a_fault_of_the_upgrades_own_stops_it_and_shows_the_first_line_that_differs(
        small: Path, monkeypatch: pytest.MonkeyPatch, fault: Callable[[str], str],
        shown: list[str]) -> None:
    change_cell(small, JOB_DAY, FIRST_DAY, f'{FIRST_DAY}FIRST_DAY = "2026-09-21"\n'
                if fault is with_two_lines_swapped else FIRST_DAY)
    with_a_fault(monkeypatch, fault)
    said = refused(small, monkeypatch)
    assert "mart.job_day" in said
    for each in shown:
        assert each in said
    assert JOB_DAY in said
    assert upgrades.project_version(small) == "8.10"


def test_a_value_only_another_function_reads_is_held_too(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A Scheduled run may send a SELECT of the logic's own, which the Upgrade never calls.
    change_cell(small, JOB_DAY, "def preview():", "LAST_DAY = \"2026-09-24\"\n\n\n"
                "def late():\n    return at_most(job_events.dt, LAST_DAY)\n\n\ndef preview():")
    with_a_fault(monkeypatch, with_another_day("2026-09-24", "2026-09-23"))
    said = refused(small, monkeypatch)
    assert "mart.job_day" in said
    assert "LAST_DAY" in said


def with_another_day(old: str, new: str) -> Callable[[str], str]:
    """A fault that writes `new` where the file should hold `old`."""
    def change(text: str) -> str:
        assert old in text
        return text.replace(old, new)

    return change


def test_a_value_that_moves_of_itself_is_said_not_to_be_compared(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # As the time of day does, but the same in each run of the test: how often it was asked.
    asked = small.parent / "asked.txt"
    asked.write_text("", encoding="utf-8")
    change_cell(small, JOB_DAY, FIRST_DAY, (
        f"{FIRST_DAY}import pathlib\nASKED = pathlib.Path({str(asked)!r})\n\n\n"
        "def times_asked():\n    ASKED.write_text(ASKED.read_text() + 'x')\n"
        "    return str(len(ASKED.read_text()))\n"))
    change_cell(small, JOB_DAY, 'AS(sum_of(job_events.minutes), "minutes")',
                'AS(sum_of(job_events.minutes, where=not_equals(job_events.dt, '
                'times_asked())), "minutes")')
    said = " ".join(upgrade(small, monkeypatch).split())
    assert upgrades.project_version(small) == "9.0"
    assert "mart.job_day's write() wasn't compared" in said
    assert "mart.team_day's" not in said
    assert "mart.job_day's write() wasn't compared" in checklist(small)


def test_a_write_that_asks_the_warehouse_is_said_not_to_be_compared(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, FIRST_DAY, "from warehouse import query\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, latest_partition(job_events.dt, query))")
    said = " ".join(upgrade(small, monkeypatch).split())
    assert upgrades.project_version(small) == "9.0"
    assert "mart.job_day's write() wasn't compared" in said
    assert "warehouse" in said


def test_the_day_is_held_still_while_the_two_are_built(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    days = iter([datetime.datetime(2026, 9, 24, 23, 59, tzinfo=datetime.timezone.utc)
                 + datetime.timedelta(days=n) for n in range(1000)])
    conditions = toolbox_module("conditions")
    change_cell(small, JOB_DAY, FIRST_DAY, "FIRST_DAY = today()\n")
    monkeypatch.setattr(conditions, "utc_now", days.__next__)
    said = upgrade(small, monkeypatch)
    assert upgrades.project_version(small) == "9.0"
    assert "wasn't compared" not in said


def test_the_checklist_says_how_many_tables_gave_the_hive_they_gave(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrade(small, monkeypatch)
    assert "from its new one: 2 tables give the same Hive" in checklist(small)
