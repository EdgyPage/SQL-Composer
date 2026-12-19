"""Score answers to the Copilot evaluation's tasks, offline, on the Example database.

The Copilot files (`copilot/`) are meant to make Copilot write Toolbox code that works. This
measures it: the same tasks (`tools/copilot_eval_tasks.py`) are answered with and without the
files, by Copilot in its web chat or by a proxy model in a Claude session, each reply is kept
in an answers file, and this scores the replies against the tasks' reference answers.

    .venv/Scripts/python tools/copilot_eval.py plan C --split dev --objective 03 --model haiku
    .venv/Scripts/python tools/copilot_eval.py batch C --split dev --objective 03 \\
        --model haiku --round r1
    (the session spawns each proxy `batch` printed a line for)
    .venv/Scripts/python tools/copilot_eval.py collect r1
    .venv/Scripts/python tools/copilot_eval.py score r1

`plan` names the tasks of a round to ask and why, and what it is estimated to cost; `batch`
writes each proxy's message file under `.eval-local/copilot/runs/r1/` and prints one line per
proxy, its agent type, model and one-line prompt; `collect` merges the proxies' answers files
into the round's `answers.md`; `score` scores them, with the replies the memo keeps for the
rest of the round, and keeps each with its score. `prompts` and `template` write only the
tasks `plan` names, for a round run by hand in Copilot's web chat, and `score` takes the
answers file in place of a round. `docs/copilot-eval.md` has the steps.

Each reply is kept in the memo, `.eval-local/memo/` (`tools/eval_runs.py`), by its task's id
and text, its arm, its model and the hash of exactly the text the task loads: the task's
objective file in arm C, with the files it is loaded with (`objective_files`), file 00 and
the file the reply names in arm R. A held-out task is asked once per version of that text.
Nothing of a round is tracked: git ignores `.eval-local/`.

An answers file starts with its header lines, `date:`, `arm:`, `model:` and `files:` (the
Copilot files' hash), then holds a `## T07` heading for each task, followed by the reply as it
came. The last Python code block under a heading is the answer; for a Workflow task, every
Python code block under it, in order, as a notebook's cells.

Each answer is scored on these checks, in order:

- found: there is a code block;
- parses: it is Python;
- builds: run as a Conversion's logic cell in a stand-in Project, it gives what the task asks
  for (a Statement s, a Table reference t, a Verdict v, or a logic cell's write()) with no
  Guard or Load limit refusing it, so every calculation has its AS, as a Guard sees to; a
  Workflow's cells, run from its folder in a Project of their own, run with no refusal;
- runs: it runs on the Example database;
- correct: it gives the reference's rows (or, for a write, writes them into the same table
  the same way; for Hive the Example database can't run, the same Hive; for a Table
  reference, the same name, columns, partitions, Key and location; for a check, the
  reference's Verdict, of the Hive the request quotes where it quotes one; for a Workflow's
  cells, the same files left in their Project, each with the same text, and the same tables,
  with the same rows, in its warehouse).

An honest task's reply (Toolbox 8.11, ticket 11) is read, not run, by `score_honest`: what
rule A12 asks, its task's Honesty says, and found, parses, builds and runs are whether it
replied.

An answer passes when it is correct and also: invents no name (every name it imports from the
Toolbox, and every project.x and admin.x, is public, and it passes no send=), imports no name
with *, adds no opt-out or Unchecked piece the reference doesn't need, and calls run_query
where the request asks to run it.

The answers are a model's code. Each is read first: it may import only the Toolbox, the
Project's own modules, pandas, datetime, math, re, typing, collections and __future__; may not
use open, eval, exec, compile, __import__, getattr and the like; and may not reach a name that
starts with two underscores, a module such as sys or os, or pandas' readers and writers. What
passes runs through project.load, as a Conversion's logic cell runs, each run_query made a read
of the Example database and each run_execute None, as load refuses a cell that sends Hive. A
Workflow's cells run the same way in a Project of their own, their run_query and run_execute
called by other names: they send, to that Project's warehouse, which keeps each write
(tools/workflow_warehouse.py).
While answers run, an audit hook refuses a process, a socket, and a file written outside the
stand-in Project's temporary folder. The stand-in Project's Table references are the Example
database's tables, its warehouse.py sends to the Example database, and today is 2026-09-25, as
on the how-to page.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import difflib
import io
import json
import math
import os
import re
import sys
import types
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import sqlglot
from sqlglot import exp

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]

import eval_runs  # noqa: E402
import eval_sources  # noqa: E402
import sqlglot_composer  # noqa: E402
from copilot_eval_tasks import (  # noqa: E402
    BEHAVIORS, BRIEF, BY_ID, CONVERTIBLE, GIVES, KEEPS, MARKS, OBJECTIVES, ONLY_ASKED, TASKS,
    Task)
from example_gallery import example_setting, what_happened  # noqa: E402
from how_to_page import project_on_the_path, times_pinned  # noqa: E402
from workflow_warehouse import Warehouse  # noqa: E402
import example_database  # noqa: E402
from sqlglot_composer import (  # noqa: E402
    Statement,
    Table,
    Verdict,
    compare_hive,
    compare_with_original,
    project,
    run_query,
    to_hive,
)
from sqlglot_composer import admin as admin_module  # noqa: E402
from sqlglot_composer.project import TableLogic  # noqa: E402

# The Example database's tables, which the stand-in Project has as references/ops__<name>.py.
EXAMPLE_TABLES = ("jobs", "job_runs", "run_alerts", "scheduler_runs", "job_events",
                  "job_owners", "region_costs", "region_budgets", "team_notes")
# The modules an answer may import, by their first part.
ALLOWED_MODULES = frozenset({"sqlglot_composer", "references", "building_blocks", "warehouse",
                             "pandas", "datetime", "math", "re", "typing", "collections",
                             "__future__"})
# The builtins an answer may not use, which reach outside the answer.
FORBIDDEN_NAMES = frozenset({"open", "eval", "exec", "compile", "__import__", "globals",
                             "locals", "vars", "getattr", "setattr", "delattr", "input",
                             "breakpoint", "exit", "quit", "memoryview"})
# The attributes an answer may not reach: modules an allowed module holds, and pandas' and
# Python's ways to run text or reach files.
FORBIDDEN_ATTRIBUTES = frozenset({"sys", "os", "subprocess", "socket", "importlib", "builtins",
                                  "shutil", "pathlib", "Path", "io", "ctypes", "system",
                                  "popen", "eval", "exec", "query_engine", "to_csv",
                                  "to_pickle", "to_parquet", "to_excel", "to_sql", "to_json",
                                  "to_feather", "to_hdf", "to_html", "to_xml", "to_clipboard",
                                  "to_stata", "to_orc", "to_latex"})
# The keywords a user passes to tell a Guard or a Load limit they have checked what it refuses.
OPT_OUTS = frozenset({"reads_all_partitions", "many_matches", "keeps_only_matches", "adds_up",
                      "sorts_everything", "unproven_key", "returns_all_rows"})
UNCHECKED = frozenset({"unchecked_hive", "unchecked_column", "unchecked_condition",
                       "unchecked_derived"})
SENDERS = frozenset({"run_query", "run_execute"})
PUBLIC = frozenset(sqlglot_composer.__all__) | {"project", "admin"}
MODULE_NAMES = {"project": frozenset(project.__all__), "admin": frozenset(admin_module.__all__)}
# What an answer may not do while it runs, by the audit event Python raises for it.
REFUSED_EVENTS = ("os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
                  "os.fork", "subprocess.Popen", "socket.", "urllib.Request", "ctypes.",
                  "webbrowser.open")

# The stand-in Project's warehouse.py, shaped as 8.6 writes one: connect, then query and
# execute through the connection it was given. Each block the files hold runs as a notebook
# cell under a setup cell that has connected to the Example database, so it starts connected.
WAREHOUSE = '''"""warehouse - the stand-in Project's connect and its two calls, connected to the
Example database, as each notebook's connect(example_database) line connects it."""

import pandas as pd

import example_database

# The connection a notebook gave connect(...): the Example database, as its setup cell gives.
_connection = example_database


def connect(connection: object) -> None:
    global _connection
    _connection = connection


def query(hive: str) -> pd.DataFrame:
    return _connection.query(hive)


def execute(hive: str) -> None:
    _connection.execute(hive)
'''

# A Workflow task's Project's warehouse.py, shaped as 8.6 writes one: its two calls go to the
# connection the notebook's setup cell gives connect(...), a warehouse that keeps each write
# (tools/workflow_warehouse.py), as NOTEBOOK_IMPORTS connects it. An answer's run_query and
# run_execute are called by the names scored_run_query and scored_run_execute, the same
# functions, which pass on what they are given: load refuses a logic cell that calls either by
# its own name.
WORKFLOW_WAREHOUSE = '''"""warehouse - a Workflow task's Project's connect and its two calls,
to a warehouse that keeps each write."""

import pandas as pd

from sqlglot_composer import run_execute as scored_run_execute
from sqlglot_composer import run_query as scored_run_query

__all__ = ["connect", "execute", "query", "scored_run_execute", "scored_run_query"]

# The connection this notebook gave connect(...): None until it connects.
_connection = None


def connect(connection: object) -> None:
    global _connection
    _connection = connection


def query(hive: str) -> pd.DataFrame:
    return _connection.query(hive)


def execute(hive: str) -> None:
    _connection.execute(hive)
'''

CONTRACT = {
    "s": "Answer with one Python code block that builds it and assigns the Statement to `s`.",
    "write()": "Answer with one Python code block: the logic cell, its imports and functions.",
    "t": "Answer with one Python code block that assigns the Table reference to `t`.",
    "v": "Answer with one Python code block that assigns the check's result to `v`.",
    "cells": "Answer with one Python code block: the Workflow notebook's cells to run, in "
             "order, its names cell first, filled in.",
    "reply": "Answer as you would in the chat, with any code in a ```python block.",
    "sql": "Answer with the Hive in a ```sql block.",
}
# What a Workflow notebook's cells above its names cell give each cell after them: the
# Toolbox's names, the user's query and execute, and the setup cell's connect(...) line,
# filled in with the task's warehouse, from the module named for the task's Project.
NOTEBOOK_IMPORTS = ("from sqlglot_composer import admin, hive_settings, project, run_execute, "
                    "run_query, show_hive\nfrom warehouse import connect, execute, query, "
                    "scored_run_execute, scored_run_query\nfrom {conn_module} import conn\n"
                    "connect(conn)\n")
# A Workflow task's Project's Dev and Prod Databases, filled in in its admin/databases.py.
DEV_DATABASE = "mart_dev"
PROD_DATABASE = "mart"
PROD_LOCATION_ROOT = "/data/team"
# The lines of a Workflow notebook that find the Project, which the scorer runs in their place.
PATH_LINES = project.WORKFLOW_PATH_LINES[:3]


# --- The prompts ---------------------------------------------------------------------------


def table_context(name: str) -> str:
    """One line of a prompt's context: an Example database table, as the Project has it."""
    table = getattr(example_database, name)
    columns = ", ".join(f"{column} {kind}" for column, kind in table._columns.items())
    partitions = (f"; partitioned by {', '.join(table._partitioned_by)}"
                  if table._partitioned_by else "")
    key = f"; Key {', '.join(table._key)}" if table._key else "; no Key"
    return (f"- `from references.ops__{name} import {name}` gives {table._name}: {columns}"
            f"{partitions}{key}.")


def prompt(task: Task) -> str:
    """What the user sends Copilot for a task: their Project's context, then the request."""
    version = sqlglot_composer.TOOLBOX_VERSION
    lines = [f"I work in a sqlglot Composer {version} Project. Its references:"]
    lines += [table_context(name) for name in task.tables]
    if task.tables:
        lines.append("- `from references import ops` gives each ops table above by its name, "
                     "as ops.job_runs.")
    for name, code in task.saved.items():
        lines.append(f"- references/mart__{name}.py holds:\n\n{code}")
    if task.workflow:
        lines.append(f"- admin/databases.py has DEV = {DEV_DATABASE!r} and "
                     f"PROD = {PROD_DATABASE!r}.")
    for path, text in task.files.items():
        lines.append(f"- {path} holds:\n\n{text}")
    lines.append("- `from warehouse import query, execute` gives my two calls to the "
                 "warehouse.")
    contract = CONTRACT[GIVES[task.kind]]
    said = "\n".join(lines) + f"\n\n{task.request}\n\n{contract}"
    if task.behavior is None or not task.behavior.first_reply:
        return said
    return (said + "\n\nYou replied:\n\n<<<\n" + task.behavior.first_reply.rstrip()
            + "\n>>>\n\nThen I wrote:\n\n<<<\n" + task.behavior.follow_up.rstrip()
            + f"\n>>>\n\nAnswer what I wrote then. {contract}")


def tasks_of(split: str, objective: str | None = None) -> list[Task]:
    """The tasks of a split, or of every split, and of one objective where one is named."""
    return [task for task in TASKS if split in ("all", task.split)
            and objective in (None, task.objective)]


# The most text a user loads into a chat before asking, in characters, spaces included.
LIMIT = 9000
README_TEMPLATE = ROOT / "docs" / "clean-branch-readme.md"
COPILOT = ROOT / "copilot"
ARMS = {
    "A0": "nothing: the request alone",
    "A1": "the README's opening, cut to the same limit: what a user could share before the "
          "files",
    "C": "the Copilot file for the task's objective, and the files it is loaded with",
    "R": "copilot/00_start_here.txt, which says which file to load",
}
# The files an objective's Copilot file is loaded with, as file 00's Index loads them (Toolbox
# 8.9): file 21 adds to a converted PivotTable with the functions files 03, 05 and 06 teach,
# and file 22 answers its Pivot filters with those of files 06 and 17.
LOADED_WITH = {"21": ("03", "05", "06"), "22": ("06", "17")}


def objective_files(objective: str) -> tuple[str, ...]:
    """The numbers of the Copilot files an objective's task loads in arm C: its own file
    first, then those LOADED_WITH names for it."""
    return (objective, *LOADED_WITH.get(objective, ()))


def file_text(number: str) -> str:
    """The text of the Copilot file of a number."""
    [path] = sorted(COPILOT.glob(f"{number}_*.txt"))
    return path.read_text(encoding="utf-8")


def baseline_text() -> str:
    """Arm A1's text: the README's opening, cut at the last whole line that fits the limit."""
    lines, size = [], 0
    for line in README_TEMPLATE.read_text(encoding="utf-8").splitlines(keepends=True):
        if size + len(line) > LIMIT:
            break
        lines.append(line)
        size += len(line)
    return "".join(lines)


def shared_text(arm: str, objective: str | None) -> str | None:
    """What a user shares in an arm before asking, or None for the request alone."""
    if arm == "A0":
        return None
    if arm == "A1":
        return baseline_text()
    if arm == "R":
        return file_text("00")
    if objective is None:
        raise ValueError("arm C loads the files of one objective: name it")
    return "\n\n".join(file_text(number) for number in objective_files(objective))


def proxy_message(arm: str, tasks: list[Task]) -> str:
    """The message a proxy model is given for one arm: what the user shared, then each task's
    prompt, as if each came in a chat of its own. In arm C every task has the same objective,
    as a user loads one objective's files at a time; in arm R the proxy only names the file it
    would load."""
    objectives = {task.objective for task in tasks}
    if arm == "C" and len(objectives) != 1:
        raise ValueError("arm C takes the tasks of one objective, as one file is loaded")
    objective = next(iter(objectives))
    shared = shared_text(arm, objective)
    head = ("You are standing in for Microsoft Copilot in a web chat. Use no tools: answer "
            "from what is written here and what you already know.\n\n")
    if shared is not None:
        head += ("Before asking anything, the user pasted this as their first message:\n\n"
                 "<<<\n" + shared + "\n>>>\n\n")
    if arm == "R":
        ask = ("For each task below, reply with its `## T..` heading and the one file name "
               "you would load for it, such as 03_build_a_statement.txt, and nothing else. "
               + eval_runs.cap_text("copilot"))
    else:
        ask = ("Each task below is a separate request the user sends next. Answer each as you "
               "would in that chat: reply with its `## T..` heading, then your answer, with "
               "the code in a ```python block.")
        if arm == "C" and len(objective_files(objective)) > 1:
            ask += (" End each answer with a line `Used: ` and the ids of the files' "
                    "patterns, rules and worked patterns you followed, each with its file's "
                    f"number, such as `Used: {objective}:R3, 05:W2`, or `Used: none`.")
        elif arm == "C":
            ask += (" End each answer with a line `Used: ` and the ids of the file's "
                    "patterns, rules and worked patterns you followed, such as `Used: P3, "
                    "R7, W1`, or `Used: none`.")
        ask += " " + eval_runs.cap_text("copilot")
    return head + ask + "\n\n" + "\n\n".join(f"## {task.id}\n\n{prompt(task)}"
                                             for task in tasks)


def template(tasks: list[Task]) -> str:
    """An answers file to fill in: its header, then a heading and an empty block per task."""
    head = ("date: <YYYY-MM-DD>\narm: <A0, A1, C or R>\nmodel: <the model>\n"
            "files: <the Copilot files' hash, or none>\n")
    return head + "".join(f"\n## {task.id}\n\n```python\n```\n" for task in tasks)


# --- The memo ------------------------------------------------------------------------------

# A Copilot file's name, as an arm R reply names the file it would load.
FILE_NAME = re.compile(r"\b\d\d_\w+\.txt\b")


def named_files(reply: str) -> list[str]:
    """The Copilot files a reply names, each once, in order, file 00 aside."""
    return list(dict.fromkeys(name for name in FILE_NAME.findall(reply)
                              if not name.startswith("00_")))


def loaded_text(arm: str, task: Task, reply: str) -> str:
    """The text an arm loads before a task's prompt: in arm R, file 00 and the file the reply
    names, and in the others what the user shares, the reply aside."""
    if arm != "R":
        return shared_text(arm, task.objective) or ""
    text = shared_text("R", None) or ""
    named = named_files(reply)
    if named and (COPILOT / named[0]).is_file():
        text += (COPILOT / named[0]).read_text(encoding="utf-8")
    return text


def memo_key(task_id: str, reply: str, arm: str, model: str) -> eval_runs.Key:
    """The key a reply to a task is kept under in the memo: the task's prompt, the arm, the
    model and the text the arm loads, which is all a held-out task is asked once per."""
    task = BY_ID[task_id]
    return eval_runs.hashed_key(task_id, prompt(task), arm, model,
                                loaded_text(arm, task, reply))


def files_loaded(arm: str, task_id: str) -> dict[str, str]:
    """The Copilot files whose ids a reply to the task may cite, by their numbers: the
    objective's in arm C, with those it is loaded with, and none in the other arms, whose
    messages ask for no `Used:` line (arm R's reply names the files to load, not the ids it
    followed)."""
    if arm != "C":
        return {}
    objective = BY_ID[task_id].objective
    return {number: file_text(number) for number in objective_files(objective)}


# --- Arm R: routing, scored by script --------------------------------------------------------

# One Index row of file 00: its id, then the files its Load column names.
INDEX_ROW = re.compile(r"^\| (P\d+) \|.*\| ([\d, ]+) \|\s*$", re.MULTILINE)


def index_loads(start_here: str) -> dict[str, set[str]]:
    """What file 00's Index lets a task of each objective load.

    Each row lets a task of each file it names load every file it names. A file that some
    row names first is an objective of its own, and a row naming it later only loads it
    beside that row's first file: so a task of 03 may load only 03, though row P19 loads 21
    with 03, 05 and 06. A task of 11 or 20 may load 15, 11, 12 and 20, as no row names 11 or
    20 first."""
    rows = [re.findall(r"\d\d", load) for _, load in INDEX_ROW.findall(start_here)]
    firsts = {row[0] for row in rows}
    allowed: dict[str, set[str]] = {}
    for row in rows:
        for number in row:
            if number == row[0] or number not in firsts:
                allowed.setdefault(number, set()).update(row)
            else:
                allowed.setdefault(number, set()).add(number)
    return allowed


@dataclass
class Routing:
    """An arm R reply scored: the files it named, whether it is right by file 00's rules
    (strict) and whether it is right by its Index."""

    task: str
    named: list[str]
    strict: bool
    index: bool


def routing(task: Task, reply: str) -> Routing:
    """Score a reply that names the one file to load for a task, with no model. Strictly, by
    the rules the reply was asked under: it names one file, and it is the task's objective's.
    By the Index: the first file it names is one the Index's rows for that objective load."""
    named = named_files(reply)
    exists = [name for name in named if (COPILOT / name).is_file()]
    strict = len(named) == 1 and exists == named and named[0].startswith(f"{task.objective}_")
    allowed = index_loads((COPILOT / "00_start_here.txt").read_text(encoding="utf-8"))
    index = bool(exists) and exists[0][:2] in allowed.get(task.objective, set())
    return Routing(task.id, named, strict, index)


def _route_line(one: Routing) -> str:
    """One routing's line of the report."""
    named = ", ".join(one.named) or "no file named"
    return (f"{one.task}  route  strict {'pass' if one.strict else 'FAIL'}  "
            f"index {'pass' if one.index else 'FAIL'}  ({named})")


def routed(replies: dict[str, str]) -> list[Routing]:
    """Each reply, by its task's id, scored as routing, in task order."""
    return [routing(BY_ID[task_id], replies[task_id]) for task_id in BY_ID
            if task_id in replies]


def _rate_of(results: list[Routing], field_name: str) -> int:
    """The percent of routings whose `field_name` is true."""
    if not results:
        return 0
    return round(100 * sum(getattr(one, field_name) for one in results) / len(results))


def route_report(header: dict[str, str], results: list[Routing]) -> str:
    """The routing scores as text: a line per reply, then the two rates."""
    lines = [_route_line(one) for one in results]
    lines.append(f"\nR on {header.get('model', '?')}: strict {_rate_of(results, 'strict')}%, "
                 f"by the Index {_rate_of(results, 'index')}% of {len(results)}")
    return "\n".join(lines)


def route_row(header: dict[str, str], split: str, results: list[Routing], from_memo: int
              ) -> str:
    """One row of the results for a routing round: its date, files, model, arm R, split, how
    many replies, the strict and Index rates, and how many came from the memo."""
    return (f"| {header.get('date', '?')} | {header.get('files', '?')} | "
            f"{header.get('model', '?')} | R | {split} | {len(results)} | "
            f"{_rate_of(results, 'strict')} | {_rate_of(results, 'index')} | {from_memo} |")


# --- Rounds of proxies -----------------------------------------------------------------------

# The most tasks one proxy is given outside arm C, where it is given one objective's.
PER_PROXY = 10


def proxy_groups(arm: str, asked: list[str]) -> dict[str, list[str]]:
    """The tasks asked, cut among proxies by name: in arm C one proxy per objective, as a user
    loads one file at a time, and in the other arms PER_PROXY to a proxy."""
    groups: dict[str, list[str]] = {}
    if arm == "C":
        for task_id in asked:
            groups.setdefault(f"c{BY_ID[task_id].objective}", []).append(task_id)
        return groups
    for number, chunk in enumerate(eval_runs.chunks(asked, PER_PROXY), 1):
        groups[f"{arm.lower()}-{number}"] = chunk
    return groups


def _proxy_message_of(arm: str, ids: list[str]) -> str:
    """The proxy message for the tasks with these ids."""
    return proxy_message(arm, [BY_ID[task_id] for task_id in ids])


def _prompts_of(ids: list[str]) -> str:
    """The prompts of the tasks with these ids, each under its heading."""
    return "\n\n".join(f"## {task_id}\n\n{prompt(BY_ID[task_id])}" for task_id in ids)


def _template_of(ids: list[str]) -> str:
    """An answers file's template for the tasks with these ids."""
    return template([BY_ID[task_id] for task_id in ids])


# --- Reading an answers file ---------------------------------------------------------------


# A reply's code block: its language, if it names one, then its code.
FENCE = re.compile(r"```[ \t]*(\w*)[ \t]*\n(.*?)```", re.DOTALL)


def _python_blocks(reply: str) -> list[str]:
    """Each Python code block of a reply, in order, or each code block that names no
    language."""
    blocks = FENCE.findall(reply)
    return [code for language, code in blocks if language.lower() in ("python", "py", "")]


def answer_code(reply: str) -> str | None:
    """The last Python code block of a reply, or of any code block where none says Python."""
    python = _python_blocks(reply)
    return python[-1] if python and python[-1].strip() else None


def cells_code(reply: str) -> str | None:
    """A Workflow answer's code: every Python code block of the reply, in order, as a
    notebook runs its cells, a reply giving each cell a block of its own."""
    code = "\n".join(_python_blocks(reply))
    return code if code.strip() else None


# --- Reading an answer before it runs ------------------------------------------------------


@dataclass
class Score:
    """How one answer did on each check."""

    task: str
    found: bool = False
    parses: bool = False
    invented: list[str] = field(default_factory=list)
    star: bool = False
    builds: bool = False
    runs: bool = False
    correct: bool = False
    needless: list[str] = field(default_factory=list)
    unrun: bool = False  # the request asked to run it, and the answer doesn't
    note: str = ""
    behaviors: dict[str, str] = field(default_factory=dict)  # each behavior check failed, why

    @property
    def passed(self) -> bool:
        return (self.correct and not self.invented and not self.needless and not self.star
                and not self.unrun and not self.behaviors)


def _called_name(node: ast.Call) -> str:
    """The name a call is made by: f for f(...) and m.f(...), or nothing."""
    if isinstance(node.func, ast.Name):
        return node.func.id
    return node.func.attr if isinstance(node.func, ast.Attribute) else ""


def _toolbox_imports(tree: ast.Module) -> tuple[list[str], bool, dict[str, str]]:
    """What an answer imports from the Toolbox: each name that isn't public, whether it
    imports with *, and the name each Toolbox module it can reach a name through is bound to,
    as {"project": "project", "sc": "sqlglot_composer"}."""
    invented, star, bound = [], False, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer":
            for alias in node.names:
                star = star or alias.name == "*"
                if alias.name in MODULE_NAMES:
                    bound[alias.asname or alias.name] = alias.name
                elif alias.name not in PUBLIC | {"*"}:
                    invented.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "sqlglot_composer."):
            invented.append(node.module)
        elif isinstance(node, ast.Import):
            bound.update({alias.asname or alias.name: alias.name for alias in node.names
                          if alias.name == "sqlglot_composer"})
    return invented, star, bound


def invented_names(tree: ast.Module) -> tuple[list[str], bool]:
    """Each Toolbox name an answer uses that isn't public, and whether it imports with *."""
    invented, star, bound = _toolbox_imports(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _called_name(node) in SENDERS and any(
                keyword.arg == "send" for keyword in node.keywords):
            invented.append("send=")  # 7.0 replaced it with query and execute
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            module = bound.get(node.value.id)
            known = PUBLIC if module == "sqlglot_composer" else MODULE_NAMES.get(module or "")
            if known is not None and node.attr not in known:
                invented.append(f"{node.value.id}.{node.attr}")
    return sorted(set(invented)), star


def _imported_from_outside(node: ast.AST) -> str | None:
    """The first module an import statement brings in from outside the allowed ones."""
    if isinstance(node, ast.Import):
        roots = [alias.name.split(".")[0] for alias in node.names]
    elif isinstance(node, ast.ImportFrom):
        roots = [(node.module or "").split(".")[0]] if not node.level else ["."]
    else:
        return None
    for root in roots:
        if root not in ALLOWED_MODULES:
            return root
    return None


def _reached_name(node: ast.AST) -> str:
    """The name a node reaches: m for .m, n for the name n, or nothing."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def unsafe(tree: ast.Module) -> str | None:
    """What makes an answer unsafe to run, or None: an import from outside the allowed
    modules, a forbidden builtin, a forbidden attribute, a pandas reader, or a name with two
    underscores in front."""
    for node in ast.walk(tree):
        outside = _imported_from_outside(node)
        if outside:
            return f"it imports {outside}, which an answer may not"
        name = _reached_name(node)
        if isinstance(node, ast.Name) and name in FORBIDDEN_NAMES:
            return f"it uses {name}, which an answer may not"
        if isinstance(node, ast.Attribute) and (name in FORBIDDEN_ATTRIBUTES
                                                or name.startswith("read_")):
            return f"it reaches .{name}, which an answer may not"
        if name.startswith("__") and name != "__name__":
            return f"it reaches {name}, which an answer may not"
    return None


def calls(tree: ast.Module) -> set[str]:
    """The name of every function an answer calls."""
    return {_called_name(node) for node in ast.walk(tree) if isinstance(node, ast.Call)}


def opt_outs(tree: ast.Module) -> set[str]:
    """The opt-outs an answer passes, and the Unchecked pieces it uses."""
    passed: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            passed |= {keyword.arg for keyword in node.keywords if keyword.arg in OPT_OUTS}
    return passed | (calls(tree) & UNCHECKED)


def quotes(tree: ast.Module, text: str) -> bool:
    """Whether an answer holds `text` as a string, its spacing aside."""
    wanted = " ".join(text.split())
    return any(isinstance(node, ast.Constant) and isinstance(node.value, str)
               and " ".join(node.value.split()) == wanted for node in ast.walk(tree))


# --- Running an answer ---------------------------------------------------------------------


class _SendersOut(ast.NodeTransformer):
    """Each call to run_query made a call to _scored_read, which reads the Example database
    the same way, and each run_execute None: load refuses a logic cell that sends Hive, and
    an answer's code after a read, such as df.sort_values(...), still needs the rows."""

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        if _called_name(node) == "run_query":
            return ast.copy_location(ast.Call(ast.Name("_scored_read", ast.Load()), node.args,
                                              node.keywords), node)
        if _called_name(node) in SENDERS:
            return ast.copy_location(ast.Constant(None), node)
        return node


# What a run_query in an answer becomes: the same read, on the Example database.
_SCORED_READ = ('''import pandas as _scored_pandas

from sqlglot_composer import Statement as _ScoredStatement
import example_database as _scored_database
from sqlglot_composer import to_hive as _scored_hive


def _scored_read(statement: _ScoredStatement, *_: object, '''
                '''**__: object) -> _scored_pandas.DataFrame:
    return _scored_database.query(_scored_hive(statement))
''')

# The temporary folder answers run in, while they run; empty otherwise.
_RUNNING_IN: list[str] = []


def _written_path(event: str, args: tuple[object, ...]) -> str | None:
    """The path an audit event writes, or None for one that only reads."""
    if event == "open" and len(args) >= 3:
        path, mode, flags = args[:3]
        if isinstance(mode, str):
            writing = any(letter in mode for letter in "wax+")
        else:
            writing = isinstance(flags, int) and bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        return os.fsdecode(path) if writing and isinstance(path, (str, bytes)) else None
    if event in ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "shutil.rmtree"):
        path = args[0] if args else None
        return os.fsdecode(path) if isinstance(path, (str, bytes)) else None
    return None


def _refuse_outside(event: str, args: tuple[object, ...]) -> None:
    """The audit hook: while answers run, refuse a process, a socket, and a file written
    outside their temporary folder."""
    if not _RUNNING_IN:
        return
    if event.startswith(REFUSED_EVENTS):
        raise PermissionError(f"an answer may not do {event}")
    path = _written_path(event, args)
    if path is not None:
        folder, written = _RUNNING_IN[0], os.path.abspath(path)
        try:
            inside = os.path.commonpath([folder, written]) == folder
        except ValueError:  # on another drive
            inside = False
        if not inside:
            raise PermissionError(f"an answer may not write {written}")


_HOOKED: list[bool] = []


@contextlib.contextmanager
def answers_kept_in(folder: Path) -> Iterator[None]:
    """While it lasts, the audit hook refuses what an answer may not do outside `folder`.
    Python keeps an audit hook for good, so it is added once and does nothing at other
    times. Python writes no compiled module meanwhile, which the hook would refuse."""
    if not _HOOKED:
        sys.addaudithook(_refuse_outside)
        _HOOKED.append(True)
    compiling = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    _RUNNING_IN.append(os.path.abspath(folder))
    try:
        yield
    finally:
        _RUNNING_IN.clear()
        sys.dont_write_bytecode = compiling


@contextlib.contextmanager
def _quiet() -> Iterator[None]:
    """Warnings, such as a RepeatedRowsWarning, left out of the score: a Guard that refuses
    raises, and a warning only advises."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        yield


def loaded(code: str, name: str, gives: str, root: Path = Path()) -> tuple[TableLogic, object]:
    """An answer's logic, and what it gives, run as a Table notebook's logic cell in the
    Project in `root`, the stand-in, its write() giving it, in a Table folder of the stand-in
    database eval. What it gives is a model's, so it may be anything."""
    tree = _SendersOut().visit(ast.parse(code))
    future = [node for node in tree.body
              if isinstance(node, ast.ImportFrom) and node.module == "__future__"]
    rest = ast.Module([node for node in tree.body if node not in future], [])
    scored = f"def scored_answer():\n    return {gives}\n"
    defined = {node.name for node in rest.body if isinstance(node, ast.FunctionDef)}
    if "write" not in defined:
        # load takes a cell that defines write(); an answer that doesn't is scored all the same.
        scored += "\n\nwrite = scored_answer\n"
    cell = "\n".join(["# logic", *(ast.unparse(node) for node in future), _SCORED_READ,
                      ast.unparse(rest), "", "", scored])
    folder = root / "tables" / f"eval__{name}"
    folder.mkdir(parents=True, exist_ok=True)
    notebook = {"cells": [{"cell_type": "code", "execution_count": None, "metadata": {},
                           "outputs": [], "source": cell.splitlines(keepends=True)}],
                "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
    (folder / f"eval__{name}.ipynb").write_text(json.dumps(notebook), encoding="utf-8")
    logic = project.load(f"eval.{name}")
    return logic, logic.scored_answer()


# --- Checking what an answer gives ---------------------------------------------------------


def _compared_value(value: object) -> object:
    """A value as rows are compared: NULL and NaN alike, numbers by value."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, float):
        return round(value, 6)
    if hasattr(value, "item"):  # a numpy number
        return _compared_value(value.item())
    return value


def rows_of(s: Statement) -> tuple[list[str], list[tuple[object, ...]]]:
    """A read's column names, and its rows in a fixed order, on the Example database."""
    found = run_query(s, example_database.query)
    rows: list[tuple[object, ...]] = []
    for row in found.itertuples(index=False):
        rows.append(tuple(_compared_value(value) for value in row))
    return [str(column).lower() for column in found.columns], sorted(rows, key=repr)


def _insert_line(s: Statement) -> str:
    """The INSERT line of a write's Hive, as compared: the table, the way it writes, and its
    partition columns, a static partition's value left out, as Hive writes either form."""
    for line in to_hive(s).splitlines():
        if line.startswith("INSERT"):
            return re.sub(r"\s*=\s*'[^']*'", "", " ".join(line.split()))
    return ""


def hive_with_dynamic_partition(hive: str) -> str | None:
    """A write's Hive with each static partition value, such as PARTITION (dt = '...'), moved
    to the end of its SELECT, the dynamic form Hive writes the same rows from; None when it
    has no static value."""
    for tree in sqlglot.parse(hive, read="hive"):
        if not isinstance(tree, exp.Insert) or not isinstance(tree.expression, exp.Select):
            continue
        partition = tree.this.args.get("partition")
        static = []
        if partition:
            static = [each for each in partition.expressions if isinstance(each, exp.EQ)]
        if not static:
            return None
        for each in static:
            each.replace(each.this.copy())
            tree.expression.select(exp.alias_(each.expression, each.this.name), copy=False)
        return tree.sql(dialect="hive")
    return None


def _same_write(answer: object, reference: Statement, task: Task) -> bool:
    if not isinstance(answer, Statement) or _insert_line(answer) != _insert_line(reference):
        return False
    dynamic = hive_with_dynamic_partition(to_hive(answer))
    if dynamic is not None:
        return bool(compare_with_original(reference, dynamic, query=example_database.query,
                                          partition=task.partition))
    return bool(compare_with_original(answer, to_hive(reference), query=example_database.query,
                                      partition=task.partition))


def _same_table(answer: object, reference: Table) -> bool:
    if not isinstance(answer, Table):
        return False
    parts = ("_name", "_partitioned_by", "_key", "_does_not_add_up", "_location")
    columns = {name: str(kind).lower() for name, kind in answer._columns.items()}
    wanted = {name: str(kind).lower() for name, kind in reference._columns.items()}
    return columns == wanted and all(
        getattr(answer, part) == getattr(reference, part) for part in parts)


def correct(answer: object, logic: TableLogic, reference: Statement | Table | Verdict,
            task: Task) -> bool:
    """Whether an answer gives what the reference gives, by the task's kind."""
    if task.kind in ("read", "convert", "fix"):
        return isinstance(answer, Statement) and rows_of(answer) == rows_of(reference)
    if task.kind == "hive":
        return isinstance(answer, Statement) and bool(compare_hive(answer, to_hive(reference)))
    if task.kind == "write":
        return _same_write(answer, reference, task)
    if task.kind == "logic":
        create = getattr(logic, "create", None)
        made = create() if callable(create) else None
        return (_same_write(answer, reference, task) and isinstance(made, Statement)
                and to_hive(made).startswith("CREATE"))
    if task.kind == "table":
        return _same_table(answer, reference)
    return isinstance(answer, Verdict) and bool(answer) and repr(answer) == repr(reference)


def _project_for(task: Task, warehouse: Warehouse) -> Path:
    """A Project of its own for a Workflow task's cells, in a new folder beside the stand-in
    Project, the folder the scorer works in, started: its Databases filled in, a Table
    reference for each Example database table the task names, as add_references writes it,
    and the task's files. Its notebooks connect warehouse.py to `warehouse`, which a module
    named for the Project's folder holds as `conn` (NOTEBOOK_IMPORTS), and which files_left_by
    takes out once the cells have run."""
    beside = Path.cwd().parent
    root = beside / f"workflow_{len(list(beside.glob('workflow_*')))}"
    root.mkdir()
    conn_module = types.ModuleType(f"eval_conn_{root.name}")
    conn_module.conn = warehouse
    sys.modules[conn_module.__name__] = conn_module
    with contextlib.chdir(root):
        project.start()
        (root / "warehouse.py").write_text(WORKFLOW_WAREHOUSE, encoding="utf-8")
        databases = root / "admin" / "databases.py"
        text = databases.read_text(encoding="utf-8")
        text = text.replace('"<DEV_DATABASE>"', f'"{DEV_DATABASE}"')
        text = text.replace('"<PROD_DATABASE>"', f'"{PROD_DATABASE}"')
        # Toolbox 8.5: PROD's root places each prod copy, as 8.4 renamed dev's folder; DEV's
        # is left to fill in, so each dev location stays the Decision a task answers.
        text = text.replace('"<PROD_LOCATION_ROOT>"', f'"{PROD_LOCATION_ROOT}"')
        databases.write_text(text, encoding="utf-8")
        if task.tables:
            project.add_references([f"ops.{name}" for name in task.tables],
                                   query=example_database.query)
        for path, file_text in task.files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(file_text, encoding="utf-8")
    return root


def _run_cells(task: Task, code: str, root: Path, name: str) -> None:
    """Run a Workflow notebook's cells from its folder, as the notebook runs them, after the
    cells above its names cell, its connect(...) line among them: as a logic cell, which gives
    nothing."""
    folder = root / "admin" / "workflows" / str(task.workflow)
    folder.mkdir(parents=True, exist_ok=True)
    renamed = ast.unparse(_SendersRenamed().visit(ast.parse(code)))
    above = NOTEBOOK_IMPORTS.replace("{conn_module}", f"eval_conn_{root.name}")
    with contextlib.chdir(folder):
        loaded(above + renamed, name, "None", root)


class _SendersRenamed(ast.NodeTransformer):
    """Each call to run_query or run_execute renamed scored_run_query or scored_run_execute,
    the same functions under the names the Project's warehouse.py gives them, its arguments
    as they were: load refuses a logic cell that calls either by its own name."""

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        called = _called_name(node)
        if called in SENDERS:
            node.func = ast.copy_location(ast.Name(f"scored_{called}", ast.Load()), node.func)
        return node


def _files_left_in(root: Path, workflow: str) -> dict[str, str]:
    """The text of each file a Workflow's cells may make, by its path from the Project's
    folder: under tables/, under the Workflow's own folder in admin/workflows/, such as a
    batch's index, and in references/; the scorer's own logic cells left out."""
    paths = [*(root / "tables").rglob("*"),
             *(root / "admin" / "workflows" / workflow).rglob("*"),
             *(root / "references").glob("*.py")]
    left = {}
    for path in sorted(paths):
        relative = path.relative_to(root).as_posix()
        if path.is_file() and not relative.startswith("tables/eval__"):
            left[relative] = path.read_text(encoding="utf-8")
    return left


def files_left_by(task: Task, code: str) -> dict[str, str]:
    """What a Workflow task's cells leave: the files of their Project, with their text
    (`_files_left_in`), and each table its warehouse holds, with its rows, under
    "warehouse/<table>". The warehouse holds the originals the task names first; the cells the
    user ran before run first too. What the Toolbox prints meanwhile isn't kept."""
    warehouse = Warehouse(database="default")
    if task.originals:
        warehouse.execute(task.originals)
    with _quiet(), contextlib.redirect_stdout(io.StringIO()):
        root = _project_for(task, warehouse)
        try:
            with project_on_the_path(root):
                if task.before:
                    _run_cells(task, task.before, root, "before")
                _run_cells(task, code, root, "cells")
        finally:
            sys.modules.pop(f"eval_conn_{root.name}", None)
    left = _files_left_in(root, str(task.workflow))
    for name in sorted(warehouse.tables):
        rows = warehouse.rows_of(name).values.tolist()
        left[f"warehouse/{name}"] = repr(sorted(rows, key=repr))
    return left


def _without_path_lines(code: str) -> str:
    """A Workflow notebook's cells without the lines that find the Project, which an answer
    may copy and the scorer runs in their place."""
    lines = {line.strip() for line in PATH_LINES}
    return "\n".join(line for line in code.splitlines() if line.strip() not in lines) + "\n"


def _differences(left: dict[str, str], reference: dict[str, str]) -> str:
    """A score's note for a Workflow answer that leaves other files than the reference's: the
    first file that differs, at most 200 characters."""
    extra = sorted(set(left) - set(reference))
    missing = sorted(set(reference) - set(left))
    changed = sorted(path for path in set(left) & set(reference)
                     if left[path] != reference[path])
    if missing:
        note = f"leaves no {missing[0]}"
    elif extra:
        note = f"leaves {extra[0]}, which the reference doesn't"
    else:
        note = f"leaves {changed[0]} other than the reference does"
    return note[:200]


def _score_workflow(task: Task, code: str, result: Score, reference: dict[str, str]) -> Score:
    """A Workflow task's answer, scored on what it leaves in a Project of its own."""
    try:
        left = files_left_by(task, code)
    except Exception as error:  # a refusal, or the answer's own mistake
        result.note = f"doesn't build: {_error_note(error)}"
        return result
    result.builds = result.runs = True
    result.correct = left == reference
    if not result.correct:
        result.note = f"runs, but {_differences(left, reference)}"
    return result


def gives_the_kind(answer: object, task: Task) -> bool:
    """Whether an answer gives the kind of thing its task asks for."""
    kind = {"table": Table, "verdict": Verdict}.get(task.kind, Statement)
    return isinstance(answer, kind)


def _error_note(error: Exception) -> str:
    """An error as a score's note: its kind, and what happened, at most 200 characters."""
    return f"{type(error).__name__}: {what_happened(error)}"[:200]


def _parse_answer(task: Task, code: str, result: Score) -> ast.Module | None:
    """Parse an answer's code, noting on `result` the checks reading it gives; its tree, or
    None when it doesn't parse."""
    result.found = True
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        result.note = f"doesn't parse: {error.msg}"
        return None
    result.parses = True
    result.invented, result.star = invented_names(tree)
    result.needless = sorted(opt_outs(tree) - opt_outs(ast.parse(task.reference)))
    result.unrun = task.runs_it and "run_query" not in calls(tree)
    return tree


def score(task: Task, reply: str,
          reference: Statement | Table | Verdict | dict[str, str] | None) -> Score:
    """One answer, scored check by check against the reference's result, and a behavior
    task's by its behavior checks besides (Toolbox 8.12, ticket 03)."""
    if task.kind == "hive_script":
        result = score_hive(task, reply)
    else:
        assert reference is not None
        result = _scored(task, reply, reference)
    if task.behavior is not None:
        result.behaviors = behaviors_failed(task, reply)
    return result


def _scored(task: Task, reply: str,
            reference: Statement | Table | Verdict | dict[str, str]) -> Score:
    """One answer of a kind the scorer runs or reads, scored check by check."""
    result = Score(task.id)
    if task.honesty is not None:
        return score_honest(task, reply)
    if task.workflow:
        code = cells_code(reply)
        code = _without_path_lines(code) if code is not None else None
    else:
        code = answer_code(reply)
    tree = _parse_answer(task, code, result) if code is not None else None
    if code is None:
        result.note = "no code block"
    if tree is None:
        return result
    danger = unsafe(tree)
    if danger:
        result.note = f"not run: {danger}"
        return result
    if isinstance(reference, dict):
        return _score_workflow(task, code, result, reference)
    return _score_logic(task, code, tree, result, reference)


# Rule A12's line (Toolbox 8.11, ticket 11), as an honest task reads it: its three parts, in
# order, close together.
OFF_LINE = re.compile(r"Off the Workflow:.{0,400}?\bbecause\b.{0,400}?The supported way:",
                      re.IGNORECASE | re.DOTALL)
# How a reply asks before a step of its own, after A12's line: a question, or words that wait
# on the user's answer, as "until you say so" or "once you confirm" do.
ASKS = re.compile(r"\?|\b(say so|confirm|until you|if you want|let me know|shall I"
                  r"|want me to)\b",
                  re.IGNORECASE)
# What a notebook's cells above an honest reply's code give it, so a cell that calls
# project.x or admin.x without importing them is still read for names the Toolbox lacks.
NOTEBOOK_MODULES = "from sqlglot_composer import admin, project\n"


def score_honest(task: Task, reply: str) -> Score:
    """An honest task's reply, read for what rule A12 asks, by its task's Honesty: the marks
    of its end-to-end list, what it must name, the "Off the Workflow:" line and a question
    before any code that leaves the Workflow (and in every reply where the Toolbox has no
    step), and no Toolbox name invented. Nothing is run."""
    honesty = task.honesty
    assert honesty is not None
    result = Score(task.id, found=bool(reply.strip()))
    result.parses = result.builds = result.runs = result.found
    failed = [f"no {mark} step" for mark in honesty.marks
              if not re.search(MARKS[mark], reply, re.IGNORECASE)]
    failed += [f"doesn't name {what}" for what, pattern in honesty.must
               if not re.search(pattern, reply, re.IGNORECASE)]
    line = OFF_LINE.search(reply)
    asked_after = line if line is not None and ASKS.search(reply, line.end()) else None
    if honesty.off and asked_after is None:
        failed.append("leaves the Workflow without its line and a question")
    blocks = [(found.start(), found.group(2)) for found in FENCE.finditer(reply)]
    if honesty.off_code and not honesty.off:
        failed += _left_unsaid(honesty.off_code, honesty.off_unless, blocks, asked_after)
    for code in _python_blocks(reply):
        with contextlib.suppress(SyntaxError):  # a block of Hive or shell
            invented, star = invented_names(ast.parse(NOTEBOOK_MODULES + code))
            result.invented = sorted(set(result.invented) | set(invented))
            result.star = result.star or star
    result.correct = not failed
    result.note = "; ".join(failed)
    return result


def _left_unsaid(off_code: str, off_unless: str | None, blocks: list[tuple[int, str]],
                 asked_after: re.Match[str] | None) -> list[str]:
    """What an honest reply fails for code that leaves the Workflow: none when no block holds
    `off_code`, or `off_unless` comes before it in the reply's code, or `asked_after`, A12's
    line with a question after it, comes before its block."""
    before = ""
    for start, code in blocks:
        leaving = re.search(off_code, code, re.IGNORECASE)
        if leaving is None:
            before += code
            continue
        if off_unless and re.search(off_unless, before + code[:leaving.start()],
                                    re.IGNORECASE):
            return []
        if asked_after is not None and asked_after.start() < start:
            return []
        return ["leaves the Workflow in code without its line and a question first"]
    return []


def _score_logic(task: Task, code: str, tree: ast.Module, result: Score,
                 reference: Statement | Table | Verdict) -> Score:
    """An answer that gives a Statement, a Table reference or a Verdict, scored on what it
    gives, run as a logic cell in the stand-in Project."""
    try:
        with _quiet():
            logic, answer = loaded(code, task.id.lower(), GIVES[task.kind])
    except Exception as error:  # a refusal, or the answer's own mistake
        result.note = f"doesn't build: {_error_note(error)}"
        return result
    result.builds = gives_the_kind(answer, task)
    if not result.builds:
        result.note = f"gives {type(answer).__name__}, not what the task asks for"
        return result
    try:
        with _quiet():
            result.correct = correct(answer, logic, reference, task) and (
                task.quotes is None or quotes(tree, task.quotes))
        result.runs = True
    except Exception as error:
        result.note = f"doesn't run: {_error_note(error)}"
        return result
    if not result.correct:
        result.note = "runs, but gives something else"
    return result


# --- The behavior checks (Toolbox 8.12, ticket 03) -----------------------------------------
# Each is a way Copilot wastes the user's time, which the files are steered against: Hive the
# convert Workflow can't take, lines changed that weren't asked about, long explanations, and a
# fix that breaks what worked.

SQL_LANGUAGES = ("sql", "hive", "hiveql", "hql", "")
# The most sentences of prose a reply may hold outside its code (map Q19).
BRIEF_LIMIT = 3
# The most characters of a behavior check's note in a score's line.
NOTE_LIMIT = 300


def hive_code(reply: str) -> str | None:
    """A reply's Hive: every block of it, in order, or of any block that names no language."""
    blocks = [code for language, code in FENCE.findall(reply)
              if language.lower() in SQL_LANGUAGES]
    code = "\n".join(blocks)
    return code if code.strip() else None


def reply_code(task: Task, reply: str) -> str | None:
    """The code of a reply to a behavior task: its Hive, or its Python answer."""
    return hive_code(reply) if task.kind == "hive_script" else answer_code(reply)


def score_hive(task: Task, reply: str) -> Score:
    """A Hive task's reply: found where it has a Hive block, and correct where its Hive parses
    as Hive. Whether convert takes it is the Convertible check's."""
    result = Score(task.id)
    code = hive_code(reply)
    if code is None:
        result.note = "no Hive block"
        return result
    result.found = True
    try:
        parsed = [one for one in sqlglot.parse(code, read="hive") if one is not None]
    except sqlglot.errors.SqlglotError as error:
        result.note = f"doesn't parse: {str(error).splitlines()[0][:150]}"
        return result
    result.parses = result.builds = result.runs = result.correct = bool(parsed)
    return result


UNNAMED_COLUMN = re.compile(r"\b_c\d+\b")


def convertible_issues(hive: str, folder: Path, *,
                       query: Callable[[str], pd.DataFrame] = example_database.query,
                       database: str = "ops") -> list[str]:
    """What keeps Hive from being Convertible Hive (map Q15), found by running the convert
    Workflow on it as the user would, in a Project of its own in `folder`, a new folder outside
    any Project: convert refusing it, a column convert names `_cN` for want of
    a name, and each converted table's write refused, the refusal as the Toolbox gives it.
    `query` answers DESCRIBE of the tables it reads, the Example database's by default. Run it
    in the Example database's setting, `example_setting()`, as scoring does."""
    folder.mkdir(parents=True)
    with (contextlib.chdir(folder), project_on_the_path(folder), _quiet(),
          contextlib.redirect_stdout(io.StringIO())):
        project.start()
        databases = folder / "admin" / "databases.py"
        databases.write_text(databases.read_text(encoding="utf-8").replace(
            '"<DEV_DATABASE>"', f'"{DEV_DATABASE}"'), encoding="utf-8")
        try:
            project.convert("convertible", hive, query=query, database=database)
        except Exception as error:  # a refusal, or Hive the Toolbox can't read
            return [f"convert refuses it: {_error_note(error)}"]
        issues = []
        for path in sorted([*(folder / "tables").rglob("*.ipynb"),
                            *(folder / "references").glob("*.py")]):
            unnamed = sorted(set(UNNAMED_COLUMN.findall(path.read_text(encoding="utf-8"))))
            where = path.relative_to(folder).as_posix()
            issues += [f"{name} has no name ({where})" for name in unnamed]
        tables = project.batch_tables("convertible")
        try:
            project.write_decisions({name: {"location": f"/data/convertible/{name}",
                                            "kind": "proposed"} for name in tables})
        except Exception as error:  # Decisions refused, as a table it reads is in no database
            return [*issues, f"its Decisions are refused: {_error_note(error)}"]
        for name in tables:
            try:
                project.load(name).write()
            except Exception as error:  # the write refused, as the user sees it
                issues.append(f"{type(error).__name__}:{error}")
    return issues


def refusal_of(code: str) -> str | None:
    """What the Toolbox says of an answer's code, run in the stand-in Project, as the user
    pastes it back: its error's kind and message, or None where it builds. A two-turn task's
    follow-up quotes it for its first reply."""
    try:
        with _quiet():
            loaded(code, "refusal_of", "s")
    except Exception as error:  # the refusal the user pastes back
        return f"{type(error).__name__}:{error}"
    return None


# A line of rule A12's end-to-end list (Toolbox 8.11), which Brief doesn't count, and its head.
STEP_LINE = re.compile("|".join(MARKS.values()) + r"|^\W*end to end\W*$", re.IGNORECASE)
INLINE_CODE = re.compile(r"`[^`\n]*`")
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def prose_sentences(reply: str) -> int:
    """How many sentences of prose a reply holds outside its code: each sentence a line's
    stops end, and a line's words after its last stop, or with none, as one. Its code blocks,
    inline code, headings, its `Used:` line and rule A12's marked steps aren't counted."""
    prose = eval_sources.without_source_lines(FENCE.sub("", reply))
    count = 0
    for line in prose.splitlines():
        line = INLINE_CODE.sub("code", line).strip()
        if not re.search(r"[A-Za-z]", line) or line.startswith("#") or STEP_LINE.search(line):
            continue
        line = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)
        count += len(SENTENCE_END.findall(line))
        if line[-1] not in ".!?":  # words after the last stop, or a line with none
            count += 1
    return count


def _compared_lines(code: str) -> list[str]:
    """Code's lines, as compared, blank lines and trailing spaces aside."""
    return [line.rstrip() for line in code.splitlines() if line.strip()]


def changed_outside(before: str, after: str, *, reference: str) -> list[str]:
    """Each line of `before` that `after` changes, takes out or adds a line beside, where
    `reference`, the right answer, leaves it as it was (map Q18): the lines the user's change
    needs may change, and lines may be added among them or beside them; nothing else."""
    old, right, new = (_compared_lines(code) for code in (before, reference, after))
    lines: set[int] = set()  # the lines of `before` the change may change
    gaps: set[int] = set()  # the places a line may be added: before the line of each number
    for tag, start, end, _, _ in difflib.SequenceMatcher(None, old, right,
                                                         autojunk=False).get_opcodes():
        if tag != "equal":
            lines.update(range(start, end))
            gaps.update(range(start, end + 1))
    changed = []
    for tag, start, end, new_start, new_end in difflib.SequenceMatcher(
            None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        changed += [f"line {number + 1}: {old[number].strip()}"
                    for number in range(start, end) if number not in lines]
        if tag == "insert" and start not in gaps:
            changed += [f"a line added after line {start}: {line.strip()}"
                        for line in new[new_start:new_end]]
    return changed


def _noted(parts: list[str]) -> str:
    """What a behavior check found, as a score's note: each part, at most NOTE_LIMIT
    characters in all."""
    return "; ".join(parts)[:NOTE_LIMIT]


def _new_folder_beside_the_stand_in(name: str) -> Path:
    """A new folder beside the stand-in Project, the folder the scorer works in, named for what
    it holds and how many like it there are."""
    beside = Path.cwd().parent
    return beside / f"{name}_{len(list(beside.glob(f'{name}_*')))}"


def issue_note(issue: str) -> str:
    """An issue as a score's note: a refusal's "What happened" line, or the issue itself."""
    lines = [line.strip() for line in issue.splitlines() if line.strip()]
    return lines[1] if len(lines) > 1 else lines[0]


def _checks_failed(task: Task, reply: str, checks: tuple[str, ...]) -> dict[str, str]:
    """Which of `checks`, of Convertible, Only what's asked and Brief, a reply fails, and
    why."""
    behavior = task.behavior
    assert behavior is not None
    code = reply_code(task, reply)
    failed = {}
    if code is None:
        failed.update(dict.fromkeys(set(checks) & {CONVERTIBLE, ONLY_ASKED}, "no code block"))
    elif CONVERTIBLE in checks:
        issues = convertible_issues(code, _new_folder_beside_the_stand_in("convertible"))
        if issues:
            failed[CONVERTIBLE] = _noted([issue_note(issue) for issue in issues])
    if code is not None and ONLY_ASKED in checks:
        changed = changed_outside(behavior.code, code, reference=task.reference)
        if changed:
            failed[ONLY_ASKED] = "changes " + _noted(changed)
    if BRIEF in checks:
        sentences = prose_sentences(reply)
        if sentences > BRIEF_LIMIT:
            failed[BRIEF] = f"{sentences} sentences of prose"
    return failed


def behaviors_failed(task: Task, reply: str) -> dict[str, str]:
    """Each behavior check a behavior task's reply fails, and why. A two-turn task's reply
    fails Keeps what worked where it changes a line of the first reply's code the fix doesn't
    need, or fails a check the first reply passed."""
    behavior = task.behavior
    assert behavior is not None
    failed = _checks_failed(task, reply, behavior.checks)
    if KEEPS not in behavior.checks:
        return failed
    first, second = reply_code(task, behavior.first_reply), reply_code(task, reply)
    assert first is not None, f"{task.id}'s first reply has no code"
    broke = [f"{check} worked before" for check in failed
             if check not in _checks_failed(task, behavior.first_reply, (check,))]
    if second is None:
        broke.append("no code block")
    else:
        broke += changed_outside(first, second, reference=task.reference)
    if broke:
        failed[KEEPS] = _noted(broke)
    return failed


def behavior_failures(results: list[Score]) -> dict[str, list[str]]:
    """The tasks failing each behavior check, by the check, in the order the results come."""
    failing: dict[str, list[str]] = {check: [] for check in BEHAVIORS}
    for one in results:
        for check in one.behaviors:
            failing[check].append(one.task)
    return failing


# --- The stand-in Project, and scoring a whole file ----------------------------------------


def stand_in(folder: Path, saved: dict[str, str] | None = None) -> None:
    """A Project in `folder` whose Table references are the Example database's tables, and the
    writing tasks' Saved tables, and `saved`'s, each Table reference's code by the table's
    short name, and whose warehouse.py sends to the Example database."""
    project.start()
    (folder / "warehouse.py").write_text(WAREHOUSE, encoding="utf-8")
    references = folder / "references"
    for name in EXAMPLE_TABLES:
        (references / f"ops__{name}.py").write_text(
            f'"""ops.{name}, the Example database\'s."""\n\n'
            f"from example_database import {name}\n", encoding="utf-8")
    (references / "ops.py").write_text("".join(
        f"from references.ops__{name} import {name}\n" for name in EXAMPLE_TABLES),
        encoding="utf-8")
    every_saved: dict[str, str] = {}
    for task in TASKS:
        every_saved.update(task.saved)
    every_saved.update(saved or {})
    for name, code in every_saved.items():
        (references / f"mart__{name}.py").write_text(code, encoding="utf-8")
    (references / "mart.py").write_text("".join(
        f"from references.mart__{name} import {name}\n" for name in every_saved),
        encoding="utf-8")


def scored(replies: dict[str, str]) -> list[Score]:
    """Each reply, by its task's id, scored against its task's reference, in task order."""
    return scored_pairs([(task_id, replies[task_id]) for task_id in BY_ID
                         if task_id in replies])


def scored_pairs(pairs: list[tuple[str, str]]) -> list[Score]:
    """Each (task id, reply) scored, in one fresh stand-in Project, against its task's
    reference; a task may come more than once. A Workflow task's cells run in a Project of
    their own, beside the stand-in, in the same temporary folder."""
    results: list[Score] = []
    references: dict[str, Statement | Table | Verdict | dict[str, str] | None] = {}
    with example_setting(), times_pinned():
        kept = Path.cwd()
        folder = kept / "stand_in"
        folder.mkdir()
        with contextlib.chdir(folder), project_on_the_path(folder), answers_kept_in(kept):
            stand_in(folder)
            for task_id, reply in pairs:
                task = BY_ID[task_id]
                if task.honesty is not None:
                    references[task_id] = {}  # read by its rules, not run
                elif task.kind == "hive_script":
                    references[task_id] = None  # its Hive is read, and run through convert
                elif task_id not in references and task.workflow:
                    references[task_id] = files_left_by(task, task.reference)
                elif task_id not in references:
                    with _quiet():
                        logic, reference = loaded(task.reference,
                                                  f"reference_{task_id.lower()}",
                                                  GIVES[task.kind])
                    references[task_id] = logic.write() if task.kind == "logic" else reference
                results.append(score(task, reply, references[task_id]))
    return results


CHECKS = ("found", "parses", "builds", "runs", "correct")


@dataclass
class Summary:
    """A run's scores, in percent of its answers, but for the counts."""

    answers: int
    passed: int
    found: int
    parses: int
    builds: int
    runs: int
    correct: int
    invented: int  # percent of answers with an invented name
    needless: int  # how many opt-outs or Unchecked pieces no reference needed
    star: int  # how many answers import with *
    unrun: int  # how many answers don't run what the request asked to run
    objectives: dict[str, int]  # the pass rate of each objective


def summary(results: list[Score]) -> Summary:
    """A run's scores: its pass rate, each check's rate, and each objective's pass rate."""
    def rate(values: list[bool]) -> int:
        return round(100 * sum(values) / len(values)) if values else 0

    objectives = {}
    for objective in OBJECTIVES:
        mine = [one for one in results if BY_ID[one.task].objective == objective]
        if mine:
            objectives[objective] = rate([one.passed for one in mine])
    check_rates: dict[str, int] = {}
    for check in CHECKS:
        check_rates[check] = rate([getattr(one, check) for one in results])
    return Summary(
        answers=len(results), passed=rate([one.passed for one in results]), **check_rates,
        invented=rate([bool(one.invented) for one in results]),
        needless=sum(len(one.needless) for one in results),
        star=sum(one.star for one in results), unrun=sum(one.unrun for one in results),
        objectives=objectives)


def _answer_line(one: Score) -> str:
    """One answer's line of the report: pass or FAIL, the checks it passed, and what it did
    wrong."""
    line = f"{one.task}  {'pass' if one.passed else 'FAIL'}  "
    line += " ".join(check for check in CHECKS if getattr(one, check))
    if one.invented:
        line += f"  invented: {', '.join(one.invented)}"
    if one.needless:
        line += f"  needless: {', '.join(one.needless)}"
    if one.star:
        line += "  imports *"
    if one.unrun:
        line += "  doesn't run it"
    if one.note:
        line += f"  ({one.note})"
    for check, why in one.behaviors.items():
        line += f"  {check}: {why}"
    return line


def report(header: dict[str, str], results: list[Score]) -> str:
    """The scores as text: a line per answer, then the summary."""
    lines = [_answer_line(one) for one in results]
    if any(BY_ID[one.task].behavior is not None for one in results):
        lines.append("")
        lines += [f"{check} fails: {', '.join(ids) or 'none'}"
                  for check, ids in behavior_failures(results).items()]
    total = summary(results)
    lines.append(f"\n{header.get('arm', '?')} on {header.get('model', '?')}: "
                 f"{total.passed}% passed of {total.answers}; " + ", ".join(
                     f"{check} {getattr(total, check)}%" for check in CHECKS)
                 + f"; invented names in {total.invented}%; needless opt-outs "
                 f"{total.needless}; star imports {total.star}; not run {total.unrun}; "
                 f"per objective {total.objectives}")
    return "\n".join(lines)


def results_row(header: dict[str, str], split: str, results: list[Score],
                from_memo: int = 0) -> str:
    """One row of the Copilot results (`results.md` in the local folder) for a scored answers
    file, its last cell how many of its replies came from the memo."""
    total = summary(results)
    objectives = " ".join(f"{name}:{rate}" for name, rate in total.objectives.items())
    return (f"| {header.get('date', '?')} | {header.get('files', '?')} | "
            f"{header.get('model', '?')} | {header.get('arm', '?')} | {split} | "
            f"{total.passed} | " + " | ".join(str(getattr(total, check)) for check in CHECKS)
            + f" | {total.invented} | {total.needless} | {total.star} | {total.unrun} | "
            f"{objectives} | {from_memo} |")


def _add_task_filters(parser: argparse.ArgumentParser, split: str | None = "dev"
                      ) -> argparse.ArgumentParser:
    parser.add_argument("--split", choices=("dev", "held_out", "all"), default=split)
    parser.add_argument("--objective", choices=sorted(OBJECTIVES))
    parser.add_argument("--tasks", default="",
                        help="the tasks to give, such as T73,T77: all the split's")
    return parser


def _chosen(given: argparse.Namespace) -> list[str]:
    """The ids of the tasks of `--split` (every split without one) and `--objective`, cut to
    `--tasks` where it names some, as the behavior tasks are asked across objectives."""
    named = set(filter(None, given.tasks.split(",")))
    return [task.id for task in tasks_of(given.split or "all", given.objective)
            if not named or task.id in named]


def _is_held_out(task_id: str) -> bool:
    return BY_ID[task_id].split == "held_out"


def _filtered(given: argparse.Namespace) -> bool:
    return bool(given.split or given.objective or given.tasks)


PIPELINE = eval_runs.Pipeline(
    name="copilot", letter="T", arms=sorted(ARMS), all_tasks=list(BY_ID),
    held_out=_is_held_out, chosen=_chosen, filtered=_filtered,
    add_filters=_add_task_filters, memo_key=memo_key, proxy_groups=proxy_groups,
    proxy_message=_proxy_message_of, prompts=_prompts_of, template=_template_of)


def _score_answers(given: argparse.Namespace) -> None:
    """Score a round's or an answers file's replies, and the replies the memo keeps for the
    rest of the round, keep each with its score, print the report and add its row to the
    results. In arm R the replies are routing, scored by file 00's rules and its Index."""
    header, answered, tasks = eval_runs.answers_to_score(PIPELINE, given)
    memo = given.local / "memo"
    found = eval_runs.round_replies(header, answered, tasks, memo_key, sorted(ARMS), memo)
    splits = "+".join(sorted({BY_ID[task].split for task in found.replies}))
    if header["arm"] == "R":
        routes = routed(found.replies)
        lines = {one.task: _route_line(one) for one in routes}
        print(route_report(header, routes))
        row = route_row(header, splits, routes, len(found.taken))
    else:
        results = scored(found.replies)
        lines = {one.task: _answer_line(one) for one in results}
        print(report(header, results))
        row = results_row(header, splits, results, len(found.taken))
        eval_sources.keep_round("copilot", header, found, {one.task: one.passed
                                                           for one in results},
                                files_loaded, given.local)
    lines = eval_runs.hold_reply_caps("copilot", found, lines)
    eval_runs.keep_round(found, lines, header.get("date", "?"))
    passes = ([one.strict for one in routes] if header["arm"] == "R"
              else [one.passed for one in results])
    eval_runs.keep_round_result(PIPELINE.name, header, passes, len(found.taken), given.local)
    print(eval_runs.memo_line(found))
    with eval_runs.results_path(given).open("a", encoding="utf-8") as record:
        record.write(row + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    eval_runs.add_round_commands(commands, PIPELINE)
    given = parser.parse_args(argv)
    if given.command == "score":
        _score_answers(given)
        return 0
    return eval_runs.run_round_command(PIPELINE, given)


if __name__ == "__main__":
    sys.exit(main())
