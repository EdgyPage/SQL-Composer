"""Project: a Project on disk, its tables found by their folders and its Decision lines.

Each table is a file, `tables/<db>/<table>.py`, in its Database's folder, so the folders are the
list of tables: nothing else, such as a `registry.csv`, keeps one. A Decision line is one of the
named `UPPER_CASE = ...` lines at the top level of a table's file, such as `KIND = "rebuilt"` or
`WRITE = None`: the lines a Project action rewrites, and the only ones. A name in UPPER_CASE
inside one of your functions is yours, not a Decision line. `admin/databases.py` gives the Dev
and Prod Database settings, read as the Workflows read them. `check()` names what waits on
you in the Project, a line for each, naming its file.

Use it as `Project(".").table("mart_dev.job_days")`, from `sqlglot_composer.project_9`. That
module's name is a working one, which a later step of Toolbox 9 changes.
"""

from __future__ import annotations

import ast
import importlib
import re
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from . import _PRODUCT, checks
from .core.refusals import refuse
from .core.shared import counted, python_literal, split_table_name
from .core.tables import Table, Verdict, check_table_reference
from .project import one_line_message
from . import tables_9
from .workflows import read_database_settings

# The folder each Database's tables are in, one folder per Database below it.
TABLES = "tables"
# The folder of a Project's Building blocks, as their modules are named from.
BLOCKS = "building_blocks"
# What makes a name a Decision line's: UPPER_CASE, as KIND and WRITE are.
_DECISION_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
# What keeps a Decision line open: a TODO: in it, or a value that is all a placeholder, such
# as KIND = "<rebuilt or history>". decisions.OPEN takes only a <PLACEHOLDER> in capitals,
# which a table file's proposals, written in words, don't use.
_TODO = re.compile(r"TODO:")
_PLACEHOLDER = re.compile(r"<[^<>\n]+>")
# The Toolbox's folder, when you pasted a copy of it into the Project.
_TOOLBOX_FOLDER = "sqlglot_composer"


class Project:
    """A Project on disk, at `root`: the folder that holds `tables/` and `admin/`."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    @property
    def tables(self) -> list[Table]:
        """Every table in the Project: the one each `tables/<db>/<table>.py` holds, by its
        Database's folder and then its name. Other files beside them, such as a `.hql`, are
        not tables."""
        return [self.table(f"{path.parent.name}.{path.stem}") for path in self._table_files()]

    def table(self, name: str) -> Table:
        """The table named `name`, such as "mart_dev.job_days": the same object
        `from tables.mart_dev.job_days import job_days` gives."""
        relative = table_file_path(name)
        if not (self.root / relative).is_file():
            refuse(what=f"The Project has no table {name}: there is no {relative}.",
                   why="Each table is the file in its Database's folder, named for it.",
                   fix=f"Check the name, or add the table's file, {relative}.",
                   error=ValueError)
        # The table's own file, imported by its name: tools/offline_policy.py's ALLOWED lists
        # this site (the user's OK, 2026-12-20). The Project's folder goes first on the path,
        # so `tables` is its own tables/ folder.
        if str(self.root) not in sys.path:
            sys.path.insert(0, str(self.root))
        database, table = split_table_name(name)
        module = importlib.import_module(f"tables.{database}.{table}")
        return getattr(module, table)

    @property
    def dev(self) -> dict[str, str]:
        """The Dev Database's settings, as admin/databases.py's DEV gives them, such as
        {"database": "mart_dev", "location_root": "/data/your_team/dev"}: each value reads
        "<DEV_DATABASE>" until you fill it in."""
        return read_database_settings(self.root)["DEV"]

    @property
    def prod(self) -> dict[str, str]:
        """The Prod Database's settings, as admin/databases.py's PROD gives them, in the same
        form as `dev`'s."""
        return read_database_settings(self.root)["PROD"]

    def check(self, query: Callable[[str], pd.DataFrame] | None = None) -> Verdict:
        """What waits on you in the Project, a line for each, naming its file and what settles
        it: first a Decision line still open, then a `.hql` older than its table's `.py`, a
        table file that doesn't import, with its error, and a pasted Toolbox folder that isn't
        as its download has it.

        >>> project.check()
        Nothing to do: 2 tables checked.

        Given your `query`, it also sends DESCRIBE for each source table, each Table that isn't
        a SavedTable, and compares its columns with the warehouse's, as check_table_reference
        does. It changes no file, and refuses nothing: a file that doesn't import is one of the
        lines, and the other tables are still checked.
        """
        decision_lines: list[str] = []
        hql_lines: list[str] = []
        import_lines: list[str] = []
        tables: list[Table] = []
        for path in self._table_files():
            relative = path.relative_to(self.root).as_posix()
            decision_lines += _open_decision_lines(path, relative)
            hql_lines += _older_hql_lines(path, relative,
                                          path.with_suffix(".hql").relative_to(self.root))
            try:
                tables.append(self.table(f"{path.parent.name}.{path.stem}"))
            # Whatever stops a table's file, the other tables are still checked.
            except Exception as error:  # noqa: BLE001
                import_lines.append(f"{relative} doesn't import, so nothing in it was checked: "
                                    f"{type(error).__name__}: {one_line_message(error)}. Fix "
                                    "the file, then check again.")
        # What is left half done comes first.
        lines = (decision_lines + hql_lines + import_lines
                 + _pasted_toolbox_lines(self.root / _TOOLBOX_FOLDER))
        ok = not lines
        if query is not None:
            for table in tables:
                if isinstance(table, tables_9.SavedTable):
                    continue
                verdict = check_table_reference(table, query=query)
                ok = ok and verdict.ok
                lines += verdict.lines
        if ok:
            lines.append(f"Nothing to do: {counted(len(tables), 'table')} checked.")
        return Verdict(ok, lines)

    def _table_files(self) -> list[Path]:
        """Each table's file, `tables/<db>/<table>.py`, by its Database's folder and then its
        name."""
        return [path for path in sorted((self.root / TABLES).glob("*/*.py"))
                if path.name != "__init__.py"]

    def write_decision(self, table: str, name: str, value: object) -> None:
        """Rewrite the Decision line `name` in `table`'s file to give `value`, such as
        write_decision("mart_dev.job_days", "KIND", "history"): `table` is the table's name,
        as text, not the object `table()` gives. Only the value is rewritten:
        every other byte of the file is kept, your spacing, comments and own lines with it."""
        relative = table_file_path(table)
        if not _DECISION_NAME.fullmatch(name):
            refuse(what=f"{name} is not a Decision line's name.",
                   why="A Decision line is named in UPPER_CASE, such as KIND or WRITE: the "
                   "Project rewrites only those lines.",
                   fix=f"Write the name in UPPER_CASE, such as {name.upper()}, if that is the "
                   f"line you meant; a line of your own in {relative} you change yourself.",
                   error=ValueError)
        path = self.root / relative
        data = path.read_bytes()
        value_node = _decision_value(ast.parse(data), name)
        if value_node is None:
            refuse(what=f"{relative} has no Decision line {name}.",
                   why=f"A Project action rewrites a Decision line, such as {name} = ..., "
                   "and adds none.",
                   fix=f"Add the line {name} = None at the top level of {relative}, below "
                   "the table, then run it again.",
                   error=ValueError)
        # ast gives each line's offsets in bytes, as the file holds them.
        lines = data.splitlines(keepends=True)
        start = sum(len(line) for line in lines[:value_node.lineno - 1]) + value_node.col_offset
        end_line = value_node.end_lineno or value_node.lineno
        end = sum(len(line) for line in lines[:end_line - 1]) + (value_node.end_col_offset or 0)
        path.write_bytes(data[:start] + python_literal(value).encode("utf-8") + data[end:])


def table_file_path(name: str) -> str:
    """The file a table named `name` is in, relative to the Project's root: "mart_dev.job_days"
    gives "tables/mart_dev/job_days.py"."""
    database, table_name = split_table_name(name)
    if not database:
        refuse(what=f"{name} names no Database.",
               why="Each table is in its Database's folder, so its name says which, as "
               "mart_dev.job_days does.",
               fix=f"Write the name as <database>.{name}.", error=ValueError)
    return f"{TABLES}/{database}/{table_name}.py"


def _decision_lines(tree: ast.Module) -> list[tuple[str, ast.stmt, ast.expr]]:
    """Each Decision line of the module: its name, its statement and its value, for each
    `NAME = ...` or `NAME: type = ...` at its top level, NAME in UPPER_CASE."""
    found = []
    for node in tree.body:
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            target = node.target
        if isinstance(target, ast.Name) and _DECISION_NAME.fullmatch(target.id):
            found.append((target.id, node, node.value))
    return found


def _decision_value(tree: ast.Module, name: str) -> ast.expr | None:
    """The value of the module's own `name = ...` line, or `name: type = ...`, or None when it
    has none."""
    for found, _, value in _decision_lines(tree):
        if found == name:
            return value
    return None


def _open_decision_lines(path: Path, relative: str) -> list[str]:
    """A line naming each Decision line of the table file at `path` still open: one holding a
    TODO:, its trailing comment with it, or a value that is all a placeholder, such as
    "<rebuilt or history>". A file Python can't read gives none: the
    import's line names it."""
    text = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    source_lines = text.splitlines()
    found = []
    for name, node, value in _decision_lines(tree):
        written = source_lines[node.lineno - 1:node.end_lineno or node.lineno]
        placeholder = any(isinstance(part, ast.Constant) and isinstance(part.value, str)
                          and _PLACEHOLDER.fullmatch(part.value) for part in ast.walk(value))
        if placeholder or any(_TODO.search(line) for line in written):
            found.append(f"{relative}: its Decision line {name} waits on you "
                         f"({written[0].strip()}). Answer it in that line, or with "
                         f"project.write_decision(...).")
    return found


def _older_hql_lines(path: Path, relative: str, hql_relative: Path) -> list[str]:
    """A line naming the `.hql` beside the table file at `path` when it is older than the
    file, so it isn't the table's Hive as the file has it now; none when it is newer, or
    there is none yet. `relative` and `hql_relative` are the two files' paths in the
    Project."""
    hql = path.with_suffix(".hql")
    if not hql.is_file() or hql.stat().st_mtime >= path.stat().st_mtime:
        return []
    return [f"{hql_relative.as_posix()} is older than {relative}, so it "
            f"may not be the table's Hive now: run {path.stem}.export() to write it again."]


def _pasted_toolbox_lines(folder: Path) -> list[str]:
    """A line naming each file of the Toolbox folder pasted into the Project at `folder` that
    isn't as its download has it: one its version.txt doesn't list, one it lists that is
    missing, and one whose hash differs. None when there is no such folder, or its
    version.txt lists no files, as dev's doesn't."""
    if not (folder / checks.VERSION_FILE).is_file():
        return []
    fix = ("Delete the sqlglot_composer folder in your Project, then copy the whole folder in "
           "again from the download.")
    try:
        hashes = checks.read_version_file(str(folder), _PRODUCT, _TOOLBOX_FOLDER).hashes
    except ImportError:
        return [f"{_TOOLBOX_FOLDER}/{checks.VERSION_FILE} doesn't say which Toolbox it is. "
                f"{fix}"]
    if hashes is None:
        return []
    present = checks.file_paths_in(str(folder))
    found = [f"{_TOOLBOX_FOLDER}/{name} isn't one of the download's files. {fix}"
             for name in present if name not in hashes and name != checks.VERSION_FILE]
    for name, listed in hashes.items():
        if name not in present:
            found.append(f"{_TOOLBOX_FOLDER}/{name} is missing. {fix}")
        elif checks.git_hash((folder / name).read_bytes()) != listed:
            found.append(f"{_TOOLBOX_FOLDER}/{name} isn't as the download has it. {fix}")
    return found


def modules_imported(text: str) -> list[str]:
    """Each module a cell imports from, or imports, by its dotted name: from a.b import c gives
    a.b, and a.b.c too, since c may be a module; whether it is, its caller looks."""
    found = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
            found += [f"{node.module}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
    return found
