"""A fresh start: Toolbox 8.11, ticket 06.

The map's Q2 to Q4 and Q14 to Q17. project.remove_table takes the table's Table reference with
its Table folder, keeping and naming the reference where another table's logic or a Building
block reads it. project.remove_conversion takes every Table folder and Table reference its
batch made, the Table references convert added for the tables it reads included, keeping and
naming any that something outside the batch reads. Each prints the admin.drop_table
Statement of each removed table created in the Dev Database, as admin/sent.csv's create says,
never one in prod, and calls nothing. Each removed name is taken out of every Workflow
notebook's names and decisions cells, so project.check() names nothing removed. Everything is
archived in admin/removed/, never deleted.

The journeys run the convert Workflow on the stand-in warehouse that keeps what each write
gives it (tools/workflow_warehouse.py), so the printed DROP is sent there and read back.
"""

from __future__ import annotations

import datetime
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import project, set_admin_log

NOW = datetime.datetime(2026, 12, 3, 9, 30, 0)
STAMP = "20261203-093000"
notebooks = toolbox_module("notebooks")
DEV, PROD = "mart_dev", "mart"
SETTINGS = (f'DEV = {{"database": "{DEV}", "location_root": "/data/team/dev"}}\n'
            f'PROD = {{"database": "{PROD}", "location_root": "/data/team/prod"}}\n')
QUERY = "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'"
SPARE = f"{DEV}.spare"
# Each answer of mart_dev.spare, a query alone: no Key, and the kind proposed, Rebuilt.
ANSWERS = {SPARE: {"key": None, "kind": "proposed"}}


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, DEV and PROD filled in, the time pinned, the Admin log unmoved."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    (tmp_path / "admin" / "databases.py").write_text(SETTINGS, encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


@pytest.fixture
def warehouse() -> Warehouse:
    return Warehouse(database="ops")


def notebook(root: Path, workflow: str) -> Path:
    return root / "admin" / "workflows" / workflow / f"{workflow}.ipynb"


def type_into(root: Path, workflow: str, line: str, value: object) -> None:
    """Type a value into a Workflow notebook's names or decisions cell, in place of `line`'s
    empty one, and save it, as the user does."""
    path = notebook(root, workflow)
    for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
        if line in text:
            notebooks.write_cell_text(path, number, text.replace(
                line, f"{line.split(' = ')[0]} = {value!r}", 1))
            return
    raise AssertionError(f"no cell of {path.name} holds {line}")


def code(root: Path, workflow: str) -> str:
    return "\n".join(text for kind, text in notebooks.read_cells(notebook(root, workflow))
                     if kind == "code")


def run_convert(warehouse: Warehouse) -> str:
    return repr(project.run_workflow("convert", query=warehouse.query,
                                     execute=warehouse.execute))


def stem(table: str) -> str:
    return table.replace(".", "__", 1)


def removed(root: Path) -> list[str]:
    return sorted(path.name for path in (root / "admin" / "removed").iterdir())


def new_table_with_logic(root: Path, table: str, logic: str) -> None:
    """Make `table`'s Table folder from a Template holding `logic`."""
    template = stem(table)
    (root / "admin" / "templates" / f"{template}.py").write_text(f"# %%\n# logic\n{logic}",
                                                                  encoding="utf-8")
    project.new_table(table, template=template)


def record_create(root: Path, table: str) -> None:
    """Record a create of `table` in admin/sent.csv, as create_table's send records it."""
    with open(root / "admin" / "sent.csv", "a", encoding="utf-8", newline="") as sent:
        sent.write(f"2026-12-03 09:00:00,create,{table},by_hand.ipynb\n")


# The Table reference of a Saved table, with a location=, so admin.drop_table takes it.
def saved_reference(table: str) -> str:
    database, short = table.split(".")
    return ("from sqlglot_composer import Table\n\n"
            f'{short} = Table("{table}", columns={{"job_id": "bigint"}},\n'
            f'    location="/data/team/{database}.db/{short}")\n')


# --- The fresh-start journey: convert a batch, give it up, remove it -------------------------


def test_a_batch_given_up_is_removed_whole_and_check_names_nothing_of_it(
        started: Path, warehouse: Warehouse) -> None:
    type_into(started, "convert", "NAME = ''", "spare")
    type_into(started, "convert", "HIVE = None", QUERY)
    stopped = run_convert(warehouse)
    assert "2. Answer each table's open Decisions" in stopped
    # Given up at its Decisions: nothing was created in dev, so nothing is dropped.
    said = repr(project.remove_conversion("spare"))
    assert said.splitlines()[:3] == [
        f"Moved admin/workflows/convert/spare/ to admin/removed/{STAMP}-spare/.",
        f"Moved tables/{stem(SPARE)}/ to admin/removed/{STAMP}-{stem(SPARE)}/.",
        f"Moved references/{stem(SPARE)}.py to admin/removed/{STAMP}-{stem(SPARE)}.py.",
    ]
    assert (f"Moved references/ops__job_runs.py to admin/removed/{STAMP}-ops__job_runs.py, "
            "which convert added for spare to read.") in said
    assert "DROP TABLE" not in said
    assert "Took spare out of admin/workflows/convert/convert.ipynb: if one is open" in said
    assert not (started / "tables" / stem(SPARE)).exists()
    assert not (started / "references" / f"{stem(SPARE)}.py").exists()
    assert not (started / "references" / "ops__job_runs.py").exists()
    assert removed(started) == [f"{STAMP}-{stem(SPARE)}", f"{STAMP}-{stem(SPARE)}.py",
                                f"{STAMP}-ops__job_runs.py", f"{STAMP}-spare"]
    assert "NAME = ''" in code(started, "convert")
    checked = repr(project.check())
    assert "spare" not in checked and "job_runs" not in checked
    assert checked == ("Every Table folder, Table reference, Building block and Scheduled run "
                       "is registered, and each one registered is there.")


def test_a_batch_created_in_dev_prints_the_drop_of_each_table_and_sends_nothing(
        started: Path, warehouse: Warehouse) -> None:
    type_into(started, "convert", "NAME = ''", "spare")
    type_into(started, "convert", "HIVE = None", QUERY)
    type_into(started, "convert", "DECISIONS = {}", ANSWERS)
    assert "convert, spare: every step is done." in run_convert(warehouse)
    assert SPARE in warehouse.tables
    sent_before = (started / "admin" / "sent.csv").read_text(encoding="utf-8")
    said = repr(project.remove_conversion("spare"))
    # A finished batch is archived from finished/, and its table's drop is printed.
    assert said.splitlines()[0] == (
        f"Moved admin/workflows/convert/spare/ to admin/removed/{STAMP}-spare/.")
    assert (f"{SPARE} was created in your Dev Database, as admin/sent.csv says, and stays "
            "there, as nothing here calls the warehouse. To drop it, send this Hive where you "
            "run Hive, such as Hue or Beeline:") in said
    assert f"DROP TABLE IF EXISTS {SPARE};" in said
    assert SPARE in warehouse.tables
    assert (started / "admin" / "sent.csv").read_text(encoding="utf-8") == sent_before
    # The Hive it printed is the Statement to send: sent, the table is gone.
    warehouse.execute(f"DROP TABLE IF EXISTS {SPARE}")
    assert SPARE not in warehouse.tables
    assert "spare" not in repr(project.check())


def test_a_batch_name_in_a_list_is_taken_out_and_the_rest_kept(
        started: Path, warehouse: Warehouse) -> None:
    for name in ("spare", "other"):
        project.convert(name, QUERY, query=warehouse.query, database="ops")
    type_into(started, "convert", "NAME = ''", ["spare", "other"])
    type_into(started, "convert", "DECISIONS = {}", {**ANSWERS, f"{DEV}.other": ANSWERS[SPARE]})
    project.remove_conversion("spare")
    written = code(started, "convert")
    assert "NAME = ['other']" in written
    assert f"'{DEV}.other'" in written and f"'{SPARE}'" not in written
    # ops.job_runs is read by the batch still there, so its Table reference stays.
    assert (started / "references" / "ops__job_runs.py").is_file()
    assert "spare" not in repr(project.check())


def test_a_table_of_the_batch_that_something_outside_reads_is_kept_and_named(
        started: Path, warehouse: Warehouse) -> None:
    project.convert("spare", QUERY, query=warehouse.query, database="ops")
    new_table_with_logic(started, "mart_dev.reads_spare",
               "from references.mart_dev__spare import spare\n")
    said = repr(project.remove_conversion("spare"))
    assert (f"Kept tables/{stem(SPARE)}/ and references/{stem(SPARE)}.py: "
            "tables/mart_dev__reads_spare/mart_dev__reads_spare.ipynb reads mart_dev.spare. "
            'Remove it with project.remove_table("mart_dev.spare") once nothing does.') in said
    assert (started / "tables" / stem(SPARE)).is_dir()
    # What the kept table reads stays with it.
    assert (started / "references" / "ops__job_runs.py").is_file()


def test_a_promoted_tables_prod_copy_is_left_as_it_is(started: Path) -> None:
    project.convert("spare", QUERY, query=example_database.query, database="ops")
    project.write_decisions(ANSWERS)
    forget_the_projects_modules()
    project.compare_batch("spare", query=example_database.query)
    project.promote(SPARE)
    prod = f"{PROD}.spare"
    record_create(started, SPARE)
    record_create(started, prod)
    before = prod_copy(started, prod)
    assert before[0]
    said = repr(project.remove_conversion("spare"))
    assert f"DROP TABLE IF EXISTS {SPARE};" in said
    assert f"DROP TABLE IF EXISTS {prod};" not in said
    assert prod_copy(started, prod) == before


def prod_copy(root: Path, prod: str) -> tuple[dict[str, bytes], list[str]]:
    """Each file of a prod table, by its path, with its bytes, and the registry rows naming
    it."""
    files = {path.relative_to(root).as_posix(): path.read_bytes()
             for path in root.rglob("*") if stem(prod) in path.as_posix() and path.is_file()}
    rows = [line for line in (root / "admin" / "registry.csv").read_text(
        encoding="utf-8").splitlines() if prod in line or stem(prod) in line]
    return files, rows


# --- remove_table ----------------------------------------------------------------------------


def test_remove_table_takes_its_table_reference_too(started: Path) -> None:
    project.new_table("mart.daily_runs")
    said = repr(project.remove_table("mart.daily_runs"))
    assert said.splitlines()[:2] == [
        f"Moved tables/mart__daily_runs/ to admin/removed/{STAMP}-mart__daily_runs/.",
        f"Moved references/mart__daily_runs.py to admin/removed/{STAMP}-mart__daily_runs.py."]
    assert not (started / "references" / "mart__daily_runs.py").exists()
    assert repr(project.check()).startswith("Every Table folder")


def test_remove_table_keeps_a_reference_another_tables_logic_reads(started: Path) -> None:
    project.new_table("mart.daily_runs")
    new_table_with_logic(started, "mart.weekly_runs",
               "from references.mart__daily_runs import daily_runs\n")
    said = repr(project.remove_table("mart.daily_runs"))
    assert ("Kept references/mart__daily_runs.py: "
            "tables/mart__weekly_runs/mart__weekly_runs.ipynb reads mart.daily_runs. Remove it "
            "with project.remove_reference(\"mart.daily_runs\") once nothing does.") in said
    assert not (started / "tables" / "mart__daily_runs").exists()
    assert (started / "references" / "mart__daily_runs.py").is_file()


@pytest.mark.parametrize("order", [["mart.daily_runs", "mart.weekly_runs"],
                                   ["mart.weekly_runs", "mart.daily_runs"]])
def test_tables_removed_together_take_their_references_in_either_order(
        started: Path, order: list[str]) -> None:
    project.new_table("mart.daily_runs")
    new_table_with_logic(started, "mart.weekly_runs",
               "from references.mart__daily_runs import daily_runs\n")
    said = repr(project.remove_table(order))
    assert "Kept" not in said
    assert not list((started / "references").glob("mart__*.py"))
    assert repr(project.check()).startswith("Every Table folder")


def test_remove_table_keeps_a_reference_a_building_block_reads(started: Path) -> None:
    project.new_table("mart.daily_runs")
    project.new_block("runs_per_job")
    block = started / "building_blocks" / "runs_per_job.py"
    block.write_text("from references.mart__daily_runs import daily_runs\n" +
                     block.read_text(encoding="utf-8"), encoding="utf-8")
    said = repr(project.remove_table("mart.daily_runs"))
    assert ("Kept references/mart__daily_runs.py: building_blocks/runs_per_job.py reads "
            "mart.daily_runs.") in said
    assert (started / "references" / "mart__daily_runs.py").is_file()


def test_remove_table_prints_the_drop_of_a_dev_table_and_never_a_prod_one(
        started: Path) -> None:
    for table in (f"{DEV}.daily_runs", f"{PROD}.daily_runs"):
        project.new_table(table)
        (started / "references" / f"{stem(table)}.py").write_text(saved_reference(table),
                                                                    encoding="utf-8")
        record_create(started, table)
    said = repr(project.remove_table([f"{DEV}.daily_runs", f"{PROD}.daily_runs"]))
    assert f"DROP TABLE IF EXISTS {DEV}.daily_runs;" in said
    assert f"-- admin.drop_table({DEV}.daily_runs) drops the table" in said
    assert "DROP TABLE IF EXISTS mart.daily_runs;" not in said
    # Not created, as admin/sent.csv says: no drop.
    project.new_table(f"{DEV}.never_sent")
    (started / "references" / f"{stem(DEV)}__never_sent.py").write_text(
        saved_reference(f"{DEV}.never_sent"), encoding="utf-8")
    assert "DROP" not in repr(project.remove_table(f"{DEV}.never_sent"))


def test_a_removed_table_is_taken_out_of_every_workflows_names_and_decisions_cells(
        started: Path) -> None:
    project.new_table("mart.daily_runs")
    project.new_table("mart.kept")
    type_into(started, "new_table", "TABLES = []", ["mart.daily_runs", "mart.kept"])
    type_into(started, "new_table", "QUERIES = {}",
              {"daily_runs": "SELECT 1", "kept": "SELECT 2"})
    type_into(started, "promote", "TABLES = []", "mart.daily_runs")
    type_into(started, "change_a_saved_table", "TABLE = ''", "mart.daily_runs")
    type_into(started, "convert", "DECISIONS = {}",
          {"mart.daily_runs": {"key": None}, "mart.kept": {"key": None}})
    said = repr(project.remove_table("mart.daily_runs"))
    assert ("Took mart.daily_runs out of admin/workflows/change_a_saved_table/"
            "change_a_saved_table.ipynb, admin/workflows/convert/convert.ipynb, "
            "admin/workflows/new_table/new_table.ipynb and admin/workflows/promote/"
            "promote.ipynb: if one is open in Jupyter, reload it before you save it, or saving "
            "puts the name back.") in said
    assert "TABLES = ['mart.kept']" in code(started, "new_table")
    assert "QUERIES = {'kept': 'SELECT 2'}" in code(started, "new_table")
    assert "TABLES = ''" in code(started, "promote")
    assert "TABLE = ''" in code(started, "change_a_saved_table")
    assert "DECISIONS = {'mart.kept': {'key': None}}" in code(started, "convert")
    assert "mart.daily_runs" not in repr(project.check())


def test_a_names_cell_keeps_its_comments_and_lines(started: Path) -> None:
    edit = toolbox_module("workflows").without_names
    source = ('TABLES = ["mart.a",  # the first\n'
              '          "mart.b"]  # the tables\n'
              "DECISIONS = {\n"
              '    "mart.a": {"key": None},\n'
              '    "mart.b": {"key": ["id"]},  # b\'s\n'
              "}\n")
    assert edit(source, "TABLES", {"mart.a"}) == ('TABLES = [  # the first\n'
                                                  '          "mart.b"]  # the tables\n'
                                                  "DECISIONS = {\n"
                                                  '    "mart.a": {"key": None},\n'
                                                  '    "mart.b": {"key": ["id"]},  # b\'s\n'
                                                  "}\n")
    assert edit(source, "DECISIONS", {"mart.a"}).endswith(
        'DECISIONS = {\n    "mart.b": {"key": ["id"]},  # b\'s\n}\n')
    assert edit(source, "DECISIONS", {"mart.b"}).endswith(
        'DECISIONS = {\n    "mart.a": {"key": None},\n}\n')
    assert edit('TABLE = "mart.a"  # one\n', "TABLE", {"mart.a"}) == "TABLE = ''  # one\n"
    assert edit("TABLES = ['mart.a', 'mart.b']\n", "TABLES", {"mart.b"}) == (
        "TABLES = ['mart.a']\n")
    assert edit("TABLES = ['mart.a']\n", "TABLES", {"mart.c"}) == "TABLES = ['mart.a']\n"


def test_a_removed_scheduled_run_is_taken_out_of_the_schedule_notebook(started: Path) -> None:
    project.new_scheduled_run("weekly")
    type_into(started, "schedule", "NAME = ''", "weekly")
    project.remove_scheduled_run("weekly")
    assert "NAME = ''" in code(started, "schedule")
