"""A Scheduled run made before 9 runs in 9 as it was (toolbox-9-build ticket 84; ADR 0022).

Each test makes a small Project in 8.10's layout, upgrades it, then runs its notebooks cell by
cell from their own folders, as a scheduler does, and reads the Hive they sent. The Upgrade may
change two things in a run: an import from references/, as that folder goes, and a line added
under the Toolbox's star import, for a name of the user's that 9's gives too, which
test_upgrade_keeps_each_tables_hive.py tests. What else it finds gets a box in the checklist.
"""

from __future__ import annotations

import json
import re
import sys
import warnings
from pathlib import Path

import notebook_runner
import pytest
from conftest import project_on_the_path

import sqlglot_composer
from sqlglot_composer import Project, notebooks, project, project_log, upgrade_runs, upgrades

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
    """A Project as 8.10 left it: mart.daily reads raw.orders, mart.totals reads mart.daily, and
    mart.by_hand, a folder someone copied in and never registered, reads mart.daily too."""
    root = tmp_path / "project"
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
    """Run a notebook's cells from its own folder, or `folder`: each Statement sent."""
    (root / "sent.txt").unlink(missing_ok=True)
    folder = folder or notebook.parent
    with monkeypatch.context() as here, project_on_the_path(folder, PROJECT_MODULES):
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


def test_the_checklist_says_how_the_runs_run(old: Path) -> None:
    _add_run(old, "daily", SETUP)
    said = " ".join(_upgrade(old).split("## Your Scheduled runs")[1].split())
    assert "They run as they are" in said
    assert "Commit admin/log.csv and admin/project_version.txt" in said
    assert "write last_day = today() in Days, to keep the days you had" in said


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
    ("# project.run_tables(execute=execute)", False),
], ids=["writes", "commented out"])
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
