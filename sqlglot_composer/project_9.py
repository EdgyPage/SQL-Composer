"""Project: a Project on disk, its tables found by their folders and its Decision lines.

Each table is a file, `tables/<db>/<table>.py`, in its Database's folder, so the folders are the
list of tables: nothing else, such as a `registry.csv`, keeps one. A Decision line is one of the
named `UPPER_CASE = ...` lines at the top level of a table's file, such as `KIND = "rebuilt"` or
`WRITE = None`: the lines a Project action rewrites, and the only ones. A name in UPPER_CASE
inside one of your functions is yours, not a Decision line. `admin/databases.py` gives the Dev
and Prod Database settings, read as the Workflows read them.

Use it as `Project(".").table("mart_dev.job_days")`, from `sqlglot_composer.project_9`. That
module's name is a working one, which a later step of Toolbox 9 changes.
"""

from __future__ import annotations

import ast
import importlib
import re
import sys
from pathlib import Path

from .core.refusals import refuse
from .core.shared import python_literal, split_table_name
from .core.tables import Table
from .workflows import read_database_settings

# The folder each Database's tables are in, one folder per Database below it.
TABLES = "tables"
# What makes a name a Decision line's: UPPER_CASE, as KIND and WRITE are.
_DECISION_NAME = re.compile(r"[A-Z][A-Z0-9_]*")


class Project:
    """A Project on disk, at `root`: the folder that holds `tables/` and `admin/`."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    @property
    def tables(self) -> list[Table]:
        """Every table in the Project: the one each `tables/<db>/<table>.py` holds, by its
        Database's folder and then its name. Other files beside them, such as a `.hql`, are
        not tables."""
        return [self.table(f"{path.parent.name}.{path.stem}")
                for path in sorted((self.root / TABLES).glob("*/*.py"))
                if path.name != "__init__.py"]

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


def _decision_value(tree: ast.Module, name: str) -> ast.expr | None:
    """The value of the module's own `name = ...` line, or `name: type = ...`, or None when it
    has none."""
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name):
            return node.value
        if (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                and node.target.id == name):
            return node.value
    return None
