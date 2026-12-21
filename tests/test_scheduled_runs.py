"""A Scheduled run's loop section and its Run log: Toolbox 8.13, ticket 02.

A new Scheduled run holds a Days cell, where the loop starts and ends, and a Loop cell, each
Run day built and sent as of that day, in place of 8.12's Build and Run cells. run_log()
writes scheduled_runs/<name>/run_log.csv beside the notebook, a line per Run day appended: the
run's start, the Run day, ok or failed, the error's type and first line. log.day(day) runs its
block as of the day, and a failure in it is printed and logged and the next day run;
log.done() prints the failed days as days = [...], to paste back in, or that none failed.
"""

from __future__ import annotations

import contextlib
import csv
import datetime
import io
import sys
import types
from collections.abc import Iterator
from pathlib import Path

import example_database
import notebook_runner
import pandas as pd
import pytest
from conftest import forget_the_projects_modules, toolbox_module

from sqlglot_composer import notebooks, project, run_log, set_admin_log, today

NOW = datetime.datetime(2026, 11, 9, 9, 30, 0)
NAME = "daily"
# A Run log's columns, in order: the run's start, the Run day, ok or failed, and the error's
# type and first line, blank on a day that ran.
LOG_COLUMNS = ["run_started", "run_day", "result", "error_type", "error"]
DAYS = [datetime.date(2026, 9, 23), datetime.date(2026, 9, 24), datetime.date(2026, 9, 25)]
CONNECT_PLACEHOLDER = toolbox_module("project_templates").CONNECT_PLACEHOLDER
CONNECTED = "from run_log_conn import conn\nconnect(conn)"


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project with one Scheduled run, daily, the time pinned, and its folder the one the
    test works in, as a scheduler runs the notebook from it."""
    forget_the_projects_modules()
    monkeypatch.setattr(sys, "path", [*sys.path])
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    project.new_scheduled_run(NAME)
    monkeypatch.chdir(tmp_path / "scheduled_runs" / NAME)
    yield tmp_path
    forget_the_projects_modules()


def code_cells(path: Path) -> list[str]:
    return [text for kind, text in notebooks.read_cells(path) if kind == "code"]


def the_notebook(root: Path) -> Path:
    return root / "scheduled_runs" / NAME / f"{NAME}.ipynb"


def log_rows(root: Path) -> list[dict[str, str]]:
    """The Run log's lines, each by its column, the header checked first."""
    with open(root / "scheduled_runs" / NAME / "run_log.csv", encoding="utf-8",
              newline="") as log:
        reader = csv.DictReader(log)
        assert reader.fieldnames == LOG_COLUMNS
        return list(reader)


# --- The template's loop section --------------------------------------------------------------


def test_the_days_and_loop_cells_stand_in_place_of_build_and_run(started: Path) -> None:
    firsts = [text.splitlines()[0] for text in code_cells(the_notebook(started))]
    assert firsts[-2:] == ["# Days: where the loop starts and ends",
                           "# Loop: each Run day built and sent"]
    assert not [line for line in firsts if line.startswith(("# Build:", "# Run:"))]


def test_the_days_cell_sets_where_the_loop_starts_and_ends_with_the_day_helpers(
        started: Path) -> None:
    days = code_cells(the_notebook(started))[-2].splitlines()
    first_day = [line for line in days if line.startswith("first_day = ")]
    last_day = [line for line in days if line.startswith("last_day = ")]
    assert len(first_day) == 1 and "earliest_partition(" in first_day[0]
    assert len(last_day) == 1 and "today_in(" in last_day[0]
    assert "days = days_between(first_day, last_day)" in days


def test_the_loop_cell_builds_and_sends_each_run_day_in_the_run_log(started: Path) -> None:
    loop = code_cells(the_notebook(started))[-1].splitlines()
    lines = [line.split("#")[0].rstrip() for line in loop if not line.startswith("#")]
    assert [line for line in lines if line] == [
        "results = {}",
        "log = run_log()",
        "for day in days:",
        "    with log.day(day):",
        "        built = project.build_run(statements, run_values={}, leave_out=[])",
        "        results[day] = built.run(query, execute)",
        "log.done()",
    ]


def test_the_steps_say_to_seed_with_a_wide_range_then_run_daily(started: Path) -> None:
    about = notebooks.read_cells(the_notebook(started))[0][1]
    assert "wide range" in about
    assert "first_day = last_day" in about


# --- run_log(), log.day and log.done ----------------------------------------------------------


def test_each_day_runs_as_of_its_run_day(started: Path) -> None:
    log = run_log()
    seen = []
    for day in DAYS:
        with log.day(day):
            seen.append(today())
    assert seen == DAYS


def test_a_failed_day_is_printed_and_the_next_day_run(
        started: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = run_log()
    ran = []
    for day in DAYS:
        with log.day(day):
            if day == DAYS[1]:
                raise RuntimeError("The warehouse lost a node.")
            ran.append(day)
    assert ran == [DAYS[0], DAYS[2]]
    printed = capsys.readouterr().out
    assert "2026-09-24" in printed
    assert "RuntimeError" in printed and "The warehouse lost a node." in printed


def test_each_run_day_is_a_line_of_the_run_log_beside_the_notebook(started: Path) -> None:
    log = run_log()
    for day in DAYS:
        with log.day(day):
            if day == DAYS[1]:
                raise ValueError("No Partition for that day.\nIts second line, not logged.")
    rows = log_rows(started)
    assert [(row["run_day"], row["result"], row["error_type"], row["error"])
            for row in rows] == [
        ("2026-09-23", "ok", "", ""),
        ("2026-09-24", "failed", "ValueError", "No Partition for that day."),
        ("2026-09-25", "ok", "", ""),
    ]
    assert len({row["run_started"] for row in rows}) == 1
    assert rows[0]["run_started"]


def test_the_run_started_is_read_from_the_clock_today_counts_from(started: Path) -> None:
    # conftest pins conditions.utc_now at noon, UTC, on its today, so the start is pinned too.
    log = run_log()
    with log.day(DAYS[0]):
        pass
    assert log_rows(started)[0]["run_started"] == f"{today().isoformat()} 12:00:00"


def test_a_refusal_is_logged_by_its_what_happened_line(
        started: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = run_log()
    with log.day(DAYS[0]):
        raise RuntimeError("\n  What happened:  It has no table mart.team_days."
                           "\n  Why it matters: The run reads it.")
    assert [row["error"] for row in log_rows(started)] == [
        "What happened: It has no table mart.team_days."]
    assert "Why it matters:" not in capsys.readouterr().out


def test_a_day_written_as_text_is_logged_as_that_day(started: Path) -> None:
    log = run_log()
    with log.day("2026-09-24"):
        assert today() == datetime.date(2026, 9, 24)
    assert [row["run_day"] for row in log_rows(started)] == ["2026-09-24"]


def test_a_second_run_appends_its_lines_under_the_one_header(started: Path) -> None:
    for days in (DAYS[:2], DAYS[2:]):
        log = run_log()
        for day in days:
            with log.day(day):
                pass
        log.done()
    assert [row["run_day"] for row in log_rows(started)] == [
        "2026-09-23", "2026-09-24", "2026-09-25"]


def test_done_prints_the_failed_days_to_paste_back_in(
        started: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = run_log()
    for day in DAYS:
        with log.day(day):
            if day != DAYS[0]:
                raise RuntimeError("The warehouse lost a node.")
    capsys.readouterr()
    log.done()
    printed = capsys.readouterr().out
    assert printed.splitlines()[-1] == (
        'days = ["2026-09-24", "2026-09-25"]')


def test_done_says_when_no_day_failed(started: Path,
                                      capsys: pytest.CaptureFixture[str]) -> None:
    log = run_log()
    for day in DAYS:
        with log.day(day):
            pass
    capsys.readouterr()
    log.done()
    printed = capsys.readouterr().out
    assert "days = [" not in printed
    assert "failed" in printed.lower()


def test_a_run_log_outside_a_scheduled_run_is_refused(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="outside a Scheduled run"):
        run_log()
    assert not list(tmp_path.rglob("run_log.csv"))


# --- The notebook, as a scheduler runs it, on the Example database ----------------------------

# The scheduled cell the user fills in: the job_events of each Run day, read through a Run value
# built on today(), so each pass of the loop reads its own day.
SCHEDULED_CELL = '''# scheduled
from sqlglot_composer import FROM, SELECT, WHERE, equals, run_value, today
from example_database import job_events


def run_day() -> datetime.date:
    return today()


def statements() -> dict[str, Statement]:
    return {"events": statement(SELECT(job_events.job_id), FROM(job_events),
                                WHERE(equals(job_events.dt, run_value(run_day))))}
'''


class FailingOneDay:
    """The Example database, failing each query of one day, as a warehouse at work fails a
    read when it loses a node; each Hive it was given kept."""

    def __init__(self, day: str) -> None:
        self.day = day
        self.sent: list[str] = []

    def query(self, hive: str) -> pd.DataFrame:
        self.sent.append(hive)
        if f"'{self.day}'" in hive:
            raise RuntimeError(f"The warehouse lost a node reading {self.day}.")
        return example_database.query(hive)

    def execute(self, hive: str) -> None:
        self.sent.append(hive)
        example_database.execute(hive)


def fill_in(notebook: Path, warehouse: FailingOneDay, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fill in the Scheduled run as its user does: its connection, its Statements, and the
    days the loop runs, 2026-09-23 to 2026-09-25."""
    conn = types.ModuleType("run_log_conn")
    conn.conn = warehouse
    monkeypatch.setitem(sys.modules, "run_log_conn", conn)
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells, 1):
        if kind != "code":
            continue
        filled = text.replace(CONNECT_PLACEHOLDER, CONNECTED)
        if text.startswith("# scheduled"):
            filled = SCHEDULED_CELL
        if text.startswith("# Days:"):
            filled = "\n".join(
                'first_day = "2026-09-23"' if line.startswith("first_day = ") else
                'last_day = "2026-09-25"' if line.startswith("last_day = ") else line
                for line in text.splitlines())
        if filled != text:
            notebooks.write_cell_text(notebook, number, filled)


def run_as_a_scheduler(notebook: Path) -> tuple[str, Exception | None]:
    """Run every code cell top to bottom from the notebook's folder, as papermill does: what
    it printed, and what it raised, or None."""
    forget_the_projects_modules()  # a scheduler starts a Python of its own
    namespace: dict[str, object] = {"__name__": "__main__"}
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        try:
            for source in notebook_runner.code_cells(notebook):
                notebook_runner.run_cell(source, namespace)
        except Exception as error:  # the scheduler sees the notebook fail
            return printed.getvalue(), error
    return printed.getvalue(), None


def test_three_days_run_by_a_scheduler_the_second_failing(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    warehouse = FailingOneDay("2026-09-24")
    fill_in(the_notebook(started), warehouse, monkeypatch)
    printed, error = run_as_a_scheduler(the_notebook(started))
    assert error is None, printed
    for day in ("2026-09-23", "2026-09-24", "2026-09-25"):
        assert [hive for hive in warehouse.sent if f"job_events.dt = '{day}'" in hive], day
    assert "lost a node reading 2026-09-24" in printed
    assert printed.splitlines()[-1] == 'days = ["2026-09-24"]'
    # Inside log.day the day is what to run again, so no START_FROM rerun line is printed.
    assert "run this notebook again with the parameter" not in printed
    assert [(row["run_day"], row["result"], row["error_type"], row["error"])
            for row in log_rows(started)] == [
        ("2026-09-23", "ok", "", ""),
        ("2026-09-24", "failed", "RuntimeError",
         "The warehouse lost a node reading 2026-09-24."),
        ("2026-09-25", "ok", "", ""),
    ]


def test_inside_a_run_day_the_lines_name_the_rows_results_day_keeps(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fill_in(the_notebook(started), FailingOneDay("2026-09-24"), monkeypatch)
    printed, _ = run_as_a_scheduler(the_notebook(started))
    assert "results[day] = built.run(query, execute) sends them." in printed
    assert "results = built.run" not in printed
    assert 'in results[day]["' in printed
    assert "results[day] holds the rows of" in printed
