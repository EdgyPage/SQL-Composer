"""What each action of 9 says of a Project in daily use (toolbox-9-build ticket 92), as the
second round of messy Upgrades found it: project.check(), check(query), promote(), change(),
change_column() and convert, and how-to 28's way back to the version before.

The Project is a small one on disk, its warehouse the stand-in the Workflow journeys write to,
which keeps each table's columns and rows. Each line of code a message prints is run as it is
printed, after the first cell of admin/workbench.ipynb, and what it was for is then seen done.
"""

from __future__ import annotations

import ast
import contextlib
import io
import os
import re
import shlex
import shutil
from collections.abc import Iterator
from pathlib import Path

import how_to_page
import notebook_runner
import pytest
import test_promote
import test_upgrades
from conftest import project_on_the_path
from test_docs_on_9 import UPGRADE_HOW_TO, without_outputs
from test_how_tos import section_of
from test_lineage import git, needs_git
from test_older_conversions import _run_in_the_workbench as run_in_the_workbench
from workflow_warehouse import Warehouse

from sqlglot_composer import Project, onboarding, project_log
from sqlglot_composer.core.describe import Description
from sqlglot_composer.onboarding.older_rows import FromBefore
from sqlglot_composer.saved_tables import SavedTable

DATABASES = '''"""databases - the settings of the two Databases you own."""

DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}
PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}
'''

JOB_RUNS = '''"""ops.job_runs - one row per run of a job."""
from sqlglot_composer.saved_tables import Table

job_runs = Table(
    "ops.job_runs",
    columns={"run_id": "bigint", "job_id": "bigint", "status": "string",
             "duration_mins": "int", "avg_retry_secs": "double", "dt": "string"},
    partitioned_by=["dt"],
    key=["run_id"],
)
'''

RUN_MINUTES = '''"""mart_dev.run_minutes - one row per run and day: how long it took."""
from sqlglot_composer import (
    AS, FROM, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, create_table, equals,
    statement,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_runs import job_runs

run_minutes = SavedTable(
    "mart_dev.run_minutes",
    columns={"run_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["run_id"],
    location="/data/team/dev/mart_dev.db/run_minutes",
)

KIND = "history"
WRITE = "replace_partition"


def rows() -> list[Clause]:
    return [
        SELECT(job_runs.run_id, AS(job_runs.duration_mins, "minutes"), job_runs.dt),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, "2026-09-24")),
    ]


def create() -> Statement:
    return create_table(run_minutes, may_exist=True)


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(run_minutes), *rows())
'''
SELECTED = 'AS(job_runs.duration_mins, "minutes")'

DEV_NAME, DEV_FILE = "mart_dev.run_minutes", "tables/mart_dev/run_minutes.py"
PROD_NAME, PROD_FILE = "mart_prod.run_minutes", "tables/mart_prod/run_minutes.py"
DEV_HQL, PROD_HQL = DEV_FILE.replace(".py", ".hql"), PROD_FILE.replace(".py", ".hql")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project with a source table and mart_dev.run_minutes, worked in from admin/."""
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables", "building_blocks")):
        with contextlib.redirect_stdout(io.StringIO()):
            Project.start()
        write_file(tmp_path, "admin/databases.py", DATABASES)
        write_file(tmp_path, "tables/ops/job_runs.py", JOB_RUNS)
        write_file(tmp_path, DEV_FILE, RUN_MINUTES)
        monkeypatch.chdir(tmp_path / "admin")
        yield tmp_path


pinned = test_upgrades.pinned


@pytest.fixture
def warehouse() -> Warehouse:
    return Warehouse()


def write_file(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def edit_file(root: Path, relative: str, before: str, after: str) -> None:
    """Edit a file as you do in your editor: `before`, which it holds once, made `after`."""
    text = (root / relative).read_text(encoding="utf-8")
    assert text.count(before) == 1, f"{relative} holds {before} {text.count(before)} times"
    write_file(root, relative, text.replace(before, after))


def saved_table(root: Path, name: str) -> SavedTable:
    table = Project(root).table(name)
    assert isinstance(table, SavedTable)
    return table


def promote(root: Path, name: str = DEV_NAME) -> str:
    """Promote a dev table, and give what it printed."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        saved_table(root, name).promote()
    return printed.getvalue()


def create_and_write(root: Path, name: str, warehouse: Warehouse) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(root, name).create(warehouse.execute)
        saved_table(root, name).write(warehouse.execute)


def lines_naming(root: Path, relative: str, warehouse: Warehouse | None = None) -> list[str]:
    """What project.check() says of the file `relative`, or check(query) with a warehouse: each
    line that starts with its path, with the indented lines to copy below it."""
    query = warehouse.query if warehouse is not None else None
    said = "\n".join(Project(root).check(query).lines)
    return re.findall(rf"^{re.escape(relative)}\b.*(?:\n    .*)*", said, re.MULTILINE)


def code_below(line: str) -> str:
    """The lines to copy that stand below a line's sentences."""
    code = [each.removeprefix("    ") for each in line.splitlines()[1:]]
    assert code, f"no line to copy below: {line}"
    return "\n".join(code)


def says_to_drop(line: str) -> bool:
    return "has to be dropped" in line or "drop_table=" in line


# --- A Saved table beside its table in the warehouse ------------------------------------------


def change_dev_and_promote(root: Path, warehouse: Warehouse, selected: str,
                           **changes: dict[str, str]) -> None:
    """With run_minutes made and written in dev and in prod, change its dev table's columns,
    have its SELECT give `selected` for minutes, write it, then promote it again."""
    create_and_write(root, DEV_NAME, warehouse)
    promote(root)
    create_and_write(root, PROD_NAME, warehouse)
    with contextlib.redirect_stdout(io.StringIO()):
        for change, columns in changes.items():
            saved_table(root, DEV_NAME).change(warehouse.execute, **{change: columns})
    edit_file(root, DEV_FILE, SELECTED, selected)
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(root, DEV_NAME).write(warehouse.execute)
    promote(root)


@pytest.mark.parametrize(("changes", "selected"), [
    ({"add_columns": {"status": "string"}}, f"{SELECTED}, job_runs.status"),
    ({"rename": {"minutes": "mins"}}, 'AS(job_runs.duration_mins, "mins")'),
    ({"retype": {"minutes": "bigint"}}, SELECTED),
    ({"rename": {"minutes": "mins"}, "retype": {"mins": "string"}},
     'AS(job_runs.duration_mins, "mins")'),
    ({"add_columns": {"status": "string"}, "retype": {"minutes": "bigint"}},
     f"{SELECTED}, job_runs.status"),
], ids=["added", "renamed", "retyped", "renamed_and_retyped", "added_and_retyped"])
def test_a_column_changed_in_dev_and_promoted_is_named_with_the_alter_prod_needs(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch,
        changes: dict[str, dict[str, str]], selected: str) -> None:
    change_dev_and_promote(project, warehouse, selected, **changes)
    assert not Project(project).check(warehouse.query).ok
    [line] = lines_naming(project, PROD_FILE, warehouse)
    assert not says_to_drop(line)
    assert lines_naming(project, DEV_FILE, warehouse) == []
    sent_before = len(warehouse.executed)

    run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)

    sent = warehouse.executed[sent_before:]
    assert sent
    assert all(hive.startswith(f"ALTER TABLE {PROD_NAME} ") for hive in sent)
    assert lines_naming(project, PROD_FILE, warehouse) == []
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, PROD_NAME).write(warehouse.execute)
    prod, dev = warehouse.rows_of(PROD_NAME), warehouse.rows_of(DEV_NAME)
    assert prod.to_dict("records") == dev.to_dict("records")


def test_the_line_of_an_added_column_gives_the_admin_statement_that_adds_it(
        project: Path, warehouse: Warehouse) -> None:
    change_dev_and_promote(project, warehouse, f"{SELECTED}, job_runs.status",
                           add_columns={"status": "string"})
    [line] = lines_naming(project, PROD_FILE, warehouse)
    assert "status" in line.partition("\n")[0]
    assert (f'run_execute(admin.add_columns(project.table("{PROD_NAME}"), query=query), '
            "execute)") in code_below(line).splitlines()


# run_minutes as a Rebuilt table with no Partition, which one write fills again whole.
WHOLE = [('    partitioned_by=["dt"],\n', ""), ('KIND = "history"', 'KIND = "rebuilt"'),
         ('WRITE = "replace_partition"', "WRITE = None")]


@pytest.mark.parametrize(("edits", "difference"), [
    ([('"run_id": "bigint", "minutes": "int"', '"minutes": "int", "run_id": "bigint"'),
      (f"job_runs.run_id, {SELECTED}", f"{SELECTED}, job_runs.run_id")], "order"),
    ([('"minutes": "int"', '"minutes": "smallint"')], "minutes"),
    ([('"minutes": "int", ', ""), (f"{SELECTED}, ", "")], "minutes"),
], ids=["another_order", "a_narrower_type", "taken_out"])
def test_a_difference_no_alter_mends_is_named_with_what_makes_the_table_again(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch,
        edits: list[tuple[str, str]], difference: str) -> None:
    for before, after in WHOLE:
        edit_file(project, DEV_FILE, before, after)
    create_and_write(project, DEV_NAME, warehouse)
    for before, after in edits:
        edit_file(project, DEV_FILE, before, after)

    [line] = lines_naming(project, DEV_FILE, warehouse)
    assert difference in line
    assert "admin." not in line

    run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)
    assert lines_naming(project, DEV_FILE, warehouse) == []
    file_columns = ast.literal_eval(re.search(
        r"columns=(\{.*?\})", (project / DEV_FILE).read_text(encoding="utf-8"))[1])
    assert list(warehouse.rows_of(DEV_NAME).columns) == list(file_columns)
    assert len(warehouse.rows_of(DEV_NAME)) > 0


def test_a_table_each_write_replaces_whole_is_filled_by_one_write_whatever_its_kind(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    """Its write() tells it, as it tells a Conversion."""
    edit_file(project, DEV_FILE, *WHOLE[0])
    create_and_write(project, DEV_NAME, warehouse)
    edit_file(project, DEV_FILE, '"minutes": "int"', '"minutes": "smallint"')
    [line] = lines_naming(project, DEV_FILE, warehouse)
    assert "new_scheduled_run" not in line

    run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)
    assert lines_naming(project, DEV_FILE, warehouse) == []
    assert len(warehouse.rows_of(DEV_NAME)) > 0


@pytest.mark.parametrize("edits", [
    [('"run_id": "bigint", "minutes": "int"', '"minutes": "int", "run_id": "bigint"'),
     (f"job_runs.run_id, {SELECTED}", f"{SELECTED}, job_runs.run_id")],
    [('"minutes": "int"', '"minutes": "smallint"')],
], ids=["another_order", "a_narrower_type"])
def test_a_history_no_alter_mends_is_made_again_with_a_run_for_its_past_days(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch,
        edits: list[tuple[str, str]]) -> None:
    create_and_write(project, DEV_NAME, warehouse)
    for before, after in edits:
        edit_file(project, DEV_FILE, before, after)
    [line] = lines_naming(project, DEV_FILE, warehouse)
    assert "one write() doesn't give them all again" in line
    code = code_below(line)
    # What may be refused stands first, before any row is taken out.
    assert code.startswith('project.new_scheduled_run("run_minutes")\n')
    assert ".write(" not in code

    run_in_the_workbench(project, code, warehouse, monkeypatch)
    assert (project / "scheduled_runs/run_minutes/run_minutes.ipynb").is_file()
    assert lines_naming(project, DEV_FILE, warehouse) == []
    assert len(warehouse.rows_of(DEV_NAME)) == 0
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, DEV_NAME).write(warehouse.execute)
    assert len(warehouse.rows_of(DEV_NAME)) > 0


def test_adding_a_column_the_file_has_already_is_refused_with_the_alter_to_run(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    change_dev_and_promote(project, warehouse, f"{SELECTED}, job_runs.status",
                           add_columns={"status": "string"})
    with pytest.raises(ValueError) as refused:
        saved_table(project, PROD_NAME).change(warehouse.execute,
                                               add_columns={"status": "string"})
    said = " ".join(str(refused.value).split())
    found = re.search(r"run_execute\(admin\.add_columns\(.*?\), execute\)", said)
    assert found, said

    run_in_the_workbench(project, "from sqlglot_composer import admin, run_execute\n"
                         f"from warehouse import execute\n{found[0]}", warehouse, monkeypatch)
    assert "status" in warehouse.rows_of(PROD_NAME).columns


LATE_RUNS = """CREATE TABLE IF NOT EXISTS team_x.late_runs (run_id BIGINT, minutes INT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE team_x.late_runs PARTITION (dt)
SELECT r.run_id, r.duration_mins AS minutes, r.dt FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.duration_mins > 10;
"""


def test_a_converted_table_that_gained_a_column_needs_no_drop(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    """Its original has no such column, so its rows can't be copied from there either."""
    dev, prod = "mart_dev.late_runs_team_x", "mart_prod.late_runs_team_x"
    dev_file = "tables/mart_dev/late_runs_team_x.py"
    prod_file = "tables/mart_prod/late_runs_team_x.py"
    with contextlib.redirect_stdout(io.StringIO()):
        onboarding.convert("late", LATE_RUNS, query=warehouse.query)
    Project(project).write_decision(dev, "KIND", "history")
    create_and_write(project, dev, warehouse)
    promote(project, dev)
    create_and_write(project, prod, warehouse)
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, dev).change(warehouse.execute, add_columns={"status": "string"})
    edit_file(project, dev_file, 'AS(r.duration_mins, "minutes"),\n',
              'AS(r.duration_mins, "minutes"),\n            r.status,\n')
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, dev).write(warehouse.execute)
    promote(project, dev)

    [line] = lines_naming(project, prod_file, warehouse)
    assert not says_to_drop(line)

    run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)
    assert warehouse.executed[-1].startswith(f"ALTER TABLE {prod} ADD COLUMNS")
    assert lines_naming(project, prod_file, warehouse) == []


WHOLE_LATE_RUNS = """CREATE TABLE IF NOT EXISTS team_x.late_runs (run_id BIGINT, minutes INT);
INSERT OVERWRITE TABLE team_x.late_runs
SELECT r.run_id, r.duration_mins AS minutes FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.duration_mins > 10;
"""
LATE_NAME, LATE_FILE = "mart_dev.late_runs_team_x", "tables/mart_dev/late_runs_team_x.py"


def note_it_was_made_again(root: Path, had: dict[str, str]) -> None:
    """Log what convert does of a table an older Toolbox got wrong, whose file gave it the
    columns `had`."""
    before = FromBefore("team_x.late_runs", "", Description(LATE_NAME, had))
    note = before.note(saved_table(root, LATE_NAME))
    project_log.log_action(root, "convert", LATE_NAME, note)


def convert_late_runs(root: Path, warehouse: Warehouse) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        onboarding.convert("late", WHOLE_LATE_RUNS, query=warehouse.query)
        saved_table(root, LATE_NAME).create(warehouse.execute)


def add_status(root: Path) -> None:
    """Give the converted table's file a column its table in the warehouse hasn't got."""
    edit_file(root, LATE_FILE, '"minutes": "int",\n',
              '"minutes": "int",\n        "status": "string",\n')
    edit_file(root, LATE_FILE, 'AS(r.duration_mins, "minutes"),\n',
              'AS(r.duration_mins, "minutes"),\n            r.status,\n')


@pytest.mark.parametrize("had", [
    {"run_id": "bigint", "minutes": "smallint"}, {"run_id": "bigint", "minutes": "int"},
], ids=["other_columns", "the_same_columns"])
def test_a_table_made_again_then_mended_needs_no_drop_for_a_column_added_since(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch,
        had: dict[str, str]) -> None:
    """An ALTER gave it the new file's columns, then a write its rows, with no drop logged."""
    convert_late_runs(project, warehouse)
    note_it_was_made_again(project, had)
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, LATE_NAME).write(warehouse.execute)
    assert lines_naming(project, LATE_FILE, warehouse) == []
    add_status(project)

    [line] = lines_naming(project, LATE_FILE, warehouse)
    assert not says_to_drop(line)
    run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)
    assert warehouse.executed[-1].startswith(f"ALTER TABLE {LATE_NAME} ADD COLUMNS")
    assert lines_naming(project, LATE_FILE, warehouse) == []


def test_a_table_made_again_gets_its_added_column_then_its_rows_with_no_drop(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    convert_late_runs(project, warehouse)
    with contextlib.redirect_stdout(io.StringIO()):
        saved_table(project, LATE_NAME).write(warehouse.execute)
    note_it_was_made_again(project, {"run_id": "bigint", "minutes": "int"})
    add_status(project)
    for sent in (f"ALTER TABLE {LATE_NAME} ADD COLUMNS", f"INSERT OVERWRITE TABLE {LATE_NAME}"):
        [line] = lines_naming(project, LATE_FILE, warehouse)
        assert "was made again" in line
        assert not says_to_drop(line)
        run_in_the_workbench(project, code_below(line), warehouse, monkeypatch)
        assert warehouse.executed[-1].startswith(sent)
    assert lines_naming(project, LATE_FILE, warehouse) == []


def test_a_table_made_again_is_left_to_the_column_change_that_waits_on_it(
        project: Path, warehouse: Warehouse) -> None:
    """The change sends the ALTER itself, so no line gives one, or a drop."""
    convert_late_runs(project, warehouse)
    note_it_was_made_again(project, {"run_id": "bigint", "minutes": "int"})
    with contextlib.redirect_stdout(io.StringIO()):
        change = Project(project).change_column("status", "string", from_table=LATE_NAME,
                                                to=LATE_NAME)
        change.run(warehouse.query, warehouse.execute, days=["2026-09-24"])
    said = Project(project).check(warehouse.query).lines
    assert said[0].startswith("Column status still waits.")
    for line in lines_naming(project, LATE_FILE, warehouse):
        assert not says_to_drop(line)
        assert "ALTER" not in line and "admin." not in line


# --- A .hql that isn't its table's Hive now ---------------------------------------------------

LONG_RUNS = '''"""long_runs - which runs took long enough to look at."""
from sqlglot_composer import Condition, more_than
from building_blocks.least_minutes import LEAST_MINUTES
from tables.ops.job_runs import job_runs


def long_runs() -> Condition:
    return more_than(job_runs.duration_mins, LEAST_MINUTES)
'''
LEAST_MINUTES = '''"""least_minutes - the minutes a long run takes at least."""
LEAST_MINUTES = 10
'''
LONG_BLOCK, LEAST_BLOCK = "building_blocks/long_runs.py", "building_blocks/least_minutes.py"
# A second table like run_minutes.
OTHER_NAME, OTHER_FILE = "mart_dev.run_lengths", "tables/mart_dev/run_lengths.py"
OTHER_HQL = OTHER_FILE.replace(".py", ".hql")


def read_the_blocks(root: Path) -> None:
    """Have run_minutes, and run_lengths beside it, read the block long_runs, which reads the
    block least_minutes."""
    write_file(root, LEAST_BLOCK, LEAST_MINUTES)
    write_file(root, LONG_BLOCK, LONG_RUNS)
    edit_file(root, DEV_FILE, "from tables.ops",
              "from building_blocks.long_runs import long_runs\nfrom tables.ops")
    edit_file(root, DEV_FILE, 'WHERE(equals(job_runs.dt, "2026-09-24"))',
              'WHERE(all_of(equals(job_runs.dt, "2026-09-24"), long_runs()))')
    edit_file(root, DEV_FILE, "create_table, equals", "all_of, create_table, equals")
    text = (root / DEV_FILE).read_text(encoding="utf-8")
    write_file(root, OTHER_FILE, text.replace("run_minutes", "run_lengths"))


def export(root: Path, *names: str) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        for name in names:
            saved_table(root, name).export()


def an_hour_passes(root: Path) -> None:
    """Make every file of the Project an hour older."""
    for path in root.rglob("*"):
        if path.is_file():
            modified = path.stat().st_mtime - 3600
            os.utime(path, (modified, modified))


@pytest.mark.parametrize(("block", "before", "after"), [
    (LONG_BLOCK, "LEAST_MINUTES)", "LEAST_MINUTES + 20)"),
    (LEAST_BLOCK, "= 10", "= 30"),
], ids=["the_block_it_reads", "a_block_that_block_reads"])
def test_each_hql_older_than_a_building_block_its_table_reads_is_named_with_the_block(
        project: Path, block: str, before: str, after: str) -> None:
    read_the_blocks(project)
    export(project, DEV_NAME, OTHER_NAME)
    an_hour_passes(project)
    edit_file(project, block, before, after)
    for hql in (DEV_HQL, OTHER_HQL):
        [line] = lines_naming(project, hql)
        assert block in line

    export(project, DEV_NAME)
    assert lines_naming(project, DEV_HQL) == []
    assert lines_naming(project, OTHER_HQL)


def test_a_prod_hql_older_than_a_prod_building_block_is_named_with_that_block(
        project: Path) -> None:
    """Promoting one table again brings a new prod block to every prod table that reads it."""
    read_the_blocks(project)
    promote(project)
    promote(project, OTHER_NAME)
    other_in_prod = "mart_prod.run_lengths"
    export(project, PROD_NAME, other_in_prod)
    an_hour_passes(project)
    edit_file(project, LEAST_BLOCK, "= 10", "= 30")
    promote(project)

    [line] = lines_naming(project, "tables/mart_prod/run_lengths.hql")
    assert "building_blocks/prod/" in line


def test_the_line_of_an_older_hql_gives_the_export_to_run_as_it_stands(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    """run_minutes.export() alone could be the dev table's or the prod copy's."""
    promote(project)
    export(project, PROD_NAME)
    an_hour_passes(project)
    edit_file(project, PROD_FILE, '"2026-09-24"', '"2026-09-23"')
    [line] = lines_naming(project, PROD_HQL)
    call = f'project.table("{PROD_NAME}").export()'
    assert f"run {call}" in line

    run_in_the_workbench(project, call, warehouse, monkeypatch)
    assert "2026-09-23" in (project / PROD_HQL).read_text(encoding="utf-8")
    assert lines_naming(project, PROD_HQL) == []


def test_promoting_again_names_the_prod_hql_that_still_holds_the_hive_from_before(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    promote(project)
    export(project, PROD_NAME)
    edit_file(project, DEV_FILE, '"2026-09-24"', '"2026-09-23"')
    call = f'project.table("{PROD_NAME}").export()'
    assert f"{PROD_HQL} still holds the Hive from before: run {call}." in promote(project)

    run_in_the_workbench(project, call, warehouse, monkeypatch)
    assert "2026-09-23" in (project / PROD_HQL).read_text(encoding="utf-8")
    assert PROD_HQL not in promote(project)


# --- A Scheduled run that only reads the dev table --------------------------------------------

RUN = "scheduled_runs/daily/daily.ipynb"
READS = ("from sqlglot_composer import project\n"
         "from tables.mart_dev.run_totals import run_totals")


@pytest.mark.parametrize("cell", [
    f'built = project.build_run(statements, run_values={{}}, leave_out=["{DEV_NAME}"])',
    f'built = project.build_run(\n    statements,\n    leave_out=[\n        "{DEV_NAME}",\n'
    "    ],\n)",
], ids=["on_one_line", "over_lines"])
def test_promote_gives_no_line_to_change_where_a_run_leaves_the_dev_table_out(
        project: Path, cell: str) -> None:
    """Changed to the prod name, build_run would refuse it: the run adds no write of that."""
    test_promote._scheduled_run(project, "daily", READS, cell)
    printed = promote(project)
    assert f"{RUN} still" not in printed
    assert "change its line" not in printed


def test_promote_names_the_write_alone_in_a_run_that_leaves_the_dev_table_out_too(
        project: Path) -> None:
    written = f'project.load("{DEV_NAME}").write()'
    test_promote._scheduled_run(
        project, "daily", READS, f'project.build_run(statements, leave_out=["{DEV_NAME}"])',
        written)
    printed = promote(project)
    assert printed.count(f"{RUN} still writes {DEV_NAME}: change its line") == 1
    assert written in printed
    assert "leave_out" not in printed


def test_promote_says_a_run_that_takes_the_dev_tables_reference_still_reads_it(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    line = f'run_minutes = project.table_reference("{DEV_NAME}")'
    test_promote._scheduled_run(project, "daily", READS, line)
    printed = promote(project)
    assert f"{RUN} still reads {DEV_NAME}" in printed
    assert "still writes" not in printed
    # The line it prints, run in the run as printed, gives the prod table's columns.
    [to_write] = [each.strip() for each in printed.splitlines()
                  if f'table_reference("{PROD_NAME}")' in each]
    its_import = READS.splitlines()[0]
    test_promote._scheduled_run(project, "weekly", its_import, to_write, (
        "from sqlglot_composer import FROM, SELECT, statement, to_hive\n"
        "print(to_hive(statement(SELECT(run_minutes.dt),\n"
        "                        FROM(run_minutes, reads_all_partitions=True))))"))
    run = project / "scheduled_runs/weekly/weekly.ipynb"
    names: dict[str, object] = {"__name__": "__main__"}
    shown = io.StringIO()
    monkeypatch.chdir(run.parent)
    with project_on_the_path(project, test_upgrades.PROJECT_MODULES), (
            contextlib.redirect_stdout(shown)):
        for cell in notebook_runner.code_cells(run):
            notebook_runner.run_cell(cell, names)
    assert f"FROM {PROD_NAME} AS run_minutes" in shown.getvalue()


# --- A new source column ----------------------------------------------------------------------


def test_the_call_check_gives_for_a_new_source_column_leaves_a_promoted_tables_copy_out(
        project: Path, warehouse: Warehouse, monkeypatch: pytest.MonkeyPatch) -> None:
    """You edit the dev file and promote it again; a prod table with no dev table stays in."""
    edit_file(project, "tables/ops/job_runs.py", ', "avg_retry_secs": "double"', "")
    promote(project)
    text = (project / PROD_FILE).read_text(encoding="utf-8")
    write_file(project, "tables/mart_prod/only_here.py",
               text.replace("run_minutes", "only_here"))

    said = Project(project).check(warehouse.query).lines
    [call] = [line for line in said if "project.change_column(" in line]
    [to] = [each.value for each in ast.walk(ast.parse(call)) if isinstance(each, ast.keyword)
            and each.arg == "to"]
    assert ast.literal_eval(to) == [DEV_NAME, "mart_prod.only_here"]

    preview = run_in_the_workbench(project, call, warehouse, monkeypatch)
    assert DEV_FILE in preview
    assert PROD_FILE not in preview


# --- A table whose file has capitals ----------------------------------------------------------


def test_convert_imports_a_table_by_the_name_its_file_has(
        project: Path, warehouse: Warehouse) -> None:
    """8.10's add_references(["ops.Job_Runs"]) made such a file, and Hive reads any capitals."""
    (project / "tables/ops/job_runs.py").unlink()
    write_file(project, "tables/ops/Job_Runs.py", JOB_RUNS.replace("job_runs = ", "Job_Runs = ")
               .replace('"ops.job_runs"', '"ops.Job_Runs"'))
    (project / DEV_FILE).unlink()
    with contextlib.redirect_stdout(io.StringIO()):
        onboarding.convert("late", LATE_RUNS, query=warehouse.query)

    assert [path.name for path in (project / "tables/ops").glob("*.py")
            if path.name != "__init__.py"] == ["Job_Runs.py"]
    code = (project / "tables/mart_dev/late_runs_team_x.py").read_text(encoding="utf-8")
    assert "from tables.ops.Job_Runs import Job_Runs" in code
    create_and_write(project, "mart_dev.late_runs_team_x", warehouse)
    assert len(warehouse.rows_of("mart_dev.late_runs_team_x")) > 0


# --- The how-tos ------------------------------------------------------------------------------


def commands_to_go_back_with() -> list[str]:
    """Each git command how-to 28 gives, whole, for a Project whose Upgrade was committed."""
    going_back = re.split(r"(?m)^### ", section_of(UPGRADE_HOW_TO, "Steps"))[-1]
    [way] = [each for each in re.split(r"(?m)^- ", going_back) if "Upgrade's\n  commit" in each
             or "Upgrade's commit" in each]
    found = re.findall(r"`(git [^`]+)`|^ +(git .+)$", way, re.MULTILINE)
    return [" ".join((quoted or alone).split()) for quoted, alone in found]


@needs_git
@pytest.mark.parametrize("since", ["the_log_uncommitted", "the_log_committed", "a_merge"])
def test_how_to_28s_way_back_works_once_tables_have_been_written_on_9(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None, since: str) -> None:
    root = tmp_path / "project"
    shutil.copytree(test_upgrades.UPGRADE_FROM / "8.10" / "starter", root)
    git(root, "init", "-q", "-b", "work")
    for name, value in {"user.email": "test@example.com", "user.name": "test",
                        "core.longpaths": "true", "core.autocrlf": "false"}.items():
        git(root, "config", name, value)

    def commit_all(message: str) -> str:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", message)
        return git(root, "rev-parse", "HEAD")

    before = commit_all("The Project on 8.10")
    test_upgrades.upgrade_whole(root, monkeypatch)
    upgrade = commit_all("Upgrade to 9")
    with project_on_the_path(root, ("tables", "building_blocks")):
        written = next(each for each in Project(root).tables if isinstance(each, SavedTable))
        written.write(lambda hive: None)
    if since != "the_log_uncommitted":
        commit_all("A day's run")
    if since == "a_merge":
        git(root, "checkout", "-q", "-b", "notes", upgrade)
        write_file(root, "admin/notes.md", "A colleague's note.\n")
        commit_all("A note")
        git(root, "checkout", "-q", "work")
        git(root, "merge", "-q", "--no-ff", "-m", "Merge the note", "notes")
    write_file(root, "tables/notes.txt", "Not committed.\n")

    # Each stops the test where git refuses it.
    for command in commands_to_go_back_with():
        program, *arguments = shlex.split(re.sub(r"<[^>]+>", upgrade, command))
        assert program == "git"
        git(root, *arguments)

    assert git(root, "status", "--porcelain", "--ignored") == ""
    assert git(root, "diff", "--name-status", before, "HEAD") == ""


def test_how_to_8_says_what_to_do_in_prod_once_a_table_is_promoted_again() -> None:
    [path] = how_to_page.HOW_TOS.glob("08_*.py")
    [step] = [each for each in re.split(r"(?m)^### ", section_of(path, "Steps"))
              if "Promote a finished table" in each.partition("\n")[0]]
    words = " ".join(without_outputs(step).split())
    assert "project.check(query)" in words
    assert ".export()" in words
