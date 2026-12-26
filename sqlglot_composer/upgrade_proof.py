"""The proof that ends the Upgrade to 9: each table gives the Hive it gave.

The Upgrade makes one file of a table's Table reference and its # logic cell, and rewrites the
imports of both. Before it changes anything, given_before runs the old files as 8.x ran them,
the reference and the logic cell each on its own and as it stands, never as the Upgrade has
rewritten it. It keeps what each table gives as text: the Hive of its create(),
session_settings() and write(), and the value of each name. Once the new files are written,
given_after imports each as a new process would, and what_changed compares the two. Hive that
differs, or a name whose value does, stops the Upgrade, whatever fault of the Upgrade's caused
it. Where a table reads one whose logic asks the warehouse as it is imported, that one's columns
alone stand in for its file, as its Table reference did in 8.x.

What moves of itself is held still: a Run value gives a stand-in, and today() one day. A value
that still moves, such as the time now, is found by building the old files a second time.
Nothing is sent: the Project's warehouse.py is closed while its files run.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import datetime
import decimal
import functools
import importlib
import itertools
import os
import sys
import warnings
from collections.abc import Iterable, Iterator
from pathlib import Path, PurePath
from types import ModuleType
from typing import NamedTuple, NoReturn

from . import project_files, table_logic, upgrade_tables, upgrades
from .core import kinds, tables as core_tables
from .core.conditions import Condition, as_of
from .core.refusals import refuse
from .core.run_values import stand_ins
from .core.tables import Column, Table
from .project_shared import one_line_message
from .running import (
    WAREHOUSE_IS_CLOSED, load_limits_switched_off, refuse_upgrade_send, to_hive,
    with_hivevar_values,
)
from .sql_builder.core.shared import (
    in_words, items_of, possessive, shortened, singular_or_plural, split_table_name,
)

# The functions of a table whose Hive the two are compared by.
FUNCTIONS = ("create", "session_settings", "write")
# What two builds give the same text for: any other value is only checked to be there.
_PLAIN = (str, bytes, bool, int, float, decimal.Decimal, datetime.date, datetime.time,
          datetime.timedelta, PurePath, type(None), Column, Condition)
# What Python gives code that neither makes nor imports a name, such as sorted.
_PYTHONS_OWN = {name: value for name, value in vars(builtins).items()
                if not name.startswith("_")}
# How much of a line, and how many changes, a refusal shows.
_LONGEST_SHOWN = 200
_MOST_SHOWN = 5


class _ReferenceValue(NamedTuple):
    """The value a Table reference gave a name in 8.x, as text or None, where the table's logic
    gave the name another, and the files that import it from the reference."""

    text: str | None
    read_by: list[str]


class TableGiven(NamedTuple):
    """What one table gives: the Hive of each of FUNCTIONS it has, or the error that stopped
    it; the value of each name, as text, or None where it can't be compared; the names its code
    reads; the error that stopped its files, if one did; and, by its name, each value of its
    Table reference that its logic changes and another file imports."""

    hive: dict[str, str | BaseException]
    values: dict[str, str | None]
    reads: set[str]
    stopped: BaseException | None = None
    values_the_logic_changes: dict[str, _ReferenceValue] = {}


class Change(NamedTuple):
    """One thing a table, or a Building block by its path, gives otherwise in its new file:
    which of them, which function or name, what to say of it, and the step that mends it, with
    no full stop, where it has one of its own."""

    table: str
    part: str
    said: str
    step: str = ""


class TablesChanged(Exception):  # noqa: N818 - it says what happened
    """Raised to put the Project back when a table gives something else than it gave."""

    def __init__(self, changes: list[Change], made_from: dict[str, list[str]]) -> None:
        super().__init__("; ".join(change.said for change in changes))
        self.changes = changes
        self.made_from = made_from  # each table's old files, by its name


# --- As a new process finds the Project -------------------------------------------------------


@contextlib.contextmanager
def as_a_new_process(root: Path) -> Iterator[None]:
    """Run the block as a new process would find the Project at `root`, its warehouse closed.
    Each module of the Project is read from disk again, and what the block loads from it, adds
    to Python's path or the environment, or moves to is gone after, so nothing one file sets up
    hides that another needs it. The notebook's own modules are put back. Libraries stay
    loaded, since some can't be loaded twice."""
    names_before = set(sys.modules)
    own = {name: sys.modules[name] for name in _loaded_from([str(root)])}
    if "warehouse" in sys.modules:
        own["warehouse"] = sys.modules["warehouse"]
    for name in own:
        del sys.modules[name]
    path_before, folder_before, environ_before = list(sys.path), Path.cwd(), dict(os.environ)
    # A file changed twice in a second can match the one Python compiled, so none is used.
    compiled_before = sys.pycache_prefix, sys.dont_write_bytecode
    sys.pycache_prefix, sys.dont_write_bytecode = "no compiled files are read here", True
    importlib.invalidate_caches()
    sys.path.insert(0, str(root))
    sys.modules["warehouse"] = _closed_warehouse(root)
    try:
        # Nor has it seen a table, such as one an Upgrade that stopped built, take its folder.
        with load_limits_switched_off(), _with_names(core_tables, {"_FOLDERS": {}}):
            yield
    finally:
        os.chdir(folder_before)
        os.environ.clear()
        os.environ.update(environ_before)
        added = [folder for folder in sys.path if folder not in path_before]
        sys.path[:] = path_before
        sys.pycache_prefix, sys.dont_write_bytecode = compiled_before
        sys.modules.pop("warehouse", None)
        for name in _loaded_from([str(root), *added]):
            if name not in names_before or name in own:
                del sys.modules[name]
        sys.modules.update(own)


def _loaded_from(folders: list[str]) -> list[str]:
    """Each module Python has loaded from a file in these folders, but for the program being
    run, the Toolbox itself and installed libraries, which a Project's folder may hold too."""
    inside = tuple(_as_a_start(folder) for folder in folders)
    found = []
    for name, module in list(sys.modules.items()):
        if name in ("__main__", "warehouse") or name.split(".")[0] == __package__:
            continue
        names = getattr(module, "__dict__", {})
        for place in [names.get("__file__"), *(names.get("__path__") or [])]:
            is_a_library = (not isinstance(place, str) or "site-packages" in place
                            or place.startswith((sys.prefix, sys.base_prefix)))
            if not is_a_library and _as_a_start(place).startswith(inside):
                found.append(name)
                break
    return found


def _as_a_start(place: str) -> str:
    """A path as every path inside it starts, however each is written."""
    return os.path.normcase(os.path.abspath(place)) + os.sep


def _closed_warehouse(root: Path) -> ModuleType:
    """What stands for the Project's warehouse.py, whose text is read and never run: its
    connect, query and execute refuse, as does each other function of yours, and a constant or
    a library it imports is itself."""
    closed = ModuleType("warehouse")
    names: dict[str, object] = dict.fromkeys(("connect", "query", "execute"),
                                             refuse_upgrade_send)
    try:
        body = ast.parse((root / "warehouse.py").read_bytes()).body
    except (OSError, SyntaxError, ValueError):
        body = []
    for node in body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = _libraries_imported(node) | names
            continue
        value: object = refuse_upgrade_send
        assignment = upgrade_tables.one_assignment(node)
        if assignment is not None:
            with contextlib.suppress(TypeError, ValueError):
                value = ast.literal_eval(assignment[1])
        for name in upgrade_tables.bound_names(node):
            if name not in ("connect", "query", "execute"):
                names[name] = value
    vars(closed).update(names)
    setattr(closed, WAREHOUSE_IS_CLOSED, True)
    return closed


def _libraries_imported(node: ast.Import | ast.ImportFrom) -> dict[str, object]:
    """What an import in warehouse.py gives, of the libraries Python has loaded already."""
    given: dict[str, object] = {}
    for alias in node.names:
        if isinstance(node, ast.Import):
            module = alias.name if alias.asname else alias.name.split(".")[0]
            found = sys.modules.get(module)
        else:
            found = getattr(sys.modules.get(node.module or ""), alias.name, None)
        if found is not None:
            given[alias.asname or alias.name.split(".")[0]] = found
    return given


# --- What a table gives -----------------------------------------------------------------------


@contextlib.contextmanager
def _held_still(day: datetime.date) -> Iterator[None]:
    """Build with nothing that moves of itself, and without a Warning: the user saw each when
    the code first ran."""
    with warnings.catch_warnings(), stand_ins(), as_of(day):
        warnings.simplefilter("ignore")
        yield


@contextlib.contextmanager
def _with_names(module: ModuleType, names: dict[str, object]) -> Iterator[None]:
    """Give a module these names while the block runs, then its own again."""
    before = {name: vars(module)[name] for name in names if name in vars(module)}
    vars(module).update(names)
    try:
        yield
    finally:
        for name in names:
            del vars(module)[name]
        vars(module).update(before)


@contextlib.contextmanager
def _toolbox_of_8(root: Path) -> Iterator[None]:
    """Give the old files what 8.x's Toolbox gave them where 9's own won't do: its star import,
    without the names 9 added, and project.load and project.table_reference over 8.x's layout,
    as no table has its new file yet."""
    from . import project  # it imports what imports this file

    # Each wraps 9's own, so a name of yours for one has the same value in both layouts.
    @functools.wraps(project.load)
    def load(name: str) -> table_logic.TableLogic:
        return table_logic.load(name, root)

    @functools.wraps(project.table_reference)
    def table_reference(name: str) -> object:
        table = split_table_name(name)[1]
        line = f"from references.{project_files.table_stem(name)} import {table}"
        return table_logic.run_logic(root, line, "upgrade")[table]

    names = list(upgrade_tables.names_given(upgrade_tables.TOOLBOX, root))
    with (_with_names(sys.modules[__package__], {"__all__": names}),
          _with_names(project, {"load": load, "table_reference": table_reference})):
        yield


def given_before(root: Path, day: datetime.date) -> dict[str, TableGiven]:
    """What each table of the 8.x Project at `root` gives, by its name, on one day, its Table
    reference and its logic cell each run on its own, as 8.x's project.load ran them; and what
    each Building block, and each file of yours in references/, gives, by its path. A Table
    notebook whose Table reference 9 can't carry is there by its path, with only what stopped
    it, if anything did: to_9 says what becomes of it."""
    given = {}
    references = upgrade_tables.read_references(root)
    for stem, name in references.names.items():
        with as_a_new_process(root), _toolbox_of_8(root), _held_still(day):
            given[name] = _given_in_8(root, stem, name)
    for stem in references.not_carried:
        notebook = project_files.table_notebook(stem)
        if (root / notebook).is_file():
            with as_a_new_process(root), _toolbox_of_8(root), _held_still(day):
                stopped = _what_stops_loading(root, project_files.table_name_of_stem(stem))
            given[notebook] = TableGiven({}, {}, set(), stopped)
    blocks = [path for path in project_files.table_references(root)
              if path.stem not in references.names | references.not_carried]
    blocks += project_files.files_under(root / project_files.BUILDING_BLOCK.folder, "*.py")
    for path in blocks:
        block = path.relative_to(root).as_posix()
        with as_a_new_process(root), _toolbox_of_8(root), _held_still(day):
            given[block] = _given_by_block(root, block)
    return given


def _what_stops_loading(root: Path, name: str) -> BaseException | None:
    """What stops 8.x's project.load from reading a table's logic, such as a logic cell nobody
    filled in; None where it reads it."""
    try:
        table_logic.load(name, root)
    except (Exception, SystemExit) as error:  # noqa: BLE001 - it may be the user's own
        return error
    return None


def _given_by_block(root: Path, block: str) -> TableGiven:
    """What a Building block gives whatever imports it: its own names, not the tables and
    Toolbox names it hands on."""
    module = block.removesuffix(".py").replace("/", ".")
    try:
        table_logic.run_logic(root, f"import {module}", "upgrade")
        held = vars(sys.modules[module])
    except (Exception, SystemExit) as error:  # noqa: BLE001 - the driver says it
        return TableGiven({}, {}, set(), error)
    return TableGiven({}, _values_given(module, held, root), set())


def _values_given(module: str, held: dict[str, object], root: Path) -> dict[str, str | None]:
    """The value of each name another file may import from a Table reference or a Building
    block, None where it can't be compared. A table or a Toolbox name it hands on is another
    file's."""
    handed_on = (f"from {__package__}", "from references", "from tables", "import references")
    values: dict[str, str | None] = {}
    for name, line in upgrade_tables.names_given(module, root).items():
        # 9 has no Seed, and writes each Script tag of TAGS on a line of its own.
        if name in held and name not in ("SEED", "TAGS") and (
                line == f"from {module} import {name}" or not line.startswith(handed_on)):
            values[name] = value_text(held[name])
    return values


def _given_in_8(root: Path, stem: str, name: str) -> TableGiven:
    """What one table's old files give, its values under the names its new file will hold."""
    module, table = f"references.{stem}", split_table_name(name)[1]
    notebook = root / project_files.table_notebook(stem)
    logic: dict[str, object] = {}
    source = ""
    try:
        table_logic.run_logic(root, f"import {module}", "upgrade")
        reference = vars(sys.modules[module])
        # Another file may import what the reference holds. The logic reads its own names.
        in_reference = _values_given(module, reference, root)
        in_reference[table] = value_text(reference[table])
        if notebook.is_file():
            source = _logic_or_nothing(notebook, root)
            logic = table_logic.run_logic(root, source, f"{project_files.LOGIC_OF}{name}")
    # Whatever stops the table's files, it stopped them before this Upgrade.
    except (Exception, SystemExit) as error:  # noqa: BLE001
        return TableGiven({}, {}, set(), error)
    reads = upgrade_tables.names_read(source, name) - {"TAGS"} if source else set()
    in_scope = _PYTHONS_OWN | logic
    in_logic = {each: value_text(in_scope[each]) for each in reads if each in in_scope}
    changed_by_the_logic = {}
    for each in sorted(in_reference.keys() & in_logic.keys()):
        if in_reference[each] != in_logic[each]:
            read_by = _files_that_import(root, stem, each)
            if read_by:
                changed_by_the_logic[each] = _ReferenceValue(in_reference[each], read_by)
    return TableGiven(_hive_given(logic), in_reference | in_logic, reads,
                      values_the_logic_changes=changed_by_the_logic)


def _files_that_import(root: Path, stem: str, name: str) -> list[str]:
    """Each file that imports `name` from references/<stem>.py, but for the tables' notebooks: a
    table's own values say what it reads."""
    found = []
    for path in upgrades.files_in_use(root):
        relative = path.relative_to(root).as_posix()
        if relative.startswith("tables/") or relative == project_files.REFERENCE.shown(stem):
            continue
        texts = [text for _, kind, text in upgrades.texts_of(path) if kind == "code"]
        if upgrade_tables.imports_from_reference(texts, upgrades.module_of(relative), root,
                                                 stem, name):
            found.append(relative)
    return found


def _logic_or_nothing(notebook: Path, root: Path) -> str:
    """A Table notebook's logic cell, as 8.x's project.load ran it, or nothing for one 8.x
    couldn't run either: only its Table reference is carried then, so only that is compared."""
    try:
        return upgrade_tables.logic_cell_text(notebook, root)
    except upgrade_tables.CannotCarry as stop:
        if stop.was_broken:
            return ""
        raise


def given_after(root: Path, name: str, day: datetime.date, before: TableGiven,
                columns_alone: dict[str, str]) -> TableGiven:
    """What a table's new file gives, or a Building block's by its path, with the names whose
    values its old files gave. One that stops only as a table it reads asks the closed
    warehouse as it is imported, where its old files read only that table's reference, is built
    again with `columns_alone` in the place of each such table's file: its text without its
    logic, by its name."""
    after = _given_by_new_file(root, name, day, before)
    if before.stopped is not None or not columns_alone or not uses_the_warehouse(after.stopped):
        return after
    with _files_holding(root, columns_alone):
        again = _given_by_new_file(root, name, day, before)
    if uses_the_warehouse(again.stopped) or _needs_the_logic_of(columns_alone, again.stopped):
        return after
    # A function that asked the warehouse in 8.x too may call the logic that isn't there.
    hive = {function: given for function, given in again.hive.items()
            if not uses_the_warehouse(before.hive.get(function))}
    return again._replace(hive=hive)


@contextlib.contextmanager
def _files_holding(root: Path, texts: dict[str, str]) -> Iterator[None]:
    """Have each of these tables' files hold its text while the block runs, then its own
    again."""
    from . import project

    own = {name: (root / project.table_file_path(name)).read_bytes() for name in texts}
    try:
        for name, text in texts.items():
            (root / project.table_file_path(name)).write_bytes(text.encode("utf-8"))
        yield
    finally:
        for name, content in own.items():
            (root / project.table_file_path(name)).write_bytes(content)


def _needs_the_logic_of(tables: Iterable[str], error: BaseException | None) -> bool:
    """Whether an error is a name of one of these tables' logic that isn't in its file."""
    if isinstance(error, ImportError):
        missing_from = error.name
    else:
        missing_from = getattr(getattr(error, "obj", None), "__name__", None)
    return missing_from in map(upgrade_tables.table_module, tables)


def _given_by_new_file(root: Path, name: str, day: datetime.date,
                       before: TableGiven) -> TableGiven:
    """What a table's new file gives, or a Building block's by its path, imported as a new
    process imports it."""
    from . import project

    with as_a_new_process(root), _held_still(day):
        if name.endswith(".py"):
            return _given_by_block(root, name)
        file = root / project.table_file_path(name)
        try:
            project.Project(root).table(name)
            names = vars(sys.modules[upgrade_tables.table_module(name)])
        except (Exception, SystemExit) as error:  # noqa: BLE001 - the driver says it
            return TableGiven({}, {}, set(), error)
        in_scope = _PYTHONS_OWN | names
        values = {each: value_text(in_scope[each]) for each in before.values
                  if each in in_scope}
        reads = upgrade_tables.names_read(file.read_text(encoding="utf-8-sig"), file.name)
        return TableGiven(_hive_given(names), values, reads)


def _hive_given(names: dict[str, object]) -> dict[str, str | BaseException]:
    """The Hive each of FUNCTIONS gives, of those a table's code holds, or what stopped it."""
    given: dict[str, str | BaseException] = {}
    for function in FUNCTIONS:
        if callable(names.get(function)):
            try:
                given[function] = "\n;\n".join(
                    _statement_text(each) for each in items_of(names[function]()))
            # The user's own function may raise anything: what_changed compares what stopped it.
            except (Exception, SystemExit) as error:  # noqa: BLE001
                given[function] = error
    return given


def _statement_text(given: object) -> str:
    """One Statement of a table, with each Hivevar's value in its place, or a Python step's
    function, what it reads and what it writes, wherever the function is defined."""
    kind = kinds.kind(given)
    if kind == kinds.PYTHON:
        reads = [f"{table._name}.{column}" for table, column in given._reads]
        rows = "" if given._rows is None else _statement_text(given._rows)
        return f"{given._name}() reads {reads}, writes {given._writes._name}\n{rows}"
    if kind in (None, kinds.SETTINGS):
        return repr(given) if kind is None else to_hive(given)
    return with_hivevar_values(given, to_hive(given))


def _module_in_both(name: str) -> str:
    """A module's name as both layouts share it: mart.job_day for logic of mart.job_day,
    references.mart__job_day and tables.mart.job_day, and for each with MART in place of
    mart."""
    from . import project

    for start in (project_files.LOGIC_OF, "references.", "tables."):
        if name.startswith(start):
            return project.in_small_letters(name.removeprefix(start).replace("__", "."))
    return name


def value_text(value: object) -> str | None:
    """A value as text two builds of it share, or None for one that has no such text. A
    function or a class is where it is defined, under the name its module has in 9."""
    try:
        return _text_of(value)
    # A value of the user's own class may raise as it is read: then it isn't compared.
    except Exception:  # noqa: BLE001
        return None


def _text_of(value: object) -> str | None:
    if isinstance(value, Table):
        return _table_text(value)
    if kinds.kind(value) is not None:
        return _statement_text(value)
    if isinstance(value, str):
        return repr(_module_in_both(value))
    if isinstance(value, (set, frozenset)) and _is_plain(value):
        return f"a set of {sorted(repr(each) for each in value)}"
    module, name = getattr(value, "__module__", None), getattr(value, "__qualname__", None)
    if isinstance(module, str) and isinstance(name, str):
        return f"{name} of {_module_in_both(module)}"
    return repr(value) if _is_plain(value) else None


def _table_text(table: Table) -> str | None:
    """A table's settings, one to a line, or None for a Derived table, whose Statement shows in
    the Hive that reads it."""
    settings = {name: each for name, each in vars(table).items() if name != "_logic"}
    if not _is_plain(settings):
        return None
    lines = [f"{name.lstrip('_')}={each!r}" for name, each in settings.items()]
    return "\n".join([f"the table {table._name}", *lines])


def _is_plain(value: object, depth: int = 0) -> bool:
    """Whether a value is text, a number, a date or the like, or holds nothing but such."""
    if depth > 20:  # a list that holds itself
        return False
    if isinstance(value, dict):
        return all(_is_plain(each, depth + 1) for each in [*value, *value.values()])
    if isinstance(value, (list, tuple, set, frozenset)):
        return all(_is_plain(each, depth + 1) for each in value)
    return isinstance(value, _PLAIN)


# --- What changed -----------------------------------------------------------------------------


def what_changed(name: str, before: TableGiven, after: TableGiven) -> list[Change]:
    """Each thing the table's new file gives otherwise than its old ones did. A function its old
    files couldn't build is no change: lines_not_compared says it."""
    changes = []
    for function in FUNCTIONS:
        old, new = before.hive.get(function), after.hive.get(function)
        if old == new or (isinstance(old, BaseException) and not is_the_upgrades(old, new)):
            continue
        shown = f"{possessive(name)} {function}()"
        if old is None:
            said = f"{shown} is there now, and its old files had none"
        elif new is None:
            first_line, _ = _lines_apart(old, "")
            said = f"{shown} is gone, which gave `{first_line}`"
        elif isinstance(new, BaseException):
            said = f"{shown} no longer builds: {error_line(new)}"
        else:
            before_line, after_line = _lines_apart(old, new)
            said = f"{shown} gave `{before_line}`, and now gives `{after_line}`"
        changes.append(Change(name, function, said))
    return (changes + _changed_values(name, before, after)
            + _changes_for_other_files(name, before, after))


def _changed_values(name: str, before: TableGiven, after: TableGiven) -> list[Change]:
    """Each name of the old files that is gone, or whose value is another one now. A value with
    no text on either side, as an imported module's, can't be told apart, so it isn't here."""
    changes = []
    for each, old in sorted(before.values.items()):
        if each not in after.values:
            if each in after.reads - set(upgrade_tables.NAMES_TAKEN_OUT) or (
                    each not in before.reads):
                changes.append(Change(name, each, f"in {name}, {each} is gone"))
        elif old != after.values[each]:
            was, now = _values_apart(old, after.values[each])
            step = ""
            if each in _PYTHONS_OWN and old == value_text(_PYTHONS_OWN[each]):
                step = (f"Give your own {each} another name wherever it is used, since the "
                        f"logic of {name} reads Python's {each}")
            changes.append(Change(
                name, each, f"in {name}, {each} was {was} and is now {now}", step))
    return changes


def _changes_for_other_files(name: str, before: TableGiven, after: TableGiven) -> list[Change]:
    """Each value that other files import from the table's reference and that is now the one its
    logic made of it, as both are in one file."""
    stem = project_files.table_stem(name)
    changes = []
    for each, (text, read_by) in before.values_the_logic_changes.items():
        if each not in after.values or after.values[each] == text:
            continue
        was, now = _values_apart(text, after.values[each])
        said = (f"{each} was {was} for {in_words(read_by)}, which "
                f"{singular_or_plural(len(read_by), 'imports', 'import')} it from "
                f"{project_files.REFERENCE.shown(stem)}, and is now {now}, as the logic of "
                f"{name} changes it")
        step = (f"Rename {each} in the # logic cell of {project_files.table_notebook(stem)}, "
                f"everywhere it is used there: for an import, write `import {each} as "
                f"LOGIC_{each}`")
        if text is not None and text.startswith(("[", "{", "a set of ")):
            step += (f", and below it `LOGIC_{each} = LOGIC_{each}.copy()`, so the logic "
                     "changes a copy alone")
        changes.append(Change(name, each, said, step))
    return changes


def _values_apart(old: str | None, new: str | None) -> tuple[str, str]:
    """What a name's value was and what it is now, each the first line they differ in."""
    lines = _lines_apart(old or "", new or "")
    not_compared = "a value the Upgrade can't compare"
    was, now = [not_compared if text is None else f"`{line}`"
                for text, line in zip((old, new), lines, strict=True)]
    return was, now


def is_the_upgrades(old: BaseException | None, new: object) -> bool:
    """Whether what stops the new file, `new`, is the Upgrade's doing, given what stopped the
    old one, None for nothing: the old one worked in 8.x."""
    if not isinstance(new, BaseException) or uses_the_warehouse(new):
        return False
    return not was_broken(old)


def was_broken(old: BaseException | None) -> bool:
    """Whether what stopped a table's old files, or a Building block's, stopped them in 8.x too:
    not a name 9 took out of the Toolbox, nor the closed warehouse, nor what the Upgrade alone
    can't read."""
    if old is None or uses_the_warehouse(old):
        return False
    if isinstance(old, upgrade_tables.CannotCarry):
        return old.was_broken
    module = getattr(old, "obj", None)
    missing = old.name if isinstance(old, ImportError) else getattr(module, "__name__", "")
    is_the_toolboxs = isinstance(old, ImportError) or isinstance(module, ModuleType)
    return not (is_the_toolboxs and str(missing).split(".")[0] == __package__)


def never_built(given: TableGiven) -> bool:
    """Whether a table's create() and its write() both stopped in 8.x too, so it was never made
    or written: what stopped each isn't the closed warehouse."""
    stops = [given.hive.get(function) for function in ("create", "write")]
    return all(isinstance(stop, BaseException) and was_broken(stop) for stop in stops)


def _lines_apart(old: str, new: str) -> tuple[str, str]:
    """The first line two texts differ in, as each has it."""
    pairs = itertools.zip_longest(old.split("\n"), new.split("\n"), fillvalue="")
    for before, after in pairs:
        if before != after:
            break
    return shortened(before.strip(), _LONGEST_SHOWN), shortened(after.strip(), _LONGEST_SHOWN)


def error_line(error: BaseException) -> str:
    """An error on one line, after its type, such as "FileNotFoundError: ...", with no full
    stop, as it stands inside a sentence."""
    return f"{type(error).__name__}: {one_line_message(error).rstrip('.')}"


def uses_the_warehouse(error: str | BaseException | None) -> bool:
    """Whether what a file or a function gave is an error, and it, or the one it came from, is
    the closed warehouse refusing."""
    while isinstance(error, BaseException):
        traceback = error.__traceback__
        while traceback is not None:
            if traceback.tb_frame.f_code is refuse_upgrade_send.__code__:
                return True
            traceback = traceback.tb_next
        error = error.__cause__ or error.__context__
    return False


def call_that_prints_hive(name: str) -> str:
    """The call that shows a table's Hive, for a cell of admin/workbench.ipynb."""
    return f'print(project.table("{name}").hive())'


def lines_of_moving_values(name: str, moving: set[tuple[str, str]]) -> list[str]:
    """What to say of each value of a table's file that couldn't be compared, as it is another
    each time. There is nothing to do about one: a function that writes it is said apart."""
    return [f"{possessive(name)} {part} wasn't compared with what it was before, since it "
            "changes by itself, as the time of day does"
            for table, part in sorted(moving) if table == name and part not in FUNCTIONS]


def lines_not_compared(name: str, before: TableGiven, after: TableGiven,
                       moving: set[tuple[str, str]]) -> list[str]:
    """What to do about each function whose Hive couldn't be compared, and why."""
    lines = []
    for function in FUNCTIONS:
        old, new = before.hive.get(function), after.hive.get(function)
        shown = f"{possessive(name)} {function}()"
        look = f"Read its Hive once: {call_that_prints_hive(name)}."
        if (name, function) in moving:
            lines.append(f"{shown} wasn't compared with what it gave before, since it changes "
                         f"by itself, as the time of day does. {look}")
        elif uses_the_warehouse(old):
            lines.append(f"{shown} wasn't compared with what it gave before, since building it "
                         f"uses the warehouse, which an Upgrade keeps closed. {look}")
        elif isinstance(old, BaseException) and is_the_upgrades(old, new):
            continue  # what_changed says it
        elif isinstance(old, BaseException) and isinstance(new, BaseException):
            lines.append(f"{shown} didn't build before the Upgrade either, so it is yours to "
                         f"fix. {error_line(new)}")
        elif isinstance(old, BaseException):
            lines.append(f"{shown} wasn't compared with what it gave before, since its old "
                         f"files didn't build it: {error_line(old)}. {look}")
    return lines


def moving_parts(changes: list[Change], first: dict[str, TableGiven],
                 again: dict[str, TableGiven]) -> set[tuple[str, str]]:
    """The parts of these changes that the old files alone give otherwise from one build to the
    next, by their table and name."""
    moving = set()
    for change in changes:
        old, new = first[change.table], again[change.table]
        if any(one.get(change.part) != other.get(change.part) for one, other in (
                (old.hive, new.hive), (old.values, new.values),
                (old.values_the_logic_changes, new.values_the_logic_changes))):
            moving.add((change.table, change.part))
    return moving


def refuse_changes(changed: TablesChanged, moving: set[tuple[str, str]], root: Path
                   ) -> NoReturn:
    """Stop the Upgrade, naming each table that would give something else, the first line that
    differs, and the files to look in. What moves of itself is left out."""
    changes = [change for change in changed.changes
               if (change.table, change.part) not in moving]
    said = [change.said for change in changes[:_MOST_SHOWN]]
    if len(changes) > _MOST_SHOWN:
        said.append(f"and {len(changes) - _MOST_SHOWN} more")
    own_steps = dict.fromkeys(change.step for change in changes if change.step)
    steps = [f"{step}." for step in own_steps]
    # A change with no step of its own: a name the merge gave another meaning.
    tables = dict.fromkeys(change.table for change in changes if not change.step)
    files: list[str] = []
    for name in tables:
        files += changed.made_from[name]
    if files:
        steps.append(f"Look in {in_words(files)} for a name above that is given twice, such "
                     "as by a constant and an import, or by two star imports. Leave only the "
                     "last, the one it stands for now.")
    if any("__file__" in project_files.file_text(root / file) for file in files):
        steps.append("A value worked out from __file__ changes as its file moves to tables/: "
                     "work it out in a file in building_blocks/, which stays where it is, and "
                     "import it.")
    refuse(
        what="project.upgrade() stopped, since your code would give something else in Toolbox "
        f"9 than it gives now: {'; '.join(said)}.",
        why="The Upgrade builds each table from its old files and from its new one, and "
        "compares the two, so no table starts to write other rows. The Project is as it was "
        "before this call.",
        fix=f"{' '.join(steps)} Then run project.upgrade() again. If that doesn't mend it, "
        "copy your earlier sqlglot_composer folder back in: the Project still runs on it.",
        error=ValueError)
