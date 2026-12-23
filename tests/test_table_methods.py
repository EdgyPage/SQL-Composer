"""What a table does in 9 (toolbox-9-build ticket 05, B9; spec stories 10 and 11).

A source table's `Table` reads what is there: `latest_partition(query)` and `rows(query)`. A
`SavedTable` adds its logic's calls: `hive()`, `preview(query)`, `write(execute)`, `lineage()`
and `export()`, the `.hql` beside the table's `.py` and the Lineage state recorded. Each gives
the same Hive and rows as the 8.12 call it replaces, on the Example database. A column whose
name is one of these calls is still reached as `t.<name>`, as today; the call is then reached
through the class, as `SavedTable.hive(t)`.

The tests write a Project's `tables/` on disk, import each file as Python does, and read back
what the user sees: the text printed, the rows, the files written.
"""

from __future__ import annotations

import csv
import datetime
import importlib
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

from conftest import example_database as _example_database
from workflow_warehouse import Stored, Warehouse
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Column, equals, latest_partition, run_execute,
    run_query, show_hive, statement, to_hive,
)
from sqlglot_composer.project import Project
from sqlglot_composer.saved_tables import SavedTable, Table

# Dev's Example database, imported after the Toolbox, as conftest imports it.
example_database = _example_database()

JOB_RUNS_FILE = '''"""ops.job_runs - one row per run of a job."""
from sqlglot_composer.saved_tables import Table

job_runs = Table(
    "ops.job_runs",
    columns={"run_id": "bigint", "job_id": "bigint", "status": "string",
             "duration_mins": "int", "avg_retry_secs": "double", "dt": "string"},
    partitioned_by=["dt"],
    key=["run_id"],
)
'''

JOBS_FILE = '''"""ops.jobs - one row per job."""
from sqlglot_composer.saved_tables import Table

jobs = Table(
    "ops.jobs",
    columns={"job_id": "bigint", "job_name": "string", "team": "string", "region": "string"},
    key=["job_id"],
)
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
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, count_rows,
    create_table, equals, statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "events": "bigint", "minutes": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/mart_dev.db/job_days",
)

KIND = "rebuilt"
WRITE = None

DAYS = ["2026-09-23", "2026-09-24"]


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def rows(day: str) -> list[Clause]:
    return [
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, day)),
        GROUP_BY(job_events.job_id, job_events.dt),
    ]


def preview() -> Statement:
    return statement(*rows(DAYS[-1]))


def write() -> list[Statement]:
    return [statement(INSERT_OVERWRITE(job_days), *rows(day)) for day in DAYS]
'''

# A Saved table with columns named as two of its calls: `logic` and `rows`.
CLASHING_FILE = '''"""mart_dev.job_logic - each job's logic and rows."""
from sqlglot_composer import (
    AS, FROM, INSERT_OVERWRITE, SELECT, WHERE, Statement, create_table, equals, statement,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_logic = SavedTable(
    "mart_dev.job_logic",
    columns={"job_id": "bigint", "logic": "string", "rows": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    location="/data/your_team/mart_dev.db/job_logic",
)


def create() -> Statement:
    return create_table(job_logic, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, AS(job_events.event_type, "logic"),
                            AS(job_events.minutes, "rows"), job_events.dt),
                     FROM(job_events), WHERE(equals(job_events.dt, "2026-09-24")))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_logic), SELECT(job_events.job_id,
                     AS(job_events.event_type, "logic"), AS(job_events.minutes, "rows"),
                     job_events.dt),
                     FROM(job_events), WHERE(equals(job_events.dt, "2026-09-24")))
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder on Python's path, as a notebook in it has it, with its `admin/`; its
    `tables` and `building_blocks` packages forgotten afterwards, so each test imports its
    own."""
    (tmp_path / "admin").mkdir()
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    for name in [each for each in sys.modules
                 if each.split(".")[0] in ("tables", "building_blocks")]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _job_days(project: Path) -> SavedTable:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    return job_days


def _module(name: str) -> object:
    return sys.modules[f"tables.mart_dev.{name}"]


def _in_order(frame: pd.DataFrame) -> pd.DataFrame:
    """The rows sorted by every column, so two queries' rows compare in any order."""
    return frame.sort_values(list(frame.columns)).reset_index(drop=True)


# --- A source table: Table.latest_partition(query) and Table.rows(query) ---------------------


def test_a_source_tables_latest_partition_is_what_latest_partition_gives(project: Path) -> None:
    _write(project, "tables/ops/job_runs.py", JOB_RUNS_FILE)
    from tables.ops.job_runs import job_runs  # type: ignore[import-not-found]

    newest = job_runs.latest_partition(example_database.query)

    assert newest == latest_partition(example_database.job_runs.dt, example_database.query)
    assert newest == datetime.date(2026, 9, 24)


def test_a_partitioned_source_tables_rows_are_its_newest_partitions(project: Path) -> None:
    _write(project, "tables/ops/job_runs.py", JOB_RUNS_FILE)
    from tables.ops.job_runs import job_runs  # type: ignore[import-not-found]
    runs = example_database.job_runs
    newest = latest_partition(runs.dt, example_database.query).isoformat()
    every_column = [getattr(runs, name) for name in runs._columns]
    expected = run_query(statement(SELECT(*every_column), FROM(runs),
                                   WHERE(equals(runs.dt, newest))), example_database.query)

    got = job_runs.rows(example_database.query)

    assert list(got.columns) == list(expected.columns)
    pd.testing.assert_frame_equal(_in_order(got), _in_order(expected))


def test_a_source_table_with_no_partitions_gives_all_its_rows(project: Path) -> None:
    _write(project, "tables/ops/jobs.py", JOBS_FILE)
    from tables.ops.jobs import jobs  # type: ignore[import-not-found]
    known = example_database.jobs
    expected = run_query(statement(SELECT(*[getattr(known, name) for name in known._columns]),
                                   FROM(known)), example_database.query)

    got = jobs.rows(example_database.query)

    pd.testing.assert_frame_equal(_in_order(got), _in_order(expected))


def test_a_saved_table_is_a_table_that_reads_what_is_there(project: Path) -> None:
    job_days = _job_days(project)

    assert isinstance(job_days, Table)
    assert callable(job_days.latest_partition)
    assert callable(job_days.rows)


# --- A Saved table: hive(), preview(query), write(execute) ------------------------------------


def test_a_saved_tables_hive_is_what_its_notebooks_show_hive_printed(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    module = _module("job_days")
    expected = show_hive([module.create(), *module.write()])
    capsys.readouterr()

    text = job_days.hive()

    assert text == expected
    assert capsys.readouterr().out.strip() == expected.strip()


def test_a_saved_tables_preview_is_the_rows_run_query_gave(project: Path) -> None:
    job_days = _job_days(project)
    module = _module("job_days")
    expected = run_query(module.preview(), example_database.query)

    got = job_days.preview(example_database.query)

    assert not got.empty
    pd.testing.assert_frame_equal(got, expected)


def test_a_saved_tables_write_sends_each_write_through_execute(project: Path) -> None:
    job_days = _job_days(project)
    module = _module("job_days")
    expected: list[str] = []
    for each in module.write():
        run_execute(each, expected.append)
    sent: list[str] = []

    job_days.write(sent.append)

    writes = [hive for hive in sent if not hive.lstrip().upper().startswith("SET ")]
    assert writes == expected


def test_a_saved_tables_write_turns_on_dynamic_partitions_before_its_first_write(
        project: Path) -> None:
    job_days = _job_days(project)
    sent: list[str] = []

    job_days.write(sent.append)

    first_write = next(n for n, hive in enumerate(sent) if hive.startswith("INSERT"))
    settings = " ".join(sent[:first_write])
    assert "hive.exec.dynamic.partition=true" in settings
    assert "hive.exec.dynamic.partition.mode=nonstrict" in settings


# --- A Saved table: lineage() and export() ---------------------------------------------------


def test_a_saved_tables_lineage_is_written_beside_its_file_with_each_writes_hive(
        project: Path) -> None:
    job_days = _job_days(project)
    module = _module("job_days")

    html_file, markdown_file = job_days.lineage()

    assert html_file.exists() and markdown_file.exists()
    assert html_file.resolve().parent == (project / "tables" / "mart_dev" / "lineage").resolve()
    assert "job_days" in html_file.name
    markdown = markdown_file.read_text(encoding="utf-8")
    for each in module.write():
        assert to_hive(each) in markdown


def test_a_saved_tables_export_writes_its_hql_beside_its_py(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    module = _module("job_days")
    steps = [("create()", module.create()),
             *[(f"write()[{n}]", each) for n, each in enumerate(module.write())]]
    expected_steps = "\n\n".join(
        f"-- {n} of {len(steps)}: {name}\n{show_hive(step)}"
        for n, (name, step) in enumerate(steps, start=1))
    capsys.readouterr()

    job_days.export()

    hql = project / "tables" / "mart_dev" / "job_days.hql"
    assert hql.exists()
    assert b"\r\n" not in hql.read_bytes()  # the same file from every computer
    text = hql.read_text(encoding="utf-8")
    assert text.startswith("-- ")
    assert "job_days.py" in text.split("\n\n")[0]
    assert text.rstrip("\n").endswith(expected_steps)
    assert "job_days.hql" in capsys.readouterr().out


def test_a_saved_tables_export_records_the_lineage_state(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)

    job_days.export()

    state = project / "admin" / "lineage" / "lineage_state.csv"
    assert state.exists()
    with state.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    recorded = {row["column"] for row in rows if row["table"] == "mart_dev.job_days"}
    assert recorded >= {"job_id", "events", "minutes", "dt"}
    assert "Lineage state" in capsys.readouterr().out


def test_a_saved_tables_export_again_with_no_change_records_nothing_new(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days(project)
    job_days.export()
    state = project / "admin" / "lineage" / "lineage_state.csv"
    before = state.read_text(encoding="utf-8")
    hql_before = (project / "tables" / "mart_dev" / "job_days.hql").read_text(encoding="utf-8")
    capsys.readouterr()

    job_days.export()

    assert state.read_text(encoding="utf-8") == before
    assert (project / "tables" / "mart_dev" / "job_days.hql").read_text(
        encoding="utf-8") == hql_before
    assert "no change" in capsys.readouterr().out


# --- A column named as one of a table's calls ------------------------------------------------


def test_a_column_named_as_a_call_is_still_reached_as_today(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_logic.py", CLASHING_FILE)
    from tables.mart_dev.job_logic import job_logic  # type: ignore[import-not-found]

    assert isinstance(job_logic.logic, Column)
    assert isinstance(job_logic.rows, Column)
    assert str(job_logic.logic) == "job_logic.logic"
    # ROWS is a word of Hive's, so its Hive puts the name in backticks.
    assert str(job_logic.rows) == "job_logic.`rows`"


def test_a_call_a_column_hides_is_reached_through_the_class(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_logic.py", CLASHING_FILE)
    from tables.mart_dev.job_logic import job_logic  # type: ignore[import-not-found]
    module = _module("job_logic")
    expected = show_hive([module.create(), module.write()])
    capsys.readouterr()

    assert SavedTable.hive(job_logic) == expected
    pd.testing.assert_frame_equal(SavedTable.preview(job_logic, example_database.query),
                                  run_query(module.preview(), example_database.query))


def test_a_column_called_as_the_call_it_hides_is_refused_saying_how_to_reach_it(
        project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_logic.py", CLASHING_FILE)
    from tables.mart_dev.job_logic import job_logic  # type: ignore[import-not-found]

    with pytest.raises(TypeError) as refused:
        job_logic.rows(example_database.query)

    assert ("job_logic.rows is job_logic's column `rows`, not its method rows(...)"
            in str(refused.value))
    assert "SavedTable.rows(job_logic, ...)" in str(refused.value)


# --- The table's file as it is on disk now (ticket 44, A1) -----------------------------------

DATABASES_FILE = """DEV = {"database": "mart_dev", "location_root": "/data/your_team"}
PROD = {"database": "mart_prod", "location_root": "/data/prod_team"}
"""

# The day and the location edited, the file's size kept: Python can take such an edit, made in
# the same second, for the file it compiled before.
EDITS = {'"2026-09-23", "2026-09-24"': '"2026-09-21", "2026-09-22"',
         "mart_dev.db/job_days": "mart_dev.db/job_runs"}


def _edited(text: str, edits: dict[str, str]) -> str:
    for old, new in edits.items():
        assert text.count(old) == 1
        text = text.replace(old, new)
    return text


def _hive_given_by(call: str, table: SavedTable, project: Path) -> str:
    """The Hive a method of the table shows, sends or writes to a file."""
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame()

    if call == "hive":
        return table.hive()
    if call == "lineage":
        return table.lineage()[1].read_text(encoding="utf-8")
    if call == "export":
        table.export()
        return (project / "tables/mart_dev/job_days.hql").read_text(encoding="utf-8")
    if call == "preview":
        table.preview(query)
    else:
        getattr(table, call)(sent.append)
    return "\n".join(sent)


@pytest.mark.parametrize("call", ["hive", "preview", "write", "lineage", "export"])
def test_an_edit_of_the_tables_file_is_used_by_the_table_already_imported(
        project: Path, call: str) -> None:
    job_days = _job_days(project)
    assert "2026-09-24" in _hive_given_by(call, job_days, project)
    _write(project, "tables/mart_dev/job_days.py", _edited(JOB_DAYS_FILE, EDITS))

    given = _hive_given_by(call, job_days, project)

    assert "2026-09-22" in given
    assert "2026-09-24" not in given


def test_an_edit_of_the_tables_file_is_used_by_its_create(project: Path) -> None:
    _write(project, "admin/databases.py", DATABASES_FILE)
    job_days = _job_days(project)
    _write(project, "tables/mart_dev/job_days.py", _edited(JOB_DAYS_FILE, EDITS))

    given = _hive_given_by("create", job_days, project)

    assert "LOCATION '/data/your_team/mart_dev.db/job_runs'" in given


def test_project_table_writes_with_an_edit_made_since_the_table_was_imported(
        project: Path) -> None:
    _job_days(project)
    _write(project, "tables/mart_dev/job_days.py", _edited(JOB_DAYS_FILE, EDITS))

    table = Project(project).table("mart_dev.job_days")
    assert isinstance(table, SavedTable)

    assert "2026-09-22" in _hive_given_by("write", table, project)


@pytest.mark.parametrize("days", [
    "from building_blocks.last_day import LAST_DAY\n\nDAYS = [LAST_DAY]\n",
    "from building_blocks import last_day\n\nDAYS = [last_day.LAST_DAY]\n",
], ids=["name", "module"])
def test_an_edit_of_a_building_block_a_block_of_the_table_imports_is_used(
        project: Path, days: str) -> None:
    _write(project, "building_blocks/last_day.py", 'LAST_DAY = "2026-09-24"\n')
    _write(project, "building_blocks/days.py", days)
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", _edited(JOB_DAYS_FILE, {
        'DAYS = ["2026-09-23", "2026-09-24"]\n': "",
        "from tables.ops": "from building_blocks.days import DAYS\nfrom tables.ops"}))
    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    _write(project, "building_blocks/last_day.py", 'LAST_DAY = "2026-09-22"\n')

    given = _hive_given_by("write", job_days, project)

    assert "2026-09-22" in given
    assert "2026-09-24" not in given


@pytest.mark.parametrize("call", ["hive", "preview", "create", "write", "lineage", "export"])
def test_a_tables_file_that_no_longer_imports_is_refused_with_its_error(
        project: Path, call: str) -> None:
    _write(project, "admin/databases.py", DATABASES_FILE)
    job_days = _job_days(project)
    _write(project, "tables/mart_dev/job_days.py", _edited(JOB_DAYS_FILE, {
        "from tables.ops": "from sqlglot_composer import no_such_name\nfrom tables.ops"}))
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame()

    arguments = {"preview": [query], "create": [sent.append], "write": [sent.append]}
    with pytest.raises(Exception, match="no_such_name") as refused:
        getattr(job_days, call)(*arguments.get(call, []))

    assert "tables/mart_dev/job_days.py" in str(refused.value)
    assert sent == []
    assert not (project / "tables/mart_dev/job_days.hql").exists()


# --- What write(), lineage() and export() say of the file's own logic (ticket 44) ------------

STEP_WRITE = """def write() -> PythonStep:
    return python_step(add_hours, reads=[job_events], writes=job_days)
"""
STEP_IN_A_LIST = """def write() -> list[Statement | PythonStep]:
    return [statement(INSERT_OVERWRITE(job_days), *rows(DAYS[-1])),
            python_step(add_hours, reads=[job_events], writes=job_days)]
"""


def _job_days_writing(project: Path, write: str, more_imports: str) -> SavedTable:
    """mart_dev.job_days with `write` as its write(), in a Project with an admin/log.csv."""
    _write(project, "admin/log.csv", "when,kind,table,what\n")
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    kept = JOB_DAYS_FILE[:JOB_DAYS_FILE.index("def write()")]
    _write(project, "tables/mart_dev/job_days.py", _edited(kept, {
        "from tables.ops": f"from sqlglot_composer import {more_imports}\nfrom tables.ops"})
        + "def add_hours(rows):\n    return rows\n\n\n" + write)
    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    return job_days


@pytest.mark.parametrize("write", [STEP_WRITE, STEP_IN_A_LIST], ids=["alone", "in_a_list"])
def test_write_says_and_logs_that_it_passed_over_a_python_step(
        project: Path, capsys: pytest.CaptureFixture[str], write: str) -> None:
    job_days = _job_days_writing(project, write, "PythonStep, python_step")
    sent: list[str] = []
    capsys.readouterr()

    job_days.write(sent.append)

    said = capsys.readouterr().out
    assert "Python step" in said and "add_hours" in said
    with (project / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        [passed_over] = [row for row in csv.DictReader(log) if "add_hours" in row["what"]]
    assert (passed_over["kind"], passed_over["table"]) == ("action", "mart_dev.job_days")


def test_lineage_shows_the_session_settings_the_file_sends_before_its_writes(
        project: Path) -> None:
    job_days = _job_days_writing(project, """def session_settings() -> SessionSettings:
    return hive_settings("map_joins")


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_days), *rows(DAYS[-1]))
""", "SessionSettings, hive_settings")

    _, markdown_file = job_days.lineage()

    assert "hive.auto.convert.join=true" in markdown_file.read_text(encoding="utf-8")


def test_export_of_a_write_giving_a_select_is_refused_as_export(project: Path) -> None:
    job_days = _job_days_writing(project, """def write() -> Statement:
    return preview()
""", "Clause")

    with pytest.raises((TypeError, ValueError)) as refused:
        job_days.export()

    assert "export()" in str(refused.value)
    assert "export_hive" not in str(refused.value)


def test_a_table_made_in_a_notebook_cell_shows_its_hive_and_says_it_has_no_file_to_write(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # A cell's names hold no __file__, unlike this file's.
    monkeypatch.delitem(globals(), "__file__")
    made = SavedTable("mart_dev.jobs_seen", columns={"job_id": "bigint"},
                      location="/data/your_team/mart_dev.db/jobs_seen")
    source = Table("ops.jobs", columns={"job_id": "bigint"})
    monkeypatch.setitem(globals(), "write",
                        lambda: statement(INSERT_OVERWRITE(made), SELECT(source.job_id),
                                          FROM(source)))
    assert "INSERT OVERWRITE TABLE mart_dev.jobs_seen" in made.hive()
    capsys.readouterr()
    sent: list[str] = []
    with pytest.raises(ValueError, match="made in a notebook cell, so it has no file"):
        made.write(sent.append)
    assert not sent


# --- A write() that gives what isn't sent ----------------------------------------------------


@pytest.mark.parametrize("gives", [
    'hive_settings("map_joins")', '"INSERT OVERWRITE TABLE mart_dev.job_days"', "None", "[]",
    "[None]", "preview()",
], ids=["Session settings", "text", "None", "an empty list", "a list of None", "a SELECT"])
@pytest.mark.parametrize("call", ["write", "export"])
def test_a_write_giving_what_no_write_sends_is_refused_and_nothing_sent_or_written(
        project: Path, gives: str, call: str) -> None:
    job_days = _job_days_writing(project, f"def write() -> object:\n    return {gives}\n",
                                 "hive_settings")
    sent: list[str] = []

    with pytest.raises((TypeError, ValueError), match="What happened") as refused:
        getattr(job_days, call)(*([sent.append] if call == "write" else []))

    assert "write()" in str(refused.value) and "job_days" in str(refused.value)
    assert sent == []
    assert not (project / "tables/mart_dev/job_days.hql").exists()


def test_a_python_step_is_comment_lines_in_the_hql_after_the_write_before_it(
        project: Path) -> None:
    job_days = _job_days_writing(project, STEP_IN_A_LIST, "PythonStep, python_step")

    job_days.export()

    text = (project / "tables/mart_dev/job_days.hql").read_text(encoding="utf-8")
    step = text[text.index("-- Python step: "):]
    assert "tables/mart_dev/job_days.py:add_hours" in step
    assert [line for line in step.splitlines() if line and not line.startswith("--")] == []
    assert text.index("INSERT OVERWRITE TABLE mart_dev.job_days") < text.index(step)


# --- A Self-read: a table written from the rows it held --------------------------------------

TEAM_COUNTS_FILE = '''"""mart_dev.team_counts - one row per team: its jobs."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Statement, at_least, count_rows,
    create_table, equals, statement,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.jobs import jobs

team_counts = SavedTable(
    "mart_dev.team_counts",
    columns={"team": "string", "jobs": "bigint"},
    key=["team"],
    location="/data/your_team/mart_dev.db/team_counts",
)


def create() -> Statement:
    return create_table(team_counts, may_exist=True)


'''
SELF_FROM = """def write() -> Statement:
    return statement(INSERT_OVERWRITE(team_counts), SELECT(team_counts.team, team_counts.jobs),
                     FROM(team_counts), WHERE(at_least(team_counts.jobs, 2)))
"""
SELF_JOIN = """def write() -> Statement:
    return statement(INSERT_OVERWRITE(team_counts), SELECT(jobs.team, AS(count_rows(), "jobs")),
                     FROM(jobs), JOIN(team_counts, ON=equals(team_counts.team, jobs.team)),
                     GROUP_BY(jobs.team))
"""


@pytest.mark.parametrize(("write", "held", "kept"), [
    (SELF_FROM, [("data", 1), ("finance", 2), ("web", 3)], [("finance", 2), ("web", 3)]),
    # ops.jobs has two finance jobs and one web job; data's, never held, is left out.
    (SELF_JOIN, [("finance", 10), ("web", 7)], [("finance", 2), ("web", 1)]),
], ids=["in FROM", "in JOIN"])
def test_a_table_reading_itself_is_written_from_the_rows_it_held_before(
        project: Path, write: str, held: list[tuple[str, int]], kept: list[tuple[str, int]]
) -> None:
    _write(project, "tables/ops/jobs.py", JOBS_FILE)
    _write(project, "tables/mart_dev/team_counts.py", TEAM_COUNTS_FILE + write)
    team_counts = Project(project).table("mart_dev.team_counts")
    warehouse = Warehouse()
    warehouse.tables["mart_dev.team_counts"] = Stored(team_counts, held)

    team_counts.write(warehouse.execute)

    rows = warehouse.rows_of("mart_dev.team_counts")
    assert sorted(rows.itertuples(index=False, name=None)) == kept
