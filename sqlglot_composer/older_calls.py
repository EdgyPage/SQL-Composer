"""The calls that code written before Toolbox 9 makes, so it runs in 9 as it was (ADR 0022).

A Scheduled run, a helper beside it or a script made in 8.10 to 8.13 starts with
`from sqlglot_composer import project`, then calls project.load, project.build_run and the
others below. The Upgrade leaves that code alone, and project.py gives these functions under
their old names. Each finds the Project as 8.x did: from the folder the code runs in, up.

They are for that code alone. New code opens a Project with Project("..") and imports each table
from its file, as in from tables.mart_dev.job_days import job_days.
"""

from __future__ import annotations

import contextlib
import functools
import inspect
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import NoReturn

import pandas as pd

from . import lineage, project, saved_tables, scheduled_runs, upgrades
from .core import (
    calculations, clauses, conditions, describe, joins, keys, kinds, refusals, run_values,
    script_tags, stacking, tables as core_tables, windows,
)
from .core.refusals import callers_frame, refuse
from .core.run_values import is_only_shown
from .core.script_tags import TAG
from .core.tables import Verdict
from .lineage.graph import (
    caller_folder, calling_file, in_order, kept_order_note, names_in_a_loop,
)
from .project_databases import database_settings
from .project_files import REGISTRY, found_or_refused, working_folder
from .project_log import KNOWN_BY, holds_a_project, project_on_either_layout
from .project_shared import ProjectReport
from .python_steps import PythonStep
from .running import (
    REFUSED_AS_SENT, hive_to_show, hivevar_values, name_in, run_execute, settings_needed,
    show_hive, to_hive, write_hivevars_file,
)
from .schedule import logs
from .sql_builder.checks import left_out_of_a_clone
from .sql_builder.core.shared import counted, in_words, items_of, python_literal
from .table_logic import TableLogic, marking_what_it_gives, writes_of
from .unchecked import SessionSettings, UncheckedStatement, hive_settings
from .upgrade_driver import other_version_line

# The files of 8.x that are in core/ in 9, each under its old name too, so
# `from sqlglot_composer.refusals import GuardRefused` still works.
for _module in (calculations, clauses, conditions, describe, joins, keys, kinds, refusals,
                run_values, script_tags, stacking, core_tables, windows):
    _old_name = _module.__name__.rpartition(".")[2]
    sys.modules[f"{__package__}.{_old_name}"] = _module
    setattr(sys.modules[__package__], _old_name, _module)


def _project_here(call: str) -> project.Project:
    """The Project `call` works in, as _any_project_here finds it, refused before its
    Upgrade."""
    this_project = _any_project_here(call)
    _refuse_before_its_upgrade(this_project.root, call)
    return this_project


def _any_project_here(call: str) -> project.Project:
    """The Project `call` works in: the folder you're working in or the nearest one above, or
    else the one the calling file is in, such as a Building block's."""
    file = calling_file(callers_frame())
    root = found_or_refused(
        project_on_either_layout(working_folder())
        or project_on_either_layout(caller_folder(file).resolve()), call, KNOWN_BY,
        why="It reads your Project's files, and finds the Project from the folder the code "
        "runs in.",
        fix="Run it from a folder of your Project, such as the Scheduled run's own. In a "
        "scheduler's copy of the Project, commit those two files.")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return project.Project(root)


def _refuse_before_its_upgrade(root: Path, call: str) -> None:
    """Refuse `call` in a Project whose files are still where 8.x kept them: it would find no
    table there, and a run that writes nothing would end as one that worked."""
    version = upgrades.project_version(root)
    if version is not None and upgrades.is_version(version) and (
            not upgrades.is_older(version, than="9.0")):
        return
    # An Upgrade at work runs the new files before it records its version.
    if holds_a_project(root) and not (root / REGISTRY).is_file():
        return
    refuse(
        what=f"{call}: this Project isn't upgraded to Toolbox 9 yet, so it did nothing.",
        why="Its tables are still where 8.x kept them, and Toolbox 9 doesn't read them there.",
        fix=other_version_line(root) or "Run project.upgrade() in it.",
        error=ValueError)


# --- A table's functions ----------------------------------------------------------------------


def load(name: str) -> TableLogic:
    """A table's functions by name, its file read again at each call.

    A day or a warehouse value worked out at the top of the file is worked out at this call, so
    a loop that loads a table for each day gets each day's. An import of a Building block after
    the call gives the one the functions read, so a day the run sets in it is the day they
    write. Each SELECT a function gives is named for the function, as a run whose statements()
    gives a list needs. What create() and write() give is refused as it is sent while its Hive
    holds a Script tag the file leaves to answer, as a table made again waits for its answers.
    """
    call = f"project.load({python_literal(name)})"
    this_project = _project_here(call)
    table_name = this_project._name_with_a_file(name)
    with _taking_turns(), project.files_read_afresh(this_project.root) as put_back_after:
        table = this_project.table(table_name)
        module = sys.modules[f"{project.TABLES}.{table_name}"]
        # As in 8.x, what this load imported stays, and what was there before it doesn't.
        modules_being_imported = _modules_being_imported(put_back_after)
        put_back_after.clear()
        put_back_after.update(modules_being_imported)
        put_back_after.update({name: loaded for name, loaded in sys.modules.items()
                               if name.split(".")[0] in (project.TABLES, project.BLOCKS)})
    if not callable(getattr(module, "write", None)):
        _refuse_no_write(call, table_name)
    functions = {}
    for key, value in vars(module).items():
        is_its_own = getattr(value, "__module__", None) == module.__name__
        if key == "write" or (callable(value) and is_its_own):
            functions[key] = value
        if key in functions and inspect.isfunction(value):
            functions[key] = marking_what_it_gives(key, value)
        if key in ("create", "write") and key in functions:
            functions[key] = _marking_an_unanswered_tag(functions[key], table._logic)
    return TableLogic(table_name, functions)


# A load empties Python's list of the Project's modules and fills it again, so two threads of a
# run that writes its tables side by side take turns.
_ONE_LOAD_AT_A_TIME = threading.RLock()
_LONGEST_WAIT_SECONDS = 5


@contextlib.contextmanager
def _taking_turns() -> Iterator[None]:
    """Wait for another thread's load to end, but no longer than a while: a table's file whose
    top waits for threads that each load a table would wait for ever. Past that the load goes
    ahead, as each did in 8.x."""
    is_its_turn = _ONE_LOAD_AT_A_TIME.acquire(timeout=_LONGEST_WAIT_SECONDS)
    try:
        yield
    finally:
        if is_its_turn:
            _ONE_LOAD_AT_A_TIME.release()


def _marking_an_unanswered_tag(function: Callable[..., object], logic: saved_tables.Logic
                               ) -> Callable[..., object]:
    """`function`, each Statement it gives whose Hive holds a Script tag the table's file leaves
    to answer marked, so run_execute refuses to send it. A run that shows the Hive, or fills the
    tag in itself, goes on, and is told."""

    @functools.wraps(function)
    def marking(*arguments: object, **keywords: object) -> object:
        given = function(*arguments, **keywords)
        waiting = logic.tags_to_answer()
        for each in items_of(given) if waiting else []:
            held = _tags_held(each, waiting)
            if held:
                setattr(each, REFUSED_AS_SENT,
                        functools.partial(logic.refuse_to_send_tags, held))
                if not is_only_shown():
                    print(f"Warning: the Hive of {logic._table_name} holds the Script tag "
                          f"{in_words(held)} as text, as its file waits for your answer. "
                          "Hive would match no row with it. run_execute refuses to send it.")
        return given

    return marking


def _tags_held(statement: object, waiting: list[str]) -> list[str]:
    """Which of these Script tags a Statement's Hive holds; none where it can't be built, as
    sending it stops at that."""
    if kinds.kind(statement) in (None, kinds.PYTHON, kinds.SETTINGS):
        return []
    try:
        hive = to_hive(statement)
    # Whatever stops it stops it again where it is sent.
    except Exception:  # noqa: BLE001
        return []
    return [name for name in dict.fromkeys(TAG.findall(hive)) if name in waiting]


def _modules_being_imported(modules: dict[str, ModuleType]) -> dict[str, ModuleType]:
    """The modules Python is still running, such as a Building block that loads a table at its
    top, each with the folders it is in: its import stops where one of them is gone."""
    modules_being_imported = {}
    for name, module in modules.items():
        if getattr(module.__spec__, "_initializing", False):
            parts = name.split(".")
            for end in range(1, len(parts) + 1):
                loaded = ".".join(parts[:end])
                modules_being_imported[loaded] = modules[loaded]
    return modules_being_imported


def _refuse_no_write(call: str, table: str) -> NoReturn:
    """Refuse a table whose file has no write(), such as a source table."""
    refuse(what=f"{call}: {project.table_file_path(table)} defines no write().",
           why="It gives the functions of a table your Project writes.",
           fix="Check the name. To read a source table, import it from its file.",
           error=ValueError)


def table_reference(name: str) -> project.Table:
    """The table `name`, its columns and Key, its file read again at each call."""
    this_project = _project_here(f"project.table_reference({python_literal(name)})")
    with _taking_turns(), project.files_read_afresh(this_project.root):
        return this_project.table(name)


class _DatabaseTables:
    """The tables of one Database by name, as ops.jobs, each file read when it is asked for."""

    def __init__(self, this_project: project.Project, name: str) -> None:
        self._project = this_project
        self._name = name

    def __getattr__(self, table: str) -> project.Table:
        if table.startswith("_"):
            raise AttributeError(table)  # Python asks for these itself, as copying does
        return self._project.table(f"{self._name}.{table}")


def database_tables(name: str) -> _DatabaseTables:
    """What `from references import ops` gave: ops.jobs is the table in tables/ops/jobs.py. The
    Upgrade writes this call in place of that import."""
    call = f"project.database_tables({python_literal(name)})"
    return _DatabaseTables(_project_here(call), name)


# --- Runs -------------------------------------------------------------------------------------


def build_run(statements: Callable[[], dict[str, object] | list[object]], *,
              run_values: dict[str, object] | None = None,
              leave_out: list[str] | None = None,
              hivevars: dict[str, object] | None = None) -> scheduled_runs.BuiltRun:
    """Build a Scheduled run's Statements in order and print their Hive, sending none.

    It adds the writes 8.10 added and sends 8.10's order. Where a run made in 9 would do
    otherwise, it says so in one line.

    The run's own cell may send a variable's SET line first, which this can't see. So Hive that
    reads one nothing here sets is warned of, not refused.
    """
    call = "project.build_run(...)"
    _, root = logs.scheduled_run_notebook(callers_frame(), call,
                                          scheduled_runs.WHY_IN_ITS_NOTEBOOK)
    _refuse_before_its_upgrade(root, call)
    with saved_tables.building_a_run(made_before_9=True):
        return scheduled_runs.build_run_in(project.Project(root), statements, run_values,
                                           leave_out, hivevars)


def run_tables(*, execute: Callable[[str], None] | None = None,
               tables: list[str] | str | None = None) -> ProjectReport:
    """Write every table a run may write, or the ones `tables` names, each before the tables
    that read it. With no `execute`, print each one's Hive and send nothing.

    The tables `tables` names go in 8.10's order. Where a run made in 9 would send another, it
    says so in one line. With no `tables`, 8.10's order rested on 8.x's registry, which the
    Upgrade takes out, so each table goes after every table it reads."""
    call = f"project.run_tables({'' if execute is None else 'execute=...'})"
    this_project = _project_here(call)
    settings: dict[str, SessionSettings] = {}
    named = []
    with (saved_tables.building_a_run(made_before_9=True),
          project.files_read_afresh(this_project.root)):
        for name, logic in _logics_to_write(this_project, tables, call).items():
            named += [(write, name) for write in writes_of(name, logic, call)]
            if logic.session_settings is not None:
                settings[name] = logic.session_settings()
    if not named:
        if tables is None and execute is not None:
            _refuse_no_table_to_write(call)
        return ProjectReport(["No table to write."])
    if tables is None and not names_in_a_loop(named):
        # 8.10 took every table as its registry listed them, one it reads listed before it. 9
        # has no such list, so each is taken after all it reads, one 8.10 didn't see among them.
        named = in_order(named, lists=[name for _, name in named])
    lists = [name for _, name in named]
    ordered = in_order(named, call=call, lists=lists, as_before_9=True)
    note = kept_order_note(named, lists)
    if note:
        print(note)
    if execute is None:
        return _printed(ordered, settings)
    return _sent(ordered, settings, execute)


def _refuse_no_table_to_write(call: str) -> NoReturn:
    """Refuse to write every table where there is none, as in a copy of the Project that lacks
    its tables' files. A run that gives tables=[] has none to write that day, and goes on."""
    refuse(what=f"{call} found no table to write, so nothing was sent.",
           why="A run that writes nothing would end as one that worked.",
           fix="Check that this copy of your Project holds each table's file, "
           f"tables/<db>/<table>.py. {left_out_of_a_clone([project.TABLES])}",
           error=ValueError)


def _logics_to_write(this_project: project.Project, tables: list[str] | str | None,
                     call: str) -> dict[str, saved_tables.Logic]:
    """The logic of each table run_tables writes, by the table's name."""
    logics = {}
    if tables is None:
        for table in this_project.tables:
            if isinstance(table, saved_tables.SavedTable) and table._logic.is_written_by_runs:
                logics[table._name] = table._logic
        return logics
    for name in items_of(tables):
        table = this_project.table(name)
        if not isinstance(table, saved_tables.SavedTable):
            _refuse_no_write(call, name)
        logics[name] = table._logic
    return logics


def _printed(ordered: list[tuple[object, str]], settings: dict[str, SessionSettings]
             ) -> ProjectReport:
    """Print each write's Hive in order, a table's Session settings before its first."""
    last = ""
    for position, (write, name) in enumerate(ordered, start=1):
        print(f"-- {position} of {len(ordered)}: {name}")
        if name != last and name in settings and kinds.kind(write) != kinds.PYTHON:
            show_hive(settings[name])
            last = name
        show_hive(write)
    return ProjectReport([f"Printed {counted(len(ordered), 'write')} in order, and sent "
                          "nothing. Pass execute= to run them."])


def _sent(ordered: list[tuple[object, str]], settings: dict[str, SessionSettings],
          execute: Callable[[str], None]) -> ProjectReport:
    """Send each write in order, printing a line as each works. The first that fails stops the
    rest. A Python step is passed over, as its rows need your query too."""
    if any(kinds.kind(write) == kinds.WRITE and settings_needed(write) for write, _ in ordered):
        run_execute(hive_settings("dynamic_partitions"), execute)
    last = ""
    written, passed_over = [], []
    for position, (write, name) in enumerate(ordered, start=1):
        shown = f"{position} of {len(ordered)}: {name}"
        if kinds.kind(write) == kinds.PYTHON:
            passed_over.append(name)
            print(f"{shown}  passed over: a Python step, which project.build_run runs")
            continue
        try:
            if name != last and name in settings:
                run_execute(settings[name], execute)
            run_execute(write, execute)
        except Exception:
            print(f"{shown}  failed: see below. The tables after it weren't written.")
            raise
        last = name
        written.append(name)
        print(f"{shown}  worked")
    lines = [f"Wrote {counted(len(dict.fromkeys(written)), 'table')}, in order."]
    if passed_over:
        lines.append(f"Passed over the Python step of {in_words(passed_over)}.")
    return ProjectReport(lines)


# --- The Project's other calls ----------------------------------------------------------------


def check(*, query: Callable[[str], pd.DataFrame] | None = None) -> Verdict:
    """What waits on you in the Project, as Project.check() says it."""
    return _any_project_here("project.check()").check(query)


def refresh_reference_sheet(name: str | list[str] | None = None) -> ProjectReport:
    """Write the Reference sheet, as Project.refresh_reference_sheet() does."""
    return _project_here("project.refresh_reference_sheet()").refresh_reference_sheet(name)


def collate_run_logs() -> None:
    """Write every Run log into admin/run_log.csv, as Project.collate_run_logs() does."""
    _project_here("project.collate_run_logs()").collate_run_logs()


def export_project_lineage() -> ProjectReport:
    """Draw the Project's lineage, as Project.export_project_lineage() does."""
    return _project_here("project.export_project_lineage()").export_project_lineage()


def export_lineage_difference(since: str | None = None,
                              tables: str | list[str] | None = None) -> ProjectReport:
    """Show what changed in the Lineage state, as Project.export_lineage_difference() does."""
    this_project = _project_here("project.export_lineage_difference()")
    return this_project.export_lineage_difference(since, tables)


def record_lineage_state() -> ProjectReport:
    """Record the Project's Lineage state as it is now."""
    root = _project_here("project.record_lineage_state()").root
    return ProjectReport(lineage.record_lineage_state(root, "project.record_lineage_state()"))


# --- Names `from sqlglot_composer import ...` gave --------------------------------------------


def export_hive(s: object = None) -> ProjectReport:
    """Write one Statement's Hive into a .hql file named for its variable, beside the notebook
    or script that calls it."""
    frame = callers_frame()
    if s is None:
        refuse(what="export_hive() was given no Statement.",
               why="Since Toolbox 9 a table has no notebook to call it from.",
               fix="Call the table's own export(), as in "
               'project.table("mart_dev.job_days").export(), on a Project you opened.',
               error=ValueError)
    name = name_in(frame, s) or "statement"
    path = caller_folder(calling_file(frame)) / f"{name}.hql"
    text = hive_to_show(s, frame, with_hivevars=False)
    # \n line endings on every computer, so a file written again matches the one committed.
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
    values = {} if isinstance(s, (SessionSettings, PythonStep)) else hivevar_values(s)
    lines = write_hivevars_file(path, values, f"export_hive({name})",
                                use="Pass each line below to Hive with it.",
                                said="for your scheduler to pass to Hive.")
    return ProjectReport([f"Wrote {path.name}, beside your notebook or script.", *lines])


def seed_copy(*arguments: object, **keywords: object) -> UncheckedStatement:
    """Refused: Toolbox 9 has no Seed. A run that imports it and never calls it still runs."""
    refuse(what="seed_copy(...) isn't in Toolbox 9.",
           why="A table's past days are written by its own write(), a day at a time.",
           fix="Give a Scheduled run's Days cell the past days, or write the copy by hand with "
           "unchecked_hive(...).", error=ValueError)


def write_table_reference(*arguments: object, **keywords: object) -> Path:
    """Refused: Toolbox 9 has no references/. A run that imports it and never calls it still
    runs."""
    refuse(what="write_table_reference(...) isn't in Toolbox 9.",
           why="A table you read is a file in tables/ since 9, not one in references/.",
           fix='Call onboarding.add_table("ops.jobs", query), from admin/onboarding.ipynb.',
           error=ValueError)


# What project.py gives under its own name.
__all__ = [
    "build_run", "check", "collate_run_logs", "database_settings", "database_tables",
    "export_lineage_difference", "export_project_lineage", "load", "record_lineage_state",
    "refresh_reference_sheet", "run_tables", "table_reference",
]
