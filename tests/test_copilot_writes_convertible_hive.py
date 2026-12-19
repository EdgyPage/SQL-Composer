"""Copilot writes Convertible Hive unless the user says "plain Hive" (Toolbox 8.12, ticket 04).

The shared block `tools/copilot_sources/_convertible.txt` is placed in each file that writes
Hive (10, 11, 12, 15, 20, 23 and 24), as `_off_the_workflow.txt` is placed; file 19's Metric
request asks the user's chatbot for it in its own words; file 00 says when the rules are off.
And the eval tasks and file 17 quote convert's step 1 as its notebook runs it since ticket 01.
"""

from __future__ import annotations

import re
from pathlib import Path

import copilot_eval_tasks
import copilot_files
import pytest

ROOT = Path(__file__).resolve().parents[1]
COPILOT = ROOT / "copilot"
FILES = sorted(COPILOT.glob("*.txt"))
WRITES_HIVE = ("10_hand_written_hive_and_functions.txt", "11_excel_formula_workbooks.txt",
               "12_excel_power_query.txt", "15_excel_workbook_steps.txt",
               "20_excel_pivot_tables.txt", "23_excel_totals.txt",
               "24_excel_pivot_filters.txt")
SELF_CHECK = "Every column has a name; the final SELECT is the target's columns in order."
# Convert's step 1, quoted with the names cell's NAME and HIVE, up to its closing bracket.
STEP_1 = re.compile(r"project\.convert\(NAME, HIVE,[^)]*\)")


def one_line(text: str) -> str:
    """The text with its line breaks and runs of spaces as one space."""
    return " ".join(text.split())


def convertible() -> str:
    """The Convertible Hive block, as its placeholder becomes it."""
    return copilot_files.block(copilot_files.CONVERTIBLE)


def test_the_convertible_block_is_its_own_shared_source() -> None:
    assert copilot_files.CONVERTIBLE == copilot_files.SOURCES / "_convertible.txt"
    assert copilot_files.CONVERTIBLE.is_file()


def test_the_convertible_block_holds_the_four_rules_and_the_self_check_line() -> None:
    block = one_line(convertible())
    assert "Convertible Hive" in block
    assert SELF_CHECK in block
    lowered = block.lower()
    # Every output column aliased, in each Staging table and the final SELECT: else convert
    # guesses a name, _c0 and on, as Hive does.
    assert "alias" in lowered and "staging table" in lowered and "_c" in lowered
    # The final SELECT names the target's columns in its order: else the write is refused.
    assert "in order" in lowered or "in its order" in lowered
    assert "refuse" in lowered
    # No SELECT * from a Staging table.
    assert "select *" in lowered
    # Each Staging table written once, before it's read.
    assert "once" in lowered and "before" in lowered


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_the_convertible_block_is_in_each_file_that_writes_hive_and_no_other(
        path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if path.name in WRITES_HIVE:
        assert convertible() in text
    else:
        assert convertible() not in text


def test_a_source_places_the_block_by_its_placeholder() -> None:
    assert convertible() in copilot_files.rendered("{convertible}")


def test_file_19_asks_the_users_chatbot_for_convertible_hive_in_its_own_words() -> None:
    text = one_line((COPILOT / "19_metric_request.txt").read_text(encoding="utf-8"))
    assert "Convertible Hive" in text
    lowered = text.lower()
    assert "every column" in lowered
    assert "select *" in lowered
    assert "in order" in lowered or "in its order" in lowered
    assert "once" in lowered and "before" in lowered


def test_file_00_says_hive_is_convertible_unless_the_user_says_plain_hive() -> None:
    text = (COPILOT / "00_start_here.txt").read_text(encoding="utf-8")
    assert 'Hive is Convertible Hive unless the user says "plain Hive"' in one_line(text)
    terms = text.split("## Terms")[1].split("\n## ")[0]
    assert "- **Convertible Hive**:" in terms


def test_every_eval_task_quotes_converts_step_1_with_its_overwrite_answers() -> None:
    quoting = []
    for task in copilot_eval_tasks.TASKS:
        for code in (task.reference, task.before):
            for call in STEP_1.findall(code):
                quoting.append(task.id)
                assert "overwrite=OVERWRITE" in call, task.id
                assert "OVERWRITE = {}" in code, task.id
    # Ticket 01's hand-over named five tasks quoting step 1: none may stop quoting it unseen.
    assert len(set(quoting)) >= 5


@pytest.mark.parametrize("name", ["13_workflows.txt", "17_run_values_and_seed_limits.txt"])
def test_a_copilot_file_quotes_converts_step_1_with_its_overwrite_answers(name: str) -> None:
    text = one_line((copilot_files.SOURCES / name).read_text(encoding="utf-8"))
    calls = STEP_1.findall(text)
    assert calls
    for call in calls:
        assert "overwrite=OVERWRITE" in call
    assert "OVERWRITE = {}" in text
