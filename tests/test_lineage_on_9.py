"""Lineage on 9's layout: toolbox-9-build ticket 18.

The Lineage state (8.8), the Lineage difference (8.8) and the Project lineage page (8.7), kept
with their behaviour unchanged (B6), read from a Project's table files, `tables/<db>/<t>.py`,
in place of its Table folders and registry. The lineage modules move into one folder,
`sqlglot_composer/lineage/`, whose `record_lineage_state(root, recorded_by)` each Project
action calls, and whose `export_lineage_difference(root)` and `export_project_lineage(root)`
write the two pages into `admin/lineage/`. Every test drives a Project on disk the test writes.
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
from conftest import ROOT, toolbox_module

from sqlglot_composer.project_9 import Project

FIRST_TIME = datetime.datetime(2026, 11, 20, 6, 0, 0)

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.tables_9 import Table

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
from sqlglot_composer.tables_9 import SavedTable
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
from sqlglot_composer.tables_9 import SavedTable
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
    each in its file; its clock at FIRST_TIME, a minute on each time it is read; its `tables`
    package forgotten before and after, so nothing the test does is imported already."""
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
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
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
