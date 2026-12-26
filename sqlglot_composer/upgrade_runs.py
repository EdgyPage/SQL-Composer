"""Carry each Scheduled run into 9 with its code as it was, but for two kinds of import.

older_calls.py holds the calls a run made in 8.x, so nothing else in it needs to change: a run
the Upgrade can't read still runs as it did. The references/ folder does go, so each import from
it becomes one from tables/ that gives the same names. And 9's star import gives names 8.x's
didn't, so one of yours it would take the place of, such as days_between, is imported again
below it. What else names a file that moved, or a name 9 lacks, gets a box in the checklist with
its file and line, and the file stays as it is.

A scheduler may run more than these. So upgrades.py asks here which lines of a script outside
scheduled_runs/ to mark, lines_on_the_old_layout, and one box lists each Table notebook that
sent something and is gone in 9, say_which_table_notebooks_sent.
"""

from __future__ import annotations

import ast
import builtins
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from . import project, upgrade_tables, upgrades
from .notebooks import LOGIC, read_cells_if_readable
from .project_files import (
    BUILDING_BLOCK, REFERENCE, SCHEDULED_RUN, files_under, is_database_module, read_python,
    table_notebook,
)
from .project_shared import one_line_message
from .sql_builder.core.shared import (
    counted, in_words, python_literal, singular_or_plural, split_table_name,
)
from .table_files import function_called

_TOOLBOX = "sqlglot_composer"
_REFERENCES = REFERENCE.folder
# The tag papermill gives the cell it puts the values passed in into, and its own metadata.
_PASSED_IN = "injected-parameters"
_PAPERMILL = "papermill"
# A name a Template leaves to fill in, such as <SAVED_TABLE>.
_TO_FILL_IN = re.compile(r"<[A-Z][A-Z_0-9]*>")
# What a text says when it names references/ as a folder or a module.
_NAMES_REFERENCES = re.compile(r"(?:^|[/\\])references(?=[/\\.]|$)")
# What a text says when it names the folder of tables itself, such as ../../tables, or a pattern
# in it, such as tables/*/*.hql. An f-string's text stops where its {name} starts.
_NAMES_TABLES = re.compile(r"^tables$|[/\\]tables$|"
                           r"(?<![\w.-])tables[/\\]+(?:$|[^/\\]*[*?\[{%$])")
# What one box or mark says of code that finds tables by the folders 8.x had.
_LAYOUT_CHANGED = (
    "if this finds your tables by their folders, in 9 it finds none, or other files. There, a "
    "table is tables/<db>/<table>.py, and its Hive tables/<db>/<table>.hql. A "
    "<table>.original.hql beside them is someone else's script, which writes their table, so "
    "keep it out of any pattern. ")
# The line of code it ends with: for code that names tables, and for code that sends their Hive.
_NAME_EACH_TABLE = (
    "To name each table of {database}, those you only read too, with root as your Project's "
    "folder: [f\"{database}.{{path.stem}}\" for path in "
    "(root / \"tables/{database}\").glob(\"*.py\")]")
_NAME_EACH_HQL = (
    "To find each .hql of {database}, with root as your Project's folder: [path for path in "
    "(root / \"tables/{database}\").glob(\"*.hql\") if not "
    "path.name.endswith(\".original.hql\")]")
# The calls pandas keeps an .h5 file with, through PyTables.
_KEEPS_AN_H5_FILE = ("HDFStore", "read_hdf", "to_hdf")
# A call to the Project's connect, before which no table's file can ask the warehouse.
_CONNECTS = re.compile(r"^\s*(?:\w+\.)?connect\(", re.MULTILINE)
_NOT_READ = ("the Upgrade couldn't read this as Python, so it left it as it is. Change by "
             "hand any import from references/ in it, as in `from tables.ops.jobs import jobs`")
_NEVER_FILLED_IN = ("this was never filled in, as its {name} says, so the Upgrade left it as "
                    "it is. Delete it, or make it again with project.new_scheduled_run(...)")


class Moved(NamedTuple):
    """Where the step to 9 puts what a run may name: each table by its old file's name, such as
    mart_dev__job_days; each new table file's text, by its path, and each Building block's that
    changes; the new path of each file that keeps its contents; each file it archives; the file
    of each table that already couldn't be imported; and the file of each table and Building
    block that asked the closed warehouse as it was imported."""

    tables: dict[str, str]
    table_texts: dict[str, str]
    block_texts: dict[str, str]
    carried: dict[str, str]
    archived: list[str]
    broken: set[str]
    asks_on_import: set[str]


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


class _RunFile(NamedTuple):
    """A run's notebook, or a Python file beside one: its path in the Project, its code and the
    encoding it is written in."""

    relative: str
    code: list[_Code]
    encoding: str


# --- Reading a file ---------------------------------------------------------------------------


def is_saved_output(path: Path) -> bool:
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
    file = read_python(path)
    if file is None:
        return None
    return _RunFile(relative, [_Code(None, file.text, _tree_of(file.text))], file.encoding)


def _run_paths(root: Path) -> list[Path]:
    """Each notebook and .py file in scheduled_runs/, at any depth."""
    return [path for path in files_under(root / SCHEDULED_RUN.folder)
            if path.suffix in (".ipynb", ".py")]


def run_trees(root: Path) -> list[tuple[str, ast.Module]]:
    """The code of each file of the Scheduled runs, a notebook's cells together, as Python reads
    it, with the file's path; none of what a past run saved."""
    trees = []
    for path in _run_paths(root):
        relative = path.relative_to(root).as_posix()
        file = None if is_saved_output(path) else _run_file(path, relative)
        if file is not None:
            statements: list[ast.stmt] = []
            for code in file.code:
                statements += [] if code.tree is None else code.tree.body
            trees.append((relative, ast.Module(statements, [])))
    return trees


def _names_bound_by(statement: ast.stmt) -> set[str]:
    """Each name a statement gives a meaning where it stands: a function's name alone, and not
    the names inside it."""
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {statement.name}
    bound = {upgrade_tables.binding_name(node) for node in ast.walk(statement)}
    return {name for name in bound if name is not None}


def _names_at_the_top(tree: ast.Module) -> set[str]:
    return set().union(*map(_names_bound_by, tree.body))


# --- An import from references/ ---------------------------------------------------------------


def _names_given_by_star(stem: str, moved: Moved, root: Path) -> list[str]:
    """What `from references.ops__jobs import *` gave that the table's new file still has. A
    star import of that file would give its logic's names too, over the run's own."""
    old = ast.parse((root / REFERENCE.shown(stem)).read_bytes())
    new = ast.parse(moved.table_texts[project.table_file_path(moved.tables[stem])])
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
        return f"import {upgrade_tables.table_module(moved.tables[module])} as {local}"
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
    if upgrade_tables.is_your_file(module, moved.tables, root):
        return None
    if module in moved.tables:
        given = ", ".join(ast.unparse(alias) for alias in node.names)
        if is_star:
            given = ", ".join(_names_given_by_star(module, moved, root))
        return [f"from {upgrade_tables.table_module(moved.tables[module])} import {given}"]
    tables = [(alias.name, ast.unparse(alias)) for alias in node.names]
    if is_star:
        tables = [(table, table) for table in _tables_named(module, words, moved)]
    if not all(f"{module}.{table}" in moved.tables.values() for table, _ in tables):
        return None
    return [f"from {upgrade_tables.table_module(f'{module}.{table}')} import {given}"
            for table, given in tables]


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


def _with_new_imports(file: _RunFile, words: set[str], moved: Moved, root: Path) -> _RunFile:
    """The file with each name of yours that 9's star import would take the place of imported
    again below it, then with each import from references/ as 9 has it."""
    texts = upgrade_tables.with_your_names_kept(
        [code.text for code in file.code], upgrades.module_of(file.relative), root,
        (root / file.relative).parent)
    after = []
    for code, text in zip(file.code, texts, strict=True):
        kept = code if text == code.text else _Code(code.number, text, _tree_of(text))
        edits = {}
        for node in kept.nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                written = _in_place_of(node, words, moved, root)
                if written != ast.unparse(node):
                    edits[node] = written
        if edits:
            text = upgrade_tables.edited_python(text, edits)
            kept = _Code(code.number, text, _tree_of(text))
        after.append(kept)
    return file._replace(code=after)


# --- What only the user can change ------------------------------------------------------------


class _Boxes:
    """Finds each line of one file that names something 9 moved or lacks, as (cell, line, what
    to do about it)."""

    def __init__(self, file: _RunFile, moved: Moved, root: Path) -> None:
        self.file = file
        self.moved = moved
        self.root = root
        # The file of each table, by its name in small letters.
        self.tables = {project.in_small_letters(name): project.table_file_path(name)
                       for name in moved.tables.values()}
        trees = [code.tree for code in file.code if code.tree is not None]
        self.imports = upgrade_tables.ProjectImports(trees)
        bound = [upgrade_tables.binding_name(node)
                 for node in ast.walk(ast.Module(trees, []))]
        self.defined = {node.name for node in ast.walk(ast.Module(trees, []))
                        if isinstance(node, ast.FunctionDef)}
        if "project" not in bound:
            # A setup file the notebook runs or imports gives it, if anything does.
            self.imports.modules.add("project")

    def lines(self) -> list[tuple[int | None, int, str]]:
        found: list[tuple[int | None, int, str | None]] = [*self.lines_on_the_old_layout()]
        for code in self.file.code:
            for line, module in _modules_with_lines(code):
                found.append((code.number, line, self._moved_file_in(module, code.text)))
            if code.tree is None:
                found.append((code.number, 1, _why_not_read(code.text)))
                continue
            found += [(code.number, node_line(node), self._what_9_lacks(node))
                      for node in code.nodes]
        texts = [code.text for code in self.file.code]
        found += [(self.file.code[index].number, line, what)
                  for index, line, what in upgrade_tables.marks_for_star_imports(
                      texts, upgrades.module_of(self.file.relative), self.root,
                      (self.root / self.file.relative).parent)]
        found += self._imports_that_may_stop()
        found = [each for each in dict.fromkeys(found) if each[2] is not None]
        return sorted(found, key=lambda each: (each[0] or 0, each[1]))

    def lines_on_the_old_layout(self) -> list[tuple[int | None, int, str]]:
        """Each line that counts on where 8.x kept files: each with a text that names a file 9
        moved, and the first that finds tables by the folders 8.x had, as one box covers the
        whole file."""
        found = []
        finds_tables = []
        for code in self.file.code:
            for line, text in _texts_that_name_files(code):
                moved = self._moved_file_in(text, code.text)
                if moved is not None:
                    found.append((code.number, line, moved))
                elif "://" not in text and (
                        _NAMES_TABLES.search(text) or self._database_named_in(text)):
                    finds_tables.append((code.number, line, text))
        lines_with_a_file = {(number, line) for number, line, _ in found}
        finds_tables = [each for each in finds_tables if each[:2] not in lines_with_a_file]
        if finds_tables and self.moved.tables:
            number, line, _ = finds_tables[0]
            database = self._example_database()
            for _, _, text in reversed(finds_tables):
                database = self._database_named_in(text) or database
            names_an_hql = any(".hql" in text for _, _, text in finds_tables)
            line_of_code = _NAME_EACH_HQL if names_an_hql else _NAME_EACH_TABLE
            found.append((number, line,
                          f"{_LAYOUT_CHANGED}{line_of_code.format(database=database)}"))
        return found

    def _database_named_in(self, text: str) -> str:
        """The Database whose tables `text` finds by the start of their folders' names, such as
        mart for "mart__*"; "" where it finds none so."""
        for stem, name in self.moved.tables.items():
            database = split_table_name(name)[0]
            start = re.escape(stem[:len(database)])
            if re.search(rf"(?<![\w.]){start}__(?:(?!\w)|\w*[*?\[{{%$(])", text):
                return _database_folder(name)
        return ""

    def _example_database(self) -> str:
        """The Database whose tables a box lists where the code names none: one the Project
        writes tables of, or else one it reads."""
        for path, text in self.moved.table_texts.items():
            if "\ndef write(" in text:
                return Path(path).parent.name
        return _database_folder(next(iter(self.moved.tables.values())))

    def _moved_file_in(self, text: str, code: str) -> str | None:
        """Where a file that `text`, a piece of `code`, names is in 9; None when it names none
        that moved."""
        if upgrade_tables.is_your_file(text.removeprefix(f"{_REFERENCES}."), self.moved.tables,
                                       self.root):
            return None
        for stem, name in self.moved.tables.items():
            if re.search(rf"(?<!\w){re.escape(stem)}(?!\w)", text) and (
                    not self._names_a_kept_file(text, stem)):
                file = project.table_file_path(name)
                hive_file = Path(file).with_suffix(".hql").as_posix()
                is_carried = hive_file in self.moved.carried.values()
                hive = f", and its Hive {hive_file}" if is_carried else ""
                return f"{stem} is {file} in 9{hive}"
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

    def _names_a_kept_file(self, text: str, stem: str) -> bool:
        """Whether a text names a file of yours that stays in a table's old folder, such as
        tables/mart__job_day/regions.csv, or its module, tables.mart__job_day.regions."""
        gone = {*self.moved.archived, *self.moved.carried}
        for path in files_under(self.root / "tables" / stem):
            names_it = re.search(
                rf"(?<!\w){re.escape(stem)}[/\\.]{re.escape(path.stem)}(?!\w)", text)
            if names_it and path.relative_to(self.root).as_posix() not in gone:
                return True
        return False

    def _what_9_lacks(self, node: ast.AST) -> str | None:
        """What to do about an import, or a call on the Project, that has nothing in 9."""
        if isinstance(node, ast.Attribute):
            action = self.imports.action(node)
            if action is not None and not is_kept(action):
                return upgrade_tables.missing_action_mark(action)
        name = self._table_name_called_for(node)
        if name is not None and project.in_small_letters(name) not in self.tables:
            return (f"the Project has no table {name}, so this line stopped the run in 8.x "
                    "too. Delete the run if you no longer need it, or take the line out")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if _reads_a_module_named_tables(node):
                return ("in 9 `tables` is the Project's own folder of tables, which hides "
                        "another module of that name. Rename yours, and this import")
            return names_9_lacks(node)
        if isinstance(node, ast.Call) and function_called(node) in _KEEPS_AN_H5_FILE and (
                function_called(node) not in self.defined):
            return ("pandas keeps an .h5 file with PyTables, whose module is named tables, and "
                    "in 9 this run finds the Project's folder of tables by that name, so this "
                    "line stops. In this run save the rows another way, such as "
                    "rows.to_pickle(\"rows.pkl\"). If you need the .h5 file, have a second "
                    "script, in a folder of its own, that doesn't have the Project on its "
                    "path, read that file and write the .h5. To read an .h5 file here, do the "
                    "reverse")
        return None

    def _imports_that_may_stop(self) -> list[tuple[int | None, int, str | None]]:
        """Each import of a table, and each project.load(...) or project.table_reference(...),
        whose file may not import where its Table reference did, as its logic is in the same
        file in 9 and runs too. A load in a function runs when the function is called, which
        may be below the connection, and one in a file with no connect(...) may find it open."""
        found = []
        is_connected = False
        opens_it_here = any(_CONNECTS.search(code.text) for code in self.file.code)
        for code in self.file.code:
            connects = _CONNECTS.search(code.text)
            line_of_connect = 0
            if connects is not None:
                line_of_connect = code.text.count("\n", 0, connects.start()) + 1
            run_in_place = set()
            if code.tree is not None and opens_it_here:
                run_in_place = set(upgrade_tables.nodes_outside_functions(code.tree))
            for node in code.nodes:
                if self._table_file_called_for(node) and node not in run_in_place:
                    continue
                line = node_line(node)
                is_below = is_connected or 0 < line_of_connect < line
                why = self._why_it_may_stop(node, is_below)
                if why is None and not is_below:
                    why = self._why_what_it_reads_may_stop(node)
                found.append((code.number, line, why))
            is_connected = is_connected or connects is not None
        return found

    def _why_it_may_stop(self, node: ast.AST, is_connected: bool) -> str | None:
        """Why the import of a table, or the call for its Table reference, may stop the run, and
        what to do about it; None for any other code."""
        file = _file_imported(node)
        if isinstance(node, ast.Call) and self.imports.action(node.func) == "table_reference":
            file = self._table_file_called_for(node)
        text = self.moved.table_texts.get(file, "")
        if not text:
            return None
        if isinstance(node, ast.ImportFrom):
            given = _names_at_the_top(ast.parse(text)) | {"*"}
            gone = [alias.name for alias in node.names if alias.name not in given]
            if gone:
                return f"{file} has no {in_words(gone)} in 9. Take it out of this line"
        asks = _asks_the_warehouse(text) or file in self.moved.asks_on_import
        if asks and not is_connected:
            return (f"{file} may ask the warehouse as it is imported. Move this line below the "
                    "line that calls connect(...)")
        if file not in self.moved.broken:
            return None
        if asks:
            return (f"{file} holds the table's logic too, which the Upgrade couldn't import "
                    "with the warehouse closed. Run this line once, after connect(...), to see "
                    "that it works")
        name = ".".join(Path(file).with_suffix("").parts[1:])
        return (f"{name}'s logic already couldn't be imported before the Upgrade. In 9 it is "
                f"in the table's own file, {file}, so this line stops the run until you mend "
                "it")

    def _why_what_it_reads_may_stop(self, node: ast.AST) -> str | None:
        """What to do about an import, or a project.load(...), above the connection that runs,
        through what the file it reads imports, a file that asks the warehouse as it is
        imported; None for any other code. A table that was broken before needs no box here: the
        Upgrade stops where a file that worked reads one."""
        modules, kind = _modules_in_an_import(node), "import"
        table_file = self._table_file_called_for(node)
        if table_file:  # 8.x's load ran the table's own logic too
            modules, kind = _modules_imported(self._text_of(table_file)), "call"
        for module in modules:  # each file's own imports are added as it is read
            file = f"{module.replace('.', '/')}.py"
            if file in self.moved.asks_on_import:
                return (f"this {kind} runs {file} too, which asks the warehouse as it is "
                        "imported. Move this line below the line that calls connect(...)")
            imported = _modules_imported(self._text_of(file))
            modules += [each for each in imported if each not in modules]
        return None

    def _table_file_called_for(self, node: ast.AST) -> str:
        """The file of the table a project.load(...) or project.table_reference(...) names; ""
        for any other code."""
        name = self._table_name_called_for(node)
        return "" if name is None else self.tables.get(project.in_small_letters(name), "")

    def _table_name_called_for(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Call) and self.imports.action(node.func) in (
                "load", "table_reference"):
            return upgrade_tables.fixed_table_name(node)
        return None

    def _text_of(self, file: str) -> str:
        """The text in 9 of a table's file or a Building block, by its path; "" for any other
        module, or a name a Building block defines."""
        texts = self.moved.table_texts | self.moved.block_texts
        if file in texts:
            return texts[file]
        path = self.root / file
        if not file.startswith(f"{BUILDING_BLOCK.folder}/") or not path.is_file():
            return ""
        block = read_python(path)
        return "" if block is None else block.text


def _database_folder(name: str) -> str:
    """The folder of a table's Database in tables/, such as ops for OPS.jobs."""
    return Path(project.table_file_path(name)).parent.name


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


def _modules_imported(text: str) -> list[str]:
    """Each module a file imports from, or imports, at its top; none where Python can't read
    it."""
    tree = _tree_of(text)
    if tree is None:
        return []
    modules = []
    for statement in tree.body:
        modules += _modules_in_an_import(statement)
    return modules


def _modules_in_an_import(node: ast.AST) -> list[str]:
    """Each module an import may run, such as building_blocks and building_blocks.days for
    `from building_blocks import days`; none for any other code."""
    if isinstance(node, ast.ImportFrom) and node.module:
        return [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    return []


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
    """Each text of the code that may name a file, with its line: each string but the
    docstrings and the key "tables", as in {"tables": [...]}, and what Python doesn't read."""
    not_files: set[ast.AST | None] = set()
    for node in code.nodes:
        if isinstance(node, ast.Expr):
            not_files.add(node.value)
        elif isinstance(node, (ast.Dict, ast.Subscript)):
            keys = node.keys if isinstance(node, ast.Dict) else [node.slice]
            not_files.update(key for key in keys
                             if isinstance(key, ast.Constant) and key.value == "tables")
    for node in code.nodes:
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and node not in not_files):
            yield node.lineno, node.value
    yield from _words_python_doesnt_read(code)


def _modules_with_lines(code: _Code) -> Iterator[tuple[int, str]]:
    """Each module the code imports, with its line."""
    for node in code.nodes:
        if isinstance(node, ast.ImportFrom) and not node.level:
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


def names_a_table_folder(text: str, stem: str) -> bool:
    """Whether a text of code, in a string or an import, names the Table folder 8.x kept a
    table in, such as mart__job_day in Path("tables/mart__job_day/regions.csv"), and not the
    table's file in references/."""
    code = _Code(None, text, _tree_of(text))
    named = [name for _, name in (*_texts_that_name_files(code), *_modules_with_lines(code))]
    folder = re.compile(rf"(?<!\w)(?<!references[./\\]){re.escape(stem)}(?!\w)")
    return any(folder.search(name) for name in named)


def lines_on_the_old_layout(relative: str, texts: list[str], moved: Moved, root: Path
                            ) -> list[tuple[int, int, str]]:
    """Each line of a script or a notebook outside scheduled_runs/ that names a file 9 moved,
    and the first that finds tables by the folders 8.x had, as (which text, line, what to do
    about it). `texts` are its cells, or its whole code."""
    code = [_Code(index, text, _tree_of(text)) for index, text in enumerate(texts)]
    return _Boxes(_RunFile(relative, code, "utf-8"), moved, root).lines_on_the_old_layout()


def is_kept(action: str) -> bool:
    """Whether 9 keeps this call of the 8.x project module, in older_calls.py."""
    from . import older_calls  # project.py imports it last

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
        return f"{name}: {upgrade_tables.NAMES_TAKEN_OUT[name]}"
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


# --- A notebook a scheduler may run too -------------------------------------------------------

# The names a notebook sends by, unless it imports one under another.
_SENDERS = ("run_execute", "execute")


def runs_the_tables(node: ast.AST) -> bool:
    """Whether code is a call of run_tables with your execute."""
    return (isinstance(node, ast.Call) and function_called(node) == "run_tables"
            and any(keyword.arg == "execute" for keyword in node.keywords))


def cells_that_send(notebook: Path) -> list[int]:
    """Each cell, by its number, that sends something with your execute, but for one that only
    creates the table, as run_execute(create(), execute) does."""
    return list(_sends_by_cell(notebook))


def _sends_by_cell(notebook: Path) -> dict[int, list[ast.Call]]:
    """Each call that sends something with your execute, by its cell's number, but for those
    that only create the table."""
    cells = _cells_outside_the_logic(notebook)
    nodes = _nodes_of(cells)
    senders = {*_SENDERS}
    for node in nodes:
        if isinstance(node, ast.ImportFrom):
            senders |= {alias.asname for alias in node.names
                        if alias.name in _SENDERS and alias.asname}
    created = _names_given_by("create", nodes)
    sends: dict[int, list[ast.Call]] = {}
    for cell in cells:
        for node in cell.nodes:
            is_a_send = isinstance(node, ast.Call) and function_called(node) in senders
            if is_a_send and node.args and _is_from("create", node.args[0], created):
                continue
            if is_a_send or runs_the_tables(node):
                sends.setdefault(cell.number, []).append(node)
    return sends


def _cells_outside_the_logic(notebook: Path) -> list[_Code]:
    """The code cells of a notebook but its # logic cell, which sends nothing."""
    file = _run_file(notebook, notebook.name)
    if file is None:
        return []
    return [code for code in file.code if code.text.strip().split("\n")[0].strip() != LOGIC]


def _nodes_of(cells: list[_Code]) -> list[ast.AST]:
    nodes: list[ast.AST] = []
    for cell in cells:
        nodes += cell.nodes
    return nodes


def _is_from(function: str, value: ast.expr, given: set[str]) -> bool:
    """Whether a value is what the notebook's own `function`, such as create, gives when it is
    called with nothing, or its Hive, or one of the names `given` it."""
    if isinstance(value, ast.Name):
        return value.id in given
    if not isinstance(value, ast.Call):
        return False
    if function_called(value) == "to_hive" and value.args:
        return _is_from(function, value.args[0], given)
    return ast.unparse(value) == f"{function}()"


def _names_given_by(function: str, nodes: list[ast.AST]) -> set[str]:
    """Each name the code gives what `function` gives, such as insert in `insert = write()`, or
    in `for insert in write()`, where it gives a list."""
    given: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Assign) and _is_from(function, node.value, given):
            given |= _names_bound_by(node)
        elif isinstance(node, ast.For) and _is_from(function, node.iter, given):
            given |= {name.id for name in ast.walk(node.target) if isinstance(name, ast.Name)}
    return given


def _values_given_again(notebook: Path, table_text: str) -> list[str]:
    """Each value of a table's logic, such as DAY, that another cell of its notebook gives a
    value too. The logic read that one in 8.x, as both were in the notebook."""
    values: set[str] = set()
    for statement in ast.parse(table_text).body:
        if isinstance(statement, (ast.Assign, ast.AnnAssign)):
            values |= _names_bound_by(statement)
    given = {upgrade_tables.binding_name(node)
             for node in _nodes_of(_cells_outside_the_logic(notebook))
             if not isinstance(node, ast.alias)}
    return sorted(name for name in values if name in given)


def _only_writes_its_table(notebook: Path, name: str) -> bool:
    """Whether all a Table notebook's cells send is what write() gives, as the table's
    write(execute) does in 9."""
    written = _names_given_by("write", _nodes_of(_cells_outside_the_logic(notebook)))
    for sends in _sends_by_cell(notebook).values():
        for call in sends:
            if runs_the_tables(call):
                tables = [ast.unparse(keyword.value) for keyword in call.keywords
                          if keyword.arg == "tables"]
                if tables not in ([repr(name)], [repr([name])]):  # as ast.unparse writes them
                    return False
            elif not call.args or not _is_from("write", call.args[0], written):
                return False
    return True


def _cells_that_save_rows(notebook: Path, step_functions: set[str]) -> list[int]:
    """Each cell, by its number, that gives the rows a Python step's function changed to a call
    of your own, which is what saves them, or to one of their own such as rows.to_sql(...).
    `step_functions` are the step's functions."""
    only_show = {*step_functions, *dir(builtins), "display"}
    names: set[str] = set()  # each name given those rows
    numbers = []
    for cell in _cells_outside_the_logic(notebook):
        for node in cell.nodes:
            if isinstance(node, ast.Assign) and _holds_rows(node.value, step_functions, names):
                names |= _names_bound_by(node)
        for node in cell.nodes:
            if not isinstance(node, ast.Call) or function_called(node) in only_show:
                continue
            given = [*node.args, *(keyword.value for keyword in node.keywords)]
            # rows.to_string() alone only shows them.
            if given and isinstance(node.func, ast.Attribute) and (
                    node.func.attr.startswith("to_")):
                given.append(node.func.value)
            if any(_holds_rows(value, step_functions, names) for value in given):
                numbers.append(cell.number)
                break
    return numbers


def _holds_rows(value: ast.expr, step_functions: set[str], names: set[str]) -> bool:
    """Whether code reads a name of `names`, or calls a function of `step_functions`."""
    for node in ast.walk(value):
        if isinstance(node, ast.Name) and node.id in names:
            return True
        if isinstance(node, ast.Call) and function_called(node) in step_functions:
            return True
    return False


def _functions_of_python_steps(table_text: str) -> set[str]:
    """The functions a table's file makes a Python step of, such as add_hours for
    python_step(add_hours, reads=..., writes=...)."""
    functions = set()
    for node in ast.walk(ast.parse(table_text)):
        if isinstance(node, ast.Call) and function_called(node) == "python_step":
            functions |= {given.id for given in node.args if isinstance(given, ast.Name)}
    return functions


def say_which_table_notebooks_sent(upgrade: upgrades.Upgrade, moved: Moved) -> None:
    """Give one box to all the Table notebooks the Upgrade takes out that hold a cell of the
    user's that sends or saves something, each with the import its cell needs in a Scheduled
    run."""
    archive = upgrade.archive.relative_to(upgrade.root).as_posix()
    listed, writes, python_steps, set_in_the_file = [], [], [], []
    for stem, name in moved.tables.items():
        notebook = table_notebook(stem)
        if notebook not in moved.archived:
            continue
        path = upgrade.root / notebook
        text = moved.table_texts[project.table_file_path(name)]
        step_functions = _functions_of_python_steps(text)
        saving = _cells_that_save_rows(path, step_functions)
        numbers = sorted({*cells_that_send(path), *saving})
        if not numbers:
            continue
        cells = singular_or_plural(len(numbers), "cell", "cells")
        cells += f" {in_words([str(number) for number in numbers])}"
        given_again = _values_given_again(path, text)
        needs = _import_for_cells(path, numbers, name, text, given_again, upgrade.root)
        listed.append(f"{notebook}, {cells}, is now {archive}/{notebook}{needs}")
        if given_again:
            example = given_again[0]
            set_in_the_file.append(
                f" The logic of {name} no longer reads the {in_words(given_again)} a cell "
                f"sets: in the run, write `import {upgrade_tables.table_module(name)} as "
                f"logic` first, keep your line `{example} = ...`, and under it add "
                f"`logic.{example} = {example}`.")
        if saving:
            python_steps.append(name)
        elif not step_functions and not given_again and _only_writes_its_table(path, name):
            writes.append(f'project.table("{name}").write(execute)')
    if not listed:
        return
    in_their_place = "To run such a cell in 9, put it in a Scheduled run, below what it needs."
    in_their_place += "".join(set_in_the_file)
    if writes:
        in_their_place += (" Or, where a cell only writes its own table, run this in its place "
                           f"in admin/workbench.ipynb: {in_words(writes)}.")
    if python_steps:
        in_their_place += (f" The cell is what saves the rows of {in_words(python_steps)}: a "
                           "table's write(execute) passes over a Python step in 9 too.")
    upgrade.boxes.append(
        "9 has no Table notebooks, and each of these has a cell of yours that sends or saves "
        "something. A scheduler that runs one by its path finds nothing there now: "
        f"{'; '.join(listed)}. {in_their_place}")


def _names_a_cell_had(table_text: str, root: Path) -> set[str]:
    """Each name a table's file gives a meaning at its top, or imports from a Building block or
    another table's file: a cell beside the logic had those from it too."""
    names: set[str] = set()
    for statement in ast.parse(table_text).body:
        modules = []
        if isinstance(statement, ast.ImportFrom):
            modules = [statement.module or ""]
        elif isinstance(statement, ast.Import):
            modules = [alias.name for alias in statement.names]
        ours = [module for module in modules
                if module.split(".")[0] in (project.TABLES, project.BLOCKS)]
        if modules and not ours:
            continue
        bound = _names_bound_by(statement)
        if "*" in bound:
            bound |= set(upgrade_tables.names_given(ours[0], root))
        names |= bound - {"*"}
    return names


def _import_for_cells(notebook: Path, numbers: list[int], name: str, table_text: str,
                      given_again: list[str], root: Path) -> str:
    """The imports that give these cells of a table's old notebook what they use of the table's
    file and of 8.x's project, as the end of a sentence; "" where they use neither. A cell gives
    each of `given_again` a value of its own."""
    names_in_its_file = _names_a_cell_had(table_text, root) - set(given_again)
    used = set()
    for cell in _cells_outside_the_logic(notebook):
        if cell.number in numbers:
            used |= {node.id for node in cell.nodes if isinstance(node, ast.Name)}
    imports = []
    if "project" in used:
        imports.append(f"`from {_TOOLBOX} import project`")
    if used & names_in_its_file:
        given = ", ".join(sorted(used & names_in_its_file))
        imports.append(f"`from {upgrade_tables.table_module(name)} import {given}`")
    return f", and needs {in_words(imports)}" if imports else ""


# --- Every Scheduled run ----------------------------------------------------------------------


def carry_runs(upgrade: upgrades.Upgrade, moved: Moved) -> None:
    """Carry each file in scheduled_runs/, at any depth, in its place."""
    paths = _run_paths(upgrade.root)
    outputs = [path for path in paths if is_saved_output(path)]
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
        after = _with_new_imports(file, words, moved, upgrade.root)
        boxes = _Boxes(after, moved, upgrade.root).lines()
    # No code of a run's may stop the Upgrade, however it is written.
    except Exception as error:  # noqa: BLE001
        upgrade.add_box(file.relative, None, 1, f"{_NOT_READ}. {one_line_message(error)}")
        return
    changed = {code.number: code.text
               for code, before in zip(after.code, file.code, strict=True)
               if code.text != before.text}
    said = f"changed only the imports in {file.relative}"
    if None in changed:
        upgrade.rewrite(file.relative, changed[None], said, newline="", encoding=file.encoding)
    elif changed:
        upgrade.rewrite_cells(file.relative, changed, said)
    for number, line, what in boxes:
        upgrade.add_box(file.relative, number, line, what)
