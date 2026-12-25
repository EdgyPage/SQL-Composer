"""Carry each Scheduled run into 9 with its code as it was, but for imports from references/.

older_calls.py holds the calls a run made in 8.x, so nothing else in it needs to change: a run
the Upgrade can't read still runs as it did. The references/ folder does go, so each import from
it becomes one from tables/ that gives the same names. What else names a file that moved, or a
name 9 lacks, gets a box in the checklist with its file and line, and the file stays as it is.
"""

from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from . import upgrade_tables, upgrades
from .notebooks import read_cells_if_readable
from .project_files import REFERENCE, SCHEDULED_RUN, files_under, is_database_module
from .project_shared import one_line_message
from .sql_builder.core.shared import counted, in_words, python_literal

_TOOLBOX = "sqlglot_composer"
_REFERENCES = REFERENCE.folder
# The tag papermill gives the cell it puts the values passed in into, and its own metadata.
_PASSED_IN = "injected-parameters"
_PAPERMILL = "papermill"
# A name a Template leaves to fill in, such as <SAVED_TABLE>.
_TO_FILL_IN = re.compile(r"<[A-Z][A-Z_0-9]*>")
# What a text says when it names references/ as a folder or a module.
_NAMES_REFERENCES = re.compile(r"(?:^|[/\\])references(?=[/\\.]|$)")
# A call to the Project's connect, before which no table's file can ask the warehouse.
_CONNECTS = re.compile(r"^\s*(?:\w+\.)?connect\(", re.MULTILINE)
# What the star import of the Toolbox gives in 9 and didn't in 8.10: each takes the place of a
# name of the user's imported above it.
_STAR_GIVES_NOW = frozenset({
    "Project", "SQLBuilder", "SavedTable", "as_day", "as_of", "check_columns", "days_between",
    "earliest_partition", "run_log", "script_tag_answers", "script_tag_function", "today_in"})
# The names 9 took out of the Toolbox, and what takes the place of each.
_TAKEN_OUT = {
    "export_hive": "import it by name, as in `from sqlglot_composer import export_hive`: the "
    "star import no longer gives it",
    "seed_copy": "it is refused when called: a Scheduled run writes a table's past days",
    "write_table_reference": "it is refused when called: `onboarding.add_table(...)` adds a "
    "table you read",
}
_NOT_READ = ("the Upgrade couldn't read this as Python, so it left it as it is. Change by "
             "hand any import from references/ in it, as in `from tables.ops.jobs import jobs`")
_NEVER_FILLED_IN = ("this was never filled in, as its {name} says, so the Upgrade left it as "
                    "it is. Delete it, or make it again with project.new_scheduled_run(...)")


class Moved(NamedTuple):
    """Where the step to 9 puts what a run may name: each table by its old file's name, such as
    mart_dev__job_days; each new table file's text, by its path; the new path of each file that
    keeps its contents; each file it archives; and each table that already couldn't be
    imported."""

    tables: dict[str, str]
    table_texts: dict[str, str]
    carried: dict[str, str]
    archived: list[str]
    broken: set[str]


class _Code(NamedTuple):
    """A cell's code by its number, or a .py file's whole code, with None. `tree` is None where
    Python can't read it, even with what Jupyter runs itself left out."""

    number: int | None
    text: str
    tree: ast.Module | None

    @property
    def nodes(self) -> list[ast.AST]:
        """Each piece of the code, as ast.walk gives them; none where Python can't read it."""
        return [] if self.tree is None else list(ast.walk(self.tree))

    @property
    def statements(self) -> list[ast.stmt]:
        """Each statement at the code's top; none where Python can't read it."""
        return [] if self.tree is None else self.tree.body


class _RunFile(NamedTuple):
    """A run's notebook, or a Python file beside one: its path in the Project, its code and the
    encoding it is written in."""

    relative: str
    code: list[_Code]
    encoding: str


# --- Reading a file ---------------------------------------------------------------------------


def _is_saved_output(path: Path) -> bool:
    """Whether a notebook is one papermill saved, a record of a past run. The run's own
    notebook never is, even where papermill saves over it."""
    if path.suffix != ".ipynb" or path.stem == path.parent.name:
        return False
    try:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        if _PAPERMILL in notebook.get("metadata", {}):
            return True
        return any(_PASSED_IN in cell.get("metadata", {}).get("tags", [])
                   for cell in notebook.get("cells", []))
    except (ValueError, TypeError, AttributeError):  # not a notebook Jupyter wrote
        return False


def _tree_of(text: str) -> ast.Module | None:
    try:
        return ast.parse(upgrades.without_magics(text))
    except (SyntaxError, ValueError):
        return None


def _run_file(path: Path, relative: str) -> _RunFile | None:
    """A file's code, or None where it isn't text Python or Jupyter could read."""
    if path.suffix == ".ipynb":
        cells = read_cells_if_readable(path)
        if cells is None:
            return None
        code = [_Code(number, text, _tree_of(text))
                for number, (kind, text) in enumerate(cells, start=1) if kind == "code"]
        return _RunFile(relative, code, "utf-8")
    data = path.read_bytes()
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        text = data.decode(encoding)
    except (SyntaxError, UnicodeDecodeError):
        return None
    return _RunFile(relative, [_Code(None, text, _tree_of(text))], encoding)


def _names_bound_by(statement: ast.stmt) -> set[str]:
    """Each name a statement gives a meaning where it stands: a function's name alone, and not
    the names inside it."""
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {statement.name}
    bound = {upgrade_tables.binding_name(node) for node in ast.walk(statement)}
    return {name for name in bound if name is not None}


def _names_at_the_top(tree: ast.Module) -> set[str]:
    return set().union(*map(_names_bound_by, tree.body))


def _is_a_file_of_yours(module: str, moved: Moved, root: Path) -> bool:
    """Whether references.<module> is a Python file the user keeps there, which stays."""
    reference = root / REFERENCE.shown(module)
    return (module not in moved.tables and reference.is_file()
            and not is_database_module(reference))


# --- An import from references/ ---------------------------------------------------------------


def _names_given_by_star(stem: str, moved: Moved, root: Path) -> list[str]:
    """What `from references.ops__jobs import *` gave that the table's new file still has. A
    star import of that file would give its logic's names too, over the run's own."""
    old = ast.parse((root / REFERENCE.shown(stem)).read_text(encoding="utf-8-sig"))
    database, table = moved.tables[stem].split(".", 1)
    new = ast.parse(moved.table_texts[f"tables/{database}/{table}.py"])
    still_there = _names_at_the_top(new)
    return [name for name in sorted(_names_at_the_top(old))
            if name in still_there and name != "*" and not name.startswith("_")]


def _tables_named(database: str, words: set[str], moved: Moved) -> list[str]:
    """The tables of a Database that the code's `words` name: all a star import of it has to
    give, so a table nothing reads isn't imported."""
    in_database = [name.split(".", 1)[1] for name in moved.tables.values()
                   if name.split(".", 1)[0] == database]
    return [table for table in in_database if table in words]


def _module_import(module: str, local: str, moved: Moved, root: Path) -> str | None:
    """What gives `local` what the module references.<module> was: a table's file, or a
    Database's tables. None for a file of the user's own, which stays."""
    if module in moved.tables:
        return f"import tables.{moved.tables[module]} as {local}"
    reference = root / REFERENCE.shown(module)
    if reference.is_file() and is_database_module(reference):
        # An underscore keeps the name out of what a setup file gives with a star import.
        return ("from sqlglot_composer import project as _project; "
                f"{local} = _project.database_tables({python_literal(module)})")
    return None


def _from_module(node: ast.ImportFrom, words: set[str], moved: Moved, root: Path
                 ) -> list[str] | None:
    """The imports in place of `from references.<module> import ...`, or None where there is
    nothing in 9 to import."""
    module = node.module.removeprefix(f"{_REFERENCES}.")
    is_star = node.names[0].name == "*"
    if _is_a_file_of_yours(module, moved, root):
        return None
    if module in moved.tables:
        given = ", ".join(ast.unparse(alias) for alias in node.names)
        if is_star:
            given = ", ".join(_names_given_by_star(module, moved, root))
        return [f"from tables.{moved.tables[module]} import {given}"]
    tables = [(alias.name, ast.unparse(alias)) for alias in node.names]
    if is_star:
        tables = [(table, table) for table in _tables_named(module, words, moved)]
    if not all(f"{module}.{table}" in moved.tables.values() for table, _ in tables):
        return None
    return [f"from tables.{module}.{table} import {given}" for table, given in tables]


def _in_place_of(node: ast.Import | ast.ImportFrom, words: set[str], moved: Moved, root: Path
                 ) -> str:
    """The code to write in place of an import, on the one line it may share with other code;
    the import as it is when it needs no change, or can't have one."""
    kept = ast.unparse(node)
    if isinstance(node, ast.ImportFrom):
        if node.level or not node.module:
            return kept
        if node.module.startswith(f"{_REFERENCES}."):
            imports = _from_module(node, words, moved, root)
            return kept if imports is None else "; ".join(imports) or "pass"
        if node.module != _REFERENCES:
            return kept
        modules = [(alias.name, alias.asname or alias.name) for alias in node.names]
        as_it_is = [f"from {_REFERENCES} import {ast.unparse(alias)}" for alias in node.names]
    else:
        # `import references.ops__jobs` alone gives the name references, which nothing in 9 can.
        modules = [(alias.name.removeprefix(f"{_REFERENCES}."), alias.asname or "")
                   if alias.name.startswith(f"{_REFERENCES}.") else ("", "")
                   for alias in node.names]
        as_it_is = [f"import {ast.unparse(alias)}" for alias in node.names]
    written = []
    for (module, local), same in zip(modules, as_it_is, strict=True):
        given = _module_import(module, local, moved, root) if module and local else None
        written.append(given or same)
    if written == as_it_is:
        return kept
    return "; ".join(written)


def _with_new_imports(file: _RunFile, words: set[str], moved: Moved, root: Path
                      ) -> dict[int | None, str]:
    """The new text of each cell, or of the file, that imports from references/."""
    changed = {}
    for code in file.code:
        edits = {}
        for node in code.nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                written = _in_place_of(node, words, moved, root)
                if written != ast.unparse(node):
                    edits[node] = written
        if edits:
            changed[code.number] = upgrade_tables.edited_python(code.text, edits)
    return changed


# --- What only the user can change ------------------------------------------------------------


class _Boxes:
    """Finds each line of one file that names something 9 moved or lacks, as (cell, line, what
    to do about it)."""

    def __init__(self, file: _RunFile, moved: Moved, root: Path) -> None:
        self.file = file
        self.moved = moved
        self.root = root
        trees = [code.tree for code in file.code if code.tree is not None]
        self.imports = upgrade_tables.ProjectImports(trees)
        bound = [upgrade_tables.binding_name(node)
                 for node in ast.walk(ast.Module(trees, []))]
        if "project" not in bound:
            # A setup file the notebook runs or imports gives it, if anything does.
            self.imports.modules.add("project")

    def lines(self) -> list[tuple[int | None, int, str]]:
        found: list[tuple[int | None, int, str | None]] = []
        for code in self.file.code:
            for line, text in _texts_that_name_files(code):
                found.append((code.number, line, self._moved_file_in(text, code.text)))
            if code.tree is None:
                found.append((code.number, 1, _why_not_read(code.text)))
                continue
            found += [(code.number, node_line(node), self._what_9_lacks(node))
                      for node in code.nodes]
        found += self._from_star_imports() + self._imports_that_may_stop()
        return [each for each in dict.fromkeys(found) if each[2] is not None]

    def _moved_file_in(self, text: str, code: str) -> str | None:
        """Where a file that `text`, a piece of `code`, names is in 9; None when it names none
        that moved."""
        if _is_a_file_of_yours(text.removeprefix(f"{_REFERENCES}."), self.moved, self.root):
            return None
        for stem, name in self.moved.tables.items():
            if re.search(rf"(?<!\w){re.escape(stem)}(?!\w)", text):
                file = f"tables/{name.replace('.', '/', 1)}"
                hive = f", and its Hive {file}.hql" if f"{file}.hql" in (
                    self.moved.carried.values()) else ""
                return f"{stem} is {file}.py in 9{hive}"
        for old, new in self.moved.carried.items():
            if _names_file(text, code, old):
                return f"{old} is {new} in 9"
        if _NAMES_REFERENCES.search(text):
            return ("9 has no references/: a table's file is tables/<db>/<table>.py, as in "
                    "tables/ops/jobs.py")
        for old in self.moved.archived:
            if _names_file(text, code, old):
                return (f"{old} is in admin/removed/ since the Upgrade. CHANGES.md, under 9.0, "
                        "says what takes its place")
        return None

    def _what_9_lacks(self, node: ast.AST) -> str | None:
        """What to do about an import, or a call on the Project, that has nothing in 9."""
        if isinstance(node, ast.Attribute):
            action = self.imports.action(node)
            if action is not None and not is_kept(action):
                return upgrade_tables.missing_action_mark(action)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if _reads_a_module_named_tables(node):
                return ("in 9 `tables` is the Project's own folder of tables, which hides "
                        "another module of that name. Rename yours, and this import")
            return names_9_lacks(node)
        return None

    def _from_star_imports(self) -> list[tuple[int | None, int, str]]:
        """Each name of the user's that 9's star import takes the place of, and each it no
        longer gives."""
        found = []
        bound: set[str] = set()
        is_after_a_star = False
        for code in self.file.code:
            for statement in code.statements:
                if (isinstance(statement, ast.ImportFrom) and statement.module == _TOOLBOX
                        and statement.names[0].name == "*"):
                    is_after_a_star = True
                    hidden = sorted(bound & _STAR_GIVES_NOW)
                    if hidden:
                        found.append((
                            code.number, statement.lineno,
                            f"9's star import gives {in_words(hidden)} too, in place of your "
                            "own above it. Move this line above the line that gives yours"))
                bound |= _names_bound_by(statement)
                if is_after_a_star:
                    used = [node for node in ast.walk(statement)
                            if isinstance(node, ast.Name) and node.id in _TAKEN_OUT]
                    found += [(code.number, node.lineno, f"{node.id}: {_TAKEN_OUT[node.id]}")
                              for node in used if node.id not in bound]
        return found

    def _imports_that_may_stop(self) -> list[tuple[int | None, int, str | None]]:
        """Each import of a table whose file may not import where its Table reference did, as
        its logic is in the same file in 9 and runs too."""
        found = []
        is_connected = False
        for code in self.file.code:
            connects = _CONNECTS.search(code.text)
            line_of_connect = 0
            if connects is not None:
                line_of_connect = code.text.count("\n", 0, connects.start()) + 1
            for node in code.nodes:
                line = node_line(node)
                is_below = is_connected or 0 < line_of_connect < line
                found.append((code.number, line, self._why_it_may_stop(node, is_below)))
            is_connected = is_connected or connects is not None
        return found

    def _why_it_may_stop(self, node: ast.AST, is_connected: bool) -> str | None:
        """Why the import of a table may stop the run, and what to do about it; None for any
        other code."""
        file = _file_imported(node)
        text = self.moved.table_texts.get(file, "")
        if not text:
            return None
        if isinstance(node, ast.ImportFrom):
            given = _names_at_the_top(ast.parse(text)) | {"*"}
            gone = [alias.name for alias in node.names if alias.name not in given]
            if gone:
                return f"{file} has no {in_words(gone)} in 9. Take it out of this line"
        name = ".".join(Path(file).with_suffix("").parts[1:])
        asks = _asks_the_warehouse(text)
        if asks and not is_connected:
            return (f"{file} may ask the warehouse as it is imported. Move this line below the "
                    "line that calls connect(...)")
        if name not in self.moved.broken:
            return None
        if asks:
            return (f"{file} holds the table's logic too, which the Upgrade couldn't import "
                    "with the warehouse closed. Run this line once, after connect(...), to see "
                    "that it works")
        return (f"{name}'s logic already couldn't be imported before the Upgrade. In 9 it is "
                f"in the table's own file, {file}, so this line stops the run until you mend "
                "it")


def _asks_the_warehouse(text: str) -> bool:
    """Whether a table's file imports from warehouse.py at its top, so it may send Hive as it is
    imported."""
    return "warehouse" in _modules_imported(text)


def node_line(node: ast.AST) -> int:
    """A node's line, or 0 for one with none."""
    return getattr(node, "lineno", 0)


def _file_imported(node: ast.AST) -> str:
    """The Project's file an import of a table reads, such as tables/ops/jobs.py; "" for any
    other code."""
    if isinstance(node, ast.ImportFrom) and node.module:
        return f"{node.module.replace('.', '/')}.py"
    if isinstance(node, ast.Import):
        return f"{node.names[0].name.replace('.', '/')}.py"
    return ""


def _modules_imported(text: str) -> set[str]:
    """Each module a file imports from, or imports, at its top."""
    modules = set()
    for statement in ast.parse(text).body:
        if isinstance(statement, ast.ImportFrom) and statement.module:
            modules.add(statement.module)
        elif isinstance(statement, ast.Import):
            modules.update(alias.name for alias in statement.names)
    return modules


def _reads_a_module_named_tables(node: ast.Import | ast.ImportFrom) -> bool:
    """Whether an import is of a module named tables, and not of a table's file in 9's."""
    if isinstance(node, ast.ImportFrom):
        return node.module == "tables" and not node.level
    return any(alias.name == "tables" for alias in node.names)


def _why_not_read(text: str) -> str:
    left = _TO_FILL_IN.search(text)
    return _NOT_READ if left is None else _NEVER_FILLED_IN.format(name=left[0])


def _names_file(text: str, code: str, path: str) -> bool:
    """Whether a text ends in a file's name, such as ../../admin/sent.csv for admin/sent.csv.
    A name alone, as in root / "admin" / "sent.csv", counts where the code names its folder
    too."""
    folder, name = Path(path).parent.name, Path(path).name
    if re.search(rf"(?<!\w){re.escape(folder)}[/\\]{re.escape(name)}$", text):
        return True
    return text == name and re.search(rf"['\"/\\]{re.escape(folder)}['\"/\\]",
                                      code) is not None


def _texts_that_name_files(code: _Code) -> Iterator[tuple[int, str]]:
    """Each text of the code that may name a file, with its line."""
    if code.tree is not None:
        yield from _strings_and_modules(code.tree)
    yield from _words_python_doesnt_read(code)


def _strings_and_modules(tree: ast.Module) -> Iterator[tuple[int, str]]:
    """Each string but the docstrings, and each module imported, with its line."""
    docstrings = {node.value for node in ast.walk(tree)
                  if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node not in docstrings:
                yield node.lineno, node.value
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield node.lineno, node.module or ""
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name


def _words_python_doesnt_read(code: _Code) -> Iterator[tuple[int, str]]:
    """Each word of a line Jupyter runs itself, or of every line where Python can't read the
    code, with its line; none of a comment's."""
    read: list[str] = []
    if code.tree is not None:
        read = upgrades.without_magics(code.text).split("\n")
    is_other_language = upgrades.is_other_language(code.text)
    for number, line in enumerate(code.text.split("\n"), start=1):
        is_read = number <= len(read) and read[number - 1] == line
        if is_read or line.lstrip().startswith("#"):
            continue
        for word in re.findall(r"[^\s'\"(),;=]+", line):
            # In SQL, references.jobs is a table of a database of that name.
            if not is_other_language or "/" in word or "\\" in word:
                yield number, word


def is_kept(action: str) -> bool:
    """Whether 9 keeps this call of the 8.x project module, in older_calls.py."""
    from . import older_calls  # it imports project.py, which imports this file

    return action in older_calls.__all__ or action in ("start", "upgrade")


def names_9_lacks(node: ast.Import | ast.ImportFrom) -> str | None:
    """What to do about an import of a name or a file 9 took out of the Toolbox; None where it
    imports nothing gone."""
    if isinstance(node, ast.Import):
        modules, names = [alias.name for alias in node.names], []
    elif node.level:
        return None  # an import from its own package, as in from .days import run_day
    else:
        modules, names = [node.module or ""], [alias.name for alias in node.names]
    for module in modules:
        if _is_gone(module):
            return f"9 has no {module}. Import what you need from sqlglot_composer itself"
    for name in names:
        if modules[0].split(".")[0] == _TOOLBOX and name != "*":
            what = _what_took_its_place(modules[0], name)
            if what is not None:
                return what
    return None


def _what_took_its_place(module: str, name: str) -> str | None:
    """What to do about `name`, imported from a file of the Toolbox; None while 9 gives it."""
    if module == f"{_TOOLBOX}.project":
        return None if is_kept(name) else upgrade_tables.missing_action_mark(name)
    if module == _TOOLBOX and name in ("seed_copy", "write_table_reference"):
        return f"{name}: {_TAKEN_OUT[name]}"
    loaded = sys.modules.get(module)
    if loaded and not hasattr(loaded, name) and _is_gone(f"{module}.{name}"):
        return f"9's {module} has no {name}. CHANGES.md, under 9.0, says what takes its place"
    return None


def imports_9_lacks(text: str) -> list[tuple[int, str]]:
    """Each line of a script that imports a name or a file 9 took out of the Toolbox, and what
    to do about it."""
    imports = [node for node in _Code(None, text, _tree_of(text)).nodes
               if isinstance(node, (ast.Import, ast.ImportFrom))]
    found = [(node.lineno, names_9_lacks(node)) for node in imports]
    return [(line, what) for line, what in found if what is not None]


def _is_gone(module: str) -> bool:
    """Whether a module's name is of a file of the Toolbox that 9 doesn't have."""
    package, *parts = module.split(".")
    if package != _TOOLBOX or not parts or module in sys.modules:
        return False
    path = Path(__file__).parent.joinpath(*parts)
    return not path.with_suffix(".py").is_file() and not path.is_dir()


# --- Every Scheduled run ----------------------------------------------------------------------


def carry_runs(upgrade: upgrades.Upgrade, moved: Moved) -> None:
    """Carry each file in scheduled_runs/, at any depth, in its place."""
    folder = upgrade.root / SCHEDULED_RUN.folder
    paths = [path for path in files_under(folder) if path.suffix in (".ipynb", ".py")]
    outputs = [path for path in paths if _is_saved_output(path)]
    files = []
    for path in paths:
        if path in outputs:
            continue
        relative = path.relative_to(upgrade.root).as_posix()
        file = _run_file(path, relative)
        if file is None:
            upgrade.add_box(relative, None, 1, _NOT_READ)
        else:
            files.append(file)
    words_of_all = set().union(*map(_words_of, files))
    for file in files:
        path = Path(file.relative)
        is_a_runs_own = path.suffix == ".ipynb" and path.stem == path.parent.name
        # A helper or a setup notebook gives its names to others, by import or %run.
        words = _words_of(file) if is_a_runs_own else words_of_all
        _carry_run_file(upgrade, file, words, moved)
    if outputs:
        upgrade.changed.append(
            f"left {counted(len(outputs), 'saved output')} of past runs in scheduled_runs/ as "
            "they were, such as "
            f"{outputs[0].relative_to(upgrade.root).as_posix()}. If your scheduler starts one "
            "itself, change its imports from references/ by hand")


def _words_of(file: _RunFile) -> set[str]:
    return set(re.findall(r"\w+", "\n".join(code.text for code in file.code)))


def _carry_run_file(upgrade: upgrades.Upgrade, file: _RunFile, words: set[str], moved: Moved
                    ) -> None:
    """Write a file's new imports, and a box for each line only the user can change."""
    try:
        changed = _with_new_imports(file, words, moved, upgrade.root)
        after = [_Code(code.number, changed[code.number], _tree_of(changed[code.number]))
                 if code.number in changed else code for code in file.code]
        boxes = _Boxes(file._replace(code=after), moved, upgrade.root).lines()
    # No code of a run's may stop the Upgrade, however it is written.
    except Exception as error:  # noqa: BLE001
        upgrade.add_box(file.relative, None, 1, f"{_NOT_READ}. {one_line_message(error)}")
        return
    said = f"changed only the imports from references/ in {file.relative}"
    if None in changed:
        upgrade.rewrite(file.relative, changed[None], said, newline="", encoding=file.encoding)
    elif changed:
        upgrade.rewrite_cells(file.relative, changed, said)
    for number, line, what in boxes:
        upgrade.add_box(file.relative, number, line, what)
