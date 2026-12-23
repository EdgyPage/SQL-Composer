"""A Table notebook's logic: its logic cell run from anywhere in the Project, giving a
TableLogic, and what its write() gives, as the Statements to send.
"""

from __future__ import annotations

import ast
import contextlib
import functools
import inspect
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

from .core import kinds
from .core.clauses import Statement
from .core.refusals import refuse
from .core.shared import in_words, items_of, python_literal
from .notebooks import LOGIC, logic_cell
from .project_files import LOGIC_OF, project_root, table_notebook
from .project_shared import table_name_parts
from .python_steps import PythonStep
from .table_files import function_called
from .unchecked import UncheckedStatement

if TYPE_CHECKING:  # tables_9.py imports this file, so its name is for the hints alone
    from . import tables_9

# The folders of a Project whose modules a logic cell imports, read again by each load.
OWN_MODULES = ("references", "building_blocks")
# What a Statement a logic function gave is marked with while project.build_run calls a
# Scheduled run's statements() (Toolbox 8.6): the function's name, which names a SELECT in its
# list. _MARKING holds an entry while it does.
LOGIC_FUNCTION = "_logic_function"
_MARKING: list[bool] = []


@contextlib.contextmanager
def logic_functions_marked() -> Iterator[None]:
    """While the block runs, each function of the logic load gives marks each Statement it
    gives with its name, LOGIC_FUNCTION; outside it, load gives each function as it is."""
    _MARKING.append(True)
    try:
        yield
    finally:
        _MARKING.pop()


class TableLogic:
    """A Table notebook's or a Conversion's logic, as load gives it: each function its logic
    cell defines, by its name, such as write; while a Scheduled run is built, each marking
    the Statements it gives with its name."""

    def __init__(self, name: str, functions: dict[str, Callable[..., object]]) -> None:
        self._name = name
        self._functions = functions
        for function_name, function in functions.items():
            if _MARKING and inspect.isfunction(function):
                function = marking_what_it_gives(function_name, function)
            setattr(self, function_name, function)

    def __repr__(self) -> str:
        return f"The logic of {self._name}: {', '.join(self._functions)}."


def marking_what_it_gives(function_name: str,
                          function: Callable[..., object]) -> Callable[..., object]:
    """`function`, each Statement it gives marked with `function_name`, it alone or each in
    the list it gives; anything else it gives is left as it is."""

    @functools.wraps(function)
    def marking(*arguments: object, **keywords: object) -> object:
        given = function(*arguments, **keywords)
        for each in items_of(given):
            if kinds.kind(each) is not None:
                setattr(each, LOGIC_FUNCTION, function_name)
        return given

    return marking


def load(name: str) -> TableLogic:
    r"""A Table notebook's or Conversion's logic, its functions by name, from anywhere.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("admin/templates/plain.py").write_text(
    ...     "# %%\n# logic\ndef write() -> str:\n    return 'what writes it'\n")
    >>> _ = project.new_table("mart.daily_job_runs", template="plain")
    >>> logic = project.load("mart.daily_job_runs")
    >>> logic
    The logic of mart.daily_job_runs: write.
    >>> logic.write()
    'what writes it'

    It reads tables/<db>__<table>/<db>__<table>.ipynb and runs only its logic cell, the cell
    whose first line is # logic. That cell only imports and defines, and it defines write(),
    which takes nothing and gives what writes the table: a Statement, an Unchecked statement,
    a Python step, or a list of them. In a notebook made from the saved_table Template, it
    defines create, rows, preview and write, and load gives each of them (the functions and
    classes only, not other names the cell sets). So another table's notebook can use this
    table's write, for lineage across your tables, and run_tables can write every table in
    order. It reads the notebook file as last saved, and your references/ and building_blocks/
    as they are on disk now. It refuses a notebook with no logic cell, a logic cell that calls
    run_query or run_execute, which would send Hive just by loading, one with a <...> still to
    fill in, and one that defines no write() taking nothing.

    In the example above, a one-line Template stands in for a notebook of yours.
    """
    call = f"project.load({python_literal(name)})"
    root = project_root(call)
    shown = table_notebook(table_name_parts(name, call)[2])
    namespace = logic_namespace(root, name, shown, call)
    module_name = f"{LOGIC_OF}{name}"
    functions = {key: value for key, value in namespace.items()
                 if callable(value) and getattr(value, "__module__", None) == module_name}
    functions["write"] = namespace["write"]  # also when it is imported from elsewhere
    return TableLogic(name, functions)


def logic_namespace(root: Path, name: str, shown: str, call: str) -> dict[str, object]:
    """Run a Table notebook's logic cell, the notebook at `shown`, and give the names it
    defines, refused, as `call` says, when it has none, calls run_query or run_execute, or
    defines no write() that takes nothing."""
    namespace = run_logic(root, checked_table_logic(root, shown, call), f"{LOGIC_OF}{name}")
    _check_write(namespace, shown, call)
    return namespace


def arguments_needed(function: Callable[..., object]) -> list[str]:
    """The names of the arguments a function can't be called without: those with no default,
    but *args and **kwargs."""
    needed = []
    for parameter in inspect.signature(function).parameters.values():
        is_catch_all = parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD)
        if parameter.default is parameter.empty and not is_catch_all:
            needed.append(parameter.name)
    return needed


def run_logic(root: Path, source: str, module_name: str) -> dict[str, object]:
    """Run a logic cell's source, as `module_name`, with the Project on Python's path and its
    references as they are on disk now: the names it defines."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    for module in [module for module in sys.modules
                   if module.split(".")[0] in OWN_MODULES]:
        del sys.modules[module]  # each run reads your references as they are now
    namespace: dict[str, object] = {"__name__": module_name}
    exec(source, namespace)
    return namespace


def _check_write(namespace: dict[str, object], shown: str, call: str) -> None:
    """Refuse a logic cell that defines no write(), or one that needs something given to it."""
    write = namespace.get("write")
    if not callable(write):
        since = (" It defines write_day(day), from before 7.0, when run_tables gave each "
                 "notebook a day: since 7.0 its write() takes nothing, and a value it needs, "
                 "such as a day, is a constant in its logic cell."
                 if callable(namespace.get("write_day")) else "")
        refuse(
            what=f"{call}: the logic cell of {shown} defines no write().{since}",
            why="write() is what writes the table: run_tables sends it, and another table's "
            "notebook reads it for lineage across your tables.",
            fix="Define write() in the logic cell, taking nothing and giving the Statement "
            "that writes the table, as the saved_table Template does. CHANGES.md, under 7.0, "
            "says how to turn a write_day(day) into it.",
            error=ValueError,
        )
    needed = arguments_needed(write)
    if needed:
        refuse(
            what=f"{call}: the write() in the logic cell of {shown} needs "
            f"{in_words(needed)} given to it.",
            why="run_tables calls each table's write() with nothing, so a write that needs a "
            "value can't be sent.",
            fix="Make write() take nothing: put a value it needs, such as a day, in a "
            "constant at the top of the logic cell, such as DAY = \"2026-09-24\".",
            error=ValueError,
        )


def checked_table_logic(root: Path, shown: str, call: str) -> str:
    """The logic cell of a Table notebook, or a Conversion's, at `shown` in the Project at
    `root`, refused if it isn't there, isn't Python yet, or calls run_query or run_execute,
    under any name it is imported as."""
    notebook = root / shown
    if not notebook.is_file():
        _refuse_missing_notebook(shown, call)
    source = logic_cell(notebook, shown=shown, call=call)
    if source is None:
        refuse(
            what=f"{call}: {shown} has no cell whose first line is {LOGIC}.",
            why="load runs only the logic cell, the one that imports and defines the "
            "table's functions, so it never runs the cells that send Hive.",
            fix=f"Put {LOGIC} as the first line of the cell that defines write() and the "
            "others, as the saved_table Template does.",
            error=ValueError,
        )
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        refuse(
            what=f"{call}: the logic cell of {shown} isn't Python yet, at its line "
            f"{error.lineno or 1}: {(error.text or '').strip()}",
            why="A placeholder such as <SOURCE_TABLE> stops Python until it is filled in.",
            fix="Fill in every <...> in the logic cell, run it in its notebook to check it, "
            "then load it again.",
            error=ValueError,
        )
    called = _sender_called(tree)
    if called is not None:
        refuse(
            what=f"{call}: the logic cell of {shown} calls {called}.",
            why="Loading the logic would send its Hive to your warehouse, from wherever it is "
            "loaded, before you chose to.",
            fix="Keep the logic cell to imports and functions that build Statements, and call "
            "run_query or run_execute in another cell, as the saved_table Template's cell 3 "
            "does.",
            error=ValueError,
        )
    return source


def _refuse_missing_notebook(shown: str, call: str) -> NoReturn:
    """Refuse to load a Table notebook that isn't there."""
    refuse(what=f"{call}: there is no {shown}.",
           why="load runs the logic cell of a Table folder's notebook.",
           fix="Check the name: the Table folders are in tables/, each named <db>__<table>. "
           "Make one with project.new_table(...).",
           error=FileNotFoundError)


# The calls that send Hive to the warehouse, which a logic cell may not make.
SENDERS = ("run_query", "run_execute")


def _sender_called(tree: ast.Module) -> str | None:
    """The first call in a logic cell of run_query or run_execute, by the name it is called
    by, its own or one it is imported as; None if it calls neither."""
    senders = set(SENDERS)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in SENDERS and alias.asname:
                    senders.add(alias.asname)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and function_called(node) in senders:
            return function_called(node)
    return None


def writes_of(name: str, logic: TableLogic | tables_9.Logic, call: str
               ) -> list[Statement | UncheckedStatement | PythonStep]:
    """The checked writes of a Saved table, from its file or its Table notebook."""
    written = logic.write()
    # A write() may give several writes, sent in the order it gives them.
    several = isinstance(written, (list, tuple))
    writes = items_of(written)
    kind = type(written).__name__
    if not writes:
        _refuse_a_write(call, name, f"an empty {kind}, with no write in it", written, logic)
    for write in writes:
        if kinds.kind(write) not in _WRITES:
            gave = (f"a {kind}, and {write!r} in it isn't" if several
                    else f"{write!r}, which isn't")
            _refuse_a_write(call, name, f"{gave} a Statement that writes, an Unchecked "
                            "statement or a Python step", write, logic)
    return writes


# What a write() may give: everything run_tables sends goes through your execute.
_WRITES = (kinds.WRITE, kinds.CREATE, kinds.UPKEEP, kinds.ADMIN, kinds.UNCHECKED, kinds.PYTHON)


def _refuse_a_write(call: str, name: str, gave: str, given: object,
                    logic: TableLogic | tables_9.Logic) -> NoReturn:
    """Refuse what `name`'s write() gave, which run_tables can't send."""
    if not isinstance(logic, TableLogic):
        refuse(
            what=f"{call}: write() in {name}'s file gave {gave}.",
            why="Each Saved table's write() must give a Statement that writes, an Unchecked "
            "statement, a Python step or a list of these.",
            fix="Open the table's file and check that write() returns the Statement that "
            "writes the table. Return a SELECT from preview() and Session settings from "
            "session_settings() in the same file.",
            given=given, call=call,
        )
    refuse(
        what=f"{call}: write(), in the logic cell of {name}'s Table notebook, gave {gave}.",
        why="run_tables sends what each write() gives through your execute, in order of the "
        "tables each one reads and writes, so each write() gives a Statement that writes, an "
        "Unchecked statement, a Python step, or a list of them: a read gives back rows, "
        "which only run_query brings back.",
        fix="Make write() return the Statement that writes the table, as the saved_table "
        "Template's does; one that gives None has lost its return. For Hive you wrote by "
        "hand, return unchecked_hive(...). Session settings aren't a write: give them from "
        "a session_settings() in the same logic cell, which run_tables sends before its "
        "writes. They hold only while your execute keeps one session (help(hive_settings)).",
        given=given, call=call,
    )
