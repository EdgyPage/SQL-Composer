"""A Scheduled run made before 9 runs in 9 as it was (toolbox-9-build ticket 84; ADR 0022).

Each test makes a small Project in 8.10's layout, upgrades it, then runs its notebooks cell by
cell from their own folders, as a scheduler does, and reads the Hive they sent. The Upgrade may
change two things in a run: an import from references/, as that folder goes, and a line added
under the Toolbox's star import, for a name of the user's that 9's gives too, which
test_upgrade_keeps_each_tables_hive.py tests. What else it finds gets a box in the checklist.
"""

from __future__ import annotations

import errno
import json
import os
import re
import shutil
import sys
import textwrap
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple
from unittest import mock

import how_to_page
import notebook_runner
import pytest
import snapshot_recorder
from conftest import project_on_the_path

import sqlglot_composer
from sqlglot_composer import (
    Project, notebooks, project, project_log, unchecked_hive, upgrade_runs, upgrades,
)
from sqlglot_composer import older_calls
from sqlglot_composer.lineage import graph

PROJECT_MODULES = ("tables", "references", "building_blocks", "warehouse", "helper")

# --- A small Project of 8.10 ------------------------------------------------------------------

ORDERS = '''"""raw.orders - one row per order."""
from sqlglot_composer import Table

orders = Table("raw.orders", columns={"shop_id": "bigint", "dt": "string"},
               partitioned_by=["dt"], key=["shop_id"])
big_shop = orders.shop_id
'''


def reference_of(name: str, partition: str = "") -> str:
    """A Saved table's Table reference, as 8.10 kept it in references/."""
    table = name.split(".")[1]
    columns = '{"shop_id": "bigint", "dt": "string"}'
    return (f'"""{name} - one row per shop."""\nfrom sqlglot_composer import Table\n\n'
            f'{table} = Table("{name}", columns={columns},{partition}\n'
            f'    key=["shop_id"], location="/data/{table}")\nKIND = "rebuilt"\n')


def logic_of(name: str, reads: str, day: str) -> str:
    """A Table notebook's # logic cell: `day` is worked out at its top, as 8.10's Template had
    its READS."""
    table, read = name.split(".")[1], reads.split(".")[1]
    return f'''# logic
import os
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Statement, create_table, equals, statement,
)
from references.{name.replace(".", "__")} import {table}
from references.{reads.replace(".", "__")} import {read}

DAY = {day}


def create() -> Statement:
    return create_table({table}, may_exist=True)


def rows(day: str) -> list:
    return [SELECT({read}.shop_id, {read}.dt), FROM({read}), WHERE(equals({read}.dt, day))]


def write() -> Statement:
    return statement(INSERT_OVERWRITE({table}), *rows(DAY))


def write_days(day: str) -> Statement:
    return statement(INSERT_OVERWRITE({table}), *rows(day))


def shops() -> Statement:
    return statement(*rows(DAY))
'''


WAREHOUSE = '''"""warehouse - what a run sends goes in sent.txt."""
from pathlib import Path

import pandas as pd

SENT = Path(__file__).with_name("sent.txt")


def query(hive: str) -> pd.DataFrame:
    execute(hive)
    return pd.DataFrame({"shop_id": [1], "dt": ["2026-09-24"]})


def execute(hive: str) -> None:
    with SENT.open("a", encoding="utf-8") as sent:
        sent.write(" ".join(hive.split()) + chr(10))
'''
A_DAY = 'os.environ.get("RUN_DAY", "2026-09-24")'
SETUP = '''import pathlib
import sys
sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))

from sqlglot_composer import Statement, project, run_execute, run_query, statement
from warehouse import execute, query
'''
PARAMETERS = '# parameters\nSTART_FROM: str = ""\n'
BUILD = "built = project.build_run(statements, run_values={}, leave_out=[])\n"
RUN = "results = built.run(query, execute)\n"


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _add_table(root: Path, name: str, reads: str, day: str = A_DAY, partition: str = ""
               ) -> None:
    stem = name.replace(".", "__")
    _write(root, f"references/{stem}.py", reference_of(name, partition))
    notebook = root / f"tables/{stem}/{stem}.ipynb"
    notebook.parent.mkdir(parents=True, exist_ok=True)
    notebooks.write_notebook(notebook, [("code", logic_of(name, reads, day))])


@pytest.fixture
def old(tmp_path: Path) -> Path:
    """A Project as 8.10 left it, for one test."""
    return _old_project(tmp_path)


def _old_project(folder: Path) -> Path:
    """A Project as 8.10 left it: mart.daily reads raw.orders, mart.totals reads mart.daily, and
    mart.by_hand, a folder someone copied in and never registered, reads mart.daily too."""
    root = folder / "project"
    _write(root, "references/raw__orders.py", ORDERS)
    _add_table(root, "mart.daily", "raw.orders")
    _add_table(root, "mart.totals", "mart.daily", '"2026-09-24"')
    _add_table(root, "mart.by_hand", "mart.daily", '"2026-09-24"')
    for database, tables in (("raw", ["orders"]), ("mart", ["by_hand", "daily", "totals"])):
        imports = "\n".join(f"from references.{database}__{t} import {t}" for t in tables)
        title = f'"""{database} - a Database: written by the Project actions, never by hand.\n'
        _write(root, f"references/{database}.py",
               f'{title}"""\n{imports}\n__all__ = {json.dumps(tables)}\n')
    listed = ["reference,raw.orders", "reference,mart.daily", "reference,mart.totals",
              "table_folder,mart.daily", "table_folder,mart.totals"]
    _write(root, "admin/registry.csv", "kind,table,created_at,removed_at\n" + "".join(
        f"{row},2026-09-25 06:00:00,\n" for row in listed))
    _write(root, "admin/project_version.txt", "8.10\n")
    _write(root, "admin/databases.py",
           'DEV = {"database": "mart"}\nPROD = {"database": "prod"}\n')
    _write(root, "warehouse.py", WAREHOUSE)
    (root / "building_blocks").mkdir()
    return root


def _add_run(root: Path, name: str, *cells: str) -> Path:
    """A Scheduled run's notebook, at scheduled_runs/<name>/<name>.ipynb."""
    notebook = root / f"scheduled_runs/{name}/{name}.ipynb"
    notebook.parent.mkdir(parents=True, exist_ok=True)
    notebooks.write_notebook(notebook, [("code", cell) for cell in cells])
    return notebook


def _upgrade(root: Path) -> str:
    """Upgrade the Project to 9.0; the checklist it wrote."""
    with project_on_the_path(root.parent, PROJECT_MODULES), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        Project(root).upgrade()
    return (root / "admin/upgrade_9.0.md").read_text(encoding="utf-8")


def _boxes(checklist: str) -> list[str]:
    return [line.removeprefix("- [ ] ") for line in checklist.splitlines()
            if line.startswith("- [ ] ")]


def _boxes_of_runs(checklist: str) -> list[str]:
    return [box for box in _boxes(checklist) if box.startswith("scheduled_runs/")]


def _sent_by(notebook: Path, root: Path, monkeypatch: pytest.MonkeyPatch,
             folder: Path | None = None) -> list[str]:
    """Run a notebook's cells from its own folder, or `folder`: each Statement sent. What a cell
    sets in os.environ, such as RUN_DAY, goes with it."""
    (root / "sent.txt").unlink(missing_ok=True)
    folder = folder or notebook.parent
    with monkeypatch.context() as here, project_on_the_path(folder, PROJECT_MODULES), (
            mock.patch.dict(os.environ)):
        here.chdir(folder)
        here.setattr(sys, "path", list(sys.path))
        names: dict[str, object] = {"__name__": "__main__"}
        for cell in notebook_runner.code_cells(notebook):
            notebook_runner.run_cell(upgrades.without_magics(cell), names)
        sys.path.insert(0, str(folder))  # what leaves the block takes one out
    if not (root / "sent.txt").is_file():
        return []
    return (root / "sent.txt").read_text(encoding="utf-8").splitlines()


def _writes(sent: list[str]) -> list[tuple[str, str]]:
    """The table each INSERT writes, and the day it reads."""
    found = [re.match(r"INSERT OVERWRITE TABLE (\S+) .*= '([^']+)'$", line) for line in sent]
    return [(match[1], match[2]) for match in found if match]


# --- A run's calls work as they were ----------------------------------------------------------

LOOP = '''import os
for day in ["2026-09-20", "2026-09-21"]:
    os.environ["RUN_DAY"] = day
    {}
'''
DAILY = 'run_execute(project.load("mart.daily").write(), execute)'
RUNS = {
    "loop": LOOP.format(DAILY),
    "function": f"def run_all():\n    {DAILY}\n\n\n" + LOOP.format("run_all()"),
    "a name worked out": 'DB = "mart"\n' + LOOP.format(
        'run_execute(project.load(f"{DB}.daily").write(), execute)'),
    "an attribute": "class Job:\n    given = project\n\n\n"
    + LOOP.format('run_execute(Job.given.load("mart.daily").write(), execute)'),
    "a parameter called project": 'def one(project):\n'
    f"    {DAILY}\n\n\n" + LOOP.format("one(project)"),
    "a load kept under another name": "fetch = project.load\n"
    + LOOP.format('run_execute(fetch("mart.daily").write(), execute)'),
    "load from the module": "from sqlglot_composer.project import load\n"
    + LOOP.format('run_execute(load("mart.daily").write(), execute)'),
}


@pytest.mark.parametrize("cell", RUNS.values(), ids=RUNS)
def test_each_load_works_out_its_tables_day_again_and_the_run_is_left_as_it_was(
        old: Path, monkeypatch: pytest.MonkeyPatch, cell: str) -> None:
    monkeypatch.setenv("RUN_DAY", "2026-09-01")  # put back once the test ends
    notebook = _add_run(old, "daily", SETUP, cell)
    before = notebook.read_bytes()

    checklist = _upgrade(old)

    assert notebook.read_bytes() == before
    assert _boxes_of_runs(checklist) == []
    sent = _sent_by(notebook, old, monkeypatch)
    assert _writes(sent) == [("mart.daily", "2026-09-20"), ("mart.daily", "2026-09-21")]


def test_a_building_block_that_loads_a_table_loads_it_at_each_call(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RUN_DAY", "2026-09-01")
    block = _write(old, "building_blocks/daily.py", (
        "from sqlglot_composer import project, run_execute\n\n\n"
        "def write_daily(execute):\n    " + DAILY + "\n"))
    before = block.read_bytes()
    run = _add_run(old, "daily", SETUP + "from building_blocks.daily import write_daily\n",
                   LOOP.format("write_daily(execute)"))
    _upgrade(old)

    assert block.read_bytes() == before
    assert _writes(_sent_by(run, old, monkeypatch)) == [
        ("mart.daily", "2026-09-20"), ("mart.daily", "2026-09-21")]


def test_a_table_loaded_inside_a_loaded_function_is_read_again_too(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RUN_DAY", "2026-09-01")
    notebook = old / "tables/mart__totals/mart__totals.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    logic = logic.replace("    return statement(INSERT_OVERWRITE(totals), *rows(DAY))", (
        "    from sqlglot_composer import project\n"
        '    first = project.load("mart.daily").first_day()\n'
        "    return statement(INSERT_OVERWRITE(totals), *rows(first))"))
    notebooks.write_cell_text(notebook, 1, logic)
    daily = old / "tables/mart__daily/mart__daily.ipynb"
    with_first_day = notebooks.read_cells(daily)[0][1] + (
        "\n\ndef first_day() -> str:\n    return DAY\n")
    notebooks.write_cell_text(daily, 1, with_first_day)
    run = _add_run(old, "daily", SETUP, LOOP.format(
        'run_execute(project.load("mart.totals").write(), execute)'))
    _upgrade(old)

    assert _writes(_sent_by(run, old, monkeypatch)) == [
        ("mart.totals", "2026-09-20"), ("mart.totals", "2026-09-21")]


def test_load_gives_a_tables_functions_by_name_and_refuses_a_source_table(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _upgrade(old)
    monkeypatch.chdir(old)
    with project_on_the_path(old, PROJECT_MODULES):
        daily = project.load("mart.daily")
        assert repr(daily) == ("The logic of mart.daily: create, rows, write, write_days, "
                               "shops.")
        assert "2026-09-20" in sqlglot_composer.to_hive(daily.write_days("2026-09-20"))
        with pytest.raises(ValueError, match=r"tables/raw/orders.py defines no write\(\)"):
            project.load("raw.orders")
        assert project.table_reference("raw.orders").shop_id is not None
        assert project.database_settings("mart") == {"database": "mart"}
        assert repr(project.run_tables(tables=["mart.daily"])).startswith("Printed 1 write")


def test_the_projects_other_calls_are_the_projects_own(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _upgrade(old)
    monkeypatch.chdir(old / "admin")
    with project_on_the_path(old, PROJECT_MODULES), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        opened = Project(old)
        assert repr(project.check()) == repr(opened.check())
        asked: list[str] = []
        project.check(query=asked.append)
        assert any("raw.orders" in hive for hive in asked)
        assert "tables/reference_sheet.csv" in repr(project.refresh_reference_sheet())
        assert "Lineage state" in repr(project.record_lineage_state())
        project.collate_run_logs()
        assert (old / "admin/run_log.csv").is_file()
        assert "admin/lineage/" in repr(project.export_project_lineage())
        assert "admin/lineage/" in repr(project.export_lineage_difference(
            since="2026-09-01", tables="mart.daily"))
        sent: list[str] = []
        project.run_tables(tables=["mart.totals", "mart.daily"], execute=sent.append)
        assert [table for table, _ in _writes([" ".join(hive.split()) for hive in sent])] == [
            "mart.daily", "mart.totals"]


def test_an_older_call_finds_the_project_of_the_file_that_makes_it(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(old, "building_blocks/daily.py",
           'from sqlglot_composer import project\n\ndaily = project.load("mart.daily")\n')
    _upgrade(old)
    monkeypatch.chdir(old.parent)
    with project_on_the_path(old, PROJECT_MODULES):
        from building_blocks.daily import daily

        assert daily.write() is not None


def test_an_older_call_outside_a_project_names_the_files_a_project_is_known_by(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="admin/log.csv or admin/project_version.txt"):
        project.load("mart.daily")


@pytest.mark.parametrize("given", [
    '[project.load("mart.daily").shops(), project.load("mart.totals").write()]',
    '{"shops": project.load("mart.daily").shops(), "t": project.load("mart.totals").write()}',
], ids=["list", "dict"])
def test_build_run_adds_the_writes_and_names_the_rows_as_before(
        old: Path, monkeypatch: pytest.MonkeyPatch, given: str) -> None:
    monkeypatch.delenv("RUN_DAY", raising=False)
    run = _add_run(old, "daily", PARAMETERS, SETUP, f"def statements():\n    return {given}\n",
                   BUILD, RUN + 'assert len(results["shops"]) == 1\n')
    _upgrade(old)

    sent = _sent_by(run, old, monkeypatch)
    assert _writes(sent) == [("mart.daily", "2026-09-24"), ("mart.totals", "2026-09-24")]


def test_a_run_finds_the_project_from_the_folder_it_is_in(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from_the_top = SETUP.replace("pathlib.Path.cwd().parents[1]", "pathlib.Path.cwd()")
    chdir = 'import os\nos.chdir("scheduled_runs/top")\n'
    statements = 'def statements():\n    return [project.load("mart.daily").write()]\n'
    top = _add_run(old, "top", PARAMETERS, from_the_top, chdir, statements, BUILD, RUN)
    draw = "print(project.export_project_lineage())\n"
    deep = _add_run(old, "deep", SETUP.replace("parents[1]", "parents[2]"), draw)
    (deep.parent / "further").mkdir()
    deep = deep.rename(deep.parent / "further/deep.ipynb")
    _upgrade(old)

    assert len(_writes(_sent_by(top, old, monkeypatch, folder=old))) == 1
    _sent_by(deep, old, monkeypatch)
    assert list((old / "admin/lineage").glob("*project.html"))
    assert not (old / "scheduled_runs/admin").exists()


def test_run_tables_writes_each_registered_table_before_its_readers(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    monkeypatch.delenv("RUN_DAY", raising=False)
    run = _add_run(old, "all", SETUP, "project.run_tables()\n",
                   "project.run_tables(execute=execute)\n",
                   'project.run_tables(tables="mart.by_hand", execute=execute)\n')
    _upgrade(old)

    sent = _writes(_sent_by(run, old, monkeypatch))
    # By name, a table the registry didn't list is written, as it was.
    assert [table for table, _ in sent] == ["mart.daily", "mart.totals", "mart.by_hand"]
    assert "-- 2 of 2: mart.totals" in capsys.readouterr().out


def test_names_a_run_imports_from_the_toolbox_still_import(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = _add_run(old, "names", SETUP + (
        "from sqlglot_composer import export_hive, seed_copy\n"
        "from sqlglot_composer.refusals import GuardRefused\n"
        "import sqlglot_composer.conditions\n"
        "sqlglot_composer.conditions.today()\n"),
        'weekly = project.load("mart.daily").write()\nexport_hive(weekly)\n')
    checklist = _upgrade(old)

    _sent_by(run, old, monkeypatch)
    # Here the cells are code Python can't place in a file, so it is the folder worked in.
    assert (run.parent / "weekly.hql").read_text("utf-8").startswith("INSERT OVERWRITE")
    [box] = _boxes_of_runs(checklist)
    assert box.startswith("scheduled_runs/names/names.ipynb, cell 1, line 7: seed_copy: it is "
                          "refused when called")
    with pytest.raises(ValueError, match="isn't in Toolbox 9"):
        sqlglot_composer.seed_copy(None, "ops.old")


# --- What a run reads and never wrote ---------------------------------------------------------


def test_a_table_the_registry_didnt_list_is_read_and_not_written(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = _add_run(old, "report", PARAMETERS, SETUP + (
        "from sqlglot_composer import FROM, SELECT\n"
        "from references.mart__by_hand import by_hand\n"),
        'def statements():\n    return {"rows": statement(SELECT(by_hand.shop_id), '
        "FROM(by_hand))}\n", BUILD, RUN)
    checklist = _upgrade(old)

    assert "3 tables give the same Hive" in checklist
    assert len(_sent_by(run, old, monkeypatch)) == 1
    [box] = _boxes(checklist)
    assert box.startswith("tables/mart/by_hand.py: 8.x's registry didn't list mart.by_hand")
    file = old / "tables/mart/by_hand.py"
    text = file.read_text(encoding="utf-8")
    assert text.endswith("WRITTEN_BY_RUNS = False\n")
    assert "WRITTEN_BY_RUNS" not in (old / "tables/mart/daily.py").read_text(encoding="utf-8")

    file.write_text(text.replace("WRITTEN_BY_RUNS = False\n", ""), encoding="utf-8")
    written = _writes(_sent_by(run, old, monkeypatch))
    assert [table for table, _ in written] == ["mart.daily", "mart.by_hand"]


def test_an_admin_statement_is_sent_in_its_place(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _add_table(old, "mart.kept", "raw.orders", partition=' partitioned_by=["dt"],')
    with (old / "admin/registry.csv").open("a", encoding="utf-8") as registry:
        registry.write("table_folder,mart.kept,2026-09-25 06:00:00,\n")
    drop = 'admin.drop_partitions(kept, where=equals(kept.dt, "2026-08-01"))'
    run = _add_run(old, "kept", PARAMETERS, SETUP + (
        "from sqlglot_composer import admin, equals\n"
        "from references.mart__kept import kept\n"),
        f'def statements():\n    return {{"old": {drop}, '
        '"new": project.load("mart.kept").write()}\n', BUILD, RUN)
    _upgrade(old)

    sent = [line for line in _sent_by(run, old, monkeypatch) if not line.startswith("SET ")]
    assert "DROP IF EXISTS PARTITION" in sent[0]
    assert sent[1].startswith("INSERT OVERWRITE TABLE mart.kept")


RAW_VARIABLE = '''    from sqlglot_composer import unchecked_hive
    return unchecked_hive(
        "INSERT OVERWRITE TABLE mart.daily SELECT * FROM raw.orders "
        "WHERE dt = '${hivevar:run_dt}'")
'''


def _give_daily_a_variable(root: Path) -> None:
    notebook = root / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "    return statement(INSERT_OVERWRITE(daily), *rows(DAY))\n", RAW_VARIABLE))


def test_a_run_that_sets_its_own_variable_still_builds_with_a_warning(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    _give_daily_a_variable(old)
    run = _add_run(old, "daily", PARAMETERS, SETUP, 'execute("SET hivevar:run_dt=2026-09-23")',
                   'def statements():\n    return [project.load("mart.totals").write()]\n',
                   BUILD, RUN)
    _upgrade(old)

    sent = _sent_by(run, old, monkeypatch)
    assert sent[0] == "SET hivevar:run_dt=2026-09-23"
    assert "${hivevar:run_dt}" in sent[1]
    printed = capsys.readouterr().out
    assert "Warning for mart.daily. Nothing sets ${hivevar:run_dt}" in printed


def test_hivevars_sets_a_variable_the_hive_holds_by_hand_and_the_refusal_says_so(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _give_daily_a_variable(old)
    _upgrade(old)
    statements = ("from tables.mart.totals import totals\n\n\n"
                  'def statements():\n    return {"t": totals.logic.write()}\n')
    setup = SETUP + ('from sqlglot_composer import Project\nproject = Project("../..")\n')
    call = 'built = project.build_run(statements, hivevars={"run_dt": "2026-09-23"})\n'
    given = _add_run(old, "given", PARAMETERS, setup, statements, call, RUN)
    refused = _add_run(old, "refused", PARAMETERS, setup, statements, BUILD, RUN)

    sent = _sent_by(given, old, monkeypatch)
    assert sent[0] == "SET hivevar:run_dt=2026-09-23"
    assert sent[1].endswith("WHERE dt = '${hivevar:run_dt}'")
    with pytest.raises(ValueError, match=r'hivevars=\{"run_dt": RUN_DATE\} in its project'):
        _sent_by(refused, old, monkeypatch)


# --- The order a run made before 9 sends (ticket 88) ------------------------------------------


class Kept(NamedTuple):
    """What a run's statements() gives, in a list: a query kept as Hive, or the name of a table
    whose write() it loads. Then the start of each Statement in the order 8.10 sent them, found
    by running it on 8.10 itself; the two tables that 9, which reads every table a query names,
    sends in another order or adds a write for; and whether 9 finds a loop in them."""

    given: list[str]
    sent: list[str]
    tables: tuple[str, str]
    is_a_loop_in_9: bool = False


REPORT = ("INSERT OVERWRITE TABLE mart.report SELECT o.shop_id, d.dt "
          "FROM raw.orders o, mart.daily d WHERE o.shop_id = d.shop_id")
KEPT = {
    "comma": Kept([REPORT], ["INSERT OVERWRITE TABLE mart.report"],
                  ("mart.report", "mart.daily")),
    "comma, its table written after it": Kept(
        [REPORT, "mart.daily"],
        ["INSERT OVERWRITE TABLE mart.report", "INSERT OVERWRITE TABLE mart.daily"],
        ("mart.report", "mart.daily")),
    "merge from a table": Kept(
        ["MERGE INTO mart.report r USING mart.daily d ON r.shop_id = d.shop_id "
         "WHEN NOT MATCHED THEN INSERT VALUES (d.shop_id, d.dt)"],
        ["MERGE INTO mart.report"], ("mart.report", "mart.daily")),
    "merge into a table": Kept(
        ["MERGE INTO mart.daily d USING raw.orders o ON d.shop_id = o.shop_id "
         "WHEN NOT MATCHED THEN INSERT VALUES (o.shop_id, o.dt)", "mart.totals"],
        ["MERGE INTO mart.daily", "INSERT OVERWRITE TABLE mart.daily",
         "INSERT OVERWRITE TABLE mart.totals"], ("mart.daily", "mart.totals")),
    "view": Kept(
        ["CREATE OR REPLACE VIEW mart.latest AS SELECT shop_id FROM mart.daily",
         "INSERT OVERWRITE TABLE mart.names SELECT shop_id FROM mart.latest"],
        ["INSERT OVERWRITE TABLE mart.names", "INSERT OVERWRITE TABLE mart.daily",
         "CREATE OR REPLACE VIEW mart.latest"], ("mart.latest", "mart.names")),
    "view of the table it fills": Kept(
        ["CREATE OR REPLACE VIEW mart.latest AS SELECT shop_id FROM mart.shops",
         "INSERT OVERWRITE TABLE mart.shops SELECT shop_id FROM mart.latest"],
        ["INSERT OVERWRITE TABLE mart.shops", "CREATE OR REPLACE VIEW mart.latest"],
        ("mart.latest", "mart.shops"), is_a_loop_in_9=True),
    "two that read each other": Kept(
        ["INSERT OVERWRITE TABLE mart.big SELECT o.shop_id FROM raw.orders o, mart.small s "
         "WHERE o.shop_id = s.shop_id",
         "INSERT OVERWRITE TABLE mart.small SELECT o.shop_id FROM raw.orders o, mart.big b "
         "WHERE o.shop_id = b.shop_id"],
        ["INSERT OVERWRITE TABLE mart.big", "INSERT OVERWRITE TABLE mart.small"],
        ("mart.big", "mart.small"), is_a_loop_in_9=True),
    "staging table emptied": Kept(
        ["INSERT INTO mart.staging SELECT shop_id FROM raw.orders",
         "INSERT OVERWRITE TABLE mart.names SELECT shop_id FROM mart.staging",
         "TRUNCATE TABLE mart.staging"],
        ["INSERT INTO mart.staging", "TRUNCATE TABLE mart.staging",
         "INSERT OVERWRITE TABLE mart.names"], ("mart.staging", "mart.names")),
}
# 9 reads mart.staging, listed after a comma, and 8.10 didn't: the order is the same.
IN_ONE_ORDER = [
    "INSERT OVERWRITE TABLE mart.staging SELECT shop_id FROM raw.orders",
    "INSERT OVERWRITE TABLE mart.names SELECT o.shop_id FROM raw.orders o, mart.staging s "
    "WHERE o.shop_id = s.shop_id",
]


def _gives(given: list[str]) -> str:
    """A cell whose statements() gives each query by hand and each named table's write()."""
    items = [f"unchecked_hive({each!r})" if " " in each else f"project.load({each!r}).write()"
             for each in given]
    return ("from sqlglot_composer import unchecked_hive\n\n\n"
            f"def statements():\n    return [{', '.join(items)}]\n")


def _starts(sent: list[str]) -> list[str]:
    """What each Statement sent does, and to which table: INSERT OVERWRITE TABLE mart.daily."""
    return [re.match(r"SET \S+|.*?\bmart\.\w+", line)[0] for line in sent]


def _said_of_9(printed: str) -> list[str]:
    """Each line a run printed on what a run made in 9 would do."""
    return [line for line in printed.splitlines() if "run made in 9" in line]


@pytest.fixture(scope="module")
def kept(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One upgraded Project with a run for each of KEPT, by its place there, made once as the
    tests only run them."""
    root = _old_project(tmp_path_factory.mktemp("kept"))
    for number, each in enumerate(KEPT.values()):
        _add_run(root, f"kept_{number}", PARAMETERS, SETUP, _gives(each.given), BUILD, RUN)
    _add_run(root, "in_one_order", PARAMETERS, SETUP, _gives(IN_ONE_ORDER), BUILD, RUN)
    _upgrade(root)
    return root


def _run_of(kept: Path, name: str) -> Path:
    number = list(KEPT).index(name)
    return kept / f"scheduled_runs/kept_{number}/kept_{number}.ipynb"


@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
@pytest.mark.parametrize("name", KEPT)
def test_a_run_with_a_query_kept_as_hive_sends_what_8_10_sent_in_its_order(
        kept: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    sent = _sent_by(_run_of(kept, name), kept, monkeypatch)
    assert _starts(sent) == KEPT[name].sent
    assert {each for each in KEPT[name].given if " " in each} <= set(sent)


@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
@pytest.mark.parametrize("name", KEPT)
def test_a_run_says_in_one_line_what_a_run_made_in_9_would_do(
        kept: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        name: str) -> None:
    _sent_by(_run_of(kept, name), kept, monkeypatch)
    said = _said_of_9(capsys.readouterr().out)
    assert len(said) == 1
    assert all(table in said[0] for table in KEPT[name].tables)
    if KEPT[name].is_a_loop_in_9:
        assert "loop" in said[0]


def test_a_run_says_nothing_of_9_where_9_would_send_the_same(
        kept: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    run = kept / "scheduled_runs/in_one_order/in_one_order.ipynb"
    assert _sent_by(run, kept, monkeypatch) == IN_ONE_ORDER
    assert _said_of_9(capsys.readouterr().out) == []


def test_the_line_on_9_lists_every_table_one_query_writes() -> None:
    filled = unchecked_hive(
        "FROM (SELECT o.shop_id FROM raw.orders o, mart.daily d WHERE o.shop_id = d.shop_id) t "
        "INSERT OVERWRITE TABLE mart.a SELECT t.shop_id "
        "INSERT OVERWRITE TABLE mart.b SELECT t.shop_id "
        "INSERT OVERWRITE TABLE mart.c SELECT t.shop_id")
    daily = unchecked_hive("INSERT OVERWRITE TABLE mart.daily SELECT shop_id FROM raw.orders")
    note = graph.kept_order_note([(filled, "Statement 1"), (daily, "Statement 2")], ["", ""])
    assert "(mart.a, mart.b and mart.c) before 2 of 2 (mart.daily)" in note
    assert "because mart.a, mart.b and mart.c read mart.daily" in note


def test_a_run_goes_on_where_the_table_only_9_would_read_cant_be_imported(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    """8.10 never read mart.daily's logic for a table listed after a comma."""
    run = _add_run(old, "comma", PARAMETERS, SETUP, _gives([REPORT]), BUILD, RUN)
    _upgrade(old)
    (old / "tables/mart/daily.py").write_text("half a line of (\n", encoding="utf-8")

    assert _sent_by(run, old, monkeypatch) == [REPORT]
    assert _said_of_9(capsys.readouterr().out) == []


def test_a_tables_session_settings_go_before_the_write_8_10_sent_them_before(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """8.10 didn't know the MERGE for a write of mart.daily, so its settings went after it,
    before the write that 8.10 added."""
    notebook = old / "tables/mart__daily/mart__daily.ipynb"
    notebooks.write_cell_text(notebook, 1, notebooks.read_cells(notebook)[0][1] + (
        "\n\ndef session_settings():\n    from sqlglot_composer import hive_settings\n"
        '    return hive_settings("dynamic_partitions")\n'))
    run = _add_run(old, "merge", PARAMETERS, SETUP, _gives(KEPT["merge into a table"].given),
                   BUILD, RUN)
    _upgrade(old)

    assert _starts(_sent_by(run, old, monkeypatch)) == [
        "MERGE INTO mart.daily", "SET hive.exec.dynamic.partition=true",
        "SET hive.exec.dynamic.partition.mode=nonstrict", "INSERT OVERWRITE TABLE mart.daily",
        "INSERT OVERWRITE TABLE mart.totals"]


def _add_table_by_hand(root: Path, name: str, *gives: str) -> None:
    """A table the registry lists last, whose write() gives Hive written by hand."""
    _add_table(root, name, "raw.orders")
    stem = name.replace(".", "__")
    notebook = root / f"tables/{stem}/{stem}.ipynb"
    items = ", ".join(f"unchecked_hive({each!r})" for each in gives)
    notebooks.write_cell_text(notebook, 1, notebooks.read_cells(notebook)[0][1] + (
        "\n\ndef write():\n    from sqlglot_composer import unchecked_hive\n"
        f"    return [{items}]\n"))
    with (root / "admin/registry.csv").open("a", encoding="utf-8") as registry:
        registry.write(f"reference,{name},2026-09-25 06:00:00,\n"
                       f"table_folder,{name},2026-09-25 06:00:00,\n")


LISTS_TOTALS = ("INSERT OVERWRITE TABLE mart.report SELECT o.shop_id, t.dt "
                "FROM raw.orders o, mart.totals t WHERE o.shop_id = t.shop_id")


def test_run_tables_keeps_the_order_8_10_sent_and_says_what_9_would_do(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    _add_table_by_hand(old, "mart.report", LISTS_TOTALS)
    tables = ["mart.report", "mart.totals", "mart.daily"]
    run = _add_run(old, "all", SETUP,
                   f"project.run_tables(tables={tables!r}, execute=execute)\n")
    _upgrade(old)

    assert _starts(_sent_by(run, old, monkeypatch)) == [
        "INSERT OVERWRITE TABLE mart.report", "INSERT OVERWRITE TABLE mart.daily",
        "INSERT OVERWRITE TABLE mart.totals"]
    said = _said_of_9(capsys.readouterr().out)
    assert len(said) == 1
    assert "mart.report" in said[0] and "mart.totals" in said[0]


def test_run_tables_of_every_table_sends_a_reader_after_the_table_8_10_sent_before_it(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """8.10 took them as the registry listed them, mart.report last. 9 lists them by name, so
    the older reading alone would send mart.report before the table it reads."""
    _add_table_by_hand(old, "mart.report", LISTS_TOTALS)
    run = _add_run(old, "all", SETUP, "project.run_tables(execute=execute)\n")
    _upgrade(old)

    assert _starts(_sent_by(run, old, monkeypatch)) == [
        "INSERT OVERWRITE TABLE mart.daily", "INSERT OVERWRITE TABLE mart.totals",
        "INSERT OVERWRITE TABLE mart.report"]


def test_run_tables_of_every_table_sends_two_that_9_would_refuse_as_a_loop(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    for name, other in (("mart.big", "mart.small"), ("mart.small", "mart.big")):
        _add_table_by_hand(old, name, f"INSERT OVERWRITE TABLE {name} SELECT o.shop_id, t.dt "
                           f"FROM raw.orders o, {other} t WHERE o.shop_id = t.shop_id")
    run = _add_run(old, "all", SETUP, "project.run_tables(execute=execute)\n")
    _upgrade(old)

    assert sorted(_starts(_sent_by(run, old, monkeypatch))) == [
        f"INSERT OVERWRITE TABLE {name}"
        for name in ("mart.big", "mart.daily", "mart.small", "mart.totals")]
    said = _said_of_9(capsys.readouterr().out)
    assert len(said) == 1
    assert "mart.big" in said[0] and "mart.small" in said[0] and "loop" in said[0]


def test_run_tables_sends_a_delete_before_the_insert_a_table_gives_after_it(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gives = ["DELETE FROM mart.names WHERE dt = '2026-09-24'",
             "INSERT INTO mart.names SELECT shop_id, dt FROM raw.orders"]
    _add_table_by_hand(old, "mart.names", *gives)
    run = _add_run(old, "names", SETUP,
                   'project.run_tables(tables="mart.names", execute=execute)\n')
    _upgrade(old)

    assert _sent_by(run, old, monkeypatch) == gives


# --- The log a run writes ---------------------------------------------------------------------


def test_a_run_without_the_log_starts_one_and_one_that_cant_write_it_still_sends(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = _add_run(old, "daily", PARAMETERS, SETUP,
                   'def statements():\n    return [project.load("mart.daily").write()]\n',
                   BUILD, RUN)
    _upgrade(old)
    log = old / "admin/log.csv"
    log.unlink()  # a scheduler's copy of the commit, where .gitignore leaves out *.csv
    monkeypatch.setattr(project_log, "WARNED_ABOUT", set())
    with pytest.warns(UserWarning, match="wasn't there") as warned:
        assert len(_writes(_sent_by(run, old, monkeypatch))) == 1
    assert len([each for each in warned if "admin/log.csv" in str(each.message)]) == 1
    assert log.read_text(encoding="utf-8").startswith("when,kind,table,what\n")

    log.unlink()
    log.mkdir()  # a file no one can open to write
    monkeypatch.setattr(project_log, "WARNED_ABOUT", set())
    with pytest.warns(UserWarning, match="can't be written") as warned:
        assert len(_writes(_sent_by(run, old, monkeypatch))) == 1
    assert len([each for each in warned if "admin/log.csv" in str(each.message)]) == 1


def test_a_project_of_9_is_known_without_its_log_and_one_of_8_isnt_taken_for_it(
        old: Path) -> None:
    assert project_log.enclosing_project_folder(old / "admin") is None
    assert project_log.project_on_either_layout(old / "admin") == old
    _upgrade(old)
    (old / "admin/log.csv").unlink()
    assert project_log.enclosing_project_folder(old / "admin") == old


# --- The Upgrade leaves a run alone -----------------------------------------------------------

LEFT_ALONE = {
    "a shell command's output": "made = !dir\nprint(made)",
    "a shell command in an if": "if True:\n    !mkdir out",
    "help": "project?",
    "a line starting with %": 'print("writing %s"\n      % "daily")',
    "one line": "import sys; from sqlglot_composer import project, run_execute",
    "another language": "%%bash\necho done",
    "a name in the way": "def go(project):\n    return project.load",
}


@pytest.mark.parametrize("cell", LEFT_ALONE.values(), ids=LEFT_ALONE)
def test_no_cell_of_a_run_stops_the_upgrade_or_is_changed(old: Path, cell: str) -> None:
    before = _add_run(old, "odd", SETUP, cell).read_bytes()

    checklist = _upgrade(old)

    assert (old / "scheduled_runs/odd/odd.ipynb").read_bytes() == before
    assert _boxes_of_runs(checklist) == []


@pytest.mark.parametrize(("cell", "said"), [
    ("from references.raw__orders import orders\nx = = 1", "couldn't read this as Python"),
    ('{"<RESULT_NAME>": project.load("<SAVED_TABLE>").<LOGIC_FUNCTION>}',
     "was never filled in"),
], ids=["not Python", "a Template"])
def test_a_cell_python_cant_read_stays_and_gets_a_box(old: Path, cell: str, said: str) -> None:
    before = _add_run(old, "odd", SETUP, cell).read_bytes()

    boxes = _boxes_of_runs(_upgrade(old))

    assert (old / "scheduled_runs/odd/odd.ipynb").read_bytes() == before
    assert any(box.startswith("scheduled_runs/odd/odd.ipynb, cell 2, line 1: ") and said in box
               for box in boxes)


def test_a_run_that_loads_a_table_since_removed_stays_and_gets_a_box(old: Path) -> None:
    # The line stopped the run in 8.x too, so the Upgrade goes on (toolbox-9-build ticket 86).
    before = _add_run(old, "odd", SETUP, 'project.load("mart.gone").write()').read_bytes()

    [box] = _boxes_of_runs(_upgrade(old))

    assert (old / "scheduled_runs/odd/odd.ipynb").read_bytes() == before
    assert box.startswith("scheduled_runs/odd/odd.ipynb, cell 2, line 1: the Project has no "
                          "table mart.gone")


def test_a_file_that_isnt_text_gets_a_box(old: Path) -> None:
    helper = old / "scheduled_runs/odd/helper.py"
    helper.parent.mkdir(parents=True)
    helper.write_bytes(b"# R\xe9\n")  # no coding line, so Python can't read it either
    assert any(box.startswith("scheduled_runs/odd/helper.py, line 1: ")
               for box in _boxes_of_runs(_upgrade(old)))
    assert helper.read_bytes() == b"# R\xe9\n"


def test_papermills_saved_outputs_are_left_and_counted_in_one_line(old: Path) -> None:
    live = _add_run(old, "daily", SETUP, "from references.raw__orders import orders")
    records = {}
    for name, passed_in in (("first", True), ("second", False)):
        record = live.parent / f"runs/{name}.ipynb"
        record.parent.mkdir(exist_ok=True)
        saved = json.loads(live.read_text(encoding="utf-8"))
        if passed_in:
            saved["cells"][0]["metadata"]["tags"] = ["injected-parameters"]
        else:
            saved["metadata"]["papermill"] = {"version": "2.6"}
        record.write_text(json.dumps(saved), encoding="utf-8")
        records[record] = record.read_bytes()

    checklist = _upgrade(old)

    assert {path: path.read_bytes() for path in records} == records
    assert "left 2 saved outputs of past runs in scheduled_runs/ as they were" in checklist
    assert _boxes_of_runs(checklist) == []
    assert "from tables.raw.orders import orders" in live.read_text(encoding="utf-8")


# --- An import from references/ ---------------------------------------------------------------

IMPORTS = {
    "a table": ("from references.raw__orders import orders", "orders"),
    "a table under another name": ("from references.raw__orders import orders as o", "o"),
    "an Alias": ("from references.raw__orders import orders, big_shop\nbig_shop", "orders"),
    "a table's file": ("import json, references.raw__orders as ro", "ro.orders"),
    "a file from the folder": ("from references import raw__orders", "raw__orders.orders"),
    "a Database": ("from references import raw", "raw.orders"),
    "a Database's table worked out": ("from references import raw as r",
                                      'getattr(r, "orders")'),
    "a table from its Database": ("from references.raw import orders", "orders"),
    "a star": ("from references.raw__orders import *", "orders"),
    "a Database's star": ("from references.raw import *", "orders"),
    "after other code": ("import os; from references import raw; import re", "raw.orders"),
    "indented with a tab": ("def go():\n\tfrom references import raw, raw__orders\n"
                            "\treturn raw__orders\nro = go()", "ro.orders"),
}


@pytest.mark.parametrize(("line", "table"), IMPORTS.values(), ids=IMPORTS)
def test_an_import_from_references_gives_the_same_names_from_tables(
        old: Path, monkeypatch: pytest.MonkeyPatch, line: str, table: str) -> None:
    read = ("from sqlglot_composer import FROM, SELECT, WHERE, equals\n"
            f"run_query(statement(SELECT({table}.shop_id), FROM({table}), "
            f'WHERE(equals({table}.dt, "2026-09-24"))), query)\n')
    run = _add_run(old, "daily", SETUP, line, read)
    before = notebooks.read_cells(run)

    checklist = _upgrade(old)

    after = notebooks.read_cells(run)
    assert (after[0], after[2]) == (before[0], before[2])
    assert "references" not in after[1][1]
    assert _boxes_of_runs(checklist) == []
    [sent] = _sent_by(run, old, monkeypatch)
    assert "FROM raw.orders" in sent


def test_a_helper_keeps_its_encoding_and_a_shared_setup_file_still_gives_its_names(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = _add_run(old, "daily", SETUP, "from helper import *\nassert raw.orders is not None")
    helper = run.with_name("helper.py")
    text = ("# -*- coding: cp1252 -*-\r\n# R\u00e9\u00e9crit\r\n"
            "from references import raw  # d\u00e9j\u00e0\r\n")
    helper.write_bytes(text.encode("cp1252"))

    _upgrade(old)

    after = helper.read_bytes().decode("cp1252")
    assert after.startswith("# -*- coding: cp1252 -*-\r\n# R\u00e9\u00e9crit\r\n")
    assert after.endswith("  # d\u00e9j\u00e0\r\n")
    assert _sent_by(run, old, monkeypatch) == []


def test_a_file_of_yours_in_references_stays_and_its_import_too(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(old, "references/shared.py", "LIMIT = 3\n")
    run = _add_run(old, "daily", SETUP,
                   "from references.shared import LIMIT\nassert LIMIT == 3")
    before = run.read_bytes()

    checklist = _upgrade(old)

    assert run.read_bytes() == before
    assert _boxes_of_runs(checklist) == []
    assert _sent_by(run, old, monkeypatch) == []


# --- What only the user can change ------------------------------------------------------------


@pytest.mark.parametrize(("cell", "line", "said"), [
    ('open("../../references/raw__orders.py")', 1, "raw__orders is tables/raw/orders.py in 9"),
    ('import sys\nsys.path.append("../../references")', 2, "9 has no references/"),
    ("%cd ../../tables/mart__daily", 1, "mart__daily is tables/mart/daily.py in 9"),
    ('open("../../admin/registry.csv")', 1, "admin/registry.csv is in admin/removed/"),
    ('import pathlib\npathlib.Path("../..") / "admin" / "registry.csv"', 2,
     "admin/registry.csv is in admin/removed/"),
    ("from sqlglot_composer.converting import x", 1, "9 has no sqlglot_composer.converting"),
    ("project.seed_tables([])", 1, "Toolbox 9's Project has no seed_tables"),
    ("import tables", 1, "Rename yours, and this import"),
    ("import json; import references.raw__orders", 1, "raw__orders is tables/raw/orders.py"),
    ("from references.mart__gone import gone", 1, "9 has no references/"),
    ("from sqlglot_composer import *\nexport_hive(built)", 2, "import it by name"),
    ("def as_of(day): return day\nfrom sqlglot_composer import *", 2, "gives as_of too"),
], ids=["a reference", "the folder", "a Table folder", "an archived file", "its name alone",
        "a file 9 lacks", "a call 9 lacks", "a module named tables", "an import with no name",
        "a table since removed", "a name no longer given", "a name now given"])
def test_a_line_only_the_user_can_change_gets_a_box_and_no_mark(
        old: Path, cell: str, line: int, said: str) -> None:
    before = _add_run(old, "odd", SETUP, cell).read_bytes()

    boxes = _boxes_of_runs(_upgrade(old))

    assert (old / "scheduled_runs/odd/odd.ipynb").read_bytes() == before
    [box] = [box for box in boxes if said in box]
    assert box.startswith(f"scheduled_runs/odd/odd.ipynb, cell 2, line {line}: ")


@pytest.mark.parametrize("cell", [
    '"""Reads references/ and admin/registry.csv."""\n# references/raw__orders.py\n',
    "%%sql\nSELECT * FROM references.jobs", 'open("registry.csv")', 'print("our references")',
], ids=["a docstring", "SQL", "a file of the user's", "a word"])
def test_a_text_that_names_no_file_that_moved_gets_no_box(old: Path, cell: str) -> None:
    _add_run(old, "odd", SETUP, cell)
    assert _boxes_of_runs(_upgrade(old)) == []


def test_an_import_that_now_asks_the_warehouse_is_told_to_wait_for_the_connection(
        old: Path) -> None:
    _add_table(old, "mart.newest", "raw.orders", 'str(query("SHOW PARTITIONS raw.orders"))')
    notebook = old / "tables/mart__newest/mart__newest.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "import os\n", "import os\nfrom warehouse import query\n"))
    line = "from references.mart__newest import newest\n"
    _add_run(old, "above", line + "from warehouse import connect\nconnect(conn)\n")
    _add_run(old, "below", "from warehouse import connect\nconnect(conn)\n" + line)

    boxes = _boxes_of_runs(_upgrade(old))

    assert len(boxes) == 2
    assert boxes[0].startswith("scheduled_runs/above/above.ipynb, cell 1, line 1: ")
    assert "below the line that calls connect(...)" in boxes[0]
    assert "Run this line once, after connect(...)" in boxes[1]


def test_an_import_of_a_name_the_tables_file_no_longer_has_gets_a_box(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reference = old / "references/mart__daily.py"
    reference.write_text(reference.read_text(encoding="utf-8")
                         + 'SEED = {"dt": "2026-01-01"}\n', encoding="utf-8")
    # A SEED line stays where a run reads it, a constant like any other.
    seeded = _add_run(old, "seeded", SETUP, "from references.mart__daily import SEED, daily\n"
                      'assert SEED == {"dt": "2026-01-01"}')
    _add_run(old, "typed", SETUP, "from references.mart__daily import Table, daily")
    [box] = _boxes_of_runs(_upgrade(old))
    assert box == ("scheduled_runs/typed/typed.ipynb, cell 2, line 1: tables/mart/daily.py has "
                   "no Table in 9. Take it out of this line")
    assert _sent_by(seeded, old, monkeypatch) == []


def _said_of_the_runs(checklist: str) -> list[str]:
    """Each item of what the checklist says of the Scheduled runs, on one line."""
    section = checklist.split("## Your Scheduled runs")[1].split("\n## ")[0]
    return [" ".join(item.split()) for item in section.split("\n- ")[1:]]


def test_the_checklist_says_how_the_runs_run(old: Path) -> None:
    _add_run(old, "daily", SETUP)
    said = " ".join(_said_of_the_runs(_upgrade(old)))
    assert "They run as they are" in said
    assert "Commit admin/log.csv and admin/project_version.txt" in said
    assert ("A run that imports a table now runs the top of that table's file, and of each "
            "table it reads, so it needs the libraries, settings and rights those lines use."
            ) in said


# --- A script, and admin/run_tables.ipynb, that a scheduler runs ------------------------------


def test_a_script_is_marked_for_what_9_lacks_and_not_for_the_calls_it_keeps(old: Path) -> None:
    script = _write(old, "nightly.py", (
        "from sqlglot_composer import project, seed_copy\n"
        'project.load("mart.daily").write()\nproject.promote("mart.daily")\n'))
    _upgrade(old)
    lines = script.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# UPGRADE 9.0: seed_copy: it is refused when called")
    assert lines[2] == 'project.load("mart.daily").write()'
    assert "has no promote" in lines[3]
    assert len(lines) == 5


@pytest.mark.parametrize(("call", "stays"), [
    ("project.run_tables(execute=execute)", True),
    ('for name in ["mart.daily", "mart.totals"]:\n'
     "    run_execute(project.load(name).write(), execute)", True),
    ("from sqlglot_composer import to_hive\n"
     'for name in ["mart.daily", "mart.totals"]:\n'
     "    execute(to_hive(project.load(name).write()))", True),
    ("# project.run_tables(execute=execute)", False),
    ("project.run_tables()", False),
], ids=["writes", "a loop of its own", "its own call", "commented out", "prints alone"])
def test_run_tables_notebook_stays_where_it_writes_the_tables(
        old: Path, monkeypatch: pytest.MonkeyPatch, call: str, stays: bool) -> None:
    notebook = old / "admin/run_tables.ipynb"
    setup = SETUP.replace("parents[1]", "parent")
    notebooks.write_notebook(notebook, [("code", setup), ("code", call)])
    checklist = _upgrade(old)

    assert notebook.is_file() == stays
    assert any("admin/run_tables.ipynb stays" in box for box in _boxes(checklist)) == stays
    if stays:
        assert len(_writes(_sent_by(notebook, old, monkeypatch))) == 2


# --- What Jupyter runs itself -----------------------------------------------------------------


@pytest.mark.parametrize(("text", "read"), [
    ('print("%s"\n  % day)', 'print("%s"\n  % day)'),
    ("%time go()\nx = 1", "pass\nx = 1"),
    ("made = !dir\nnow = %time", "made = None\nnow = None"),
    ("if x:\n    !mkdir out\n", "if x:\n    pass\n"),
    ("!pip install \\\n  one\nx = 1", "pass\n\nx = 1"),
    ('%time go()\nprint("%s"\n  % day)', 'pass\nprint("%s"\n  % day)'),
    ('text = """\n%s\n""" % 1\n!dir', 'text = """\n%s\n""" % 1\npass'),
    ("run_execute?\n?project", "pass\npass"),
    ("%%bash\nls", ""),
])
def test_what_jupyter_runs_is_left_out_only_where_a_statement_starts(
        text: str, read: str) -> None:
    assert upgrades.without_magics(text) == read


def test_an_error_in_reading_a_run_is_a_box_and_never_a_stop(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*given: object) -> None:
        raise RecursionError("too deep")

    _add_run(old, "odd", SETUP, 'project.load("mart.daily")')
    monkeypatch.setattr(upgrade_runs, "is_kept", fail)
    assert any("too deep" in box for box in _boxes_of_runs(_upgrade(old)))


# --- A day set after the load (ticket 91) -----------------------------------------------------


def _read_the_day_from_a_block(root: Path) -> None:
    """Have mart.daily's write() read its day from a Building block, as it runs."""
    _write(root, "building_blocks/run_day.py", 'DAY = "2026-09-01"\n')
    notebook = root / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    logic = logic.replace("import os\n", "import os\nfrom building_blocks import run_day\n")
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "INSERT_OVERWRITE(daily), *rows(DAY)", "INSERT_OVERWRITE(daily), *rows(run_day.DAY)"))


SET_THE_DAY = '''daily = project.load("mart.daily")
    from building_blocks import run_day
    run_day.DAY = {}
'''


@pytest.mark.parametrize(("cells", "days"), [
    (['for day in ["2026-09-20", "2026-09-21", "2026-09-22"]:\n    '
      + SET_THE_DAY.format("day") + "    run_execute(daily.write(), execute)\n"],
     ["2026-09-20", "2026-09-21", "2026-09-22"]),
    (["def statements():\n    " + SET_THE_DAY.format('"2026-09-20"')
      + "    return [daily.write()]\n", BUILD, RUN], ["2026-09-20"]),
], ids=["a catch-up", "a build"])
def test_a_day_set_in_a_building_block_after_the_load_is_the_day_written(
        old: Path, monkeypatch: pytest.MonkeyPatch, cells: list[str], days: list[str]) -> None:
    _read_the_day_from_a_block(old)
    run = _add_run(old, "daily", PARAMETERS, SETUP, *cells)
    _upgrade(old)

    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.daily", day) for day in days]


def test_a_day_at_the_top_of_a_block_write_imports_is_worked_out_again_at_each_load(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RUN_DAY", "2026-09-01")
    _write(old, "building_blocks/run_day.py", f"import os\n\nDAY = {A_DAY}\n")
    notebook = old / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "    return statement(INSERT_OVERWRITE(daily), *rows(DAY))",
        "    from building_blocks import run_day\n"
        "    return statement(INSERT_OVERWRITE(daily), *rows(run_day.DAY))"))
    run = _add_run(old, "daily", SETUP, LOOP.format(DAILY))
    _upgrade(old)

    assert _writes(_sent_by(run, old, monkeypatch)) == [
        ("mart.daily", "2026-09-20"), ("mart.daily", "2026-09-21")]


# --- What finds tables by the layout of tables/ (ticket 91) -----------------------------------

# What one box says of 9's layout, and of the file a pattern now finds beside a table's own.
SAID_OF_THE_LAYOUT = ("tables/<db>/<table>.py", "<table>.original.hql", "someone else's script")
FINDS_TABLES = {
    "a pattern": ('import glob\nglob.glob("../../tables/*/*.hql")', 2),
    "a Database's prefix in a pattern": ('import glob\nglob.glob("../../tables/mart__*")', 2),
    "a listing": ('import os\nos.listdir("../../tables")', 2),
    "the folder and a pattern on two lines": (
        'folder = pathlib.Path("../..") / "tables"\nfound = list(folder.glob("mart__*"))', 1),
    "a prefix alone": ('found = []\n[name for name in found\n'
                       ' if name.startswith("mart__")]', 3),
    "a shell command": ("!cat ../../tables/*/*.hql", 1),
}


@pytest.mark.parametrize(("cell", "line"), FINDS_TABLES.values(), ids=FINDS_TABLES)
def test_a_run_that_finds_its_tables_by_the_old_layout_gets_one_box(
        old: Path, cell: str, line: int) -> None:
    before = _add_run(old, "all", SETUP, cell).read_bytes()

    boxes = _boxes_of_runs(_upgrade(old))

    assert (old / "scheduled_runs/all/all.ipynb").read_bytes() == before
    [box] = boxes
    assert box.startswith(f"scheduled_runs/all/all.ipynb, cell 2, line {line}: ")
    for said in SAID_OF_THE_LAYOUT:
        assert said in box


def test_the_step_for_a_run_that_finds_its_tables_writes_them_as_printed(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup = SETUP + 'root = pathlib.Path("../..")\n'
    write_them = "project.run_tables(tables=names, execute=execute)\n"
    run = _add_run(old, "all", setup, (
        'names = [folder.name.replace("__", ".", 1)\n'
        '         for folder in (root / "tables").glob("mart__*")]\n') + write_them)
    [box] = _boxes_of_runs(_upgrade(old))

    step = re.search(r"\[f\".+?\"\)\]", box)
    assert step is not None, box
    notebooks.write_cell_text(run, 2, f"names = {step[0]}\n{write_them}")
    assert sorted(table for table, _ in _writes(_sent_by(run, old, monkeypatch))) == [
        "mart.by_hand", "mart.daily", "mart.totals"]


def test_the_step_for_a_run_that_sends_each_hql_by_a_pattern_leaves_the_others_script_out(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(old, "tables/mart__daily/mart__daily.hql", "INSERT INTO mart.daily SELECT 1\n")
    _write(old, "tables/mart__daily/conversion/statement.hql", "INSERT INTO fin.daily SELECT 1")
    send_them = "for path in found:\n    execute(path.read_text(encoding='utf-8'))\n"
    run = _add_run(old, "all", f'{SETUP}root = pathlib.Path("../..")\n', (
        f'found = (root / "tables").glob("mart__*/*.hql")\n{send_them}'))
    [box] = _boxes_of_runs(_upgrade(old))

    step = re.search(r"\[path for path in .+\]", box)
    assert step is not None, box
    notebooks.write_cell_text(run, 2, f"found = {step[0]}\n{send_them}")
    assert _sent_by(run, old, monkeypatch) == ["INSERT INTO mart.daily SELECT 1"]


@pytest.mark.parametrize("cell", [
    'print("Wrote our tables.")', 'open("../../data/tables.csv")', '["ops__", "a__b"]',
    'query("SELECT name FROM sys.tables")', "%%sql\nSELECT * FROM sys.tables",
    '"""Reads tables/*/*.hql."""\n# tables/mart__*\nproject.run_tables(tables=[])',
], ids=["a word", "a file of the user's", "a prefix of no Database", "Hive's own tables",
        "SQL", "a docstring"])
def test_a_text_that_finds_no_table_by_its_folder_gets_no_box(old: Path, cell: str) -> None:
    _add_run(old, "odd", SETUP, cell)
    assert _boxes_of_runs(_upgrade(old)) == []


def test_the_box_of_moved_hive_files_says_which_file_a_pattern_must_leave_out(
        old: Path) -> None:
    # A cron job outside the Project may send tables/*/*.hql, a pattern that still matches.
    _write(old, "tables/mart__daily/mart__daily.hql", "INSERT INTO mart.daily SELECT 1\n")
    _write(old, "tables/mart__daily/conversion/statement.hql",
           "INSERT INTO fin.daily SELECT 1\n")

    [box] = [box for box in _boxes(_upgrade(old))
             if box.startswith("If a scheduler, or a script outside the Project")]

    assert (old / "tables/mart/daily.original.hql").is_file()
    assert "tables/mart/daily.hql" in box
    for said in SAID_OF_THE_LAYOUT[1:]:
        assert said in box


@pytest.mark.parametrize("long_text", [
    "Pass the connection itself, and nothing else. " * 8, "é" * 150],
    ids=["a_sentence", "letters_of_two_bytes"])
def test_a_long_text_in_a_script_is_never_looked_up_as_a_file(
        old: Path, monkeypatch: pytest.MonkeyPatch, long_text: str) -> None:
    """Linux stops at a file's name of over 255 bytes, where Windows finds no such file."""
    asked = Path.stat

    def as_on_linux(path: Path, **how: bool) -> os.stat_result:
        if any(len(part.encode("utf-8")) > 255 for part in path.parts):
            raise OSError(errno.ENAMETOOLONG, "File name too long", str(path))
        return asked(path, **how)

    for script in ("nightly.py", "building_blocks/words.py"):
        _write(old, script, f"SAID = {long_text!r}\n")
    _add_run(old, "daily", SETUP, f"said = {long_text!r}\n{DAILY}")
    monkeypatch.setattr(Path, "stat", as_on_linux)
    assert _boxes_of_runs(_upgrade(old)) == []


# --- A script outside scheduled_runs/ (ticket 91) ---------------------------------------------

SCRIPT_LINES = {
    "a table's Hive": ('open("tables/mart__daily/mart__daily.hql")', "tables/mart/daily.hql"),
    "the Reference sheet": ('open("references/reference_sheet.csv")', "reference_sheet.csv"),
    "the registry": ('open("admin/registry.csv")', "admin/registry.csv is in admin/removed/"),
    "one table's folder": ('glob.glob("tables/mart__daily*/*.hql")', "tables/mart/daily.py"),
    "every table's folder": ('glob.glob("tables/*/*.hql")', "<table>.original.hql"),
}


@pytest.mark.parametrize("script", ["nightly.py", "scripts/nightly.py"])
@pytest.mark.parametrize(("line", "said"), SCRIPT_LINES.values(), ids=SCRIPT_LINES)
def test_a_line_of_a_script_that_names_a_file_that_moved_is_marked(
        old: Path, script: str, line: str, said: str) -> None:
    _write(old, "tables/mart__daily/mart__daily.hql", "INSERT INTO mart.daily SELECT 1\n")
    _write(old, "references/reference_sheet.csv", "table,column\n")
    path = _write(old, script, f"import glob\n\nfound = {line}\nprint(found, glob)\n")

    checklist = _upgrade(old)

    lines = path.read_text(encoding="utf-8").splitlines()
    assert [each for each in lines if "# UPGRADE" not in each] == [
        "import glob", "", f"found = {line}", "print(found, glob)"]
    mark = lines[lines.index(f"found = {line}") - 1]
    assert mark.startswith("# UPGRADE 9.0: ")
    assert said in mark
    assert any(box.startswith(f"{script}, line 3: ") for box in _boxes(checklist))


def test_a_script_that_finds_tables_by_the_old_layout_gets_one_mark(old: Path) -> None:
    path = _write(old, "nightly.py", (
        'import pathlib\n\nfolder = pathlib.Path("tables")\n'
        'for table in folder.glob("mart__*"):\n    print(table)\n'))
    _upgrade(old)
    lines = path.read_text(encoding="utf-8").splitlines()
    [mark] = [line for line in lines if "# UPGRADE" in line]
    assert lines.index(mark) == lines.index('folder = pathlib.Path("tables")') - 1
    for said in SAID_OF_THE_LAYOUT:
        assert said in mark


def test_a_tables_own_words_get_no_mark(old: Path) -> None:
    # Neither text names a file of the Project: a table's own folder in the warehouse, and the
    # answer to a Pivot filter that keeps every value.
    reference = old / "references/mart__daily.py"
    text = reference.read_text(encoding="utf-8").replace("/data/daily", "/data/mart__daily")
    reference.write_text(text + 'PIVOT_FILTERS = {"team": "tables"}\n', encoding="utf-8")
    _upgrade(old)
    assert "/data/mart__daily" in (old / "tables/mart/daily.py").read_text(encoding="utf-8")
    assert "# UPGRADE" not in (old / "tables/mart/daily.py").read_text(encoding="utf-8")


# --- A Table notebook that sends (ticket 91) --------------------------------------------------


def _add_cell(root: Path, name: str, text: str) -> None:
    """Add a cell of its owner's below a Table notebook's own."""
    stem = name.replace(".", "__")
    notebook = root / f"tables/{stem}/{stem}.ipynb"
    notebooks.write_notebook(notebook, [*notebooks.read_cells(notebook), ("code", text)])


def _boxes_of_table_notebooks(checklist: str) -> list[str]:
    return [box for box in _boxes(checklist) if re.search(r"tables/\w+/\w+\.ipynb", box)]


ONLY_ITS_WRITE = {
    "its write": "run_execute(write(), execute)",
    "its write's Hive": "execute(to_hive(write()))",
    "its write, kept first": "insert = write()\nrun_execute(insert, execute)",
    "each write of a list": "for insert in write():\n    run_execute(insert, execute)",
    "run_tables of it": 'project.run_tables(tables=["mart.daily"], execute=execute)',
}
# What table.write(execute) in 9 wouldn't send, each with the tables and days it writes.
OTHER_SENDS = {
    "each day's write": (
        'for day in ["2026-09-20", "2026-09-21"]:\n    run_execute(write_days(day), execute)',
        [("mart.daily", "2026-09-20"), ("mart.daily", "2026-09-21")]),
    "run_tables of another": (
        'project.run_tables(tables=["mart.totals"], execute=execute)',
        [("mart.totals", "2026-09-24")]),
    "run_tables of all": (
        "project.run_tables(execute=execute)",
        [("mart.daily", "2026-09-24"), ("mart.totals", "2026-09-24")]),
    "another Statement of yours": (
        'execute("ALTER TABLE mart.daily DROP IF EXISTS PARTITION (dt=1)")', []),
    "its write and another": (
        'run_execute(write(), execute)\nexecute("DROP TABLE IF EXISTS mart.old_daily")',
        [("mart.daily", "2026-09-24")]),
    "another table's write": (
        'run_execute(project.load("mart.totals").write(), execute)',
        [("mart.totals", "2026-09-24")]),
}
WRITES_IN_9 = re.compile(r'project\.table\("[\w.]+"\)\.write\(execute\)')


@pytest.mark.parametrize("cell", ONLY_ITS_WRITE.values(), ids=ONLY_ITS_WRITE)
def test_a_table_notebook_with_a_cell_that_writes_its_table_gets_what_to_run_in_its_place(
        old: Path, cell: str) -> None:
    _add_cell(old, "mart.daily", cell)

    [box] = _boxes_of_table_notebooks(_upgrade(old))

    assert not (old / "tables/mart__daily").exists()
    assert "tables/mart__daily/mart__daily.ipynb" in box
    [archived] = set(re.findall(r"admin/removed/[\w./-]+\.ipynb", box))
    assert notebooks.read_cells(old / archived)[-1] == ("code", cell)
    assert "Scheduled run" in box
    [call] = set(WRITES_IN_9.findall(box))
    sent: list[str] = []
    with project_on_the_path(old, PROJECT_MODULES):
        notebook_runner.run_cell(call, {"project": Project(old), "execute": sent.append})
    assert [table for table, _ in _writes([" ".join(hive.split()) for hive in sent])] == [
        "mart.daily"]


@pytest.mark.parametrize(("cell", "writes"), [
    (ONLY_ITS_WRITE["its write"], [("mart.daily", "2026-09-24")]), *OTHER_SENDS.values()],
    ids=["its write", *OTHER_SENDS])
def test_a_table_notebooks_cell_runs_in_a_scheduled_run_below_what_its_box_says_it_needs(
        old: Path, monkeypatch: pytest.MonkeyPatch, cell: str, writes: list[tuple[str, str]]
        ) -> None:
    monkeypatch.delenv("RUN_DAY", raising=False)
    _add_cell(old, "mart.daily", cell)
    [box] = _boxes_of_table_notebooks(_upgrade(old))

    needed = "\n".join(re.findall(r"`(from [^`]+)`", box))
    setup = SETUP.replace("Statement, project, ", "")
    run = _add_run(old, "daily", setup, f"{needed}\n{cell}")

    assert _writes(_sent_by(run, old, monkeypatch)) == writes


@pytest.mark.parametrize("cell", [cell for cell, _ in OTHER_SENDS.values()], ids=OTHER_SENDS)
def test_a_table_notebooks_cell_that_sends_something_else_gets_no_write_in_its_place(
        old: Path, cell: str) -> None:
    _add_cell(old, "mart.daily", cell)
    [box] = _boxes_of_table_notebooks(_upgrade(old))
    assert "put it in a Scheduled run" in box
    assert WRITES_IN_9.findall(box) == []


def test_a_cell_that_sets_the_logics_day_writes_that_day_as_its_box_says(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # In 8.x the cell and the logic were in one notebook, so write() read the cell's DAY.
    _add_cell(old, "mart.daily", 'DAY = "2026-09-20"\nrun_execute(write(), execute)')
    [box] = _boxes_of_table_notebooks(_upgrade(old))
    assert WRITES_IN_9.findall(box) == []

    [write_import] = re.findall(r"`(from tables[^`]+)`", box)
    [file_import] = re.findall(r"`(import [^`]+)`", box)
    assert "keep your line `DAY = ...`" in box
    [below] = re.findall(r"under it add `(logic\.\w+ = \w+)`", box)
    run = _add_run(old, "daily", SETUP, f"{write_import}\n{file_import}\n"
                   f'DAY = "2026-09-20"\n{below}\nrun_execute(write(), execute)')
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.daily", "2026-09-20")]


def test_a_cell_that_gives_its_own_day_to_a_function_keeps_that_day_as_its_box_says(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The box imported the file's DAY too, so the cell wrote the day the file has.
    _add_cell(old, "mart.daily", 'DAY = "2026-09-20"\nrun_execute(write_days(DAY), execute)')
    [box] = _boxes_of_table_notebooks(_upgrade(old))
    imports = re.findall(r"`((?:from tables|import)[^`]+)`", box)
    assert "from tables.mart.daily import write_days" in imports
    [below] = re.findall(r"under it add `(logic\.\w+ = \w+)`", box)
    run = _add_run(old, "daily", SETUP, "\n".join([
        *imports, 'DAY = "2026-09-20"', below, "run_execute(write_days(DAY), execute)"]))
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.daily", "2026-09-20")]


@pytest.mark.parametrize(("line", "day"), [
    ("from building_blocks.days import last_week", "last_week()"),
    ("from building_blocks.days import *", "last_week()"),
    ("import building_blocks.days as days", "days.last_week()"),
    ("from building_blocks import days", "days.last_week()")])
def test_a_cell_gets_the_import_of_what_the_logic_took_from_a_building_block(
        old: Path, monkeypatch: pytest.MonkeyPatch, line: str, day: str) -> None:
    _write(old, "building_blocks/days.py", 'def last_week() -> str:\n    return "2026-09-17"\n')
    notebook = old / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "import os\n", f"import os\n{line}\n"))
    cell = f"run_execute(write_days({day}), execute)"
    _add_cell(old, "mart.daily", cell)
    [box] = _boxes_of_table_notebooks(_upgrade(old))
    needed = "\n".join(re.findall(r"`(from tables[^`]+)`", box))
    run = _add_run(old, "daily", SETUP, f"{needed}\n{cell}")
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.daily", "2026-09-17")]


def test_one_box_lists_every_table_notebook_that_sends_and_no_other(old: Path) -> None:
    _add_table(old, "mart.shown", "mart.daily")
    _add_cell(old, "mart.daily", "run_execute(write(), execute)")
    _add_cell(old, "mart.totals", "project.run_tables(execute=execute)")
    _add_cell(old, "mart.by_hand", "run_execute(create(), execute)")
    _add_cell(old, "mart.shown", "# run_execute(write(), execute)\nrun_query(shops(), query)")

    [box] = _boxes_of_table_notebooks(_upgrade(old))

    assert set(re.findall(r"\bmart__\w+(?=\.ipynb)", box)) == {"mart__daily", "mart__totals"}


SPEED_LOGIC = '''# logic
import pandas as pd
from sqlglot_composer import (
    FROM, SELECT, PythonStep, Statement, create_table, python_step, statement,
)
from references.mart__speed import speed
from references.mart__daily import daily


def create() -> Statement:
    return create_table(speed, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(daily.shop_id, daily.dt), FROM(daily))


def with_the_next_shop(shops: pd.DataFrame) -> pd.DataFrame:
    return shops.assign(shop_id=shops.shop_id + 1)


def write() -> PythonStep:
    return python_step(with_the_next_shop, reads=[daily.shop_id, daily.dt], writes=speed)
'''
# 8.10's own how-to has cell 3 save the rows, and that notebook run "on each day its rows
# should change".
SPEED_SAVE = '''# 3. Pull the rows, change them in pandas, and save them with your own call
from helper import write_table

changed = with_the_next_shop(run_query(preview(), query))
write_table(changed, "mart.speed", partition_by=["dt"])
'''
TEAMS_OWN_CALL = '''from warehouse import execute


def write_table(rows, name, partition_by):
    execute(f"saved {len(rows)} row of {name}")
'''


def test_a_python_steps_notebook_that_saves_its_rows_is_in_the_box_and_its_cell_still_works(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(old, "helper.py", TEAMS_OWN_CALL)
    _write(old, "references/mart__speed.py", reference_of("mart.speed"))
    _write(old, "tables/mart__speed/mart__speed.ipynb", "")
    notebooks.write_notebook(old / "tables/mart__speed/mart__speed.ipynb",
                             [("code", SPEED_LOGIC), ("code", SPEED_SAVE)])

    [box] = _boxes_of_table_notebooks(_upgrade(old))

    # In 9 a table's write(execute) passes over a Python step, so it saves nothing.
    assert 'project.table("mart.speed").write(execute)' not in box
    assert "Scheduled run" in box
    [archived] = set(re.findall(r"admin/removed/[\w./-]+/mart__speed\.ipynb", box))
    cell = notebooks.read_cells(old / archived)[1][1]
    imports = "from tables.mart.speed import preview, with_the_next_shop\n"
    run = _add_run(old, "speed", SETUP + imports, cell)
    assert _sent_by(run, old, monkeypatch)[-1] == "saved 1 row of mart.speed"


# --- An import that runs another table's logic (ticket 91) ------------------------------------

ASKS_ONCE_CONNECTED = WAREHOUSE.replace("def query(", '''connections = []


def connect(connection: object) -> None:
    connections.append(connection)


def query(''').replace("    execute(hive)\n", '''    if not connections:
        raise RuntimeError("No connection: call connect(...) first")
    execute(hive)
''')


def _add_a_table_that_asks(root: Path, name: str, day: str) -> None:
    """A table whose logic imports the warehouse's query, and `day`, worked out at its top."""
    _write(root, "warehouse.py", ASKS_ONCE_CONNECTED)
    _add_table(root, name, "raw.orders", day)
    stem = name.replace(".", "__")
    notebook = root / f"tables/{stem}/{stem}.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "import os\n", "import os\nfrom warehouse import query\n"))


@pytest.mark.parametrize("read", ["mart.reader", "mart.second_reader"])
def test_an_import_of_a_table_that_reads_one_that_asks_is_told_to_wait_for_the_connection(
        old: Path, monkeypatch: pytest.MonkeyPatch, read: str) -> None:
    _add_a_table_that_asks(old, "mart.newest", 'query("SHOW PARTITIONS raw.orders").dt[0]')
    _add_table(old, "mart.reader", "mart.newest")
    _add_table(old, "mart.second_reader", "mart.reader")
    stem, table = read.replace(".", "__"), read.split(".")[1]
    imports = SETUP.replace("import execute", "import connect, execute")
    run = _add_run(
        old, "counts", f"{imports}from references.{stem} import {table}\nconnect(1)\n",
        "from sqlglot_composer import FROM, SELECT\n"
        f"run_query(statement(SELECT({table}.dt), FROM({table})), query)")

    [box] = _boxes_of_runs(_upgrade(old))

    number = imports.count("\n") + 1
    assert box.startswith(f"scheduled_runs/counts/counts.ipynb, cell 1, line {number}: ")
    assert "Move this line below the line that calls connect(...)" in box
    assert re.search(r"\bmart[./]newest\b", box)
    notebooks.write_cell_text(
        run, 1, f"{imports}connect(1)\nfrom tables.{read} import {table}\n")
    assert _sent_by(run, old, monkeypatch)[-1] == (
        f"SELECT {table}.dt FROM {read} AS {table}")


@pytest.mark.parametrize("line", [
    "from building_blocks.days import newest_days", "from building_blocks import days"])
def test_an_import_of_a_block_that_reads_a_table_that_asks_gets_the_same_box(
        old: Path, line: str) -> None:
    _add_a_table_that_asks(old, "mart.newest", 'query("SHOW PARTITIONS raw.orders").dt[0]')
    _write(old, "building_blocks/days.py", (
        "from references.mart__newest import newest\n\n\n"
        "def newest_days() -> list:\n    return [newest.dt]\n"))
    _write(old, "building_blocks/shops.py", "def shops() -> list:\n    return []\n")
    imports = SETUP.replace("import execute", "import connect, execute")
    imports += "from building_blocks.shops import shops\n"
    _add_run(old, "counts", f"{imports}{line}\nconnect(1)\n{line}\n")

    [box] = _boxes_of_runs(_upgrade(old))

    number = imports.count("\n") + 1
    assert box.startswith(f"scheduled_runs/counts/counts.ipynb, cell 1, line {number}: ")
    assert "tables/mart/newest.py" in box
    assert "Move this line below the line that calls connect(...)" in box


def test_an_import_of_a_table_that_reads_one_that_asks_only_as_it_writes_gets_no_box(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _add_a_table_that_asks(old, "mart.later", '"2026-09-24"')
    _add_table(old, "mart.reader", "mart.later")
    imports = SETUP.replace("import execute", "import connect, execute")
    run = _add_run(old, "counts", f"{imports}from references.mart__reader import reader\n"
                   "connect(1)\n")
    assert _boxes_of_runs(_upgrade(old)) == []
    assert _sent_by(run, old, monkeypatch) == []


@pytest.mark.parametrize("through", ["a table", "a Building block"])
def test_an_import_that_reaches_a_table_that_was_broken_before_stops_the_upgrade_itself(
        old: Path, through: str) -> None:
    # So no run can be left with such an import, and no box is needed for one.
    _add_table(old, "mart.broken", "raw.orders")
    notebook = old / "tables/mart__broken/mart__broken.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "import os\n", "import os\nimport a_library_you_took_out\n"))
    if through == "a table":
        _add_table(old, "mart.reader", "mart.broken")
        _add_run(old, "counts", "from references.mart__reader import reader")
    else:
        _write(old, "building_blocks/days.py", "from references.mart__broken import broken\n")
        _add_run(old, "counts", "from building_blocks.days import broken")
    with pytest.raises(ValueError, match="can't be imported in Toolbox 9") as refused:
        _upgrade(old)
    assert "tables/mart/broken.py" in str(refused.value)


# --- 9's folder in a Project not upgraded yet (ticket 91) -------------------------------------

BEFORE_THE_UPGRADE = {
    "run_tables": "project.run_tables(execute=execute)",
    "run_tables, sending nothing": "project.run_tables()",
    "run_tables of some": 'project.run_tables(tables=["mart.daily"], execute=execute)',
    "load": 'run_execute(project.load("mart.daily").write(), execute)',
    "table_reference": 'project.table_reference("mart.daily")',
    "build_run": 'def statements():\n    return [project.load("mart.daily").write()]\n\n\n'
    + BUILD + RUN,
    "build_run of a query of its own": (
        "from sqlglot_composer import FROM, SELECT\n"
        "from references.mart__daily import daily\n\n\n"
        "def statements():\n"
        '    return {"rows": statement(SELECT(daily.dt), FROM(daily))}\n\n\n') + BUILD + RUN,
}


@pytest.mark.parametrize("cell", BEFORE_THE_UPGRADE.values(), ids=BEFORE_THE_UPGRADE)
def test_a_run_in_a_project_not_upgraded_yet_stops_and_works_once_it_is(
        old: Path, monkeypatch: pytest.MonkeyPatch, cell: str) -> None:
    monkeypatch.delenv("RUN_DAY", raising=False)
    run = _add_run(old, "daily", PARAMETERS, SETUP, cell)

    with pytest.raises(Exception, match="last written by Toolbox 8.10") as refused:
        _sent_by(run, old, monkeypatch)
    assert "project.upgrade()" in str(refused.value)
    assert "Check the name" not in str(refused.value)
    assert not (old / "sent.txt").exists()

    _upgrade(old)
    _sent_by(run, old, monkeypatch)


def test_check_still_says_that_a_project_needs_its_upgrade(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(old)
    with project_on_the_path(old, PROJECT_MODULES):
        assert "last written by Toolbox 8.10" in repr(project.check())


def test_run_tables_with_no_table_to_write_stops_and_with_an_empty_list_goes_on(
        old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
        ) -> None:
    every_table = _add_run(old, "all", SETUP, "project.run_tables(execute=execute)")
    none_today = _add_run(old, "some", SETUP,
                          'print(project.run_tables(tables=[], execute=execute), "went on")')
    _upgrade(old)
    # A clone whose .gitignore leaves the folder out, until it is added with git add -f.
    left_out = shutil.move(old / "tables/mart", old.parent / "mart")

    assert _sent_by(none_today, old, monkeypatch) == []
    assert "went on" in capsys.readouterr().out
    with pytest.raises(ValueError, match="(?i)no table") as refused:
        _sent_by(every_table, old, monkeypatch)
    assert "git add -f tables" in str(refused.value)
    shutil.move(left_out, old / "tables/mart")
    assert len(_writes(_sent_by(every_table, old, monkeypatch))) == 2


@pytest.mark.parametrize("call", ["load", "table_reference"])
def test_a_load_of_a_table_that_reads_one_that_asks_is_told_to_wait_for_the_connection(
        old: Path, monkeypatch: pytest.MonkeyPatch, call: str) -> None:
    # 8.10 read mart.newest's Table reference alone there, so the run sent its Statement.
    _add_a_table_that_asks(old, "mart.newest", 'query("SHOW PARTITIONS raw.orders").dt[0]')
    _add_table(old, "mart.reader", "mart.newest")
    imports = SETUP.replace("import execute", "import connect, execute")
    load = f'reader = project.{call}("mart.reader")\n'
    send = ("run_execute(reader.write(), execute)" if call == "load" else
            "from sqlglot_composer import FROM, SELECT\n"
            "run_query(statement(SELECT(reader.dt), FROM(reader)), query)")
    run = _add_run(old, "counts", imports, f"{load}connect(1)\n", send)

    [box] = _boxes_of_runs(_upgrade(old))

    assert box.startswith("scheduled_runs/counts/counts.ipynb, cell 2, line 1: ")
    assert "Move this line below the line that calls connect(...)" in box
    assert re.search(r"\bmart[./]newest\b", box)
    notebooks.write_cell_text(run, 2, f"connect(1)\n{load}")
    assert "mart.reader" in _sent_by(run, old, monkeypatch)[-1]


def test_a_load_that_runs_once_the_warehouse_is_connected_gets_no_box(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _add_a_table_that_asks(old, "mart.newest", 'query("SHOW PARTITIONS raw.orders").dt[0]')
    _add_table(old, "mart.reader", "mart.newest")
    imports = SETUP.replace("import execute", "import connect, execute")
    run = _add_run(old, "counts", imports,
                   'def rows():\n    return project.load("mart.reader").write()\n',
                   "connect(1)\nrun_execute(rows(), execute)")
    assert _boxes_of_runs(_upgrade(old)) == []
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.reader", "2026-09-24")]


def test_a_load_in_a_run_that_another_file_connects_gets_no_box(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _add_a_table_that_asks(old, "mart.newest", 'query("SHOW PARTITIONS raw.orders").dt[0]')
    _add_table(old, "mart.reader", "mart.newest")
    _write(old, "building_blocks/opened.py",
           "def open_it():\n    from warehouse import connect\n    connect(1)\n")
    opens = "from building_blocks.opened import open_it\nopen_it()\n"
    run = _add_run(old, "counts", f"{SETUP}{opens}",
                   'reader = project.load("mart.reader")\nrun_execute(reader.write(), execute)')
    assert _boxes_of_runs(_upgrade(old)) == []
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.reader", "2026-09-24")]


@pytest.mark.parametrize("a_lambda", [False, True], ids=["in_write", "in_a_lambda"])
@pytest.mark.parametrize("reads", ["raw.orders", "mart.daily"],
                         ids=["reads_another_table", "reads_the_table_it_loads"])
def test_a_table_that_loads_another_in_a_function_has_its_day_afresh_at_each_write(
        old: Path, monkeypatch: pytest.MonkeyPatch, reads: str, a_lambda: bool) -> None:
    # 8.10 ran the other table's logic at each load. The import once written there gave each
    # write the first one's day.
    imports = "import os\nfrom sqlglot_composer import project\n"
    the_day = 'project.load("mart.daily").the_day()'
    if a_lambda:
        imports, the_day = f"{imports}their_day = lambda: {the_day}\n", "their_day()"
    logics = {
        "mart__daily": logic_of("mart.daily", "raw.orders", A_DAY)
        + "\n\ndef the_day() -> str:\n    return DAY\n",
        "mart__totals": logic_of("mart.totals", reads, '""').replace("import os\n", imports)
        .replace("*rows(DAY)", f"*rows({the_day})", 1)}
    for stem, logic in logics.items():
        notebooks.write_notebook(old / f"tables/{stem}/{stem}.ipynb", [("code", logic)])
    run = _add_run(old, "counts", SETUP, 'totals = project.load("mart.totals")',
                   LOOP.format("run_execute(totals.write(), execute)"))
    before = [("mart.totals", "2026-09-20"), ("mart.totals", "2026-09-21")]

    _upgrade(old)

    assert _writes(_sent_by(run, old, monkeypatch)) == before


def test_tables_that_load_another_in_a_function_can_be_written_side_by_side(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Each load empties Python's list of the Project's modules, so two at once stopped a run.
    daily = old / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(daily)[0][1]
    notebooks.write_cell_text(daily, 1, logic.replace(  # A file slow to read, so they overlap.
        "import os\n", "import os\nimport time\ntime.sleep(0.05)\n"))
    names = [f"mart.part_{number}" for number in range(6)]
    for name in names:
        _add_table(old, name, "raw.orders", '""')
        notebook = old / f"tables/{name.replace('.', '__')}/{name.replace('.', '__')}.ipynb"
        logic = notebooks.read_cells(notebook)[0][1]
        notebooks.write_cell_text(notebook, 1, logic.replace(
            "import os\n", "import os\nfrom sqlglot_composer import project\n").replace(
            "*rows(DAY)", '*rows(project.load("mart.daily").write_days("x") and "2026-09-20")',
            1))
    run = _add_run(old, "all", SETUP, (
        "from concurrent.futures import ThreadPoolExecutor\n"
        f"tables = [project.load(name) for name in {names!r}]\n"
        "def written(table: object) -> object:\n    return table.write()\n"
        "with ThreadPoolExecutor(4) as workers:\n"
        "    for hive in list(workers.map(written, tables * 2)):\n"
        "        run_execute(hive, execute)\n"))
    _upgrade(old)
    assert len(_writes(_sent_by(run, old, monkeypatch))) == 12


def test_a_load_keeps_the_projects_folders_imported_for_another_threads_import(
        old: Path) -> None:
    # Python looks a table's folders up by name halfway through an import of it.
    _upgrade(old)
    folders = ("tables", "tables.mart")
    with project_on_the_path(old, PROJECT_MODULES):
        daily = Project(old).table("mart.daily")
        before = {name: sys.modules[name] for name in (*folders, "tables.mart.daily")}
        with older_calls.project.files_read_afresh(old, beside_other_threads=True):
            assert [sys.modules.get(name) for name in folders] == [
                before[name] for name in folders]
            assert "tables.mart.daily" not in sys.modules
            assert Project(old).table("mart.daily") is not daily
        assert {name: sys.modules[name] for name in before} == before
        assert before["tables.mart"].daily is before["tables.mart.daily"]


def test_a_table_whose_file_waits_for_threads_that_load_tables_still_loads(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Those loads wait for the one that imports the file, which waits for them.
    monkeypatch.setattr(older_calls, "LONGEST_WAIT_SECONDS", 0.2)
    notebook = old / "tables/mart__totals/mart__totals.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace("import os\n", (
        "import os\nfrom concurrent.futures import ThreadPoolExecutor\n"
        "from sqlglot_composer import project\n")).replace(
        '\nDAY = "2026-09-24"', '\nDAY = "2026-09-24"\nwith ThreadPoolExecutor(1) as workers:\n'
        '    LOGICS = list(workers.map(project.load, ["mart.daily"]))'))
    run = _add_run(old, "totals", SETUP,
                   'run_execute(project.load("mart.totals").write(), execute)')
    monkeypatch.chdir(old)
    _upgrade(old)
    assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.totals", "2026-09-24")]


# --- The loop, added by hand to a run made before 8.13 (ticket 93) ----------------------------

LOOP_HOW_TO = "A run made before 8.13"
RUN_DAYS = ["2026-09-20", "2026-09-21", "2026-09-22"]


def _loop_how_to() -> str:
    """What how-to 31 says of adding the loop to a run made before 8.13."""
    page = how_to_page.docstring_of(how_to_page.HOW_TOS / "31_schedule_a_run.py")
    return page.partition(f"### {LOOP_HOW_TO}\n")[2].partition("\n## ")[0]


def _said_of_a_trap(name: str) -> str:
    """What that section says where it names `name`, each such item on one line, without its
    backticks."""
    items = re.split(r"\n\n|\n- |\n\d\. ", _loop_how_to().replace("`", ""))
    said = [" ".join(item.split()) for item in items]
    found = [item for item in said if name in item]
    assert found, f"how-to 31's {LOOP_HOW_TO!r} says nothing of {name}"
    return " ".join(found)


def _add_the_loop(run: Path, build: str, first_day: str, last_day: str) -> None:
    """Do as how-to 31 says: its Days and Loop cells, as it prints them, in place of the run's
    last two cells, Build and Run, with the run's own project.build_run(...) line, `build`, in
    the loop, and the names they need imported."""
    cells = [text for _, text in notebooks.read_cells(run)]
    days, loop = (textwrap.dedent(re.search(rf"^ +# {name}: .*?(?=\n\n)", _loop_how_to(),
                                            re.DOTALL | re.MULTILINE)[0])
                  for name in ("Days", "Loop"))
    days = re.sub(r"(?m)^last_day = .*$", f"last_day = {last_day}", days)
    days = re.sub(r"(?m)^first_day = .*$", f"first_day = {first_day}", days)
    loop = re.sub(r"(?m)^( +)built = .*$", rf"\1{build.strip()}", loop)
    setup = ["from warehouse import" in cell for cell in cells].index(True)
    cells[setup] += "from sqlglot_composer import days_between, run_log\n"
    notebooks.write_notebook(run, [("code", cell) for cell in [*cells[:-2], days, loop]])


def test_the_checklist_leaves_the_steps_of_the_loop_to_how_to_31(old: Path) -> None:
    # Its own steps once took the run's leave_out= and RUN_DATE out, and said nothing of it.
    _add_run(old, "daily", PARAMETERS, SETUP, BUILD, RUN)
    items = _said_of_the_runs(_upgrade(old))
    [loop] = [item for item in items if "the loop" in item.lower()]
    assert "how-to 31" in loop
    assert LOOP_HOW_TO in loop
    for step in ("admin/templates/scheduled_run.py", "days_between", "last_day"):
        assert not [item for item in items if step in item], step


def test_a_run_given_the_loop_as_how_to_31_says_sends_what_its_own_build_run_line_sent(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build = ('built = project.build_run(statements, run_values={"night": RUN_DATE}, '
             'leave_out=["mart.daily"])\n')
    run = _add_run(old, "nightly", '# parameters\nRUN_DATE: str = "2026-09-23"\n', SETUP, (
        "from references.mart__totals import totals\n"
        "from sqlglot_composer import FROM, SELECT, WHERE, equals, run_value\n\n\n"
        "def night() -> str:\n    return '2026-01-01'\n\n\n"
        "def statements() -> dict[str, Statement]:\n"
        "    return {'rows': statement(SELECT(totals.shop_id), FROM(totals),\n"
        "                              WHERE(equals(totals.dt, run_value(night))))}\n"),
        build, RUN)
    _upgrade(old)
    before = _sent_by(run, old, monkeypatch)
    assert _writes(before) == [("mart.totals", "2026-09-24")]
    assert before[-1].endswith("= '2026-09-23'")

    _add_the_loop(run, build, "RUN_DATE", "RUN_DATE")
    assert _sent_by(run, old, monkeypatch) == before


def test_a_function_named_as_the_days_cell_names_a_day_is_renamed_as_how_to_31_says(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said = _said_of_a_trap("first_day, last_day or days")
    assert "function of yours" in said
    assert "ename" in said
    scheduled = (
        "from references.mart__daily import daily\n"
        "from sqlglot_composer import FROM, SELECT, WHERE, equals, run_value\n\n\n"
        "def first_day() -> str:\n    return '2026-09-01'\n\n\n"
        "def statements() -> dict[str, Statement]:\n"
        "    return {'rows': statement(SELECT(daily.shop_id), FROM(daily),\n"
        "                              WHERE(equals(daily.dt, run_value(first_day))))}\n")
    build = 'built = project.build_run(statements, leave_out=["mart.daily"])\n'
    run = _add_run(old, "nightly", PARAMETERS, SETUP, scheduled, build, RUN)
    _upgrade(old)
    before = _sent_by(run, old, monkeypatch)

    _add_the_loop(run, build, repr(RUN_DAYS[0]), repr(RUN_DAYS[1]))
    cell = notebooks.read_cells(run)[2][1]
    notebooks.write_cell_text(run, 3, cell.replace("first_day", "first_day_kept"))
    assert _sent_by(run, old, monkeypatch) == before * 2


def _give_daily_the_day(root: Path, imports: str, day: str) -> None:
    """Have mart.daily's logic work out its day at its top, from today."""
    notebook = root / "tables/mart__daily/mart__daily.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace(
        "import os\n", f"import os\n{imports}\n").replace(f"DAY = {A_DAY}", f"DAY = {day}"))


def test_a_load_at_the_top_of_the_scheduled_cell_moves_into_statements_as_how_to_31_says(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said = _said_of_a_trap("project.load")
    assert "inside statements()" in said
    _give_daily_the_day(old, "from sqlglot_composer import today", "str(today())")
    loads = 'daily = project.load("mart.daily")\n'
    run = _add_run(old, "nightly", PARAMETERS, SETUP, (
        f"{loads}\n\ndef statements() -> list[Statement]:\n    return [daily.write()]\n"),
        BUILD, RUN)
    _upgrade(old)

    _add_the_loop(run, BUILD, repr(RUN_DAYS[0]), repr(RUN_DAYS[-1]))
    notebooks.write_cell_text(run, 3, (
        f"def statements() -> list[Statement]:\n    {loads}    return [daily.write()]\n"))
    assert _writes(_sent_by(run, old, monkeypatch)) == [
        ("mart.daily", day) for day in RUN_DAYS]


# --- A day the loop can't move (ticket 93) ----------------------------------------------------

DAYS_OF_PYTHONS_OWN = {
    "datetime.date.today()": ("import datetime", "str(datetime.date.today())"),
    "date.today()": ("from datetime import date", "str(date.today())"),
    "datetime.now()": ("from datetime import datetime as clock", "str(clock.now().date())"),
    "a renamed module": ("import datetime as dt", "str(dt.datetime.now().date())"),
}


@pytest.mark.parametrize("imports, day", DAYS_OF_PYTHONS_OWN.values(), ids=DAYS_OF_PYTHONS_OWN)
def test_the_checklist_names_each_file_whose_day_the_loop_cant_move(
        old: Path, monkeypatch: pytest.MonkeyPatch, imports: str, day: str) -> None:
    _give_daily_the_day(old, imports, day)
    _write(old, "building_blocks/days.py", f"{imports}\n\n\ndef this_day():\n"
           f"    return {day}\n")
    _write(old, "building_blocks/weeks.py", "from sqlglot_composer import today\n\n\n"
           'def this_week():\n    """Not datetime.date.today()."""\n    return today()\n')
    run = _add_run(old, "nightly", PARAMETERS, SETUP, (
        "def statements() -> list[Statement]:\n"
        '    return [project.load("mart.daily").write()]\n'), BUILD, RUN)
    with snapshot_recorder.the_real_day_left_out():
        checklist = _upgrade(old)

    [said] = [item for item in _said_of_the_runs(checklist) if "tables/mart/daily.py" in item]
    assert "building_blocks/days.py" in said
    assert "building_blocks/weeks.py" not in said
    assert "tables/mart/totals.py" not in said
    # The run works as it is, so it is no box: only the loop needs the change.
    assert not [box for box in _boxes(checklist) if "daily" in box or "days.py" in box]

    # "Change it to today() from sqlglot_composer", which the loop moves.
    file = old / "tables/mart/daily.py"
    changed = file.read_text(encoding="utf-8").replace(day, "str(today())")
    file.write_text(changed.replace(imports, "from sqlglot_composer import today"),
                    encoding="utf-8")
    _add_the_loop(run, BUILD, repr(RUN_DAYS[0]), repr(RUN_DAYS[-1]))
    assert _writes(_sent_by(run, old, monkeypatch)) == [
        ("mart.daily", day) for day in RUN_DAYS]


def test_the_checklist_names_no_day_where_the_loop_moves_each(old: Path) -> None:
    _give_daily_the_day(old, "from sqlglot_composer import today", "str(today())")
    _add_run(old, "nightly", PARAMETERS, SETUP, BUILD, RUN)
    assert "datetime" not in " ".join(_said_of_the_runs(_upgrade(old)))


def test_how_to_31_says_the_loop_moves_only_the_toolboxs_today() -> None:
    said = _said_of_a_trap("datetime.date.today()")
    assert "datetime.now()" in said
    assert "today() from sqlglot_composer" in said


# --- A table that works only from its run's folder (ticket 93) --------------------------------


@pytest.mark.parametrize("is_run", [True, False])
def test_a_table_that_reads_a_file_by_the_folder_it_runs_in_is_not_said_to_be_broken(
        old: Path, monkeypatch: pytest.MonkeyPatch, is_run: bool) -> None:
    # As 8.10's Template had it in its setup cell. An Upgrade works in the Project's folder.
    _write(old, "day.txt", "2026-09-20")
    notebook = old / "tables/mart__totals/mart__totals.ipynb"
    logic = notebooks.read_cells(notebook)[0][1]
    notebooks.write_cell_text(notebook, 1, logic.replace("import os\n", "import pathlib\n")
                              .replace('DAY = "2026-09-24"', "DAY = (pathlib.Path.cwd()"
                                       '.parents[1] / "day.txt").read_text(encoding="utf-8")'))
    if is_run:
        run = _add_run(old, "totals", SETUP,
                       'run_execute(project.load("mart.totals").write(), execute)')
    monkeypatch.chdir(old)
    checklist = _upgrade(old)

    [said] = [box for box in _boxes(checklist) if box.startswith("mart.totals ")]
    assert "day.txt" in said
    assert "didn't work" not in said
    assert "yours to fix" not in said
    assert "its Hive wasn't compared" in said
    assert "run one once" in said
    assert (old / "tables/mart/totals.py").is_file()
    if is_run:
        assert _writes(_sent_by(run, old, monkeypatch)) == [("mart.totals", "2026-09-20")]


# --- Beside PyTables, whose module is named tables too (ticket 93) ----------------------------

KEEPS_AN_H5_FILE = {
    "HDFStore": 'import pandas as pd\nkept = pd.HDFStore("kept.h5", "w")\n',
    "read_hdf": 'from pandas import read_hdf\nrows = read_hdf("kept.h5", "rows")\n',
    "to_hdf": 'rows = query("SELECT 1")\nrows.to_hdf("kept.h5", key="rows")\n',
}


def _install_pytables(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A stand-in for PyTables on Python's path, as Anaconda installs it: pandas asks it for
    its version, then has it open the file."""
    _write(folder, "site-packages/tables/__init__.py", (
        '__version__ = "3.10.1"\n\n\ndef open_file(path, mode, **settings):\n'
        '    return open(path, "w", encoding="utf-8")\n'))
    monkeypatch.syspath_prepend(str(folder / "site-packages"))
    monkeypatch.setattr("pandas.io.pytables._table_mod", None)  # pandas keeps the one it found


@pytest.mark.parametrize("cell", KEEPS_AN_H5_FILE.values(), ids=KEEPS_AN_H5_FILE)
def test_a_run_that_keeps_rows_in_an_h5_file_gets_a_box(old: Path, cell: str) -> None:
    _add_run(old, "daily", SETUP, cell)
    [box] = _boxes_of_runs(_upgrade(old))
    assert box.startswith("scheduled_runs/daily/daily.ipynb, cell 2, line 2: ")
    assert "PyTables" in box
    assert "doesn't have the Project on its path" in box


def test_an_h5_file_is_saved_by_a_script_without_the_project_on_its_path_as_the_box_says(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pytables(old.parent, monkeypatch)
    run = _add_run(old, "daily", SETUP, KEEPS_AN_H5_FILE["HDFStore"])
    _upgrade(old)
    with pytest.raises(ImportError, match="tables"):
        _sent_by(run, old, monkeypatch)

    [box] = _boxes_of_runs((old / "admin/upgrade_9.0.md").read_text(encoding="utf-8"))
    assert "rows.to_pickle(" in box
    without_the_project = _add_run(old, "keep_rows", (
        f'{KEEPS_AN_H5_FILE["HDFStore"]}kept.close()\n'))
    _sent_by(without_the_project, old, monkeypatch)
    assert (without_the_project.parent / "kept.h5").is_file()


@pytest.mark.parametrize("cell", [
    'rows = query("SELECT 1")\nrows.to_parquet("kept.parquet")\n',
    '"""Once this was read_hdf("kept.h5")."""\n',
    "def rows_in_hdf():\n    return []\n\n\nrows_in_hdf()\n"])
def test_a_run_that_keeps_no_h5_file_gets_no_box(old: Path, cell: str) -> None:
    _add_run(old, "daily", SETUP, cell)
    assert _boxes_of_runs(_upgrade(old)) == []


def test_the_checklist_says_how_a_run_finds_the_projects_tables_beside_pytables(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pytables(old.parent, monkeypatch)
    last_on_the_path = SETUP.replace("sys.path.insert(0, ", "sys.path.append(")
    send = ("from sqlglot_composer import FROM, SELECT\n"
            "run_query(statement(SELECT(daily.dt), FROM(daily)), query)")
    run = _add_run(
        old, "daily", f"{last_on_the_path}from references.mart__daily import daily\n", send)
    said = " ".join(_said_of_the_runs(_upgrade(old)))
    assert "The Project's folder now takes the module name tables" in said
    assert "sys.path.insert(0, ...)" in said

    cell = notebooks.read_cells(run)[0][1]
    notebooks.write_cell_text(run, 1, cell.replace("sys.path.append(", "sys.path.insert(0, "))
    assert _sent_by(run, old, monkeypatch) == [
        "SELECT daily.dt FROM mart.daily AS daily"]


# --- A Database typed in capitals (ticket 93) -------------------------------------------------

SENDS_THE_COUNTS = {
    "load": 'run_execute(project.load("MART.counts").write(), execute)',
    "an import": "from references.MART__counts import counts\n"
    "from sqlglot_composer import FROM, SELECT\n"
    "run_query(statement(SELECT(counts.dt), FROM(counts)), query)",
    "build_run": "from references.MART__counts import counts\n"
    "from sqlglot_composer import FROM, SELECT\n\n\n"
    "def statements() -> dict[str, Statement]:\n"
    '    return {"rows": statement(SELECT(counts.dt), FROM(counts))}\n\n\n' + BUILD + RUN,
}
OF_THE_COUNTS = "INSERT OVERWRITE TABLE MART.counts PARTITION(dt) SELECT"


@pytest.mark.parametrize("cell", SENDS_THE_COUNTS.values(), ids=SENDS_THE_COUNTS)
def test_a_run_of_a_table_whose_database_is_in_capitals_sends_what_it_sent(
        old: Path, monkeypatch: pytest.MonkeyPatch, cell: str) -> None:
    monkeypatch.delenv("RUN_DAY", raising=False)
    _add_table(old, "MART.counts", "raw.orders")
    with (old / "admin/registry.csv").open("a", encoding="utf-8") as registry:
        for kind in ("reference", "table_folder"):
            registry.write(f"{kind},MART.counts,2026-09-25 06:00:00,\n")
    run = _add_run(old, "counts", PARAMETERS, SETUP, cell)

    assert _boxes_of_runs(_upgrade(old)) == []

    sent = _sent_by(run, old, monkeypatch)
    assert sent
    assert all("MART.counts" in hive for hive in sent)
    if "run_execute" in cell or "build_run" in cell:
        assert _writes(sent) == [("MART.counts", "2026-09-24")]


# --- A Project opened from admin/ (ticket 93) -------------------------------------------------


def _open_and(action: Callable[[Project], object]) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pytest.raises(ValueError, match="isn't a Project's folder"):
            action(Project("."))


def test_a_project_opened_in_admin_by_mistake_stops_no_scheduled_notebook_there(
        old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    every_table = _add_run(old, "all", SETUP.replace("parents[1]", "parent"),
                           "project.run_tables(execute=execute)")
    kept = old / "admin/run_tables.ipynb"
    shutil.copy(every_table, kept)
    _upgrade(old)
    before = _sent_by(kept, old, monkeypatch)
    assert len(_writes(before)) == 2

    # Each once made admin/admin/, which then counted as the Project of what runs in admin/.
    with project_on_the_path(old, PROJECT_MODULES), monkeypatch.context() as here:
        here.chdir(old / "admin")
        _open_and(Project.export_project_lineage)
        _open_and(Project.collate_run_logs)

    assert not (old / "admin/admin").exists()
    assert _sent_by(kept, old, monkeypatch) == before
