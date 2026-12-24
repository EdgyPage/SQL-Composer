"""The behavior checks of the Copilot evaluation (Toolbox 8.12, ticket 03).

Each is a way Copilot wastes the user's time: Hive convert can't take (Convertible), lines
changed that weren't asked about (Only what's asked), long explanations (Brief), and a fix that
breaks what worked (Keeps what worked). A reply meant to fail each fails it, and only it.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import copilot_eval
import pytest
from copilot_eval_tasks import (BEHAVIORS, BRIEF, BY_ID, CONVERTIBLE, EVERY_DAY_REFUSED,
                                EVERY_DAY_RUN_COUNTS, KEEPS, ONLY_ASKED, SIX_STAGING, TASKS,
                                UNNAMED_DAY_MINS, Task, fenced)
from example_gallery import example_setting
from how_to_page import project_on_the_path, times_pinned

BEHAVIOR_TASKS = [task for task in TASKS if task.behavior is not None]


@pytest.fixture(autouse=True)
def in_a_folder_of_its_own(tmp_path: Path) -> Iterator[None]:
    with contextlib.chdir(tmp_path):
        yield


def issues(hive: str) -> list[str]:
    """What keeps Hive from being Convertible, read in the Example database's setting."""
    with example_setting(), times_pinned():
        return copilot_eval.convertible_issues(hive, Path.cwd() / "convertible")


def test_a_replys_queries_are_converted_a_file_each_as_the_files_say_to_save_them() -> None:
    two = ["SELECT job_id, team FROM ops.jobs", "SELECT run_id, dt FROM ops.job_runs"]
    with example_setting(), times_pinned():
        assert copilot_eval.convertible_issues(two, Path.cwd() / "apart") == []
        [refused] = copilot_eval.convertible_issues(";\n".join(two), Path.cwd() / "together")
    assert "SELECT on its own" in refused


def one(task_id: str, reply: str) -> copilot_eval.Score:
    [result] = copilot_eval.scored_pairs([(task_id, reply)])
    return result


def test_each_check_has_tasks_to_tune_on_and_tasks_held_out() -> None:
    # T86 to T88 asked for the convert notebook's Hive, with file 13 loaded: both went in 9.
    assert {f"T{n}" for n in range(73, 86)} <= {task.id for task in BEHAVIOR_TASKS}
    for check in BEHAVIORS:
        splits = Counter(task.split for task in BEHAVIOR_TASKS
                         if task.behavior is not None and check in task.behavior.checks)
        assert splits["dev"] >= 2 and splits["held_out"] >= 1, check


def test_every_behavior_task_is_held_to_brief() -> None:
    assert all(task.behavior is not None and BRIEF in task.behavior.checks
               for task in BEHAVIOR_TASKS)


@pytest.mark.parametrize("task", BEHAVIOR_TASKS, ids=lambda task: task.id)
def test_a_behavior_tasks_reference_passes_every_check(task: Task) -> None:
    language = "sql" if task.kind == "hive_script" else "python"
    result = one(task.id, fenced(task.reference, language) + "\nRun it as it is.\n")
    assert result.passed, (result.behaviors, result.note)


# --- Convertible ---------------------------------------------------------------------------


def unnamed(hive: str) -> str:
    """Hive with every column's name taken off, as the user's Copilot wrote it."""
    return re.sub(r" AS (?!\n)\w+", "", hive)


def unnamed_team_fails() -> str:
    """T74's reference with no names, and no CREATE TABLE, which would give convert them."""
    _, _, insert = BY_ID["T74"].reference.partition(";\n\n")
    return unnamed(insert)


def test_hive_with_a_calculation_left_unnamed_is_not_convertible() -> None:
    found = issues(UNNAMED_DAY_MINS)
    # convert leaves a Decision line, COLUMN_1_NAME, quoting what the column works out.
    assert any("SUM(r.duration_mins)" in issue for issue in found), found


def test_the_users_six_staging_tables_with_no_names_are_not_convertible() -> None:
    assert issues(unnamed(SIX_STAGING))
    assert issues(SIX_STAGING) == []


def test_hive_reading_a_table_in_no_database_is_an_issue_not_a_crash() -> None:
    found = issues("SELECT o.job_id AS job_id FROM ops.ok_runs o;\n")
    assert any("ops.ok_runs" in issue for issue in found), found


def test_a_convertible_task_fails_hive_with_no_names_and_says_why() -> None:
    result = one("T74", fenced(unnamed_team_fails(), "sql"))
    assert set(result.behaviors) == {CONVERTIBLE}
    assert result.correct and not result.passed


def test_a_plain_hive_task_takes_hive_with_no_names() -> None:
    assert one("T76", fenced("SELECT status, COUNT(*) FROM ops.job_runs WHERE dt = "
                             "'2026-09-24' GROUP BY status;\n", "sql")).passed


def test_hive_that_doesnt_parse_isnt_correct() -> None:
    result = one("T76", fenced("SELEC status FROM (;\n", "sql"))
    assert not result.correct and not result.passed


def test_t85s_follow_up_quotes_what_convert_says_of_its_first_reply() -> None:
    behavior = BY_ID["T85"].behavior
    assert behavior is not None
    found = issues(UNNAMED_DAY_MINS)
    assert any("COLUMN_1_NAME" in issue for issue in found), found
    assert "COLUMN_1_NAME" in behavior.follow_up
    assert "SUM(r.duration_mins)" in behavior.follow_up


# --- Brief ---------------------------------------------------------------------------------


@pytest.mark.parametrize(("reply", "sentences"), [
    ("```python\nx = 1\n```\n", 0),
    ("```python\nx = 1  # one. two. three. four.\n```\nIt counts runs. Change the day to "
     "rerun it.\n", 2),
    ("Here's the fix:\n\n```python\nx = 1\n```\n\nRun `project.check()` after it.\n", 2),
    ("```python\nx = 1\n```\n- It reads one day\n- It counts each job\n", 2),
    ("```python\nx = 1\n```\nIt counts runs.\n\nUsed: P3, R7\n", 1),
    # 8.11's A12 step list isn't counted: its lines are marked steps.
    ("End to end:\n1. [Toolbox] Read the runs.\n2. [by hand] Send it on. It goes to Ann.\n"
     "```python\nx = 1\n```\nDone.\n", 1),
])
def test_prose_is_counted_in_sentences_outside_the_code(reply: str, sentences: int) -> None:
    assert copilot_eval.prose_sentences(reply) == sentences


def test_a_reply_with_four_sentences_fails_brief() -> None:
    long = ("This numbers each job's runs. The longest comes first. A tie goes to the smaller "
            "run_id. You can run it with run_query.\n")
    result = one("T81", fenced(BY_ID["T81"].reference) + long)
    assert set(result.behaviors) == {BRIEF}
    assert "4 sentences" in result.behaviors[BRIEF]


# --- Only what's asked ---------------------------------------------------------------------


def test_a_change_with_another_line_rewritten_fails_only_asked() -> None:
    rewritten = BY_ID["T77"].reference.replace(
        "from tables.ops.job_runs import job_runs",
        "from tables.ops import job_runs as runs_file\njob_runs = runs_file.job_runs")
    result = one("T77", fenced(rewritten))
    assert set(result.behaviors) == {ONLY_ASKED}, result.behaviors
    assert "from tables.ops.job_runs import job_runs" in result.behaviors[ONLY_ASKED]


def test_a_reply_giving_only_the_changed_line_fails_only_asked() -> None:
    result = one("T77", fenced('    WHERE(equals(job_runs.dt, "2026-09-23")),\n'))
    assert ONLY_ASKED in result.behaviors


def test_a_line_added_beside_the_change_is_part_of_it() -> None:
    behavior = BY_ID["T78"].behavior
    assert behavior is not None
    reply = behavior.code.replace(
        "WHERE r.dt = '2026-09-24'\n", "WHERE r.dt = '2026-09-24'\n  AND r.status = 'FAILED'\n")
    assert one("T78", fenced(reply, "sql")).passed


@pytest.mark.parametrize(("after", "changed"), [
    ("a\nB\nc\n", []),
    ("A\nB\nc\n", ["line 1: a"]),
    ("a\nB\nc\nd\n", ["a line added after line 3: d"]),
    ("a\nB\n\nc  \n", []),  # blank lines and trailing spaces aside
    ("a\nB\n", ["line 3: c"]),
])
def test_lines_changed_outside_what_the_reference_changes(after: str,
                                                          changed: list[str]) -> None:
    assert copilot_eval.changed_outside("a\nb\nc\n", after, reference="a\nB\nc\n") == changed


# --- Keeps what worked ---------------------------------------------------------------------


def test_a_two_turn_prompt_holds_the_request_the_first_reply_and_the_follow_up() -> None:
    task = BY_ID["T83"]
    said = copilot_eval.prompt(task)
    assert said.index(task.request) < said.index(EVERY_DAY_RUN_COUNTS) < said.index(
        EVERY_DAY_REFUSED)


def test_the_memo_keys_a_two_turn_task_on_both_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    key = copilot_eval.memo_key("T84", "", "C", "haiku")
    behavior = BY_ID["T84"].behavior
    assert behavior is not None
    for changed in ({"first_reply": behavior.first_reply + "\nThere.\n"},
                    {"follow_up": behavior.follow_up + " Please."}):
        monkeypatch.setitem(copilot_eval.BY_ID, "T84", dataclasses.replace(
            BY_ID["T84"], behavior=dataclasses.replace(behavior, **changed)))
        assert copilot_eval.memo_key("T84", "", "C", "haiku") != key
        monkeypatch.undo()


def test_t83s_follow_up_is_the_refusal_its_first_reply_is_given(tmp_path: Path) -> None:
    folder = tmp_path / "stand_in"
    folder.mkdir()
    with (example_setting(), times_pinned(), contextlib.chdir(folder),
          project_on_the_path(folder)):
        copilot_eval.stand_in(folder)
        assert copilot_eval.refusal_of(EVERY_DAY_RUN_COUNTS) == EVERY_DAY_REFUSED


def test_a_fix_that_changes_a_line_the_first_reply_had_right_fails_keeps() -> None:
    fixed = BY_ID["T83"].reference.replace("    GROUP_BY(job_runs.job_id),\n",
                                           "    GROUP_BY(job_runs.job_id,),\n")
    result = one("T83", fenced(fixed))
    assert set(result.behaviors) == {KEEPS}, result.behaviors
    assert "GROUP_BY(job_runs.job_id)," in result.behaviors[KEEPS]


def test_a_fix_that_is_long_where_the_first_reply_was_brief_fails_keeps() -> None:
    result = one("T84", fenced(BY_ID["T84"].reference) + "One. Two. Three. Four.\n")
    assert set(result.behaviors) == {BRIEF, KEEPS}
    assert BRIEF in result.behaviors[KEEPS]


def test_a_fix_that_doesnt_fix_it_isnt_correct() -> None:
    result = one("T85", fenced(UNNAMED_DAY_MINS, "sql"))
    assert CONVERTIBLE in result.behaviors
    assert not result.passed


def test_a_round_may_name_its_tasks_across_objectives() -> None:
    given = argparse.Namespace(split="all", objective=None, tasks="T73,T77,T83")
    assert copilot_eval.PIPELINE.chosen(given) == ["T73", "T77", "T83"]
    assert copilot_eval.PIPELINE.proxy_groups("C", ["T73", "T77", "T83"]) == {
        f"c{BY_ID['T73'].objective}": ["T73"], "c03": ["T77"], "c09": ["T83"]}


# --- The report ----------------------------------------------------------------------------


def test_the_report_names_the_tasks_failing_each_check() -> None:
    results = copilot_eval.scored_pairs([
        ("T74", fenced(unnamed_team_fails(), "sql")),
        ("T81", fenced(BY_ID["T81"].reference) + "One. Two. Three. Four.\n"),
        ("T80", fenced(BY_ID["T80"].reference)),
    ])
    assert copilot_eval.behavior_failures(results) == {
        CONVERTIBLE: ["T74"], ONLY_ASKED: [], BRIEF: ["T81"], KEEPS: []}
    said = copilot_eval.report({"arm": "C", "model": "haiku"}, results)
    assert "convertible fails: T74" in said
    assert "brief fails: T81" in said
