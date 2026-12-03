"""A Self-read is never a loop: Toolbox 8.11, ticket 01.

The map's Q12, and CONTEXT.md's Self-read: a table's write reading its own rows reads the rows
held before this write, so the table never waits on itself, however its Statement reads them.
run_tables, build_run, project.check, the Project lineage and export_lineage leave a table's
read of itself out of what it waits on; a loop through two or more tables is still refused.

The tables are written on the stand-in warehouse that keeps what each write gives it
(tools/workflow_warehouse.py), each holding rows before its write, so a test reads back that
the write read those.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest
from conftest import toolbox_module
from workflow_warehouse import Stored, Warehouse

from sqlglot_composer import (
    FROM,
    INSERT_OVERWRITE,
    SELECT,
    WHERE,
    Table,
    at_least,
    derived,
    equals,
    export_lineage,
    project,
    set_admin_log,
    statement,
)

NOW = datetime.datetime(2026, 12, 3, 9, 30, 0)

# Each Table notebook's logic cell, by its table. mart.kept reads itself in FROM, keeping its
# rows of 2 jobs or more; mart.seen reads itself in a JOIN, counting the jobs of each team it
# held before; mart.seen_count reads mart.seen.
TABLES = '''
from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Table,
                              at_least, count_rows, equals, statement)
from example_database import jobs

kept = Table("mart.kept", columns={"team": "string", "jobs": "bigint"}, key=["team"],
             location="/data/your_team/mart.db/kept")
seen = Table("mart.seen", columns={"team": "string", "jobs": "bigint"}, key=["team"],
             location="/data/your_team/mart.db/seen")
seen_count = Table("mart.seen_count", columns={"teams": "bigint"},
                   location="/data/your_team/mart.db/seen_count")
'''
LOGIC = {
    "mart.kept": TABLES + '''

def write():
    return statement(INSERT_OVERWRITE(kept), SELECT(kept.team, kept.jobs), FROM(kept),
                     WHERE(at_least(kept.jobs, 2)))
''',
    "mart.seen": TABLES + '''

def write():
    return statement(INSERT_OVERWRITE(seen), SELECT(jobs.team, AS(count_rows(), "jobs")),
                     FROM(jobs), JOIN(seen, ON=equals(seen.team, jobs.team)),
                     GROUP_BY(jobs.team))
''',
    "mart.seen_count": TABLES + '''

def write():
    return statement(INSERT_OVERWRITE(seen_count), SELECT(AS(count_rows(), "teams")),
                     FROM(seen))
''',
}
# The rows each table holds before its write.
HELD = {
    "mart.kept": [("data", 1), ("finance", 2), ("web", 3)],
    "mart.seen": [("finance", 10), ("web", 7)],
    "mart.seen_count": [(0,)],
}


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project with LOGIC's three Table folders, the time pinned, the Admin log unmoved."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    for name, logic in LOGIC.items():
        template = name.replace(".", "_")
        (tmp_path / "admin" / "templates" / f"{template}.py").write_text(
            f"# %%\n# logic\n{logic}", encoding="utf-8")
        project.new_table(name, template=template)
    return tmp_path


@pytest.fixture
def warehouse(started: Path) -> Warehouse:
    """The stand-in warehouse, each table of LOGIC in it holding HELD's rows."""
    held = Warehouse(database="ops")
    for name, rows in HELD.items():
        table = project.load(name).write()._write
        held.tables[name] = Stored(table, list(rows))
    return held


def rows(warehouse: Warehouse, name: str) -> list[tuple[object, ...]]:
    return sorted(warehouse.rows_of(name).itertuples(index=False, name=None))


# --- run_tables ------------------------------------------------------------------------------


def test_a_self_from_is_written_from_the_rows_held_before_its_write(
        warehouse: Warehouse, capsys: pytest.CaptureFixture[str]) -> None:
    project.run_tables(execute=warehouse.execute, tables=["mart.kept"])
    assert capsys.readouterr().out == "1 of 1: mart.kept  worked\n"
    assert rows(warehouse, "mart.kept") == [("finance", 2), ("web", 3)]


def test_a_self_join_is_written_from_the_rows_held_before_its_write(
        warehouse: Warehouse) -> None:
    project.run_tables(execute=warehouse.execute, tables=["mart.seen"])
    # ops.jobs has two finance jobs and one web job; data's, never held, is left out.
    assert rows(warehouse, "mart.seen") == [("finance", 2), ("web", 1)]


def test_a_table_reading_a_self_reader_waits_on_it_alone(
        warehouse: Warehouse, capsys: pytest.CaptureFixture[str]) -> None:
    project.run_tables(execute=warehouse.execute)
    printed = capsys.readouterr().out.splitlines()
    assert [line.split()[3] for line in printed] == ["mart.kept", "mart.seen",
                                                     "mart.seen_count"]
    assert rows(warehouse, "mart.seen_count") == [(2,)]


# A table that reads the other one: two of them, each reading the other, are a loop.
PING_PONG = '''
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Table, statement

ping = Table("mart.ping", columns={"n": "bigint"}, location="/data/your_team/mart.db/ping")
pong = Table("mart.pong", columns={"n": "bigint"}, location="/data/your_team/mart.db/pong")


def write():
    return statement(INSERT_OVERWRITE(<TABLE>), SELECT(<OTHER>.n), FROM(<OTHER>))
'''


def make_a_loop(root: Path) -> None:
    """Add mart.ping and mart.pong to the Project, each reading the other."""
    for table, other in (("ping", "pong"), ("pong", "ping")):
        logic = PING_PONG.replace("<TABLE>", table).replace("<OTHER>", other)
        (root / "admin" / "templates" / f"{table}.py").write_text(
            f"# %%\n# logic\n{logic}", encoding="utf-8")
        project.new_table(f"mart.{table}", template=table)


def test_a_loop_of_two_tables_is_still_refused_naming_only_its_tables(started: Path) -> None:
    make_a_loop(started)
    with pytest.raises(ValueError, match="go round in a loop") as refused:
        project.run_tables()
    message = " ".join(str(refused.value).split())
    assert "mart.ping writes mart.ping, which mart.pong reads" in message
    assert "mart.pong writes mart.pong, which mart.ping reads" in message
    assert "mart.kept" not in message and "mart.seen" not in message


# --- project.check and the Project lineage ---------------------------------------------------


def test_check_names_no_loop_for_a_self_read(started: Path) -> None:
    assert "loop" not in repr(project.check())


def test_check_names_a_loop_of_two_tables_beside_a_self_read(started: Path) -> None:
    make_a_loop(started)
    report = repr(project.check())
    assert "A loop among your tables: mart.ping reads mart.pong; mart.pong reads " \
           "mart.ping." in " ".join(report.split())
    assert "mart.seen reads" not in report and "mart.kept reads" not in report


def test_the_project_lineage_draws_a_self_read_as_a_read_of_its_earlier_rows(
        started: Path) -> None:
    project.export_project_lineage()
    (html_file,) = (started / "admin" / "lineage").glob("*.html")
    page = html_file.read_text(encoding="utf-8")
    markdown = html_file.with_suffix(".md").read_text(encoding="utf-8")
    assert "A loop among" not in markdown and "In a loop" not in markdown
    assert '<p class="loopnote">' not in page and 'class="e loop"' not in page
    assert "- Reads: its own rows held before each write (a Self-read, never a loop)\n" in \
        markdown
    assert ("- Reads: ops.jobs, and its own rows held before each write (a Self-read, never a "
            "loop)\n") in markdown


# --- build_run --------------------------------------------------------------------------------


def test_a_scheduled_run_builds_a_self_reader_once_before_what_reads_it(
        started: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    project.new_scheduled_run("weekly")
    monkeypatch.chdir(started / "scheduled_runs" / "weekly")
    # This module's names stand for the run notebook's: its parameters cell's START_FROM.
    monkeypatch.setitem(globals(), "START_FROM", "")

    def statements() -> dict[str, object]:
        return {"count": project.load("mart.seen_count").write()}

    built = project.build_run(statements)
    assert [step.table for step in built.steps] == ["mart.seen", "mart.seen_count"]
    assert "-- 1 of 2: mart.seen (read by mart.seen_count)" in capsys.readouterr().out


def test_a_scheduled_run_builds_a_self_reader_it_names_itself(
        started: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    project.new_scheduled_run("weekly")
    monkeypatch.chdir(started / "scheduled_runs" / "weekly")
    monkeypatch.setitem(globals(), "START_FROM", "")

    def statements() -> list[object]:
        return [project.load("mart.kept").write(), project.load("mart.seen").write()]

    built = project.build_run(statements)
    assert [step.table for step in built.steps] == ["mart.kept", "mart.seen"]
    assert "Built 2 Statements in order" in capsys.readouterr().out


# --- export_lineage ---------------------------------------------------------------------------

daily = Table("mart.daily", columns={"team": "string", "jobs": "bigint"},
              location="/data/your_team/mart.db/daily")


def test_export_lineage_draws_a_self_read_from_the_rows_held_before_the_write(
        tmp_path: Path) -> None:
    again = statement(INSERT_OVERWRITE(daily), SELECT(daily.team, daily.jobs), FROM(daily),
                      WHERE(equals(daily.team, "web")))
    html_file, markdown_file = export_lineage(again, to=tmp_path / "lineage.html")
    page = html_file.read_text(encoding="utf-8")
    markdown = markdown_file.read_text(encoding="utf-8")
    assert "It reads the rows that mart.daily held before this write: a Self-read." in markdown
    assert "`team` comes from mart.daily.team, held before this write" in markdown
    assert "mart.daily, before this write" in page
    assert "rows held before this write" in page


def test_a_self_read_in_a_derived_table_is_of_the_rows_held_before_the_write(
        tmp_path: Path) -> None:
    held = derived("held", statement(SELECT(daily.team, daily.jobs), FROM(daily)))
    again = statement(INSERT_OVERWRITE(daily), SELECT(held.team, held.jobs), FROM(held),
                      WHERE(at_least(held.jobs, 2)))
    html_file, markdown_file = export_lineage(again, to=tmp_path / "lineage.html")
    markdown = markdown_file.read_text(encoding="utf-8")
    assert "It reads the rows that mart.daily held before this write: a Self-read." in markdown
    assert "mart.daily, before this write" in html_file.read_text(encoding="utf-8")


other = Table("mart.other", columns={"team": "string", "jobs": "bigint"},
              location="/data/your_team/mart.db/other")


def test_a_self_read_waits_on_a_write_of_its_table_given_before_it(tmp_path: Path) -> None:
    # first writes mart.daily from mart.other, which fill writes after it; then keeps reads
    # mart.daily, its own table, and so the rows first left there.
    first = statement(INSERT_OVERWRITE(daily), SELECT(other.team, other.jobs), FROM(other))
    keeps = statement(INSERT_OVERWRITE(daily), SELECT(daily.team, daily.jobs), FROM(daily),
                      WHERE(at_least(daily.jobs, 2)))
    fill = statement(INSERT_OVERWRITE(other), SELECT(daily_of_jobs.team, daily_of_jobs.jobs),
                     FROM(daily_of_jobs))
    _, markdown_file = export_lineage(first, keeps, fill, to=tmp_path / "lineage.html")
    markdown = markdown_file.read_text(encoding="utf-8")
    order = [markdown.index(f"\n## {name}\n") for name in ("fill", "first", "keeps")]
    assert order == sorted(order)


daily_of_jobs = Table("ops.daily_of_jobs", columns={"team": "string", "jobs": "bigint"})


def test_export_lineage_still_refuses_a_loop_of_two_statements() -> None:
    one = statement(INSERT_OVERWRITE(other), SELECT(daily.team, daily.jobs), FROM(daily))
    two = statement(INSERT_OVERWRITE(daily), SELECT(other.team, other.jobs), FROM(other),
                    WHERE(at_least(other.jobs, 1)))
    with pytest.raises(ValueError, match="one writes mart.other, which two reads"):
        export_lineage(one, two)
