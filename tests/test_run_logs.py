"""The Run logs collated: admin/run_logs.ipynb and project.collate_run_logs, Toolbox 8.13,
ticket 02.

Each Scheduled run writes its own Run log, scheduled_runs/<name>/run_log.csv, as its loop runs.
project.start() makes admin/run_logs.ipynb, whose one cell, project.collate_run_logs(), reads
every scheduled_runs/*/run_log.csv and writes admin/run_log.csv, each line naming its run,
sorted by Run day then run, and prints the failed lines.
"""

from __future__ import annotations

import csv
import datetime
from pathlib import Path

import pytest
from conftest import run_admin_notebook, toolbox_module

from sqlglot_composer import notebooks, project, run_log, set_admin_log

NOW = datetime.datetime(2026, 11, 9, 9, 30, 0)
NOTEBOOK = Path("admin") / "run_logs.ipynb"
COLLATED = Path("admin") / "run_log.csv"


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project just started in a folder of its own, the time pinned, with two Scheduled
    runs, daily and weekly."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    project.new_scheduled_run(["daily", "weekly"])
    return tmp_path


def ran(root: Path, name: str, days: list[str], failing: str | None,
        monkeypatch: pytest.MonkeyPatch) -> None:
    """One run of the Scheduled run `name` over `days`, `failing` failing, its Run log written
    as its loop writes it."""
    monkeypatch.chdir(root / "scheduled_runs" / name)
    log = run_log()
    for day in days:
        with log.day(day):
            if day == failing:
                raise RuntimeError(f"{name} lost a node on {day}.")
    log.done()
    monkeypatch.chdir(root)


def collated(root: Path) -> list[dict[str, str]]:
    with open(root / COLLATED, encoding="utf-8", newline="") as log:
        return list(csv.DictReader(log))


def test_start_makes_the_run_logs_notebook_of_one_cell(started: Path) -> None:
    code = [text for kind, text in notebooks.read_cells(started / NOTEBOOK) if kind == "code"]
    own = [line for line in code[-1].splitlines() if line and not line.startswith("#")]
    assert own == ["project.collate_run_logs()"]


def test_every_run_log_is_collated_sorted_by_run_day_then_run(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ran(started, "weekly", ["2026-09-23", "2026-09-24"], None, monkeypatch)
    ran(started, "daily", ["2026-09-24", "2026-09-25"], "2026-09-24", monkeypatch)
    ran(started, "daily", ["2026-09-23"], None, monkeypatch)
    project.collate_run_logs()
    assert [(row["run_day"], row["scheduled_run"], row["result"])
            for row in collated(started)] == [
        ("2026-09-23", "daily", "ok"),
        ("2026-09-23", "weekly", "ok"),
        ("2026-09-24", "daily", "failed"),
        ("2026-09-24", "weekly", "ok"),
        ("2026-09-25", "daily", "ok"),
    ]


def test_a_collated_line_keeps_its_runs_error(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ran(started, "daily", ["2026-09-24"], "2026-09-24", monkeypatch)
    project.collate_run_logs()
    [row] = collated(started)
    assert (row["error_type"], row["error"]) == ("RuntimeError",
                                                 "daily lost a node on 2026-09-24.")
    assert row["run_started"]


def test_it_prints_the_failed_lines_alone(
        started: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    ran(started, "daily", ["2026-09-23", "2026-09-24"], "2026-09-24", monkeypatch)
    ran(started, "weekly", ["2026-09-25"], "2026-09-25", monkeypatch)
    capsys.readouterr()
    project.collate_run_logs()
    printed = capsys.readouterr().out
    assert "daily lost a node on 2026-09-24." in printed
    assert "weekly lost a node on 2026-09-25." in printed
    assert "2026-09-23" not in printed


def test_a_scheduled_run_with_no_run_log_yet_is_passed_over(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ran(started, "daily", ["2026-09-23"], None, monkeypatch)
    project.collate_run_logs()
    assert [row["scheduled_run"] for row in collated(started)] == ["daily"]


def test_the_notebook_collates_as_its_cell_runs(
        started: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    ran(started, "weekly", ["2026-09-23"], "2026-09-23", monkeypatch)
    capsys.readouterr()
    printed = run_admin_notebook(started / NOTEBOOK, capsys=capsys)
    assert "weekly lost a node on 2026-09-23." in printed
    assert [row["run_day"] for row in collated(started)] == ["2026-09-23"]
