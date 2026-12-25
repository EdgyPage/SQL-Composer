"""Lineage on 9's layout: toolbox-9-build ticket 18.

The Lineage state (8.8), the Lineage difference (8.8) and the Project lineage page (8.7), kept
with their behaviour unchanged (B6), read from a Project's table files, `tables/<db>/<t>.py`,
in place of its Table folders and registry. The lineage modules move into one folder,
`sqlglot_composer/lineage/`, whose `record_lineage_state(root, recorded_by)` each Project
action calls, and whose `export_lineage_difference(root)` and `export_project_lineage(root)`
write the two pages into `admin/lineage/`. Every test drives a Project on disk the test writes.

Ticket 39 adds the Scheduled runs: the page lists each one and what it writes, and the Lineage
state records each one's SELECTs, from its notebook built under stand-ins.
"""

from __future__ import annotations

import csv
import datetime
import importlib
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import example_database
import pandas as pd
import pytest
from conftest import ROOT, project_on_the_path, toolbox_module

from sqlglot_composer import as_of, notebooks, project as project_module, set_admin_log
from sqlglot_composer.project import Project

# The folders and files a Project's own code is imported from, 8.x's references/ among them.
PROJECT_MODULES = ("tables", "references", "building_blocks", "warehouse")
FIRST_TIME = datetime.datetime(2026, 11, 20, 6, 0, 0)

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
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Statement, count_rows, create_table,
    equals, statement, sum_of,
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


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return write()


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(job_days),
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(MINUTES, "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, "2026-09-24")),
        GROUP_BY(job_events.job_id, job_events.dt),
    )
'''

# job_days's minutes, as first written, and as the user edits it: a column's own change.
MINUTES = "sum_of(job_events.minutes)"
RUN_MINUTES = 'sum_of(job_events.minutes, where=equals(job_events.event_type, "run"))'

JOB_TOTALS_FILE = '''"""mart_dev.job_totals - one row per job: its minutes over every day."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, Statement, create_table, statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.mart_dev.job_days import job_days

job_totals = SavedTable(
    "mart_dev.job_totals",
    columns={"job_id": "bigint", "minutes": "bigint"},
    key=["job_id"],
    location="/data/your_team/mart_dev.db/job_totals",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_totals, may_exist=True)


def preview() -> Statement:
    return write()


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(job_totals),
        SELECT(job_days.job_id, AS(sum_of(job_days.minutes), "minutes")),
        FROM(job_days, reads_all_partitions=True),
        GROUP_BY(job_days.job_id),
    )
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder holding a source table and two Saved tables, one reading the other,
    each in its file; its clock at FIRST_TIME, a minute on each time it is read; its own
    modules forgotten before and after, so nothing the test does is imported already."""
    (tmp_path / "admin").mkdir()
    _write(tmp_path, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(tmp_path, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace("MINUTES", MINUTES))
    _write(tmp_path, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE)
    times = iter(FIRST_TIME + datetime.timedelta(minutes=n) for n in range(100))
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: next(times))
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _forget_the_tables()
    yield tmp_path
    _forget_the_tables()


def _forget_the_tables() -> None:
    for name in [each for each in sys.modules if each.split(".")[0] in PROJECT_MODULES]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _lineage() -> object:
    return importlib.import_module("sqlglot_composer.lineage")


def _state_rows(root: Path) -> list[dict[str, str]]:
    with open(root / "admin" / "lineage" / "lineage_state.csv", encoding="utf-8",
              newline="") as state:
        return list(csv.DictReader(state))


def _changes(rows: list[dict[str, str]], recorded_at: str) -> dict[tuple[str, str], str]:
    return {(row["table"], row["column"]): row["change"] for row in rows
            if row["recorded_at"] == recorded_at and row["kind"] != "building_block"}


def _edit_job_days_minutes(root: Path) -> None:
    """The user's edit of job_days's file: its minutes now only a run's."""
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE.replace("MINUTES", RUN_MINUTES))


def _one_file(root: Path, pattern: str) -> str:
    found = sorted((root / "admin" / "lineage").glob(pattern))
    assert len(found) == 1, found
    return found[0].read_text(encoding="utf-8")


# --- The lineage modules in one folder --------------------------------------------------------


def test_the_lineage_modules_are_one_folder_of_the_toolbox() -> None:
    folder = ROOT / "sqlglot_composer"

    assert (folder / "lineage" / "__init__.py").is_file()
    left_at_the_top = [name for name in ("lineage.py", "lineage_state.py",
                                         "lineage_difference.py", "project_lineage.py",
                                         "effective_logic.py")
                       if (folder / name).exists()]
    assert left_at_the_top == []


# --- The Lineage state, from tables/ ----------------------------------------------------------


def test_the_first_recording_holds_every_column_of_every_table_file(project: Path) -> None:
    lines = _lineage().record_lineage_state(project, "promote")

    rows = _state_rows(project)
    recorded = {(row["table"], row["column"]) for row in rows}
    assert recorded >= {("mart_dev.job_days", name)
                        for name in ("job_id", "events", "minutes", "dt")}
    assert recorded >= {("mart_dev.job_totals", "job_id"), ("mart_dev.job_totals", "minutes")}
    assert {row["change"] for row in rows} == {"first"}
    assert {row["recorded_by"] for row in rows} == {"promote"}
    totals = next(row for row in rows
                  if (row["table"], row["column"]) == ("mart_dev.job_totals", "minutes"))
    # Its rows are one per job_id, so the GROUP BY column counts among what it reads, as 8.8.
    assert totals["reads"] == "mart_dev.job_days.job_id;mart_dev.job_days.minutes"
    assert any("Lineage state: the first recording" in line for line in lines)


def test_a_recording_with_no_file_changed_adds_no_row(project: Path) -> None:
    _lineage().record_lineage_state(project, "promote")
    before = (project / "admin" / "lineage" / "lineage_state.csv").read_text(encoding="utf-8")

    lines = _lineage().record_lineage_state(project, "promote")

    after = (project / "admin" / "lineage" / "lineage_state.csv").read_text(encoding="utf-8")
    assert after == before
    assert lines == ["Lineage state: no change since the last recording."]


def test_an_edited_table_file_is_an_own_change_and_inherited_by_what_reads_it(
        project: Path) -> None:
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)

    _lineage().record_lineage_state(project, "change")

    rows = _state_rows(project)
    assert _changes(rows, "2026-11-20 06:01:00") == {
        ("mart_dev.job_days", "minutes"): "own",
        ("mart_dev.job_totals", "minutes"): "inherited"}
    inherited = next(row for row in rows if row["change"] == "inherited")
    assert inherited["because"] == "mart_dev.job_days.minutes"


def test_a_table_file_that_doesnt_import_keeps_its_rows_and_is_named(project: Path) -> None:
    _lineage().record_lineage_state(project, "promote")
    _write(project, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE + "\nthis is not Python\n")
    _edit_job_days_minutes(project)

    lines = _lineage().record_lineage_state(project, "change")

    changed = _changes(_state_rows(project), "2026-11-20 06:01:00")
    assert changed == {("mart_dev.job_days", "minutes"): "own"}
    assert any(line.startswith("Not recorded, its rows from before kept: mart_dev.job_totals")
               for line in lines)


def test_export_records_every_table_file_even_one_not_imported(project: Path) -> None:
    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]

    job_days.export()

    recorded = {row["table"] for row in _state_rows(project)}
    assert "mart_dev.job_totals" in recorded


# --- The Lineage difference -------------------------------------------------------------------


def test_the_difference_page_shows_an_own_change_and_the_change_it_makes_downstream(
        project: Path) -> None:
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)
    _lineage().record_lineage_state(project, "change")

    lines = _lineage().export_lineage_difference(project)

    markdown = _one_file(project, "*-difference.md")
    _one_file(project, "*-difference.html")
    assert "`mart_dev.job_days`:" in markdown
    assert "`mart_dev.job_totals`:" in markdown
    assert "`minutes`: own change" in markdown
    assert "`minutes`: inherited change" in markdown
    assert lines[0].startswith("Wrote admin/lineage/")


# A write of job_days as the log keeps it, the Hive sent, with no comma to quote.
INSERT_JOB_DAYS = "INSERT OVERWRITE TABLE mart_dev.job_days SELECT * FROM ops.job_events"


def test_the_difference_says_when_a_changed_table_was_next_written_from_the_log(
        project: Path) -> None:
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)
    _lineage().record_lineage_state(project, "change")
    (project / "admin" / "log.csv").write_text(
        "when,kind,table,what\n"
        f"2026-11-20 05:00:00,sent,mart_dev.job_days,{INSERT_JOB_DAYS}\n"
        "2026-11-20 07:00:00,action,mart_dev.job_days,change\n"
        f"2026-11-20 08:00:00,sent,mart_dev.job_days,{INSERT_JOB_DAYS}\n",
        encoding="utf-8")

    _lineage().export_lineage_difference(project)

    markdown = _one_file(project, "*-difference.md")
    assert "First written with this logic: 2026-11-20 08:00:00 (admin/log.csv)." in markdown
    assert "Not written since the change (admin/log.csv)." in markdown


@pytest.mark.parametrize("kind, counts", [
    ("write", True), ("unchecked", True), ("seed", True),
    ("create", False), ("admin", False), ("upkeep", False)])
def test_the_difference_counts_only_the_writes_an_upgrade_carried_from_sent_csv(
        project: Path, kind: str, counts: bool) -> None:
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)
    _lineage().record_lineage_state(project, "change")
    (project / "admin" / "log.csv").write_text(
        "when,kind,table,what\n"
        f"2026-11-20 08:00:00,sent,mart_dev.job_days,{kind}: daily.ipynb\n", encoding="utf-8")

    assert ("First written with this logic" in _newest_difference(project)) == counts


# job_days's preview() as a read of its own, sent when the user looks at the rows.
READING_PREVIEW = """def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.minutes), FROM(job_events),
                     WHERE(equals(job_events.dt, "2026-09-24")))
"""


def _job_days_changed_and_recorded(project: Path) -> object:
    """job_days, its minutes changed since the first recording and recorded again, in a
    Project with a log nothing is in yet."""
    (project / "admin" / "log.csv").write_text("when,kind,table,what\n", encoding="utf-8")
    _lineage().record_lineage_state(project, "promote")
    changed = JOB_DAYS_FILE.replace("MINUTES", RUN_MINUTES).replace(
        "def preview() -> Statement:\n    return write()\n", READING_PREVIEW)
    assert READING_PREVIEW in changed
    _write(project, "tables/mart_dev/job_days.py", changed)
    _lineage().record_lineage_state(project, "change")
    _forget_the_tables()
    return Project(project).table("mart_dev.job_days")


def _log_rows(project: Path) -> list[dict[str, str]]:
    with open(project / "admin" / "log.csv", encoding="utf-8", newline="") as log:
        return list(csv.DictReader(log))


def _newest_difference(project: Path) -> str:
    _lineage().export_lineage_difference(project)
    return max((project / "admin" / "lineage").glob("*-difference.md")).read_text(
        encoding="utf-8")


def test_the_difference_does_not_count_a_preview_as_a_write(project: Path) -> None:
    job_days = _job_days_changed_and_recorded(project)
    read: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        read.append(hive)
        return pd.DataFrame({"job_id": [1], "minutes": [5]})

    job_days.preview(query)

    assert any("SELECT" in hive for hive in read)
    assert "First written with this logic" not in _newest_difference(project)


@pytest.mark.parametrize("refused", ["SET", "INSERT"])
def test_the_difference_counts_a_write_only_once_one_reaches_the_table(
        project: Path, refused: str) -> None:
    job_days = _job_days_changed_and_recorded(project)

    def failing(hive: str) -> None:
        if hive.startswith(refused):
            raise RuntimeError("the warehouse is down")

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        job_days.write(failing)
    after_the_failure = _newest_difference(project)
    job_days.write(lambda hive: None)
    after_the_retry = _newest_difference(project)

    assert "First written with this logic" not in after_the_failure
    assert "First written with this logic" in after_the_retry


def test_a_send_that_fails_leaves_a_line_saying_so_after_the_line_of_the_send(
        project: Path) -> None:
    job_days = _job_days_changed_and_recorded(project)

    def failing(hive: str) -> None:
        if hive.startswith("INSERT"):
            raise RuntimeError("the warehouse is down")

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        job_days.write(failing)

    sent, failed = _log_rows(project)[-2:]
    assert sent["kind"] == "sent" and sent["what"].startswith("INSERT")
    assert failed["table"] == "mart_dev.job_days"
    assert "failed" in failed["what"] and "the warehouse is down" in failed["what"]


# --- The Project lineage page -----------------------------------------------------------------


def test_the_project_page_draws_every_table_file_and_an_arrow_to_each_that_reads_it(
        project: Path) -> None:
    lines = _lineage().export_project_lineage(project)

    markdown = _one_file(project, "*-project.md")
    page = _one_file(project, "*-project.html")
    assert "## `ops.job_events`\n" in markdown
    assert "- Reads: ops.job_events\n- Read by: mart_dev.job_totals\n" in markdown
    assert "- Reads: mart_dev.job_days\n- Read by: no table\n" in markdown
    assert page.count('<g class="n ') == 3
    assert page.count('<path class="e"') == 2
    assert "3 tables" in lines[0]


def test_the_project_page_shows_a_table_file_that_doesnt_import_never_raising(
        project: Path) -> None:
    _write(project, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE + "\nthis is not Python\n")

    lines = _lineage().export_project_lineage(project)

    _one_file(project, "*-project.md")
    assert any("mart_dev.job_totals" in line for line in lines[1:])


# --- The Scheduled runs, on the page and in the Lineage state (ticket 39) ---------------------


# A run that names one SELECT, of job_totals: its build adds the writes of both Saved tables.
READS_TOTALS = """# scheduled
from tables.mart_dev.job_totals import job_totals


def statements() -> dict[str, Statement]:
    return {"totals": statement(SELECT(job_totals.job_id, job_totals.minutes),
                                FROM(job_totals))}
"""


@pytest.fixture
def started(project: Path) -> Path:
    """The Project with all start() makes, so it can make a Scheduled run from its Template."""
    project_module.add_what_start_makes(project)
    return project


def _make_run(root: Path, name: str = "weekly", scheduled: str = READS_TOTALS) -> Path:
    """Make the Scheduled run `name` from the Template, its # scheduled cell filled in."""
    Project(root).new_scheduled_run(name)
    notebook = root / "scheduled_runs" / name / f"{name}.ipynb"
    _fill_cell(notebook, "# scheduled", scheduled)
    return notebook


def _fill_cell(notebook: Path, first_line: str, text: str) -> None:
    [number] = [number for number, (kind, cell) in
                enumerate(notebooks.read_cells(notebook), start=1)
                if kind == "code" and cell.startswith(first_line)]
    notebooks.write_cell_text(notebook, number, text)


def _table_section(markdown: str, table: str) -> str:
    return markdown.split(f"## `{table}`\n")[1].split("\n## ")[0]


def _rows_of(root: Path, table: str) -> dict[str, dict[str, str]]:
    """The newest row of each of a table's columns."""
    return {row["column"]: row for row in _state_rows(root) if row["table"] == table}


def test_the_project_page_lists_each_scheduled_run_and_what_it_writes(started: Path) -> None:
    _make_run(started)

    lines = _lineage().export_project_lineage(started)

    markdown = _one_file(started, "*-project.md")
    assert "3 tables and 1 Scheduled run." in lines[0]
    sends = markdown.split("### weekly\n")[1]
    days, totals, read = (sends.index(step) for step in (
        "1 of 3: mart_dev.job_days", "2 of 3: mart_dev.job_totals", "3 of 3: totals"))
    assert days < totals < read
    for written in ("mart_dev.job_days", "mart_dev.job_totals"):
        assert "- Written by Scheduled runs: weekly\n" in _table_section(markdown, written)
    assert "- Written by Scheduled runs: none\n" in _table_section(markdown, "ops.job_events")


@pytest.mark.parametrize(("imported", "made"), [
    ("from sqlglot_composer import Project", "Project("),
    ("from sqlglot_composer import Project as Mine, SavedTable, Table", "Mine("),
    ("from sqlglot_composer.project import Project", "Project("),
], ids=["the one import", "by another name", "the old import"])
def test_a_scheduled_run_is_in_the_lineage_by_either_import_of_its_project(
        started: Path, imported: str, made: str) -> None:
    notebook = _make_run(started)
    [(number, setup)] = [(number, cell) for number, (kind, cell) in
                         enumerate(notebooks.read_cells(notebook), start=1)
                         if kind == "code" and "= Project(" in cell]
    assert " Project," in setup
    setup = setup.replace(" Project,", "").replace("from sqlglot_composer",
                                                   f"{imported}\nfrom sqlglot_composer", 1)
    assert setup.count("= Project(") == 1
    notebooks.write_cell_text(notebook, number, setup.replace("= Project(", f"= {made}"))

    lines = _lineage().export_project_lineage(started)

    assert "3 tables and 1 Scheduled run." in lines[0]
    assert "3 of 3: totals" in _one_file(started, "*-project.md").split("### weekly\n")[1]


# A run whose one Statement writes a table no file of the Project does.
WRITES_JOB_EXPORT = """# scheduled
from sqlglot_composer import UncheckedStatement, unchecked_hive


def statements() -> dict[str, UncheckedStatement]:
    return {"save": unchecked_hive("INSERT OVERWRITE TABLE mart_dev.job_export "
                                   "SELECT job_id FROM mart_dev.job_totals")}
"""


def test_the_project_page_draws_a_table_only_a_scheduled_run_writes(started: Path) -> None:
    _make_run(started, scheduled=WRITES_JOB_EXPORT)

    _lineage().export_project_lineage(started)

    section = _table_section(_one_file(started, "*-project.md"), "mart_dev.job_export")
    assert "- Reads: mart_dev.job_totals\n" in section
    assert "- Written by Scheduled runs: weekly\n" in section


def test_the_lineage_state_records_each_select_of_a_scheduled_run(started: Path) -> None:
    _lineage().record_lineage_state(started, "promote")
    tables_alone = _rows_of(started, "mart_dev.job_totals")
    _make_run(started)

    _lineage().record_lineage_state(started, "change")

    recorded = _rows_of(started, "weekly.totals")
    assert set(recorded) == {"job_id", "minutes"}
    assert recorded["minutes"]["kind"] == "scheduled_run"
    assert recorded["minutes"]["change"] == "added"
    assert recorded["minutes"]["reads"] == "mart_dev.job_totals.minutes"
    # The write the build adds is the table's own, already recorded from its file.
    assert _rows_of(started, "mart_dev.job_totals") == tables_alone


def test_a_scheduled_runs_select_inherits_the_change_of_a_table_edited_on_disk(
        started: Path) -> None:
    _make_run(started)
    _lineage().record_lineage_state(started, "promote")
    _edit_job_days_minutes(started)

    _lineage().record_lineage_state(started, "change")

    minutes = _rows_of(started, "weekly.totals")["minutes"]
    assert minutes["change"] == "inherited"
    assert minutes["because"] == "mart_dev.job_days.minutes"


@pytest.mark.parametrize("call", ["record", "export"])
def test_a_scheduled_run_with_a_loop_is_built_once_as_of_today(
        started: Path, call: str) -> None:
    notebook = _make_run(started, scheduled=READS_TOTALS.replace(
        "    return {", """    with open("built.txt", "a", encoding="utf-8") as built:
        built.write(f"{today()}\\n")
    return {"""))
    _fill_cell(notebook, "# Days", """# Days
days = days_between("2026-09-20", "2026-09-22")""")

    with as_of("2026-09-24"):
        if call == "record":
            _lineage().record_lineage_state(started, "promote")
        else:
            _lineage().export_project_lineage(started)

    built = notebook.with_name("built.txt")
    assert built.is_file(), "the run was never built"
    assert built.read_text(encoding="utf-8").splitlines() == ["2026-09-24"]


def test_recording_a_scheduled_run_reaches_no_warehouse_and_logs_no_run(started: Path) -> None:
    _write(started, "warehouse.py", """from pathlib import Path


def query(*given: object) -> None:
    Path(__file__).with_name("warehouse_called").touch()
    raise AssertionError("No connection")


connect = execute = query
""")
    notebook = _make_run(started, scheduled="""# scheduled
from tables.ops.job_events import job_events


def newest_day() -> str:
    return query("SELECT MAX(dt) FROM ops.job_events")


def statements() -> dict[str, Statement]:
    return {"events": statement(SELECT(job_events.event_id), FROM(job_events),
                                WHERE(equals(job_events.dt, run_value(newest_day))))}
""")

    _lineage().record_lineage_state(started, "promote")

    assert set(_rows_of(started, "weekly.events")) == {"event_id"}
    assert not (started / "warehouse_called").exists()
    assert not notebook.with_name("run_log.csv").exists()
    assert [row for row in _log_rows(started) if row["kind"] == "sent"] == []


@pytest.mark.parametrize("scheduled, recorded", [
    (READS_TOTALS, "weekly.totals"), (WRITES_JOB_EXPORT, "mart_dev.job_export")])
def test_a_scheduled_run_that_doesnt_build_keeps_its_rows_and_is_named_with_why(
        started: Path, scheduled: str, recorded: str) -> None:
    """The rows of its SELECTs, and of a table only it writes."""
    notebook = _make_run(started, scheduled=scheduled)
    _lineage().record_lineage_state(started, "promote")
    before = _rows_of(started, recorded)
    assert before
    _fill_cell(notebook, "# scheduled", scheduled.replace(
        "    return {", """    raise ValueError("not finished yet")
    return {"""))

    lines = _lineage().record_lineage_state(started, "change")

    assert _rows_of(started, recorded) == before
    [line] = [line for line in lines if "kept: weekly: " in line]
    assert "not finished yet" in line


def test_the_project_page_shows_a_scheduled_run_that_doesnt_build_with_why(
        started: Path) -> None:
    _make_run(started, scheduled=READS_TOTALS.replace(
        "    return {", """    raise ValueError("not finished yet")
    return {"""))

    lines = _lineage().export_project_lineage(started)

    section = _one_file(started, "*-project.md").split("### weekly\n")[1]
    assert "Not built" in section and "not finished yet" in section
    assert any("weekly" in line and "not finished yet" in line for line in lines[1:])


def test_after_an_upgrade_every_live_scheduled_run_is_in_the_lineage(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    copy = shutil.copytree(ROOT / "tests" / "in_use" / "8.10", tmp_path / "in_use")
    runs = sorted(path.name for path in (copy / "scheduled_runs").iterdir())
    set_admin_log()
    monkeypatch.setattr(sys, "path", list(sys.path))
    with project_on_the_path(copy, PROJECT_MODULES):
        Project(copy).upgrade()
        importlib.import_module("warehouse").connect(example_database)
        capsys.readouterr()
        Project(copy).table("mart_dev.period_runs").export()
        exported = capsys.readouterr().out
        lines = _lineage().export_project_lineage(copy)

    assert "Lineage state:" in exported
    assert "Not recorded" not in exported
    checklist = (copy / "admin" / "upgrade_9.0.md").read_text(encoding="utf-8")
    assert "isn't in the Project" not in checklist
    assert len(runs) == 5 and "5 Scheduled runs" in lines[0]
    markdown = _one_file(copy, "*-project.md")
    for run in runs:
        assert "What it sends, in order:" in markdown.split(f"### {run}\n")[1].split("### ")[0]


# --- What is gone from the Project (ticket 39) -----------------------------------------------


# What 8.x's line for something gone names, none of which a Project of 9 has.
ONLY_IN_8 = ("registry", "remove_table", "remove_reference", "remove_scheduled_run")


def test_a_table_file_deleted_by_hand_is_named_with_9s_own_action(started: Path) -> None:
    _lineage().record_lineage_state(started, "promote")
    (started / "tables" / "mart_dev" / "job_totals.py").unlink()

    lines = _lineage().record_lineage_state(started, "change")

    [line] = [line for line in lines if "mart_dev.job_totals" in line]
    assert ".remove()" in line
    assert [name for name in ONLY_IN_8 if name in line] == []


def test_a_scheduled_run_deleted_by_hand_is_named_with_no_call_9_lacks(started: Path) -> None:
    notebook = _make_run(started)
    _lineage().record_lineage_state(started, "promote")
    assert _rows_of(started, "weekly.totals")
    shutil.rmtree(notebook.parent)

    lines = _lineage().record_lineage_state(started, "change")

    [line] = [line for line in lines if "weekly" in line]
    assert [name for name in ONLY_IN_8 if name in line] == []


def test_a_table_taken_out_with_remove_is_recorded_as_removed(
        started: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _lineage().record_lineage_state(started, "promote")

    Project(started).table("mart_dev.job_totals").remove()

    assert "isn't in the Project" not in capsys.readouterr().out
    assert {column: row["change"] for column, row in
            _rows_of(started, "mart_dev.job_totals").items()} == {
        "job_id": "removed", "minutes": "removed"}


# --- A change made in a Building block (8.8's two tests, ticket 39) ---------------------------


MINUTES_BLOCK = """from sqlglot_composer import Column, equals, sum_of
from sqlglot_composer.saved_tables import Table


def minutes_of(events: Table) -> Column:
    return sum_of(events.minutes)
"""
RUN_MINUTES_BLOCK = MINUTES_BLOCK.replace(
    "sum_of(events.minutes)", 'sum_of(events.minutes, where=equals(events.event_type, "run"))')


def _make_job_days_with_a_block(root: Path, table: str, block: str,
                                block_file: str = MINUTES_BLOCK) -> None:
    """Write job_days as `table`, its minutes from a Building block, and record it."""
    _write(root, "building_blocks/prod/__init__.py", "")
    _write(root, f"building_blocks/{block}.py", block_file)
    module = f"building_blocks.{block.replace('/', '.')}"
    file = JOB_DAYS_FILE.replace("MINUTES", "minutes_of(job_events)").replace(
        "from tables.ops", f"from {module} import minutes_of\nfrom tables.ops")
    _write(root, project_module.table_file_path(table),
           file.replace("mart_dev.job_days", table))
    _lineage().record_lineage_state(root, "promote")


@pytest.mark.parametrize(("table", "block"), [
    ("mart_dev.job_days", "minutes_of"), ("mart.job_days", "prod/minutes_of")])
def test_an_own_change_made_in_a_building_block_names_the_block(
        started: Path, table: str, block: str) -> None:
    _make_job_days_with_a_block(started, table, block)
    _write(started, f"building_blocks/{block}.py", RUN_MINUTES_BLOCK)
    _forget_the_tables()  # as in a notebook started again

    lines = _lineage().record_lineage_state(started, "change")

    rows = _rows_of(started, table)
    assert rows["minutes"]["change"] == "own"
    assert rows["minutes"]["because"] == f"building_block:{block}"
    assert rows["events"]["change"] == "first"
    assert f"Building blocks changed: {block}." in lines


@pytest.mark.parametrize(("table", "folder"), [
    ("mart_dev.job_days", ""), ("mart.job_days", "prod/")], ids=["dev", "prod"])
@pytest.mark.parametrize("block_file", [
    "from .event_minutes import minutes_of\n",
    "from . import event_minutes\n\nminutes_of = event_minutes.minutes_of\n",
], ids=["name", "module"])
def test_an_own_change_names_the_block_that_the_tables_block_imports_with_a_dot(
        started: Path, table: str, folder: str, block_file: str) -> None:
    changed = f"{folder}event_minutes"
    _write(started, f"building_blocks/{changed}.py", MINUTES_BLOCK)
    _make_job_days_with_a_block(started, table, f"{folder}minutes_of", block_file)
    _write(started, f"building_blocks/{changed}.py", RUN_MINUTES_BLOCK)
    _forget_the_tables()  # as in a notebook started again

    _lineage().record_lineage_state(started, "change")

    minutes = _rows_of(started, table)["minutes"]
    assert minutes["change"] == "own"
    assert minutes["because"] == f"building_block:{changed}"


def test_a_building_block_edited_in_an_open_notebook_is_read_as_it_is_on_disk(
        started: Path) -> None:
    _make_job_days_with_a_block(started, "mart_dev.job_days", "minutes_of")
    _write(started, "building_blocks/minutes_of.py", RUN_MINUTES_BLOCK)

    # The block as it was is still imported, as after an export() earlier in the notebook.
    _lineage().record_lineage_state(started, "change")

    minutes = _rows_of(started, "mart_dev.job_days")["minutes"]
    assert minutes["change"] == "own"
    assert minutes["because"] == "building_block:minutes_of"


# --- What records, and what doesn't (ticket 47) ----------------------------------------------


def test_a_scheduled_run_built_and_sent_records_nothing(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notebook = _make_run(started)
    job_totals = Project(started).table("mart_dev.job_totals")
    monkeypatch.chdir(notebook.parent)
    sent: list[str] = []

    Project(started).build_run(lambda: {"save": job_totals.logic.write()}).run(
        lambda hive: pd.DataFrame(), sent.append)

    assert any(hive.startswith("INSERT") for hive in sent)
    assert not (started / "admin" / "lineage" / "lineage_state.csv").exists()


def _pin_the_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: FIRST_TIME)


def test_two_recordings_in_one_second_each_have_a_time_of_their_own(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_the_clock(monkeypatch)
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)

    _lineage().record_lineage_state(project, "change")

    times = list(dict.fromkeys(row["recorded_at"] for row in _state_rows(project)))
    assert times == ["2026-11-20 06:00:00", "2026-11-20 06:00:01"]
    assert _changes(_state_rows(project), times[1]) == {
        ("mart_dev.job_days", "minutes"): "own",
        ("mart_dev.job_totals", "minutes"): "inherited"}


# --- The Lineage difference, once more (ticket 47) -------------------------------------------


def test_two_differences_in_one_second_each_keep_their_page(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _lineage().record_lineage_state(project, "promote")
    _edit_job_days_minutes(project)
    _lineage().record_lineage_state(project, "change")
    _pin_the_clock(monkeypatch)

    _lineage().export_lineage_difference(project)
    _lineage().export_lineage_difference(project, tables="mart_dev.job_days")

    first, second = sorted((project / "admin" / "lineage").glob("*-difference*.md"),
                           key=lambda path: len(path.name))
    assert "mart_dev.job_totals" in first.read_text(encoding="utf-8")
    assert "## `mart_dev.job_totals`" not in second.read_text(encoding="utf-8")


def test_the_difference_names_the_building_block_and_the_column_it_changed(
        started: Path) -> None:
    _make_job_days_with_a_block(started, "mart_dev.job_days", "minutes_of")
    _write(started, "building_blocks/minutes_of.py", RUN_MINUTES_BLOCK)
    _lineage().record_lineage_state(started, "change")

    _lineage().export_lineage_difference(started)

    markdown = _one_file(started, "*-difference.md")
    assert "## `mart_dev.job_days`: own change" in markdown
    job_days = markdown.split("## `mart_dev.job_days`")[1].split("\n## ")[0]
    [minutes] = [part for part in job_days.split("\n### ") if part.startswith("`minutes`")]
    assert "It came with a change to the Building block `minutes_of`." in minutes
    assert "event_type" in minutes  # its logic after: the block's new filter


def test_a_difference_before_any_recording_is_refused_and_writes_no_page(
        project: Path) -> None:
    with pytest.raises((FileNotFoundError, ValueError), match="What happened") as refused:
        _lineage().export_lineage_difference(project)
    assert "admin/lineage/lineage_state.csv" in str(refused.value)
    assert not list(project.rglob("*-difference*"))


# --- The Project page's loops, Self-reads and shared tables (ticket 47) ----------------------


def make_table_reading(root: Path, name: str, reads: str) -> None:
    """A Saved table of mart_dev whose write() reads the Saved table `reads` of mart_dev,
    imported inside write(), so each file imports even when two read each other."""
    imported = "" if reads == name else f"    from tables.mart_dev.{reads} import {reads}\n"
    _write(root, f"tables/mart_dev/{name}.py", f'''"""mart_dev.{name}."""
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, statement,
)

{name} = SavedTable("mart_dev.{name}", columns={{"job_id": "bigint"}},
                    location="/data/your_team/dev/{name}")


def write() -> Statement:
{imported}    return statement(INSERT_OVERWRITE({name}), SELECT({reads}.job_id), FROM({reads}))
''')


def test_the_project_page_draws_a_loop_red_and_lists_its_tables_at_the_top(
        project: Path) -> None:
    make_table_reading(project, "ping", reads="pong")
    make_table_reading(project, "pong", reads="ping")

    lines = _lineage().export_project_lineage(project)

    page, markdown = _one_file(project, "*-project.html"), _one_file(project, "*-project.md")
    [loop] = [line for line in lines if "loop" in line]
    assert "mart_dev.ping and mart_dev.pong" in loop
    top = markdown.split("\n## ")[0]
    assert "A loop among your tables: mart_dev.ping and mart_dev.pong." in top
    assert page.count('<path class="e loop"') == 2
    assert page.count(' loop" id="box-table-') == 2


def test_the_project_page_draws_a_table_reading_itself_as_no_loop(project: Path) -> None:
    make_table_reading(project, "balances", reads="balances")

    lines = _lineage().export_project_lineage(project)

    page, markdown = _one_file(project, "*-project.html"), _one_file(project, "*-project.md")
    assert "loop" not in " ".join(lines)
    assert "In a loop" not in markdown and 'class="e loop"' not in page
    assert "its own rows held before each write (a Self-read, never a loop)" in _table_section(
        markdown, "mart_dev.balances")


def test_a_table_two_scheduled_runs_write_is_marked_with_both(started: Path) -> None:
    _make_run(started, "weekly")
    _make_run(started, "daily", READS_TOTALS.replace("job_totals", "job_days").replace(
        "FROM(job_days)", "FROM(job_days, reads_all_partitions=True)"))

    lines = _lineage().export_project_lineage(started)

    markdown = _one_file(started, "*-project.md")
    [shared] = [line for line in lines if "more than one Scheduled run" in line]
    assert "mart_dev.job_days, by" in shared and "weekly" in shared and "daily" in shared
    [written] = [line for line in _table_section(markdown, "mart_dev.job_days").splitlines()
                 if "Written by Scheduled runs" in line]
    assert "weekly" in written and "daily" in written and written.endswith("⚠")
    assert "Written by Scheduled runs: weekly\n" in _table_section(markdown,
                                                                    "mart_dev.job_totals")


# --- A Scheduled run built from outside its notebook (ticket 47) -----------------------------


LOOP_CELL = """# Loop
for day in days:
    built = project.build_run(statements, {keywords})
"""


def _weekly_on_the_page(root: Path) -> str:
    """The Scheduled run weekly's section of the Project page, its lines run together."""
    _lineage().export_project_lineage(root)
    return " ".join(_one_file(root, "*-project.md").split("### weekly\n")[1].split())


def test_a_run_is_built_with_its_parameters_defaults_and_its_loops_run_values(
        started: Path) -> None:
    notebook = _make_run(started, scheduled="""# scheduled
from tables.ops.job_events import job_events


def the_day() -> str:
    raise RuntimeError("run_values= gives the day in its place")


def statements() -> dict[str, Statement]:
    return {"events": statement(SELECT(job_events.event_id), FROM(job_events),
                                WHERE(equals(job_events.dt, run_value(the_day))))}
""")
    _fill_cell(notebook, "# parameters", '# parameters\nRUN_DATE: str = "2026-09-20"\n')
    _fill_cell(notebook, "# Loop",
               LOOP_CELL.format(keywords='run_values={"the_day": RUN_DATE}'))

    built, printed = toolbox_module("project_lineage").built_run_of(
        started, "weekly", "the test")

    assert [step.name for step in built.steps] == ["events"]
    assert "job_events.dt = '2026-09-20'" in printed


def test_a_run_on_the_page_leaves_out_what_its_loop_leaves_out(started: Path) -> None:
    _fill_cell(_make_run(started), "# Loop",
               LOOP_CELL.format(keywords='leave_out=["mart_dev.job_days"]'))

    weekly = _weekly_on_the_page(started)

    assert "1 of 2: mart_dev.job_totals" in weekly and "2 of 2: totals" in weekly


def test_a_setup_cell_that_cannot_connect_here_is_passed_over(started: Path) -> None:
    notebook = _make_run(started)
    [setup] = [text for _, text in notebooks.read_cells(notebook) if text.startswith("# Setup")]
    _fill_cell(notebook, "# Setup", setup + "\nfrom no_such_connection import conn\n"
               'raise RuntimeError("a line of the Setup cell ran")\n')

    assert "3 of 3: totals" in _weekly_on_the_page(started)


@pytest.mark.parametrize(("first_line", "text", "said"), [
    ("# Loop", "# Loop\n# nothing here", "calls project.build_run"),
    ("# scheduled", READS_TOTALS.replace('"totals"', "NAME_ABOVE"),
     "Move NAME_ABOVE into the # scheduled cell"),
    ("# scheduled", READS_TOTALS.replace('"totals"', "NOWHERE"),
     "name 'NOWHERE' is not defined"),
], ids=["no build_run", "a name a cell above defines", "a name defined nowhere"])
def test_a_run_that_cannot_be_built_from_outside_is_shown_with_what_to_change(
        started: Path, first_line: str, text: str, said: str) -> None:
    notebook = _make_run(started)
    [setup] = [cell for _, cell in notebooks.read_cells(notebook) if cell.startswith("# Setup")]
    _fill_cell(notebook, "# Setup", setup + '\nNAME_ABOVE = "totals"\n')
    _fill_cell(notebook, first_line, text)

    weekly = _weekly_on_the_page(started)

    assert "Not built" in weekly
    assert said in weekly


# --- The two pages as methods of the Project (ticket 52) --------------------------------------


def test_the_project_writes_its_own_lineage_page(project: Path) -> None:
    said = str(Project(project).export_project_lineage())

    assert "mart_dev.job_totals" in _one_file(project, "*-project.md")
    [page] = (project / "admin/lineage").glob("*-project.html")
    assert page.name in said


def test_the_project_writes_its_own_lineage_difference(project: Path) -> None:
    _job_days_changed_and_recorded(project)

    said = str(Project(project).export_lineage_difference())

    [page] = (project / "admin/lineage").glob("*difference*.html")
    assert page.name in said
    assert "mart_dev.job_days" in page.with_suffix(".md").read_text(encoding="utf-8")


def test_the_projects_lineage_difference_takes_since_and_tables(project: Path) -> None:
    _job_days_changed_and_recorded(project)
    first = min(row["recorded_at"] for row in _state_rows(project))

    Project(project).export_lineage_difference(since=first, tables="mart_dev.job_days")

    text = _one_file(project, "*difference*.md")
    assert first in text
    assert "mart_dev.job_days" in text
