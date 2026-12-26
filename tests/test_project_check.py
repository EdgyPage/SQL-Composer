"""project.check() in 9 (toolbox-9-build ticket 07, B13 and B14; spec story 13).

`Project(root).check()` names what waits on the user, a line for each, naming its file: a
Decision line still open, a `.hql` older than its table's `.py`, a table file that doesn't
import, with its error, and a stale pasted Toolbox folder. Given the user's query,
`check(query)` also compares each source table's columns with the warehouse, as
check_references does today. It changes nothing. The tests write a Project on disk, as a
user's is, and read back the report the user sees.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import add_byte_order_mark, project_on_the_path

from sqlglot_composer import Table as TableReference, notebooks, project_making
from sqlglot_composer.sql_builder.checks import git_hash
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.project import Project

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

TEAM_DAYS_FILE = '''"""mart_dev.team_days - one row per job and day."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

team_days = SavedTable(
    "mart_dev.team_days",
    columns={"job_id": "bigint", "dt": "string"},
    partitioned_by=["dt"], location="/data/your_team/dev/team_days",
)

{decisions}


def create() -> Statement:
    # TODO: my own note, no Decision line
    return create_table(team_days, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.dt), FROM(job_events))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(team_days), SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events, reads_all_partitions=True))
'''

ANSWERED = ('KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its INSERT '
            "OVERWRITE replaces the whole table\nWRITE = None")
KIND_OPEN = ("KIND = None  # TODO: nothing proposed: its INSERT OVERWRITE fills Partitions "
             "from its rows' own dt\nWRITE = None")
KIND_PLACEHOLDER = 'KIND = "<rebuilt or history>"\nWRITE = None'

BROKEN_FILE = '''"""mart_dev.broken_days - reads a table the Project doesn't have."""
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.no_such_table import no_such_table

broken_days = SavedTable("mart_dev.broken_days", columns={"job_id": "bigint"})
'''

TEAM_DAYS = "tables/mart_dev/team_days.py"

BLOCK = "building_blocks/minutes_per_job.py"
# Its docstring keeps the Template's own words, and "<BR>" is the user's text: neither is a
# blank.
FILLED_BLOCK = '''"""minutes_per_job - one row per job: its minutes.

    <NUMBER_COLUMN> names the column to add up, such as duration_mins.
"""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, derived, statement, sum_of,
)
from tables.ops.job_events import job_events

LINE_BREAK = "<BR>"


def minutes_per_job(reads: Condition) -> Table:
    return derived(
        "minutes_per_job",
        statement(
            SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "minutes")),
            FROM(job_events),
            WHERE(reads),
            GROUP_BY(job_events.job_id),
        ),
    )
'''


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder, worked in and on Python's path, as a notebook in it has it; its
    `tables` and `building_blocks` packages forgotten afterwards, so each test imports its
    own."""
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables", "building_blocks")):
        yield tmp_path


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _project(root: Path, decisions: str = ANSWERED) -> Project:
    """A Project with a source, ops.job_events, and a Saved table, mart_dev.team_days, whose
    Decision lines are `decisions`."""
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, TEAM_DAYS, TEAM_DAYS_FILE.replace("{decisions}", decisions))
    return Project(root)


def _project_with_a_block(root: Path, block: str) -> Project:
    """The Project of `_project`, its Saved table importing the Building block `block`."""
    project = _project(root)
    text = (root / TEAM_DAYS).read_text(encoding="utf-8")
    first_import = "from tables.ops.job_events import job_events\n"
    _write(root, TEAM_DAYS, text.replace(
        first_import,
        f"from building_blocks.minutes_per_job import minutes_per_job\n{first_import}"))
    _write(root, BLOCK, block)
    return project


def _lines(report: object) -> list[str]:
    return str(report).splitlines()


def _lines_naming(report: object, *words: str) -> list[str]:
    return [line for line in _lines(report) if all(word in line for word in words)]


def _snapshot(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts}


# Decision lines waiting on the user


def test_an_open_decision_line_is_named_with_its_file(root: Path) -> None:
    project = _project(root, KIND_OPEN)
    assert _lines_naming(project.check(), "KIND", TEAM_DAYS, "waits on you")


def test_a_decision_line_holding_a_placeholder_is_named_with_its_file(root: Path) -> None:
    project = _project(root, KIND_PLACEHOLDER)
    assert _lines_naming(project.check(), "KIND", TEAM_DAYS, "waits on you")


def test_a_decision_line_whose_text_holds_angle_brackets_is_not_named(root: Path) -> None:
    project = _project(root, ANSWERED + '\nNOTE = "keep each <b> tag"')
    assert not _lines_naming(project.check(), "NOTE")


def test_an_answered_decision_line_and_a_todo_of_your_own_are_not_named(root: Path) -> None:
    project = _project(root, ANSWERED)
    report = project.check()
    assert not _lines_naming(report, "KIND")
    assert not _lines_naming(report, "waits on you")


# A .hql older than its .py


def test_a_hql_older_than_its_py_is_named_with_the_call_that_writes_it_again(
        root: Path) -> None:
    project = _project(root)
    hql = _write(root, "tables/mart_dev/team_days.hql", "-- exported earlier\n")
    py_time = (root / TEAM_DAYS).stat().st_mtime
    os.utime(hql, (py_time - 3600, py_time - 3600))
    found = _lines_naming(project.check(), "tables/mart_dev/team_days.hql")
    assert found
    assert any("export()" in line for line in found)


@pytest.mark.parametrize(("older_by", "named"), [(50, False), (70, True)])
def test_a_hql_is_named_only_when_its_py_is_over_a_minute_newer(
        root: Path, older_by: int, named: bool) -> None:
    # Git keeps no file's time: a clone writes the two files moments apart, in any order.
    project = _project(root)
    hql = _write(root, "tables/mart_dev/team_days.hql", "-- exported\n")
    py_time = (root / TEAM_DAYS).stat().st_mtime
    os.utime(hql, (py_time - older_by, py_time - older_by))
    assert bool(_lines_naming(project.check(), "team_days.hql")) is named


def test_a_hql_that_is_still_the_tables_hive_is_not_named_however_old(root: Path) -> None:
    # Git keeps no file's time: a pull that changes only a comment of the .py makes it newer.
    project = _project(root)
    project.table("mart_dev.team_days").export()
    hql, file = root / "tables/mart_dev/team_days.hql", root / TEAM_DAYS
    file.write_text(file.read_text(encoding="utf-8") + "\n# A note.\n", encoding="utf-8")
    hour_before = file.stat().st_mtime - 3600
    os.utime(hql, (hour_before, hour_before))
    assert not _lines_naming(project.check(), "team_days.hql")


def test_a_hql_newer_than_its_py_is_not_named(root: Path) -> None:
    project = _project(root)
    hql = _write(root, "tables/mart_dev/team_days.hql", "-- exported since\n")
    py_time = (root / TEAM_DAYS).stat().st_mtime
    os.utime(hql, (py_time + 3600, py_time + 3600))
    assert not _lines_naming(project.check(), "team_days.hql")


# A table file that doesn't import


def test_a_table_file_that_does_not_import_is_named_with_its_error(root: Path) -> None:
    project = _project(root)
    _write(root, "tables/mart_dev/broken_days.py", BROKEN_FILE)
    report = project.check()
    assert _lines_naming(report, "tables/mart_dev/broken_days.py")
    assert "tables.ops.no_such_table" in str(report)


def test_a_file_that_does_not_import_leaves_the_other_tables_checked(root: Path) -> None:
    project = _project(root, KIND_OPEN)
    _write(root, "tables/mart_dev/broken_days.py", BROKEN_FILE)
    assert _lines_naming(project.check(), "KIND", TEAM_DAYS, "waits on you")


# A table whose write doesn't build


def test_a_copied_table_file_is_named_with_the_table_it_holds(root: Path) -> None:
    project = _project(root)
    copy = _write(root, "tables/mart_dev/team_days_old.py",
                  (root / TEAM_DAYS).read_text(encoding="utf-8"))
    [line] = _lines_naming(project.check(), "tables/mart_dev/team_days_old.py")
    assert "mart_dev.team_days" in line.replace("mart_dev.team_days_old", "")
    assert "doesn't import" not in line
    assert "move" in line.lower() or "rename" in line.lower()
    copy.unlink()
    assert _lines(project.check()) == ["Nothing to do: 2 tables checked."]


def test_the_projects_tables_leave_out_a_copied_table_file(root: Path) -> None:
    project = _project(root)
    _write(root, "tables/mart_dev/team_days_old.py",
           (root / TEAM_DAYS).read_text(encoding="utf-8"))
    assert [table._name for table in project.tables] == ["mart_dev.team_days", "ops.job_events"]


def test_a_table_whose_write_does_not_build_is_named_with_its_error(root: Path) -> None:
    project = _project(root)
    before, write = TEAM_DAYS_FILE.replace("{decisions}", ANSWERED).split("def write()")
    write = write.replace("job_events.job_id", "job_events.gone")
    _write(root, TEAM_DAYS, before + "def write()" + write)
    report = project.check()
    assert not report.ok
    assert _lines_naming(report, TEAM_DAYS, "write()", "gone")


def test_a_table_that_asks_the_warehouse_before_it_is_connected_needs_no_change(root: Path
                                                                                ) -> None:
    project = _project(root)
    # As warehouse.py itself refuses, whose words check() goes by.
    _write(root, "warehouse.py", project_making.WAREHOUSE_TEXT)
    _write(root, TEAM_DAYS, 'from warehouse import query\n\nquery("SELECT 1")\n')
    [line] = _lines_naming(project.check(), f"{TEAM_DAYS} doesn't import")
    assert "needs no change" in line
    assert "connect(...), as admin/workbench.ipynb does" in line
    assert "Fix the file" not in line
    assert ".." not in line.replace("(...)", "")


# A stale pasted Toolbox folder


def _paste_toolbox(root: Path, *, extra: str | None = None, edited: bool = False) -> None:
    """A Toolbox folder pasted into the Project, as an export's: its version.txt lists each
    file with its hash. `extra` is a file left over from an older paste, not listed; `edited`
    changes a listed file after its hash was taken."""
    folder = root / "sqlglot_composer"
    files = {"__init__.py": '"""The Toolbox."""\n', "core/__init__.py": "",
             "core/engine.py": "ENGINE = 1\n"}
    for name, text in files.items():
        _write(folder, name, text)
    listed = [f"{git_hash(text.encode('utf-8'))}  {name}"
              for name, text in sorted(files.items())]
    _write(folder, "version.txt", "sqlglot Composer 9.0\n"
           "exported 2026-12-20 10:00 from dev commit 0123456\n" + "\n".join(listed) + "\n")
    if extra:
        _write(folder, extra, "OLD = True\n")
    if edited:
        _write(folder, "core/engine.py", "ENGINE = 2\n")


def test_a_file_left_in_the_pasted_toolbox_folder_is_named(root: Path) -> None:
    project = _project(root)
    _paste_toolbox(root, extra="core/old_engine.py")
    assert _lines_naming(project.check(), "core/old_engine.py")


def test_a_file_of_the_pasted_toolbox_folder_that_differs_is_named(root: Path) -> None:
    project = _project(root)
    _paste_toolbox(root, edited=True)
    assert _lines_naming(project.check(), "core/engine.py")


@pytest.mark.parametrize("is_there", [True, False])
def test_the_pasted_toolbox_folders_gitignore_is_named_only_where_it_is_missing(
        root: Path, is_there: bool) -> None:
    # A hidden file, which the list of the folder's files passes over and a copy may leave out.
    project = _project(root)
    _paste_toolbox(root)
    folder = root / "sqlglot_composer"
    version = folder / "version.txt"
    _write(folder, "version.txt", version.read_text(encoding="utf-8")
           + f"{git_hash(b'__pycache__/')}  .gitignore\n")
    if is_there:
        (folder / ".gitignore").write_bytes(b"__pycache__/")
    assert bool(_lines_naming(project.check(), "sqlglot_composer")) is not is_there


def test_a_pasted_toolbox_folder_as_its_download_has_it_is_not_named(root: Path) -> None:
    project = _project(root)
    _paste_toolbox(root)
    assert not _lines_naming(project.check(), "sqlglot_composer")


# Nothing waiting, and nothing changed


def test_a_project_with_nothing_waiting_names_no_file(root: Path) -> None:
    project = _project(root)
    report = project.check()
    assert _lines(report)
    assert not _lines_naming(report, "tables/")


def test_check_changes_no_file(root: Path) -> None:
    project = _project(root, KIND_OPEN)
    hql = _write(root, "tables/mart_dev/team_days.hql", "-- exported earlier\n")
    py_time = (root / TEAM_DAYS).stat().st_mtime
    os.utime(hql, (py_time - 3600, py_time - 3600))
    _write(root, "tables/mart_dev/broken_days.py", BROKEN_FILE)
    before = _snapshot(root)
    project.check()
    assert _snapshot(root) == before


# check(query): each source table's columns compared with the warehouse


def _warehouse(minutes_type: str = "int") -> StandIn:
    """A warehouse holding ops.job_events, its minutes column of type `minutes_type`."""
    return StandIn(TableReference(
        "ops.job_events",
        columns={"event_id": "bigint", "job_id": "bigint", "minutes": minutes_type,
                 "dt": "string"},
        partitioned_by=["dt"]))


def test_a_source_table_that_differs_from_the_warehouse_is_named_with_the_line_to_change(
        root: Path) -> None:
    project = _project(root)
    report = project.check(_warehouse("bigint"))
    assert "ops.job_events" in str(report)
    assert "minutes is bigint in the table" in str(report)


def test_a_clean_project_whose_source_differs_from_the_warehouse_is_not_all_clear(
        root: Path) -> None:
    project = _project(root)
    report = project.check(_warehouse("bigint"))
    assert not report.ok
    assert "Nothing to do" not in str(report)


def test_a_source_table_that_matches_the_warehouse_reports_no_difference(root: Path) -> None:
    project = _project(root)
    report = project.check(_warehouse())
    assert "differs" not in str(report)
    assert "is bigint in the table" not in str(report)


def test_check_with_query_reads_the_sources_columns_and_only_the_saved_tables_formats(
        root: Path) -> None:
    project = _project(root)
    warehouse = _warehouse()
    project.check(warehouse)
    assert warehouse.sent == ["DESCRIBE ops.job_events",
                              "DESCRIBE FORMATTED mart_dev.team_days"]


def test_check_without_query_compares_no_columns(root: Path) -> None:
    project = _project(root)
    _write(root, "tables/ops/job_events.py",
           JOB_EVENTS_FILE.replace('"minutes": "int"', '"minutes": "bigint"'))
    report = project.check()
    assert "is bigint in the table" not in str(report)


# What 8.x's check() named and 9's missed (ticket 43)


@pytest.mark.parametrize("blank", ["<LOCATION>", "<PROD_LOCATION_ROOT>/mart_dev.db/team_days"])
def test_a_blank_left_in_quotes_is_named_with_its_file(root: Path, blank: str) -> None:
    project = _project(root)
    text = (root / TEAM_DAYS).read_text(encoding="utf-8")
    _write(root, TEAM_DAYS, text.replace("/data/your_team/dev/team_days", blank))
    report = project.check()
    assert not report.ok
    assert _lines_naming(report, TEAM_DAYS, blank.split("/")[0])


def _write_saved_table(root: Path, name: str, reads: str) -> None:
    """A Saved table in mart_dev whose write() reads the Saved table `reads` of mart_dev,
    imported inside write(), so each file imports even when the two read each other."""
    imported = "" if reads == name else f"    from tables.mart_dev.{reads} import {reads}\n"
    _write(root, f"tables/mart_dev/{name}.py", f'''"""mart_dev.{name}."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, statement
from sqlglot_composer.saved_tables import SavedTable

{name} = SavedTable("mart_dev.{name}", columns={{"job_id": "bigint"}},
                    location="/data/your_team/dev/{name}")

KIND = "rebuilt"
WRITE = None


def write() -> Statement:
{imported}    return statement(INSERT_OVERWRITE({name}), SELECT({reads}.job_id), FROM({reads}))
''')


def test_a_loop_of_two_tables_is_named_with_both_their_files(root: Path) -> None:
    _write_saved_table(root, "ping", reads="pong")
    _write_saved_table(root, "pong", reads="ping")
    report = Project(root).check()
    assert not report.ok
    assert _lines_naming(report, "loop", "mart_dev.ping", "mart_dev.pong")
    assert _lines_naming(report, "tables/mart_dev/ping.py")
    assert _lines_naming(report, "tables/mart_dev/pong.py")


def _import_at_the_top(root: Path, name: str, reads: str) -> None:
    """Move a Saved table's import of the table it reads to the top of its file."""
    path = root / f"tables/mart_dev/{name}.py"
    imported = f"from tables.mart_dev.{reads} import {reads}\n"
    text = path.read_text(encoding="utf-8").replace(f"    {imported}", "")
    path.write_text(text.replace("\n\n", f"\n{imported}\n", 1), encoding="utf-8")


def test_a_loop_of_two_tables_that_import_each_other_at_the_top_is_named(root: Path) -> None:
    _write_saved_table(root, "ping", reads="pong")
    _write_saved_table(root, "pong", reads="ping")
    _write_saved_table(root, "scores", reads="ping")
    for name, reads in {"ping": "pong", "pong": "ping", "scores": "ping"}.items():
        _import_at_the_top(root, name, reads)
    report = Project(root).check()
    assert not report.ok
    loop = _lines_naming(report, "loop", "mart_dev.ping reads mart_dev.pong",
                         "mart_dev.pong reads mart_dev.ping")
    assert loop
    assert "mart_dev.scores" not in str(loop)
    files = [line.strip() for line in report.lines]
    assert "tables/mart_dev/ping.py" in files
    assert "tables/mart_dev/pong.py" in files
    assert "tables/mart_dev/scores.py" not in files


def test_a_table_that_reads_itself_is_not_named_beside_a_loop(root: Path) -> None:
    _write_saved_table(root, "ping", reads="pong")
    _write_saved_table(root, "pong", reads="ping")
    _write_saved_table(root, "balances", reads="balances")
    report = Project(root).check()
    assert _lines_naming(report, "loop")
    assert not _lines_naming(report, "balances")


@pytest.mark.parametrize(("line", "values"), [
    ('KIND = "daily"', ["rebuilt", "history"]),
    ('WRITE = "sometimes"', ["append", "replace_partition", "new_rows", "newest_version"]),
])
def test_a_kind_or_write_that_isnt_one_of_its_values_is_named_with_those_it_takes(
        root: Path, line: str, values: list[str]) -> None:
    decisions = {"KIND": 'KIND = "history"', "WRITE": 'WRITE = "append"'}
    name, bad_value = line.split(" = ")
    project = _project(root, "\n".join({**decisions, name: line}.values()))
    report = project.check()
    assert not report.ok
    assert _lines_naming(report, TEAM_DAYS, name, bad_value.strip('"'), *values)


def test_check_of_a_folder_that_is_no_project_does_not_say_nothing_to_do(root: Path) -> None:
    _project(root)
    (root / "admin").mkdir()
    report = Project("admin").check()
    assert not report.ok
    assert "Nothing to do" not in str(report)
    assert "tables/" in str(report)


@pytest.mark.parametrize(("write", "said"), [
    ("", "write"), ("def write(day: str) -> Statement:", "'day'")],
    ids=["no write()", "a write() needing a value"])
def test_a_table_whose_write_cannot_be_called_is_named_with_why(
        root: Path, write: str, said: str) -> None:
    project = _project(root)
    before, body = TEAM_DAYS_FILE.replace("{decisions}", ANSWERED).split(
        "def write() -> Statement:")
    _write(root, TEAM_DAYS, before + (write + body if write else ""))

    report = project.check()

    assert not report.ok
    assert _lines_naming(report, TEAM_DAYS, said)


# Each file as it is on disk now, in the session that imported it (ticket 52)


def test_an_error_saved_after_the_import_is_named_until_it_is_mended(root: Path) -> None:
    project = _project(root)
    project.table("mart_dev.team_days")
    as_it_was = (root / TEAM_DAYS).read_text(encoding="utf-8")
    _write(root, TEAM_DAYS, as_it_was + "\nfrom tables.ops.gone import gone\n")

    broken = project.check()

    assert not broken.ok
    assert _lines_naming(broken, TEAM_DAYS, "doesn't import", "tables.ops.gone")
    _write(root, TEAM_DAYS, as_it_was)
    assert project.check().ok


def test_an_error_saved_in_a_building_block_after_the_import_is_named_until_it_is_mended(
        root: Path) -> None:
    project = _project_with_a_block(root, FILLED_BLOCK)
    project.table("mart_dev.team_days")
    _write(root, BLOCK, FILLED_BLOCK + "\nfrom tables.ops.gone import gone\n")

    broken = project.check()

    assert not broken.ok
    assert _lines_naming(broken, "tables.ops.gone")
    _write(root, BLOCK, FILLED_BLOCK)
    assert project.check().ok


def test_a_source_column_mended_after_the_import_is_compared_as_saved(root: Path) -> None:
    project = _project(root)
    warehouse = _warehouse("bigint")
    assert "minutes is bigint in the table" in str(project.check(warehouse))
    _write(root, "tables/ops/job_events.py",
           JOB_EVENTS_FILE.replace('"minutes": "int"', '"minutes": "bigint"'))

    assert "minutes is bigint in the table" not in str(project.check(warehouse))


def test_a_source_column_made_wrong_after_the_import_is_named(root: Path) -> None:
    project = _project(root)
    warehouse = _warehouse()
    assert "ops.job_events matches" in str(project.check(warehouse))
    _write(root, "tables/ops/job_events.py",
           JOB_EVENTS_FILE.replace('"minutes": "int"', '"minutes": "bigint"'))

    report = project.check(warehouse)

    assert not report.ok
    assert "minutes is int in the table" in str(report)


# A blank left in a Building block a table imports (ticket 52)


@pytest.mark.parametrize(("filled", "left", "blank"), [
    ('"minutes")', "<TOTAL_NAME>)", "<TOTAL_NAME>"),
    ('"minutes")', '"<TOTAL_NAME>")', "<TOTAL_NAME>"),
    ("sum_of(job_events.minutes)", "sum_of(job_events.<NUMBER_COLUMN>)", "<NUMBER_COLUMN>"),
    ("sum_of(job_events.minutes)", "sum_of(<the minutes>)", "<the minutes>"),
], ids=["bare", "in quotes", "a column", "in small letters"])
def test_a_blank_left_in_a_building_block_a_table_imports_is_named_until_it_is_filled_in(
        root: Path, filled: str, left: str, blank: str) -> None:
    assert FILLED_BLOCK.count(filled) == 1
    unfinished = FILLED_BLOCK.replace(filled, left)
    line = 1 + unfinished[:unfinished.index(left)].count("\n")
    project = _project_with_a_block(root, unfinished)

    report = project.check()

    assert not report.ok
    assert _lines_naming(report, BLOCK, blank, f"line {line} ")
    assert "<BR>" not in str(report)
    _write(root, BLOCK, FILLED_BLOCK)
    assert project.check().ok


def test_an_f_string_or_a_comparison_in_a_building_block_is_no_blank(root: Path) -> None:
    project = _project_with_a_block(root, FILLED_BLOCK.replace(
        'LINE_BREAK = "<BR>"',
        'TAG = "br"\nLINE_BREAK = f"<{TAG}>"\n'
        'IS_BETWEEN = f"{TAG}" < "c" and "c" > TAG'))

    assert project.check().ok


def test_a_blank_in_a_building_block_another_block_imports_is_named(root: Path) -> None:
    project = _project_with_a_block(root, FILLED_BLOCK.replace(
        "from tables.ops", "from building_blocks.day_read import DAY_READ\nfrom tables.ops"))
    _write(root, "building_blocks/day_read.py", '"""The day read."""\nDAY_READ = <RUN_DAY>\n')

    assert _lines_naming(project.check(), "building_blocks/day_read.py", "<RUN_DAY>")


def test_check_reads_a_building_block_in_the_encoding_it_names(root: Path) -> None:
    project = _project_with_a_block(root, FILLED_BLOCK)
    (root / BLOCK).write_bytes(
        f"# -*- coding: cp1252 -*-\n# Les minutes de Zoé\n{FILLED_BLOCK}".encode("cp1252"))

    assert project.check().ok


def test_a_check_of_a_second_project_leaves_pythons_path_as_it_was(
        root: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    second = _project(tmp_path_factory.mktemp("second"))
    path_before = list(sys.path)

    second.check()

    assert sys.path == path_before


def test_the_check_reads_its_own_project_while_another_is_open(
        root: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    _project(root).table("mart_dev.team_days")
    other = tmp_path_factory.mktemp("other")
    broken = _project(other)
    _write(other, TEAM_DAYS, "from tables.ops.gone import gone\n")

    assert _lines_naming(broken.check(), TEAM_DAYS, "doesn't import", "tables.ops.gone")
    assert Project(root).check().ok


# A table's file saved with a byte order mark, as Notepad saves one (ticket 80)


@pytest.mark.parametrize("decisions", [
    KIND_OPEN, KIND_PLACEHOLDER, "KIND = None  # Decision: choose one\nDAY = <RUN_DAY>",
], ids=["none", "placeholder", "in_a_file_still_to_fill_in"])
def test_an_open_decision_line_is_named_in_a_file_with_a_byte_order_mark(
        root: Path, decisions: str) -> None:
    project = _project(root, decisions)
    add_byte_order_mark(root / TEAM_DAYS)

    report = project.check()

    assert not report.ok
    assert _lines_naming(report, "KIND", TEAM_DAYS, "waits on you")


def test_a_blank_left_in_quotes_is_named_in_a_file_with_a_byte_order_mark(root: Path) -> None:
    project = _project(root)
    text = (root / TEAM_DAYS).read_text(encoding="utf-8")
    _write(root, TEAM_DAYS, text.replace("/data/your_team/dev/team_days", "<LOCATION>"))
    add_byte_order_mark(root / TEAM_DAYS)

    assert _lines_naming(project.check(), TEAM_DAYS, "<LOCATION>")


def test_a_kind_it_cant_take_is_named_in_a_file_with_a_byte_order_mark(root: Path) -> None:
    project = _project(root, 'KIND = "daily"\nWRITE = None')
    add_byte_order_mark(root / TEAM_DAYS)

    assert _lines_naming(project.check(), TEAM_DAYS, "KIND can't be", '"daily"')


def test_a_loop_of_two_files_with_a_byte_order_mark_that_import_each_other_is_named(
        root: Path) -> None:
    for name, reads in {"ping": "pong", "pong": "ping"}.items():
        _write_saved_table(root, name, reads)
        _import_at_the_top(root, name, reads)
        add_byte_order_mark(root / f"tables/mart_dev/{name}.py")

    assert _lines_naming(Project(root).check(), "loop", "mart_dev.ping reads mart_dev.pong",
                         "mart_dev.pong reads mart_dev.ping")


def test_check_reads_a_tables_file_in_the_encoding_it_names(root: Path) -> None:
    project = _project(root, KIND_OPEN)
    text = (root / TEAM_DAYS).read_text(encoding="utf-8")
    (root / TEAM_DAYS).write_bytes(
        f"# -*- coding: cp1252 -*-\n# Les jours de Zoé\n{text}".encode("cp1252"))

    assert _lines_naming(project.check(), "KIND", TEAM_DAYS, "waits on you")


# A Scheduled run that needs a table whose file is gone (ticket 94)

RUN = "scheduled_runs/nightly/nightly.ipynb"
HELPER = "scheduled_runs/nightly/helper.py"
NEEDS_GONE_DAYS = {
    "import_of_the_file": "from tables.mart_dev.gone_days import gone_days\n",
    "import_of_its_write": "from tables.mart_dev.gone_days import write as gone_days\n",
    "import_from_its_folder": "from tables.mart_dev import gone_days\n",
    # As a run made before 9 does.
    "load_by_name": 'daily = project.load("mart_dev.gone_days")\n',
    "read_by_name": 'daily = project.table_reference("mart_dev.gone_days")\n',
    # As a run of 9 does, whose project is Project(".").
    "table_by_name": 'daily = project.table("mart_dev.gone_days")\n',
}


def _write_run(root: Path, *cells: str) -> None:
    (root / RUN).parent.mkdir(parents=True)
    notebooks.write_notebook(root / RUN, [("code", cell) for cell in cells])


@pytest.mark.parametrize("needs", NEEDS_GONE_DAYS.values(), ids=NEEDS_GONE_DAYS)
def test_a_run_that_needs_a_table_with_no_file_is_named_with_the_table(root: Path, needs: str
                                                                       ) -> None:
    project = _project(root)
    _write_run(root, "%matplotlib inline", needs)
    report = project.check()
    assert not report.ok
    [line] = _lines_naming(report, RUN)
    assert "mart_dev.gone_days" in line or "tables/mart_dev/gone_days.py" in line


def test_a_helper_beside_a_run_that_needs_a_table_with_no_file_is_named(root: Path) -> None:
    project = _project(root)
    _write_run(root, "from helper import *")
    _write(root, HELPER, NEEDS_GONE_DAYS["import_of_the_file"])
    report = project.check()
    assert not report.ok
    [line] = _lines_naming(report, HELPER)
    assert "gone_days" in line


def test_a_run_whose_tables_all_have_a_file_is_not_named(root: Path) -> None:
    """Nor for a comment."""
    project = _project(root)
    _write_run(root, "from tables.mart_dev.team_days import team_days",
               "from tables.ops import job_events",
               "def statements():\n"
               '    # project.load("mart_dev.gone_days").write()\n'
               '    return {"team_days": project.load("mart_dev.team_days").write()}\n')
    report = project.check()
    assert report.ok, str(report)


def _write_run_papermill_saved(root: Path) -> None:
    """A run that needs a table with no file, with papermill's mark, as after a run."""
    _write_run(root, NEEDS_GONE_DAYS["import_of_the_file"])
    saved = json.loads((root / RUN).read_text(encoding="utf-8"))
    saved["metadata"]["papermill"] = {"version": "2.6"}
    (root / RUN).write_text(json.dumps(saved), encoding="utf-8")


def test_the_notebook_papermill_saved_of_a_past_run_is_not_named(root: Path) -> None:
    """It is a record, which no scheduler runs again."""
    project = _project(root)
    _write_run_papermill_saved(root)
    (root / RUN).rename((root / RUN).with_name("nightly_2026-09-24.ipynb"))
    report = project.check()
    assert report.ok, str(report)


def test_the_runs_own_notebook_is_named_even_where_papermill_saved_over_it(root: Path) -> None:
    """The scheduler runs it again the next day, as is_saved_output says."""
    project = _project(root)
    _write_run_papermill_saved(root)
    [line] = _lines_naming(project.check(), RUN)
    assert "gone_days" in line


# An Unchecked piece whose text has an operator at its top, beside another piece (ticket 94)

ODD_DAYS = "tables/mart_dev/odd_days.py"
ODD_DAYS_FILE = '''"""mart_dev.odd_days - the minutes of each job of one day."""
from sqlglot_composer import (
    AS, FROM, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement, all_of, any_of, equals,
    statement, unchecked_column, unchecked_condition,
)
from tables.ops.job_events import job_events

odd_days = SavedTable("mart_dev.odd_days", columns={"job_id": "bigint", "minutes": "int"},
                      location="/data/your_team/dev/odd_days")
KIND = "rebuilt"
WRITE = None


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(odd_days),
        SELECT(job_events.job_id, AS(<minutes>, "minutes")),
        FROM(job_events),
        WHERE(<where>),
    )
'''
MINUTES = "job_events.minutes"
OF_THE_DAY = 'equals(job_events.dt, "2026-09-24")'
AN_OR = """unchecked_condition("{id} RLIKE '7' OR {minutes} = 1", id=job_events.job_id,
                                minutes=job_events.minutes)"""
ONE_MORE = 'unchecked_column("{minutes} + 1", minutes=job_events.minutes)'
HOURS = 'unchecked_column("{minutes} DIV 60", minutes=job_events.minutes)'
THE_DAY_OR = ("job_events.dt = '2026-09-24' AND job_events.job_id RLIKE '7' "
              "OR job_events.minutes = 1")
# The minutes column, the WHERE, what is sent of them, and the text to write in its place.
WITHOUT_BRACKETS = {
    "an_or_in_a_where": (MINUTES, f"{OF_THE_DAY}, {AN_OR}", THE_DAY_OR,
                         "{id} RLIKE '7' OR {minutes} = 1"),
    "an_or_in_all_of": (MINUTES, f"all_of({OF_THE_DAY}, {AN_OR})", THE_DAY_OR,
                        "{id} RLIKE '7' OR {minutes} = 1"),
    "a_sum_taken_away": (f"100 - {ONE_MORE}", OF_THE_DAY, "100 - job_events.minutes + 1",
                         "{minutes} + 1"),
    "a_division_multiplied": (f"60 * {HOURS}", OF_THE_DAY, "60 * job_events.minutes DIV 60",
                              "{minutes} DIV 60"),
}
# Hive reads each of these as it is meant.
RIGHT_WITHOUT_BRACKETS = {
    "an_or_alone": (MINUTES, f"{AN_OR}, reads_all_partitions=True"),
    "an_or_in_any_of": (MINUTES, f"{OF_THE_DAY}, any_of({OF_THE_DAY}, {AN_OR})"),
    "an_and_in_a_where": (MINUTES, f"{OF_THE_DAY}, {AN_OR.replace(' OR ', ' AND ')}"),
    "an_operator_alone": (HOURS, OF_THE_DAY),
    "an_operator_compared": (MINUTES, f"{OF_THE_DAY}, equals({HOURS}, 1)"),
    "a_division_added_to": (f"{HOURS} + 1", OF_THE_DAY),
    "an_operator_in_a_call": (
        f"60 * {HOURS.replace('{minutes} DIV 60', 'nvl({minutes} DIV 60, 0)')}", OF_THE_DAY),
}


def _with_odd_days(root: Path, minutes: str, where: str) -> Project:
    """The Project of `_project`, and mart_dev.odd_days, written by hand."""
    project = _project(root)
    text = ODD_DAYS_FILE.replace("<minutes>", minutes).replace("<where>", where)
    if where.endswith(", reads_all_partitions=True"):
        text = text.replace(", reads_all_partitions=True", "").replace(
            "FROM(job_events)", "FROM(job_events, reads_all_partitions=True)")
    _write(root, ODD_DAYS, text)
    return project


def _closed_up(hive: str) -> str:
    """Without its blanks and line ends, which the Hive's layout chooses."""
    return "".join(hive.split())


@pytest.mark.parametrize("name", WITHOUT_BRACKETS)
def test_an_unchecked_piece_that_needs_brackets_keeps_the_hive_it_gives(root: Path, name: str
                                                                        ) -> None:
    """As a table that writes it now must."""
    minutes, where, sent, _ = WITHOUT_BRACKETS[name]
    _with_odd_days(root, minutes, where)
    assert _closed_up(sent) in _closed_up(Project(root).table("mart_dev.odd_days").hive())


@pytest.mark.parametrize("name", WITHOUT_BRACKETS)
def test_an_unchecked_piece_that_needs_brackets_is_named_with_where_they_go(
        root: Path, name: str) -> None:
    minutes, where, sent, text = WITHOUT_BRACKETS[name]
    report = _with_odd_days(root, minutes, where).check()
    assert not report.ok
    [line] = [each for each in report.lines if ODD_DAYS in each]
    assert _closed_up(sent) in _closed_up(line)
    assert f'"({text})"' in line

    mended = [each.replace(f'"{text}"', f'"({text})"') for each in (minutes, where)]
    report = _with_odd_days(root, *mended).check()
    assert report.ok, str(report)


@pytest.mark.parametrize("name", RIGHT_WITHOUT_BRACKETS)
def test_an_unchecked_piece_that_needs_no_brackets_is_not_named(root: Path, name: str) -> None:
    report = _with_odd_days(root, *RIGHT_WITHOUT_BRACKETS[name]).check()
    assert report.ok, str(report)
