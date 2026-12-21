"""Scheduled runs: a notebook an outside scheduler runs top to bottom (Toolbox 8.6).

Most of it isn't for you to call, and isn't brought by `from sqlglot_composer import *`:
project.build_run uses it. The one exception is run_log (Toolbox 8.13): the star import
brings it, and a Scheduled run's Loop cell calls it to run each Run day and write its Run log.

A Scheduled run's parameters cell, the code cell whose first line is # parameters, names
each Parameter, a value the scheduler passes in, with its type hint and its default, such as
RUN_DATE: datetime.date | None = None. A scheduler passes text, so each value
is read by its hint before anything is built: "2026-11-01" given for a datetime.date is that
date, and one that can't be read is refused, naming the parameter.

The build then calls the run's statements() within the Run values run_values= gives, adds the
writes of each Project table the Statements read, all the way up, as run_tables does, puts
them in lineage order and prints each one's Hive, sending nothing: a BuiltRun. Its
built.run(query, execute) sends them, in that order.
"""

from __future__ import annotations

import ast
import csv
import datetime
import inspect
import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from types import FrameType
from typing import NamedTuple, NoReturn

import pandas as pd

from .core import conditions, kinds
from .core.clauses import Statement
from .core.conditions import as_of
from .lineage.graph import caller_folder, calling_file, in_order, tables_read, tables_written
from .notebooks import PARAMETERS, PARAMETERS_TAG, parameters_cell
from .project import (LOGIC_FUNCTION, RUN_LOG, RUN_LOG_COLUMNS, TableLogic, failed_run_day,
                      load, logic_functions_marked, project_folder, writes_of)
from .project_files import SCHEDULED_RUN, TABLE_FOLDER, Registry
from .python_steps import PythonStep, changed_rows, is_partitioned, saving_hive, step_rows
from .core.refusals import GuardLetThrough, guards_warn_in, need_warehouse_call, refuse
from .core.run_values import as_day, hivevars_given, values_given
from .running import hive_to_show, run_execute, run_query, settings_needed, statement_text
from .core.shared import (counted, in_words, items_of, python_literal, singular_or_plural,
                          with_article)
from .unchecked import TIME_SHOWN, SessionSettings, UncheckedStatement, hive_settings

# How a list is passed: its items split at commas, or as a JSON list.
LIST_PASSED_AS = 'its items split by commas, as "2026-11-01,2026-11-08", or a JSON list'
# A date as text: the only form read as a datetime.date.
_DATE_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")
# A whole number as text.
_WHOLE_NUMBER = re.compile(r"[+-]?\d+")
# What reading a value gives when it can't be read as its hint's type.
_UNREAD = object()


class Hint(NamedTuple):
    """A parameter's type hint, read: as the cell writes it, such as "list[datetime.date]",
    the type of each value, one of TYPES_READ, whether it is a list of them, and whether None,
    written | None, is a value too."""

    shown: str
    each: str
    is_list: bool
    may_be_none: bool


class TypeRead(NamedTuple):
    """How a type a hint may name is read: its reader, which gives the value or _UNREAD, and
    the text a scheduler passes that reads as one, as a refusal says to pass it."""

    read: Callable[[object], object]
    passed_as: str


class Parameter(NamedTuple):
    """One parameter as the build uses it: its name, its hint, the value passed in, as the
    scheduler or the cell's default left it, and the value read from it by its hint."""

    name: str
    hint: Hint
    passed_in: object
    value: object


def use_parameters(notebook: Path, shown: str, names: dict[str, object],
                   call: str) -> list[Parameter]:
    """Read each parameter the parameters cell of the Scheduled run at `notebook` (shown as
    `shown`) names, its value as `names`, the notebook's own names, holds it, by its hint, and
    give each value read back to `names`, once every one is read: each parameter, in the
    cell's order. Only that cell is read: a cell of the user's own beside it is theirs.

    Refused, naming the parameter, before any is given back: a name with no hint, a hint
    outside TYPES_READ, a value that can't be read, None or "" where the hint has no | None
    (but "" is a str), and one `names` doesn't hold. Refused too: a notebook with no
    parameters cell, or one not tagged parameters."""
    parameters = []
    for name, hint in _declared_parameters(notebook, shown, call):
        if name not in names:
            refuse(
                what=f"{call}: the parameter {name} isn't set in this notebook.",
                why="The build reads each parameter of the parameters cell as the notebook "
                "holds it, so that cell runs first.",
                fix="Run the notebook's cells from the top, the parameters cell first, then "
                "the cell that calls project.build_run, the Loop cell.",
                error=NameError,
            )
        value = _read_value(name, hint, names[name], call)
        parameters.append(Parameter(name, hint, names[name], value))
    for parameter in parameters:
        names[parameter.name] = parameter.value
    return parameters


def parameter_lines(parameters: list[Parameter]) -> list[str]:
    """What the build prints first, so the scheduler's log holds what it ran with: each
    parameter as used, and the text it was read from where that differs."""
    if not parameters:
        return ["Parameters: none, as the parameters cell names none."]
    lines = ["Parameters, as this run uses them:"]
    for parameter in parameters:
        line = f"  {parameter.name} = {python_literal(parameter.value)}"
        if parameter.passed_in is not parameter.value:
            line += (f", read as {parameter.hint.shown} from "
                     f"{python_literal(parameter.passed_in)}")
        lines.append(line)
    return lines


def _declared_parameters(notebook: Path, shown: str, call: str) -> list[tuple[str, Hint]]:
    """Each name the parameters cell assigns, with its hint, in order; refused when the
    notebook has no parameters cell, when it isn't tagged, and for a name with no hint or a
    hint the build doesn't read."""
    found = parameters_cell(notebook, shown=shown, call=call)
    if found is None:
        refuse(
            what=f"{call}: {shown} has no cell whose first line is {PARAMETERS}.",
            why="The build reads each parameter a scheduler passes in from that cell: its "
            "name and its type hint.",
            fix=f"Put {PARAMETERS} as the first line of the cell that names the parameters, "
            "the notebook's first code cell, as the scheduled_run Template does.",
            error=ValueError,
        )
    text, is_tagged = found
    if not is_tagged:
        refuse(
            what=f"{call}: the {PARAMETERS} cell of {shown} isn't tagged {PARAMETERS_TAG}.",
            why="A scheduler such as papermill puts the values it passes in a cell after the "
            f"one tagged {PARAMETERS_TAG}; with none tagged, it puts them first, and the "
            "parameters cell's defaults then write over them.",
            fix=f"Give the cell the tag {PARAMETERS_TAG}, the word papermill looks for: in "
            "JupyterLab, select the cell, open the Property Inspector (the gear icon in the "
            f"right sidebar) and add {PARAMETERS_TAG} under Cell Tags; in VS Code, with the "
            "cell selected, run Add Cell Tag from the Command Palette and type "
            f"{PARAMETERS_TAG}. Then save the notebook.",
            error=ValueError,
        )
    declared = []
    for node in ast.parse(text).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            declared.append((node.target.id, _hint_of(node.target.id, node.annotation, shown,
                                                      call)))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    _refuse_no_hint(target.id, shown, call)
    return declared


def _refuse_no_hint(name: str, shown: str, call: str) -> NoReturn:
    """Refuse a parameter the parameters cell names with no type hint."""
    refuse(
        what=f"{call}: the parameter {name}, in the {PARAMETERS} cell of {shown}, has no type "
        "hint.",
        why="A scheduler passes each value as text, and the build reads it by its hint, so a "
        "date arrives as a date; with no hint it can't tell what the text is.",
        fix=f"Give it one, such as {name}: datetime.date | None = None, or {name}: str = \"\". "
        f"The hints it reads: {in_words(list(TYPES_READ))}, each alone, in list[...] or with "
        "| None.",
        error=ValueError,
    )


def _hint_of(name: str, annotation: ast.expr, shown: str, call: str) -> Hint:
    """A parameter's hint, read from the cell; refused when it is one the build doesn't
    read."""
    hint = _hint_read(annotation)
    if hint is None:
        refuse(
            what=f"{call}: the parameter {name}, in the {PARAMETERS} cell of {shown}, has the "
            f"hint {ast.unparse(annotation)}, which the build doesn't read.",
            why="A scheduler passes each value as text, and the build reads it by its hint: "
            "it knows how to read text as each of the types it names.",
            fix=f"Use {in_words(list(TYPES_READ), last='or')}, alone, in list[...] or with "
            "| None, such as list[datetime.date] or int | None. For any other value, take it "
            "as str and read it yourself in the # scheduled cell.",
            error=ValueError,
        )
    return hint


def _hint_read(annotation: ast.expr) -> Hint | None:
    """A hint, as Python writes it, read: None when it names a type outside TYPES_READ, or
    isn't one of them alone, in list[...] or with | None."""
    node, may_be_none = annotation, False
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr) and _is_none(node.right):
        node, may_be_none = node.left, True
    is_list = (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
               and node.value.id == "list")
    if is_list:
        node = node.slice
    each = ast.unparse(node)
    if each not in TYPES_READ:
        return None
    return Hint(ast.unparse(annotation), each, is_list, may_be_none)


def _is_none(node: ast.expr) -> bool:
    """Whether a hint's part is None, as in datetime.date | None."""
    return isinstance(node, ast.Constant) and node.value is None


def _read_value(name: str, hint: Hint, given: object, call: str) -> object:
    """A parameter's value read by its hint, from text as a scheduler passes it or from the
    value itself: refused, naming the parameter, its hint and the value, when it can't be."""
    if _is_missing(hint, given):
        refuse(
            what=f"{call}: the parameter {name}, {with_article(hint.shown)}, was left empty: "
            f"it was given {python_literal(given)}.",
            why="Its hint has no | None, so the run needs a value for it.",
            fix=f"Have the scheduler pass {name} a value, such as {_passed_as(hint)}, or give "
            f"it a default in the {PARAMETERS} cell. If the run can do without it, write its "
            f"hint {hint.shown} | None and read None in the # scheduled cell.",
            error=ValueError,
        )
    value = _value_read(hint, given)
    if value is _UNREAD:
        _refuse_unread(name, hint, given, call)
    return value


def _is_missing(hint: Hint, given: object) -> bool:
    """Whether a value is left empty where its hint has no | None, so the run has none."""
    return _is_left_empty(hint, given) and not hint.may_be_none


def _value_read(hint: Hint, given: object) -> object:
    """A value read by its hint, from text as a scheduler passes it or from the value itself:
    None for one left empty, and _UNREAD for one that can't be read. Its callers refuse one
    left empty where the hint has no | None first, as _is_missing tells."""
    if _is_left_empty(hint, given):
        return None
    read = TYPES_READ[hint.each].read
    if not hint.is_list:
        return read(given)
    items = _list_items(given)
    if items is None:
        return _UNREAD
    values = [read(item) for item in items]
    if any(value is _UNREAD for value in values):
        return _UNREAD
    return values


def _is_left_empty(hint: Hint, given: object) -> bool:
    """Whether a value is left empty: None, or "" for any hint but a str alone, whose "" is a
    value, as START_FROM's default is."""
    if given is None:
        return True
    if isinstance(given, str) and given == "":
        return hint.each != "str" or hint.is_list
    return False


def _list_items(given: object) -> list[object] | None:
    """The items of a list's value: JSON list text read, other text split at its commas, and
    anything else as items_of gives it; None for text that starts a JSON list but isn't
    one."""
    if isinstance(given, str) and given.strip().startswith("["):
        try:
            return json.loads(given)
        except ValueError:  # text such as "[1, 2" that isn't JSON
            return None
    if isinstance(given, str):
        return [item.strip() for item in given.split(",")]
    return items_of(given)


def _as_text(item: object) -> object:
    """Text as it is, and a number as its text, as papermill's -p passes 12345 for "12345";
    _UNREAD for anything else."""
    if isinstance(item, str):
        return item
    if isinstance(item, (int, float)) and not isinstance(item, bool):
        return str(item)
    return _UNREAD


def _as_bool(item: object) -> object:
    """True or False, as it is or from "true" or "false" in any case; _UNREAD for anything
    else."""
    if isinstance(item, bool):
        return item
    if isinstance(item, str) and item.strip().lower() in ("true", "false"):
        return item.strip().lower() == "true"
    return _UNREAD


def _as_whole_number(item: object) -> object:
    """A whole number, as it is or from its digits; _UNREAD for anything else, True and
    False among them."""
    if isinstance(item, bool):
        return _UNREAD
    if isinstance(item, int):
        return item
    if isinstance(item, str) and _WHOLE_NUMBER.fullmatch(item.strip()):
        return int(item)
    return _UNREAD


def _as_number(item: object) -> object:
    """A number as a float, as it is or from its text; _UNREAD for anything else."""
    if isinstance(item, bool) or not isinstance(item, (int, float, str)):
        return _UNREAD
    try:
        return float(item)
    except ValueError:  # text that isn't a number
        return _UNREAD


def _as_date(item: object) -> object:
    """A datetime.date, as it is or from text written yyyy-mm-dd that is a day the calendar
    has; _UNREAD for anything else, a datetime among them."""
    if type(item) is datetime.date:
        return item
    if not isinstance(item, str) or not _DATE_TEXT.fullmatch(item.strip()):
        return _UNREAD
    try:
        return datetime.date.fromisoformat(item.strip())
    except ValueError:  # a month or a day the calendar hasn't, as 2026-13-01
        return _UNREAD


# Each type a hint may name, as Python writes it, alone, in list[...] or with | None: how it
# is read.
TYPES_READ = {
    "datetime.date": TypeRead(_as_date, '"2026-11-01"'),
    "int": TypeRead(_as_whole_number, '"7"'),
    "float": TypeRead(_as_number, '"1.5"'),
    "bool": TypeRead(_as_bool, '"true" or "false"'),
    "str": TypeRead(_as_text, "any text"),
}


def _passed_as(hint: Hint) -> str:
    """How a value of `hint` is passed, as text, for a refusal's fix."""
    if hint.is_list:
        return LIST_PASSED_AS
    return TYPES_READ[hint.each].passed_as


def _refuse_unread(name: str, hint: Hint, given: object, call: str) -> NoReturn:
    """Refuse a parameter's value that can't be read by its hint."""
    fix = f"Pass it as {_passed_as(hint)}"
    if hint.is_list:
        fix += f", each item as {TYPES_READ[hint.each].passed_as}"
    refuse(
        what=f"{call}: the parameter {name}, {with_article(hint.shown)}, was given "
        f"{python_literal(given)}, which can't be read as one.",
        why="A scheduler passes each value as text, and the build reads it by its hint before "
        "anything is built, so the run never sends Hive built from a value it misread.",
        fix=f"{fix}, or change its hint in the parameters cell.",
        error=ValueError,
    )


def _run_value_read(name: str, given: object, function: Callable[..., object],
                    call: str) -> object:
    """A value run_values= gives the Run value `name`, read for `function`, the function it
    stands in for, by the hint of what that function gives back, as a parameter is read by its
    own: "2026-11-01" given for a function that gives a datetime.date is that date, and "7"
    for one that gives a str stays "7". A function with no such hint, or one the build doesn't
    read, takes the value as it is. Refused when the value can't be read by that hint."""
    hint = _return_hint(function)
    if hint is None:
        return given
    value = _value_read(hint, given)
    if _is_missing(hint, given) or value is _UNREAD:
        refuse(
            what=f"{call}: run_values= gives {name} {python_literal(given)}, which can't be "
            f"read as {with_article(hint.shown)}, what {name}() gives back.",
            why="A value run_values= gives stands in for what the Run value's function gives, "
            "so it is read by that function's hint, as a parameter is read by its own, and the "
            "Hive is built with the value the function would give.",
            fix=f"Give {name} {with_article(hint.shown)}, or text that reads as one, as "
            f"{_passed_as(hint)}; or change the hint of what {name}() gives back.",
            error=ValueError,
        )
    return value


def _return_hint(function: Callable[..., object]) -> Hint | None:
    """The hint of what `function` gives back, read as a parameter's is: None when it has
    none, or one the build doesn't read."""
    annotation = getattr(function, "__annotations__", {}).get("return")
    if annotation is None:
        return None
    if isinstance(annotation, str):  # as from __future__ import annotations keeps it
        written = annotation
    else:
        written = inspect.formatannotation(annotation)
    try:
        node = ast.parse(written, mode="eval").body
    except SyntaxError:  # a hint Python shows as no Python reads, such as <class 'Day'>
        return None
    return _hint_read(node)


# --- The build --------------------------------------------------------------------------------

# What statements() may give: each one a run sends, through query or execute. A write is any
# of those run_tables writes with: a Statement that writes, create_table(...)'s and an upkeep
# Statement, an Admin statement, an Unchecked statement and a Python step.
GIVEN_KINDS = (kinds.READ, kinds.WRITE, kinds.CREATE, kinds.UPKEEP, kinds.ADMIN,
               kinds.UNCHECKED, kinds.PYTHON)
# The parameter a rerun names the table to start from by, as a run that failed prints it.
START_FROM = "START_FROM"


class RunStep(NamedTuple):
    """One Statement of a built run: the Statement; the name its heading shows, the table it
    writes or its name in statements(); the name its rows come back by in results, for a
    SELECT; the table it writes, if any; and, for a write the build added, what reads that
    table."""

    statement: Statement | UncheckedStatement | PythonStep
    name: str
    result: str | None
    table: str | None
    read_by: list[str]

    @property
    def is_python_step(self) -> bool:
        """Whether its Statement is a Python step, whose table the run writes from rows."""
        return kinds.kind(self.statement) == kinds.PYTHON

    @property
    def start_from_name(self) -> str | None:
        """What START_FROM names it by, to start a rerun from it: the table it writes, or a
        SELECT's name; None for a step with neither."""
        return self.table or self.result

    def heading(self, position: int, count: int) -> str:
        """Its heading, such as 3 of 7: mart.team_days (read by week_totals): the build prints
        it after --, above its Hive, and lists a step START_FROM passes over by it."""
        heading = f"{position} of {count}: {self.name}"
        if self.read_by:
            heading += f" (read by {in_words(self.read_by)})"
        return heading


class BuiltRun:
    """A Scheduled run, built by project.build_run: the parameters as used, each Statement in
    the order it is sent, those START_FROM passes over, each table's Session settings, the
    value each Run value run_values= named was given, as read for its function, and as
    run_values= gave it, each Guard the run's own cell tripped, let through, and the value
    hivevars= gave each Hivevar it named, as read, and as hivevars= gave it."""

    def __init__(self, parameters: list[Parameter], steps: list[RunStep],
                 passed_over: list[RunStep], settings: dict[str, SessionSettings],
                 run_values: dict[str, object], run_values_read_from: dict[str, object],
                 guards_let_through: list[GuardLetThrough],
                 hivevars: dict[str, object], hivevars_read_from: dict[str, object]) -> None:
        self.parameters = parameters
        self.steps = steps
        self.passed_over = passed_over
        self.settings = settings
        self.run_values = run_values
        self.run_values_read_from = run_values_read_from
        self.guards_let_through = guards_let_through
        self.hivevars = hivevars
        self.hivevars_read_from = hivevars_read_from

    def __repr__(self) -> str:
        count = counted(len(self.steps), "Statement")
        return (f"A built run of {count}, in order: "
                f"{in_words([step.name for step in self.steps])}. Nothing is sent until "
                "built.run(query, execute).")

    def run(self, query: Callable[[str], pd.DataFrame], execute: Callable[[str], None]
            ) -> dict[str, pd.DataFrame]:
        """Send each Statement the build made, in its order, and give back each SELECT's rows.

        >>> import os
        >>> from sqlglot_composer import project
        >>> project.start()
        Started a Project in the folder you're working in: admin/, references/,
        building_blocks/, tables/, scheduled_runs/ and warehouse.py.
        Next: at the top of each notebook, fill in connect(...) with your connection.
        >>> project.new_scheduled_run("weekly")
        Made scheduled_runs/weekly/: weekly.ipynb, from admin/templates/scheduled_run.py.
        Fill in its <...>: its parameters, its connection and the Statements it runs.
        >>> os.chdir("scheduled_runs/weekly")
        >>> START_FROM = ""  # as the notebook's parameters cell sets it
        >>> def statements():
        ...     return {"failed_runs": statement(
        ...         SELECT(job_runs.run_id),
        ...         FROM(job_runs),
        ...         WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
        ...     )}
        >>> built = project.build_run(statements)
        Parameters, as this run uses them:
        ...
        >>> results = built.run(query, execute)
        1 of 1: failed_runs  worked: 1 row, in results["failed_runs"]
        Sent 1 Statement in order. results holds the rows of failed_runs, by name, as
        results["failed_runs"].
        >>> results["failed_runs"]
           run_id
        0     102

        It is called in the Loop cell of a Scheduled run's notebook, once for each Run day:
        results[day] = built.run(query, execute), your own two functions, from warehouse.py.
        Inside a `with log.day(day):` block its lines name the rows results[day] keeps, such as
        results[day]["failed_runs"]. Each Statement goes in the order the build
        printed: a SELECT through run_query and your query, its rows kept in results by its
        name; a write, an Admin statement or an Unchecked statement through run_execute and
        your execute. It prints a line as each one works, numbered as the build numbered it.
        The Session setting "dynamic_partitions" is sent once, before the first write that fills
        Partitions from its rows, and a table's session_settings() before its first write, as
        the build printed them.

        A Python step given rows= (help(python_step)) writes its table: its rows= SELECT is
        sent through your query, the function is given the DataFrame, and what it gives back
        is saved to its table through your execute, each value cast to its column's type. A
        Python step with no rows= is refused before anything is sent.

        The first that fails stops the rest. Inside a `with log.day(day):` block, the day is
        printed and logged as failed, and log.done() prints how to run it again. Otherwise it
        prints the tables this run wrote before it, and the parameter that sends the rest, such
        as START_FROM = "mart.team_days", or a SELECT's name, as START_FROM = "week_totals", for
        a SELECT that failed, so a rerun sends no write before it again; then it raises the
        error your query or execute raised, so the scheduler sees the notebook fail. Rerun with
        that START_FROM, or run it all again: each write writes its table again. It writes no
        lineage and no file of its own; an Admin or Unchecked statement is logged in the Admin
        log by run_execute, as anywhere.
        """
        return run_built(self, query, execute)


def build_scheduled_run(statements: Callable[[], object], run_values: dict[str, object],
                        hivevars: dict[str, object], leave_out: list[str], frame: FrameType,
                        call: str) -> BuiltRun:
    """project.build_run's work, the caller's frame `frame`: the parameters read and printed,
    then the Statements built within the Run values given, each read for its function, and the
    Hivevars given, the writes of each Project table they read added, all put in lineage
    order, and printed."""
    notebook, root = _scheduled_run_notebook(
        frame, call, "The build reads the parameters from the Scheduled run's own notebook, "
        "its # parameters cell, so it runs in that notebook.")
    parameters = use_parameters(notebook, _path_in_project(notebook, root), frame.f_globals,
                                call)
    print("\n".join(parameter_lines(parameters)))
    hivevars_read = {name: _hivevar_read(value) for name, value in hivevars.items()}
    with (values_given(run_values, partial(_run_value_read, call=call)) as run_values_given,
          hivevars_given(hivevars_read) as hivevars_met):
        given, guards_let_through = _given_by(statements, frame.f_globals)
        steps = _given_steps(given, call)
        added, settings = _added_writes(root, steps, leave_out, call)
    _check_values_given_were_met(run_values, run_values_given.met, call)
    _check_hivevars_were_met(hivevars, hivevars_met.met, call)
    ordered = _steps_in_order(steps + added, call)
    passed_over, sent = _split_at_start_from(ordered, _start_from(parameters), call)
    built = BuiltRun(parameters, sent, passed_over, settings, run_values_given.used,
                     run_values, guards_let_through, hivevars_read, hivevars)
    _print_build(built)
    return built


def _hivevar_read(given: object) -> object:
    """A value hivevars= gives a Hivevar, read as a parameter's text is: a date written as
    text, such as "2026-11-01", as a scheduler passes it, is that date, so it stands in quotes
    where a bare tag stood; "", a parameter left empty, is None, which sends the default; any
    other value is kept as it is. The hivevars= of the build_run call is written before the
    build reads the parameters, so it holds their text."""
    if given == "":
        return None
    if isinstance(given, str) and _as_date(given) is not _UNREAD:
        return _as_date(given)
    return given


def _scheduled_run_notebook(frame: FrameType, call: str, why: str) -> tuple[Path, Path]:
    """The notebook of the Scheduled run `call` runs in, and its Project's folder: the
    calling notebook's folder, or else the folder you're working in, where a scheduler runs a
    notebook. Refused when neither is a Scheduled run's folder holding its notebook, `why`
    saying why the call needs one."""
    for folder in dict.fromkeys([caller_folder(calling_file(frame)).resolve(),
                                 Path.cwd().resolve()]):
        root = project_folder(folder)
        is_a_run_folder = root is not None and folder.parent == root / SCHEDULED_RUN.folder
        notebook = folder / f"{folder.name}.ipynb"
        if is_a_run_folder and notebook.is_file():
            return notebook, root
    refuse(
        what=f"{call} was run outside a Scheduled run: neither your notebook's folder nor the "
        "folder you're working in is a Scheduled run's folder of a Project, such as "
        "scheduled_runs/weekly/.",
        why=why,
        fix="Make one with project.new_scheduled_run(\"weekly\"), and run its cells from its "
        "folder, as Jupyter does, or as a scheduler does from the notebook's folder, such as "
        "papermill with --cwd scheduled_runs/weekly.",
        error=FileNotFoundError,
    )


def _path_in_project(notebook: Path, root: Path) -> str:
    """A notebook's path in its Project, as messages show it."""
    return notebook.relative_to(root).as_posix()


def _given_by(statements: Callable[[], object], names: dict[str, object]
              ) -> tuple[object, list[GuardLetThrough]]:
    """What statements() gives, each Statement a Table notebook's logic function gave it
    through load marked with that function's name, LOGIC_FUNCTION; and each Guard let through
    as it ran, tripped by code whose names are `names`, the Scheduled run's own notebook's."""
    with logic_functions_marked(), guards_warn_in(names) as let_through:
        return statements(), let_through


def _given_steps(given: object, call: str) -> list[RunStep]:
    """Each Statement statements() gave, as a step: a dict names each by its key; a list
    names each SELECT by the logic function it came from. Refused: anything else, a
    Statement no run sends, two SELECTs by one name, and a SELECT in a list that came from no
    Table notebook's logic, as it has no name."""
    if isinstance(given, dict):
        steps = []
        for key, value in given.items():
            steps += _named_steps(key, value, call)
        return steps
    if not isinstance(given, (list, tuple)):
        _refuse_given(call, f"{given!r}, {with_article(type(given).__name__)}", given)
    steps = []
    for value in given:
        steps += [_step_of(item, getattr(item, LOGIC_FUNCTION, None), call)
                  for item in items_of(value)]
    _check_each_select_named(steps, call)
    return steps


def _named_steps(key: object, value: object, call: str) -> list[RunStep]:
    """The steps of one entry of statements()'s dict: one Statement or a list of them, at
    most one a SELECT, which `key` names."""
    if not isinstance(key, str) or not key:
        _refuse_given(call, f"a dict with the key {key!r}, where each key is a name, as text",
                      key)
    items = items_of(value)
    selects = [item for item in items if kinds.kind(item) == kinds.READ]
    if len(selects) > 1:
        refuse(
            what=f"{call}: statements() gave {counted(len(selects), 'SELECT')} under the one "
            f"name {python_literal(key)}.",
            why="Each SELECT's rows come back in results by its name, so two by one name "
            "would leave one's rows out.",
            fix="Give each SELECT a name of its own in the dict statements() gives.",
            error=ValueError,
        )
    return [_step_of(item, key, call) for item in items]


def _step_of(item: object, name: str | None, call: str) -> RunStep:
    """A Statement statements() gave, as a step: a SELECT by `name`, a write by the table it
    writes; refused if no run sends it."""
    if kinds.kind(item) not in GIVEN_KINDS:
        _refuse_given(call, f"{item!r}, which isn't a Statement a run sends", item)
    written = tables_written(item)
    table = written[0] if written else None
    if kinds.kind(item) == kinds.READ:
        if name is None:
            refuse(
                what=f"{call}: statements() gave a list holding a SELECT that came from no "
                "Table notebook's logic, so it has no name.",
                why="Each SELECT's rows come back in results by its name: in a list, by the "
                "logic function it came from, such as week_totals.",
                fix='Give statements() a dict, each Statement by its name, as '
                '{"week_totals": ...}.',
                error=ValueError,
            )
        return RunStep(item, name, name, None, [])
    shown = table or getattr(item, "_admin_call", None) or name or kinds.WORDS[kinds.kind(item)]
    return RunStep(item, shown, None, table, [])


def _check_each_select_named(steps: list[RunStep], call: str) -> None:
    """Refuse two SELECTs in statements()'s list that came from one logic function."""
    names = [step.result for step in steps if step.result is not None]
    repeated = [name for name in dict.fromkeys(names) if names.count(name) > 1]
    if repeated:
        refuse(
            what=f"{call}: statements() gave a list holding more than one SELECT from "
            f"{in_words(repeated)}, which name them.",
            why="In a list, each SELECT's rows come back in results by the logic function it "
            "came from, so two from one function would leave one's rows out.",
            fix="Give statements() a dict, each SELECT by a name of its own, as "
            '{"this_week": ..., "last_week": ...}.',
            error=ValueError,
        )


def _refuse_given(call: str, gave: str, given: object) -> NoReturn:
    """Refuse what statements() gave, which a run can't send."""
    refuse(
        what=f"{call}: statements() gave {gave}.",
        why="A run sends what statements() gives: a dict of Statements by name, or a list of "
        "them, each a SELECT, a write, an Admin statement, an Unchecked statement or a Python "
        "step, and each SELECT's rows come back in results by its name.",
        fix='Have statements() return a dict, as {"week_totals": project.load('
        '"mart.team_days").week_totals(FIRST_DAY, LAST_DAY)}. A function given with no '
        "return gives None. "
        "Session settings aren't sent by a run: a Table notebook's session_settings() are "
        "sent before its writes.",
        given=given, call=call,
    )


def _added_writes(root: Path, steps: list[RunStep], leave_out: list[str], call: str
                  ) -> tuple[list[RunStep], dict[str, SessionSettings]]:
    """The writes of each Project table the steps read, all the way up, less `leave_out`,
    each from its Table notebook's logic through load; and the Session settings of each
    Project table the run writes. A `leave_out` name the build wouldn't add is refused,
    naming those it would."""
    project_tables = Registry(root).in_force(TABLE_FOLDER)
    logics: dict[str, TableLogic] = {}

    def writes_of_table(table: str) -> list[Statement | UncheckedStatement | PythonStep]:
        if table not in logics:
            logics[table] = load(table)
        return writes_of(table, logics[table], call)

    every_table_read_up = _tables_read_up(steps, project_tables, [], writes_of_table)
    unknown = [name for name in leave_out if name not in every_table_read_up]
    if unknown:
        _refuse_leave_out(call, unknown, list(every_table_read_up))
    readers = _tables_read_up(steps, project_tables, leave_out, writes_of_table)
    added = []
    for table, read_by in readers.items():
        added += [RunStep(write, table, None, table, read_by)
                  for write in writes_of_table(table)]
    settings = {}
    for table in dict.fromkeys(step.table for step in steps + added):
        if table in project_tables and table not in logics:
            logics[table] = load(table)
        if table in logics and hasattr(logics[table], "session_settings"):
            settings[table] = logics[table].session_settings()
    return added, settings


def _tables_read_up(steps: list[RunStep], project_tables: list[str], leave_out: list[str],
                    writes: Callable[[str], list[Statement | UncheckedStatement | PythonStep]]
                    ) -> dict[str, list[str]]:
    """Each Project table the steps read, and the tables their writes read, all the way up,
    with what reads each, in the order they are met: none the steps write themselves, none
    in `leave_out`, and none the Project holds no Table folder for, which are read only."""
    written: set[str] = set()
    for step in steps:
        written.update(tables_written(step.statement))
    readers: dict[str, list[str]] = {}
    to_read = [(step.name, step.statement) for step in steps]
    while to_read:
        reader, statement = to_read.pop(0)
        for table in sorted(tables_read(statement)):
            if table not in project_tables or table in written or table in leave_out:
                continue
            if table in readers:
                if reader != table and reader not in readers[table]:
                    readers[table].append(reader)
                continue
            readers[table] = [reader]
            to_read += [(table, write) for write in writes(table)]
    return readers


def _refuse_leave_out(call: str, unknown: list[str], would_add: list[str]) -> NoReturn:
    """Refuse a leave_out= name the build wouldn't add, naming those it would."""
    if would_add:
        could = (f"It would add the writes of {in_words(would_add)}: leave out any of "
                 f"{singular_or_plural(len(would_add), 'it', 'them')}.")
    else:
        could = ("It adds no table's writes, so there is nothing to leave out: take "
                 "leave_out= away.")
    refuse(
        what=f"{call}: leave_out= names {in_words(unknown)}, whose writes the build wouldn't "
        "add.",
        why="leave_out= leaves out a table of this Project the run's Statements read, whose "
        "writes the build would add before them; it can't leave out what the run's own "
        "Statements write, or a table with no Table folder, which is only read.",
        fix=could,
        error=ValueError,
    )


def _check_values_given_were_met(run_values: dict[str, object], run_values_met: list[str],
                                 call: str) -> None:
    """Refuse a run_values= name no Statement of the run has a Run value of, naming those it
    has."""
    unknown = [name for name in run_values if name not in run_values_met]
    if not unknown:
        return
    held = list(dict.fromkeys(run_values_met))
    if held:
        has = f"Its Statements' Run values are {in_words(held)}."
    else:
        has = "Its Statements have no Run value: take run_values= away."
    refuse(
        what=f"{call}: run_values= names {in_words(unknown)}, which no Statement of this run "
        "has a Run value of.",
        why="run_values= gives a Run value a value for this run, by its function's name, in "
        "place of what the function gives; a name no Statement has gives nothing.",
        fix=f"{has} Check the name against the function's, such as period_end.",
        error=ValueError,
    )


def _check_hivevars_were_met(hivevars: dict[str, object], hivevars_met: list[str],
                             call: str) -> None:
    """Refuse a hivevars= name no Statement of the run holds a Hivevar of, naming those it
    holds."""
    unknown = [name for name in hivevars if name not in hivevars_met]
    if not unknown:
        return
    held = list(dict.fromkeys(hivevars_met))
    if held:
        has = f"Its Statements' Hivevars are {in_words(held)}."
    else:
        has = "Its Statements hold no Hivevar: take hivevars= away."
    refuse(
        what=f"{call}: hivevars= names {in_words(unknown)}, but no Statement of this run has a "
        "Hivevar by that name.",
        why="hivevars= gives a Hivevar a value for this run, by its NAME, in place of its "
        "default; a name no Statement holds gives nothing.",
        fix=f"{has} Check the name against the NAME hivevar(...) was given, in TAGS.",
        error=ValueError,
    )


def _steps_in_order(steps: list[RunStep], call: str) -> list[RunStep]:
    """The steps in lineage order: a write before each that reads its table; a loop refused,
    naming its tables."""
    named = [(step.statement, step.name) for step in steps]
    by_entry = {id(entry): step for entry, step in zip(named, steps)}
    ordered = in_order(named, call=call, leave_one_out_with="leave_out=[...]")
    return [by_entry[id(entry)] for entry in ordered]


def _start_from(parameters: list[Parameter]) -> str:
    """The START_FROM parameter's value, or "" when the parameters cell has none."""
    for parameter in parameters:
        if parameter.name == START_FROM and isinstance(parameter.value, str):
            return parameter.value
    return ""


def _split_at_start_from(ordered: list[RunStep], start_from: str, call: str
                         ) -> tuple[list[RunStep], list[RunStep]]:
    """The steps before the one START_FROM names, passed over, and the rest, sent: the first
    write of the table it names, or else the SELECT it names; with START_FROM empty, none
    passed over. A name no step writes or gives its rows by is refused."""
    if not start_from:
        return [], ordered
    for position, step in enumerate(ordered):
        if step.table == start_from:
            return ordered[:position], ordered[position:]
    for position, step in enumerate(ordered):
        if step.result == start_from:
            return ordered[:position], ordered[position:]
    names = list(dict.fromkeys(step.start_from_name for step in ordered
                               if step.start_from_name))
    if names:
        fix = (f"Give it a table this run writes or one of its SELECTs, {in_words(names)}, or "
               "\"\" to send them all.")
    else:
        fix = "This run writes no table and has no SELECT: give START_FROM \"\"."
    refuse(
        what=f"{call}: START_FROM is {python_literal(start_from)}, which no Statement of this "
        "run writes and no SELECT of it is named.",
        why="START_FROM names where a rerun starts, as a run that failed prints it: a table, "
        "whose first write it starts from, or a SELECT, by its name; the Statements before it "
        "are passed over.",
        fix=fix,
        error=ValueError,
    )


def step_texts(built: BuiltRun, *, with_hivevars: bool = True) -> list[str]:
    """Each Statement the built run sends, in order, as the build prints it: its heading, such
    as -- 3 of 7: mart.team_days (read by week_totals); the Session setting
    "dynamic_partitions", once, before the first step that fills Partitions from its rows, as
    built.run sends it; a table's Session settings before its first write, as
    settings_before_each says; and its Hive, as show_hive shows it, but a write's without the
    Session setting it needs, sent once already. project.export_run_hive writes them, with
    with_hivevars=False: with no SET hivevar line."""
    count = len(built.passed_over) + len(built.steps)
    settings_before = settings_before_each(built)
    first_filling = _first_filling_partitions(built)
    texts = []
    for index, step in enumerate(built.steps):
        lines = [f"-- {step.heading(len(built.passed_over) + index + 1, count)}"]
        if index == first_filling:
            lines.append(hive_to_show(hive_settings("dynamic_partitions"), None))
        if settings_before[index] is not None:
            lines.append(hive_to_show(settings_before[index], None))
        if kinds.kind(step.statement) == kinds.WRITE:
            lines.append(statement_text(step.statement, with_hivevars=with_hivevars))
        else:
            lines.append(hive_to_show(step.statement, None, with_hivevars=with_hivevars))
        texts.append("\n".join(lines))
    return texts


def _first_filling_partitions(built: BuiltRun) -> int | None:
    """The place, among the steps the built run sends, of the first that fills Partitions from
    its rows, before which built.run sends the Session setting "dynamic_partitions", once, as
    the build prints it; None when none does."""
    for index, step in enumerate(built.steps):
        if _fills_partitions(step):
            return index
    return None


def lines_before_steps(built: BuiltRun) -> list[str]:
    """What the build prints before its first Statement: each parameter as used, the Run
    values run_values= gave, and the Statements START_FROM passes over.
    project.export_run_hive heads its file with them."""
    return [*parameter_lines(built.parameters), *_lines_after_parameters(built)]


def _lines_after_parameters(built: BuiltRun) -> list[str]:
    """What the build prints after the parameters, before its first Statement: the Run values
    given, each as used and the value run_values= gave where that differs, then the steps
    START_FROM passes over."""
    lines = []
    if built.run_values:
        lines.append("Run values given by run_values=, in place of what each one's function "
                     "gives:")
    for name, value in built.run_values.items():
        line = f"  {name} = {python_literal(value)}"
        read_from = built.run_values_read_from[name]
        if value is not read_from:
            line += f", read from {python_literal(read_from)}"
        lines.append(line)
    if built.hivevars:
        lines.append("Hivevars given by hivevars=, in place of each one's default:")
    for name, value in built.hivevars.items():
        line = f"  {name} = {python_literal(value)}"
        read_from = built.hivevars_read_from[name]
        if value is not read_from:
            line += f", read from {python_literal(read_from)}"
        if value is None:
            line += ", so its default is sent"
        lines.append(line)
    if built.passed_over:
        start = built.steps[0]
        before = "before its first write" if start.table else "before it"
        lines.append(f"START_FROM is {python_literal(start.start_from_name)}: the "
                     f"{counted(len(built.passed_over), 'Statement')} {before} "
                     f"{singular_or_plural(len(built.passed_over), 'is', 'are')} passed over, "
                     "as the run before sent them:")
    count = len(built.passed_over) + len(built.steps)
    for position, step in enumerate(built.passed_over, start=1):
        lines.append(f"  {step.heading(position, count)}")
    return lines


def _print_build(built: BuiltRun) -> None:
    """Print what the build made, after the parameters, printed first: what comes before its
    first Statement, then each step's heading and its Hive, a table's Session settings before
    its first write, each Guard let through, and a last line saying nothing was sent."""
    for line in _lines_after_parameters(built):
        print(line)
    for text in step_texts(built):
        print(text)
    _print_guards_let_through(built.guards_let_through)
    print(f"Built {counted(len(built.steps), 'Statement')} in order, and sent nothing: "
          f"{results_name()} = {RUN_CALL} sends them.")


def settings_before_each(built: BuiltRun) -> list[SessionSettings | None]:
    """The Session settings sent just before each step the run sends, in order, as the build
    prints them and built.run sends them: a table's session_settings() before its first write,
    and again before its next write after another table's; None before every other step. A
    Python step's table gets none: the Hive that saves its rows needs only
    "dynamic_partitions", which built.run sends once, before the first step needing it."""
    settings_before: list[SessionSettings | None] = []
    last_table_written = ""
    for step in built.steps:
        if step.is_python_step:
            settings_before.append(None)
            continue
        is_new_table = bool(step.table) and step.table != last_table_written
        settings_before.append(built.settings.get(step.table) if is_new_table else None)
        last_table_written = step.table or last_table_written
    return settings_before


def _print_guards_let_through(let_through: list[GuardLetThrough]) -> None:
    """Print each Guard the run's own cell tripped and the build let through: the line of the
    call that tripped it, and what happened."""
    if let_through:
        print(f"{counted(len(let_through), 'Guard')} let through, as this run's own cell "
              f"composed {singular_or_plural(len(let_through), 'it', 'them')}, each warned of "
              "above:")
    for each in let_through:
        print(f"  {each.line}\n    {each.what}")


# --- The run ----------------------------------------------------------------------------------

# The call, as the Loop cell writes it and its messages name it.
RUN_CALL = "built.run(query, execute)"


def results_name() -> str:
    """What the run's rows are kept in, as its messages name it: results[day] inside a
    `with log.day(day):` block, as the Loop cell keeps each Run day's rows, else results."""
    return "results[day]" if _RUN_DAYS_OPEN else "results"


def run_built(built: BuiltRun, query: Callable[[str], pd.DataFrame],
              execute: Callable[[str], None]) -> dict[str, pd.DataFrame]:
    """built.run's work: each step sent in the build's order, a line printed as each works,
    and each SELECT's rows given back by its name. The first that fails stops the rest, and
    its error is raised again once the START_FROM that sends the rest is printed; inside
    log.day, which names the day to run again, no START_FROM is printed."""
    _check_query_and_execute(query, execute)
    _check_python_steps_have_rows(built.steps)
    if not built.steps:
        print("Sent nothing: the build has no Statement to send.")
        return {}
    results: dict[str, pd.DataFrame] = {}
    count = len(built.passed_over) + len(built.steps)
    width = max(len(step.name) for step in built.steps)
    settings_before = settings_before_each(built)
    first_filling = _first_filling_partitions(built)
    for index, step in enumerate(built.steps):
        position = len(built.passed_over) + index + 1
        shown = f"{position} of {count}: {step.name:<{width}}"
        try:
            if index == first_filling:
                run_execute(hive_settings("dynamic_partitions"), execute)
            if settings_before[index] is not None:
                run_execute(settings_before[index], execute)
            worked = _send_step(step, query, execute, results)
        except Exception:
            print(f"{shown}  failed: see below. The Statements after it weren't sent.")
            if not _RUN_DAYS_OPEN:
                print("\n".join(_rerun_lines(built, index)))
            raise
        print(f"{shown}  {worked}")
    print(_run_end_line(built, results))
    return results


def _check_query_and_execute(query: object, execute: object) -> None:
    """Refuse a query or an execute that isn't a function, and the two given the other way
    round, before anything is sent."""
    need_warehouse_call(RUN_CALL, "query", query,
                        "A run sends each SELECT through your query, which gives back rows.")
    need_warehouse_call(RUN_CALL, "execute", execute,
                        "A run sends each write through your execute, which changes something.")
    is_swapped = (getattr(query, "__name__", "") == "execute"
                  or getattr(execute, "__name__", "") == "query")
    if is_swapped:
        refuse(
            what=f"{RUN_CALL} was given your query and execute the other way round.",
            why="It sends each SELECT through your query, which gives back rows, and each "
            "write through your execute: the other way round, each would get Hive it isn't "
            "for.",
            fix=f"Pass your query first, then your execute: {results_name()} = {RUN_CALL}.",
        )


def _check_python_steps_have_rows(steps: list[RunStep]) -> None:
    """Refuse a Python step with no rows=, whose rows the run can't pull, before anything is
    sent."""
    lacking = [step.table for step in steps
               if step.is_python_step and step_rows(step.statement) is None]
    if not lacking:
        return
    refuse(
        what=f"{RUN_CALL}: the Python step writing {in_words(lacking)} has no rows=, so the "
        "run can't pull the rows its function takes.",
        why="A run writes a Python step's table itself: it sends the step's rows= SELECT "
        "through your query, gives the rows to the function, and saves what it gives back "
        "through your execute.",
        fix="Give python_step the SELECT whose rows its function takes, such as its Table "
        "notebook's rows(): python_step(add_margin, reads=[...], writes=margins, "
        "rows=rows()). Or leave the table out of this run with leave_out=[...] in the Build "
        "cell, and save its rows as its own notebook does.",
        error=ValueError,
    )


def _fills_partitions(step: RunStep) -> bool:
    """Whether a step fills Partitions from its rows, so the Session setting
    "dynamic_partitions" is sent before it: a write whose show_hive names it, or a Python step
    saving to a partitioned table."""
    if step.is_python_step:
        return is_partitioned(step.statement)
    return kinds.kind(step.statement) == kinds.WRITE and bool(settings_needed(step.statement))


def _send_step(step: RunStep, query: Callable[[str], pd.DataFrame],
               execute: Callable[[str], None], results: dict[str, pd.DataFrame]) -> str:
    """Send one step, a SELECT's rows put in `results` by its name, and give back what its
    line says once it worked."""
    if kinds.kind(step.statement) == kinds.READ:
        rows = run_query(step.statement, query)
        results[step.result] = rows
        return (f"worked: {counted(len(rows), 'row')}, in "
                f"{results_name()}[{python_literal(step.result)}]")
    if step.is_python_step:
        rows = run_query(step_rows(step.statement), query)
        changed = changed_rows(step.statement, rows, RUN_CALL)
        hive = saving_hive(step.statement, changed, RUN_CALL)
        if hive is None:
            return "worked: its function gave back no rows, so nothing was saved"
        execute(hive)
        return f"worked: {counted(len(changed), 'row')} saved"
    run_execute(step.statement, execute)
    return "worked"


def _rerun_lines(built: BuiltRun, failed: int) -> list[str]:
    """What the run prints when its step at `failed` failed: the tables it wrote before it,
    and the START_FROM line that sends the rest from it. START_FROM names the failed step's
    own table, or a SELECT's name, so the rerun sends no write before it again."""
    failed_step = built.steps[failed]
    written = list(dict.fromkeys(step.table for step in built.steps[:failed]
                                 if step.table and step.table != failed_step.table))
    if written:
        lines = [f"This run wrote each table before it: {in_words(written)}."]
    else:
        lines = ["This run wrote no table before it."]
    start_from = failed_step.start_from_name
    if start_from is None:
        start_from = _last_table_first_written_before(built, failed)
    lines.append("To send it and the rest, run this notebook again with the parameter:")
    lines.append(f"{START_FROM} = {python_literal(start_from)}")
    return lines


def _last_table_first_written_before(built: BuiltRun, failed: int) -> str:
    """For a failed step START_FROM can't name, an Admin or Unchecked statement that writes no
    table: the table whose first write comes last before it, which a rerun starts from and
    writes again; "", which sends them all, when no table's first write comes before it."""
    every = built.passed_over + built.steps
    failed_at = len(built.passed_over) + failed
    first_written: list[str] = []
    for step in every[:failed_at]:
        if step.table and step.table not in first_written:
            first_written.append(step.table)
    if not first_written:
        return ""
    return first_written[-1]


def _run_end_line(built: BuiltRun, results: dict[str, pd.DataFrame]) -> str:
    """The run's last line: what it sent, and the names its SELECTs' rows are in results by."""
    line = f"Sent {counted(len(built.steps), 'Statement')} in order."
    if results:
        names = list(results)
        kept_in = results_name()
        line += (f" {kept_in} holds the rows of {in_words(names)}, by name, as "
                 f"{kept_in}[{python_literal(names[0])}].")
    return line


# --- The Run log: each Run day of a Scheduled run's loop, a line (Toolbox 8.13) ---------------

# The Run days whose `with log.day(day):` block is running: inside one, a failed run prints
# no START_FROM, as log.done()'s days = [...] is the one way to run the day again.
_RUN_DAYS_OPEN: list[datetime.date] = []


class RunLog:
    """A Scheduled run's Run log, as run_log() gives it: log.day(day) runs one Run day, and
    log.done() prints the days that failed."""

    def __init__(self, path: Path, run_started: str) -> None:
        self.path = path
        self.run_started = run_started
        self.failed_days: list[datetime.date] = []
        self.days_started = 0

    def __repr__(self) -> str:
        return f"<Run log {self.path.name}: {counted(self.days_started, 'Run day')} so far>"

    @contextmanager
    def day(self, day: datetime.date | int | str) -> Iterator[None]:
        """Used as `with log.day(day):`, its block runs as if today were that day: today(),
        today_in() and each Run value built on them give that day, as inside as_of(day).

        An error in the block is printed, the rest of the block skipped, and the loop goes on
        to the next day: the notebook itself doesn't fail, so read log.done()'s printout or
        the Run log for the days that did. Either way the day is a line of the Run log: ok, or
        failed with the error's type and its first line that isn't blank. The day may be a date,
        digits or text, as as_day reads it.
        """
        run_day = as_day(day)
        print(f"Run day {run_day.isoformat()}:")
        self.days_started += 1
        _RUN_DAYS_OPEN.append(run_day)
        try:
            with as_of(run_day):
                yield
        except Exception as error:  # a failed day is logged, and the loop goes on
            self.failed_days.append(run_day)
            row = self._write_line(run_day, "failed", type(error).__name__,
                                   _first_line_of(error))
            print(failed_run_day(row))
            return
        finally:
            _RUN_DAYS_OPEN.pop()
        print(f"Run day {run_day.isoformat()} ran.")
        self._write_line(run_day, "ok", "", "")

    def done(self) -> None:
        """Print the days that failed as a days = [...] line, to paste into the Days cell in
        place of its days line and run again, or say that none failed."""
        if not self.failed_days:
            print(f"No Run day failed: {counted(self.days_started, 'Run day')} ran.")
            return
        failed = len(self.failed_days)
        print(f"{counted(failed, 'Run day')} of {self.days_started} failed, as {RUN_LOG} "
              f"records. To run {singular_or_plural(failed, 'it', 'them')} again, paste "
              "this line into the Days cell in place of its days = line:")
        days = ", ".join(python_literal(day.isoformat()) for day in self.failed_days)
        print(f"days = [{days}]")

    def _write_line(self, run_day: datetime.date, result: str, error_type: str,
                    error: str) -> dict[str, str]:
        """Append one Run day's line to the Run log, its header first in a new file, and give
        the line back with its Scheduled run's name, as collate_run_logs reads it."""
        row = {"run_started": self.run_started, "run_day": run_day.isoformat(),
               "result": result, "error_type": error_type, "error": error}
        is_new = not self.path.is_file() or self.path.stat().st_size == 0
        with open(self.path, "a", encoding="utf-8", newline="") as log:
            writer = csv.DictWriter(log, fieldnames=RUN_LOG_COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerow(row)
        return {**row, "scheduled_run": self.path.parent.name}


def _first_line_of(error: Exception) -> str:
    """An error's first line with text, as the Run log keeps it, its spaces run together: a
    Toolbox refusal starts on a new line, so this is its "What happened:" line. "" when the
    error has no text."""
    for line in str(error).splitlines():
        if line.strip():
            return " ".join(line.split())
    return ""


def run_log() -> RunLog:
    """Give this notebook's Run log, which runs each Run day and records how it went.

    >>> import os
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("daily")
    Made scheduled_runs/daily/: daily.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> os.chdir("scheduled_runs/daily")  # where the notebook runs
    >>> from sqlglot_composer import days_between, run_log, today
    >>> log = run_log()
    >>> for day in days_between("2026-09-23", "2026-09-24"):
    ...     with log.day(day):  # the Loop cell builds and sends here; this stands in for it
    ...         print("today() is", today())
    ...         if day.isoformat() == "2026-09-24":
    ...             raise RuntimeError("The warehouse lost a node.")
    Run day 2026-09-23:
    today() is 2026-09-23
    Run day 2026-09-23 ran.
    Run day 2026-09-24:
    today() is 2026-09-24
    Scheduled run daily, Run day 2026-09-24, failed: RuntimeError: The warehouse lost a node.
    >>> log.done()
    1 Run day of 2 failed, as run_log.csv records. To run it again, paste this line into the
    Days cell in place of its days = line:
    days = ["2026-09-24"]

    Each `with log.day(day):` runs its block as of that day, and a day that fails is printed and
    the next day run. Each day is a line of run_log.csv beside the notebook, added to what
    earlier runs wrote: when this run started, in UTC, the Run day, ok or failed, and the
    error's type and first line that isn't blank. log.done() prints the days that failed as
    days = [...], to paste into the Days cell and run again. A failed day doesn't fail the
    notebook, so a scheduler shows the run as a success: admin/run_logs.ipynb collates every
    Scheduled run's Run log.

    Refused outside a Scheduled run's notebook, or its folder, as project.build_run is.
    """
    notebook, _ = _scheduled_run_notebook(
        inspect.currentframe().f_back, "run_log()",
        "The Run log is written beside the Scheduled run's own notebook, as run_log.csv, so "
        "it runs in that notebook.")
    return RunLog(notebook.parent / RUN_LOG, conditions.utc_now().strftime(TIME_SHOWN))
