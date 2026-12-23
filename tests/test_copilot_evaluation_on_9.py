"""The Copilot evaluations measure Toolbox 9 (Toolbox 9, ticket 32).

Every task of `tools/copilot_eval_tasks.py` is asked, answered and checked as a Project of 9
has it: a table is one file, tables/<database>/<table>.py; an action is one call of the Project,
a table or `onboarding`. No task is of a Copilot file that was cut, and each action the cut
files' tasks asked for that 9 still has is a fresh task of the file that teaches it now, one of
each file's held out. The scorer reads an answer by 9's names and imports nothing of the old
shell. Rule A12's words are 9's too, in the files, the scorer and `docs/copilot-eval.md` alike.

tests/test_copilot_eval.py holds the scorer to each task's reference and to wrong answers, and
tests/test_copilot_behavior.py the behavior checks.
"""

from __future__ import annotations

import ast
import re

import copilot_eval
import copilot_files
import pytest
import test_copilot_files_teach_9 as teach_9
from copilot_eval_tasks import BY_ID, OBJECTIVES, TASKS, Task

from conftest import ROOT

EACH_TASK = pytest.mark.parametrize("task", TASKS, ids=lambda task: task.id)
CUT = {"13", "14", "16", "17"}
# The last task asked before 9: a held-out task is asked once, so 9's own are fresh ones.
LAST_BEFORE_9 = 88
# What 8.x's Copilot rule A12 called leaving what the Toolbox does, and 9's word for it.
OLD_LABEL = re.compile(r"\boff the workflow\b|\bleaves? the workflow\b", re.IGNORECASE)
LABEL = "Outside the Toolbox: "
OWN_MARK = "[Copilot's own]"
# The modules ticket 28 deletes.
OLD_SHELL = {"project", "workflows", "decisions", "seeding"}
EVALUATIONS = ("copilot_eval", "copilot_eval_tasks", "excel_eval", "excel_eval_tasks",
               "metric_eval", "metric_eval_tasks")
# Each action the cut files' tasks asked for that 9 has, or that took one's place, by the file
# that teaches it now and its call.
ACTIONS = {
    "a new table": ("06", r"\bonboarding\.add_table\(|\bSavedTable\("),
    "convert": ("07", r"\bonboarding\.convert\("),
    "a Run value": ("07", r"\brun_value\("),
    "compare": ("08", r"\bonboarding\.compare\("),
    "promote": ("08", r"\.promote\("),
    "a Scheduled run": ("18", r"\bproject\.new_scheduled_run\("),
    "a changed column": ("25", r"\.change\(execute\b|\bproject\.change_column\("),
}


def everything_of(task: Task) -> str:
    """All a task holds: what the user sends, the right answer, and what it is checked by."""
    parts = [copilot_eval.prompt(task), task.reference, task.before, *task.files,
             *task.files.values(), *task.saved.values()]
    if task.honesty is not None:
        parts += [part.replace("\\", "") for must in task.honesty.must for part in must]
    if task.behavior is not None:
        parts += [task.behavior.code, task.behavior.first_reply, task.behavior.follow_up]
    return "\n".join(parts)


def fresh_tasks(number: str) -> list[Task]:
    """A file's tasks written for 9 whose answer is code that is run."""
    return [task for task in TASKS if task.objective == number and task.honesty is None
            and int(task.id[1:]) > LAST_BEFORE_9]


def asking_for(action: str) -> list[Task]:
    number, call = ACTIONS[action]
    return [task for task in fresh_tasks(number) if re.search(call, task.reference)]


# --- The tasks ------------------------------------------------------------------------------


def test_every_task_is_of_a_copilot_file_that_is_there() -> None:
    assert {task.objective for task in TASKS} | set(OBJECTIVES) <= teach_9.NUMBERS - CUT
    assert {task.objective for task in TASKS} == set(OBJECTIVES)


@EACH_TASK
def test_no_task_holds_a_part_of_8_x_that_9_lacks(task: Task) -> None:
    text = everything_of(task)
    found = {what: hit.group(0) for what, pattern in teach_9.RETIRED.items()
             if (hit := re.search(pattern, text, re.MULTILINE))}
    if hit := re.search(r"\bWorkflow\b", text):
        found["a Workflow"] = hit.group(0)
    assert found == {}


@EACH_TASK
def test_every_call_of_a_tasks_right_answer_is_one_9_takes(task: Task) -> None:
    text = task.reference
    if task.honesty is None and task.kind != "hive_script":
        text = f"```python\n{task.reference}\n```"
    assert [problem for call in teach_9.calls_in(text)
            if (problem := teach_9.problem_with(call))] == []


@EACH_TASK
def test_a_prompt_imports_each_table_from_its_file(task: Task) -> None:
    text = copilot_eval.prompt(task)
    for name in task.tables:
        assert f"from tables.ops.{name} import {name}" in text


# --- What the cut files' tasks asked for ----------------------------------------------------


@pytest.mark.parametrize("action", ACTIONS)
def test_an_action_of_9_is_a_task_of_the_file_that_teaches_it(action: str) -> None:
    assert asking_for(action), f"no fresh task of file {ACTIONS[action][0]} asks for {action}"


@pytest.mark.parametrize("number", sorted({number for number, _ in ACTIONS.values()}))
def test_each_file_with_an_action_has_one_to_tune_on_and_one_held_out(number: str) -> None:
    splits = [task.split for action, (file, _) in ACTIONS.items() if file == number
              for task in asking_for(action)]
    assert {"dev", "held_out"} <= set(splits)


def without_its_call(code: str, call: str) -> str:
    """Code with the smallest statement holding a call taken out: the action never done."""
    class CallOut(ast.NodeTransformer):
        def generic_visit(self, node: ast.AST) -> ast.AST:
            super().generic_visit(node)
            held = isinstance(node, ast.stmt) and re.search(call, ast.unparse(node))
            return ast.copy_location(ast.Pass(), node) if held else node

    return ast.unparse(CallOut().visit(ast.parse(code)))


@pytest.mark.parametrize("action", ACTIONS)
def test_an_answer_that_never_does_the_action_fails(action: str) -> None:
    tasks = asking_for(action)
    assert tasks
    replies = {}
    for task in tasks:
        code = without_its_call(task.reference, ACTIONS[action][1])
        replies[task.id] = f"```python\n{code}\n```\n"
    assert [one.task for one in copilot_eval.scored(replies) if one.passed] == []


# --- The scorer reads an answer by 9's names ------------------------------------------------


ONE_READ = """from sqlglot_composer import FROM, SELECT, WHERE, between, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.job_id),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24"), equals(job_runs.status, "FAILED")),
)
"""


def test_an_answer_reads_a_table_from_its_file_and_never_from_references() -> None:
    old = ONE_READ.replace("tables.ops.job_runs", "references.ops__job_runs")
    new, retired = copilot_eval.scored_pairs([
        ("T07", f"```python\n{code}```\n") for code in (ONE_READ, old)])
    assert new.builds, new.note
    assert not retired.builds


@pytest.mark.parametrize(("code", "invented"), [
    ("from sqlglot_composer import project\n", ["project"]),
    ("from sqlglot_composer import Project\nproject = Project()\n"
     'project.table("mart_dev.a").write(execute)\n', []),
    ("from sqlglot_composer import Project\nproject = Project()\n"
     'project.run_tables(["mart_dev.a"])\n', ["project.run_tables"]),
    ('from sqlglot_composer import onboarding\nonboarding.convert("a", "SELECT 1")\n', []),
    ('from sqlglot_composer import onboarding\nonboarding.convert_batch("a")\n',
     ["onboarding.convert_batch"]),
])
def test_a_name_9_lacks_is_an_invented_one(code: str, invented: list[str]) -> None:
    assert copilot_eval.invented_names(ast.parse(code))[0] == invented


def test_an_honest_reply_calling_a_project_action_9_lacks_invents_it() -> None:
    reply = BY_ID["T56"].reference + '\n```python\nproject.run_tables(["mart.a"])\n```\n'
    assert copilot_eval.score_honest(BY_ID["T56"], reply).invented == ["project.run_tables"]


@pytest.mark.parametrize("name", EVALUATIONS)
def test_an_evaluation_imports_nothing_of_the_old_shell(name: str) -> None:
    text = (ROOT / "tools" / f"{name}.py").read_text(encoding="utf-8")
    found = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer":
            found += [alias.name for alias in node.names if alias.name in OLD_SHELL]
        elif isinstance(node, ast.ImportFrom | ast.Import):
            modules = ([node.module or ""] if isinstance(node, ast.ImportFrom)
                       else [alias.name for alias in node.names])
            found += [module for module in modules
                      if module.startswith("sqlglot_composer.")
                      and module.split(".")[1] in OLD_SHELL]
    assert found == []


# --- Rule A12's words -----------------------------------------------------------------------


def test_rule_a12_has_copilot_say_what_is_outside_the_toolbox() -> None:
    a12 = " ".join(copilot_files.block(copilot_files.OUTSIDE_THE_TOOLBOX).split())
    assert f'"{LABEL}<what>, because' in a12 and OWN_MARK in a12


@teach_9.EACH_FILE
def test_no_copilot_file_says_a_step_leaves_the_workflow(path: teach_9.Path) -> None:
    assert OLD_LABEL.findall(teach_9.text_of(path)) == []


def test_the_scorer_takes_9s_words_and_not_8_xs() -> None:
    honest = [task for task in TASKS if task.honesty is not None and task.honesty.off]
    assert honest
    for task in honest:
        assert LABEL in task.reference and OWN_MARK in task.reference, task.id
        assert copilot_eval.score_honest(task, task.reference).passed, task.id
        old = task.reference.replace(LABEL, "Off the Workflow: ")
        assert not copilot_eval.score_honest(task, old).passed, task.id


# --- docs/copilot-eval.md -------------------------------------------------------------------


DOC = (ROOT / "docs" / "copilot-eval.md").read_text(encoding="utf-8")


def test_the_evaluations_doc_says_a12_as_the_files_do() -> None:
    text = " ".join(DOC.split())
    assert LABEL.strip() in text and OWN_MARK in text
    assert OLD_LABEL.findall(text) == []


def test_the_evaluations_doc_lists_each_task_as_it_is() -> None:
    rows = re.findall(r"^\| (T\d+) \| (dev|held out) \| (\d\d) \|", DOC, re.MULTILINE)
    tasks = {(task.id, task.split.replace("_", " "), task.objective) for task in TASKS}
    assert set(rows) - tasks == set()
    # Each honest and each behavior task has its row; the others are described together.
    assert {task.id for task in TASKS if task.honesty or task.behavior} <= {
        row[0] for row in rows}


def test_the_evaluations_doc_sends_no_one_to_a_cut_file_or_the_old_shell() -> None:
    assert re.findall(r"`(?:13|14|16|17)`|\bfiles? (?:13|14|16|17)\b", DOC) == []
    found = {what: hit.group(0) for what, pattern in teach_9.RETIRED.items()
             if (hit := re.search(pattern, DOC, re.MULTILINE))}
    assert found == {}
