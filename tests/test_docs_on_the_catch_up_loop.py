"""What the docs say about the catch-up loop, its day helpers and the Run log (Toolbox 8.13,
ticket 04).

Since 8.13, a new Scheduled run has a Days cell, which lists its Run days with
`days_between(first_day, last_day)`, and a Loop cell, which builds and sends its Statements
once for each, as of that day, inside `with log.day(day):` of `run_log()`, and ends with
`log.done()`. A failed day is printed and logged, and the notebook still ends as a success for
the scheduler. Each run's Run log is `run_log.csv` beside its notebook, and
`project.collate_run_logs()` collates them into `admin/run_log.csv`. A Scheduled run made before
8.13 keeps its Build and Run cells: how-to 31 shows how to add the loop to it by hand. These
tests read the docs a user reads for each: how-to 31, the README, the Workflows overview,
`CONTEXT.md`, ADR 0017, `CHANGES.md`, Copilot file 18 and the Example projects.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import example_project
import pytest

from conftest import ROOT
from markdown_sections import context_entry, markdown_section

HOW_TO_31 = ROOT / "worked_examples" / "how_to" / "31_schedule_a_run.py"
README = ROOT / "docs" / "clean-branch-readme.md"
CHANGES = ROOT / "CHANGES.md"
WORKFLOWS = ROOT / "docs" / "workflows.md"
ADR_0017 = ROOT / "docs" / "adr" / "0017-the-catch-up-loop-is-the-users-cell.md"
FILE_18_SOURCE = ROOT / "tools" / "copilot_sources" / "18_scheduled_runs.txt"
FILE_18 = ROOT / "copilot" / "18_scheduled_runs.txt"
SOURCES = ROOT / "tools" / "example_project_sources"
PROJECTS = ROOT / "example_projects"
# The cells a Scheduled run had before 8.13, which the Days and Loop cells replace. How-to 31
# names them, to show how to add the loop to a run made before 8.13 by hand.
OLD_CELLS = re.compile(r"\b(?:Build|Run) cell\b")
# The Scheduled run every Example project had before 8.13, kept as it was for the Upgrade.
BEFORE_THE_LOOP = "weekly_team"


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check_teaches_the_loop(words: str) -> None:
    """The words teach the Days and Loop cells, by the names a user writes in them."""
    for name in ("Days cell", "Loop cell", "days_between", "run_log()", "log.day(",
                 "log.done()", "run_log.csv"):
        assert name in words, f"{name} isn't named"


def check_says_a_failed_day_leaves_the_run_a_success(words: str) -> None:
    """The words say a failed day leaves the notebook, so the scheduler, seeing success."""
    assert re.search(r"scheduler[^.]*\bsucce(?:ss|eds|ssful)", words, re.DOTALL), (
        "nothing says a failed day leaves the scheduler seeing success")


# --- How-to 31 --------------------------------------------------------------------------------


def test_how_to_31_teaches_the_days_and_loop_cells() -> None:
    check_teaches_the_loop(text(HOW_TO_31))


def test_how_to_31_seeds_with_a_wide_range_then_runs_daily() -> None:
    words = text(HOW_TO_31)
    assert "earliest_partition" in words
    assert "first_day = last_day" in words


def test_how_to_31_shows_how_to_add_the_loop_to_a_run_made_before_8_13() -> None:
    words = text(HOW_TO_31)
    assert "before 8.13" in words
    assert re.search(r"\bby hand\b", words)


def test_how_to_31_shows_how_to_read_a_run_log_and_the_collated_one() -> None:
    words = text(HOW_TO_31)
    assert "collate_run_logs" in words
    assert "admin/run_log.csv" in words


def test_how_to_31_says_a_failed_day_leaves_the_run_a_success() -> None:
    check_says_a_failed_day_leaves_the_run_a_success(text(HOW_TO_31))


# --- The README and the Workflows overview ----------------------------------------------------


def test_the_readme_s_scheduled_runs_teach_the_days_and_loop_cells() -> None:
    check_teaches_the_loop(markdown_section(README, "Scheduled runs"))


def test_the_readme_s_scheduled_runs_say_a_failed_day_leaves_the_run_a_success() -> None:
    check_says_a_failed_day_leaves_the_run_a_success(markdown_section(README, "Scheduled runs"))


@pytest.mark.parametrize("path", [README, WORKFLOWS], ids=lambda path: path.name)
def test_no_doc_but_how_to_31_teaches_the_build_and_run_cells(path: Path) -> None:
    found = OLD_CELLS.findall(text(path))
    assert not found, f"{path.name} still teaches {sorted(set(found))}"


def test_the_workflows_overview_names_the_loop_cell_and_its_run_log() -> None:
    words = text(WORKFLOWS)
    assert "Loop cell" in words
    assert "run_log" in words


def test_the_readme_s_update_tells_what_8_13_does_to_a_project_at_8_12() -> None:
    update = markdown_section(README, "Update")
    bullet = re.search(r"^   - If your Project was at 8\.12, (.*?)(?=^   - |\Z)", update,
                       re.DOTALL | re.MULTILINE)
    assert bullet, "the README's Update has no bullet for a Project at 8.12"
    assert "Scheduled run" in bullet.group(1)
    assert "how-to 31" in bullet.group(1).lower()


# --- The glossary, the ADR and the change notes -----------------------------------------------


def test_context_defines_the_run_day() -> None:
    words = context_entry("Run day")
    assert "today()" in words
    assert "Run value" in words


def test_context_defines_the_run_log() -> None:
    words = context_entry("Run log")
    assert "run_log.csv" in words
    assert "admin/run_log.csv" in words


def test_adr_0017_supersedes_adr_0011_s_own_loop_line() -> None:
    words = text(ADR_0017)
    status = re.search(r"^Status: (.*?)\n\n", words, re.DOTALL | re.MULTILINE)
    assert status, "ADR 0017 has no Status"
    assert re.search(r"supersedes ADR 0011", status.group(1))
    assert "own loop" in words


def test_changes_8_13_names_the_loop_its_helpers_and_the_run_log() -> None:
    section = markdown_section(CHANGES, "8.13")
    for name in ("days_between", "today_in", "earliest_partition", "run_log",
                 "collate_run_logs", "overwrite=True"):
        assert name in section, f"8.13's notes don't name {name}"


# --- Copilot file 18 --------------------------------------------------------------------------


def test_file_18_names_the_day_helpers_and_the_run_log_through_its_names_list() -> None:
    found = re.search(r"^\{names: ([^}]*)\}$", text(FILE_18_SOURCE), re.MULTILINE)
    assert found, "file 18's source has no {names: ...} list"
    names = {name.strip() for name in found.group(1).split(",")}
    missing = {"days_between", "today_in", "earliest_partition", "run_log",
               "project.collate_run_logs"} - names
    assert not missing, f"file 18's names list leaves out {sorted(missing)}"


def test_file_18_teaches_the_days_and_loop_cells() -> None:
    check_teaches_the_loop(text(FILE_18))


def test_file_18_no_longer_teaches_the_build_and_run_cells() -> None:
    found = OLD_CELLS.findall(text(FILE_18))
    assert not found, f"file 18 still teaches {sorted(set(found))}"


# --- The Example projects ---------------------------------------------------------------------


def loop_runs() -> list[tuple[str, str]]:
    """Each Example project's Scheduled runs made with the loop, as (project, run)."""
    found = [(name, run) for name, runs in example_project.SCHEDULED_RUNS.items()
             for run in runs if run != BEFORE_THE_LOOP]
    assert found, "no Example project has a Scheduled run besides weekly_team"
    return found


def code_cells(name: str, run: str) -> list[str]:
    notebook = PROJECTS / name / "scheduled_runs" / run / f"{run}.ipynb"
    cells = json.loads(text(notebook))["cells"]
    return ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"]


def test_an_example_project_has_a_scheduled_run_made_with_the_loop() -> None:
    assert loop_runs()


def test_each_loop_run_catches_up_over_a_wide_range_in_its_days_cell() -> None:
    for name, run in loop_runs():
        days = [cell for cell in code_cells(name, run) if "days_between(" in cell]
        assert days, f"{run} has no Days cell"
        first_day = re.search(r"^first_day = (.*)$", days[0], re.MULTILINE)
        assert first_day, f"{run}'s Days cell sets no first_day"
        assert not first_day.group(1).startswith("last_day"), (
            f"{run}'s Days cell runs one day, not a range to catch up")


def test_each_loop_run_s_statements_read_the_run_day() -> None:
    # Each Run day writes its own Partitions only when what the run sends reads that day.
    for name, run in loop_runs():
        source = text(SOURCES / name / "scheduled_runs" / f"{run}.py")
        assert re.search(r"\btoday(?:_in)?\(", source), (
            f"{run}'s Statements never read the Run day, so each day builds the same Hive")


def test_each_loop_run_runs_each_day_in_its_run_log() -> None:
    for name, run in loop_runs():
        assert any("with log.day(day):" in cell for cell in code_cells(name, run)), (
            f"{run} has no Loop cell")
