"""A Table reference's file read as text, its code never run: its columns, their types and what
each says, the Reference sheet of every table's columns, and a column's line written again.
"""

from __future__ import annotations

import ast
import copy
import csv
from pathlib import Path

from . import unchecked
from .core.refusals import refuse
from .sql_builder.core.shared import counted, in_words, python_literal
from .decision_types import has_columns_written
from .project_files import python_text
from .project_shared import table_name_from_file

# The Reference sheet: one row per column of every Table reference in references/.
REFERENCE_SHEET = Path("references") / "reference_sheet.csv"
# The Reference sheet's columns, the sheet being REFERENCE_SHEET: one row per column
# of every Table reference, "yes" in partition and in_key for its partition columns and the
# Key's columns, and the column's Aliases and description.
SHEET_COLUMNS = ["table", "column", "type", "partition", "in_key", "aliases",
                 "description", "exported_at"]


def column_constants(keyword: ast.keyword, column: str, name: str, column_type: str
                     ) -> list[tuple[ast.Constant, str]]:
    """Each text of a Table(...) call's keyword that names `column`, with what to write in
    its place: in columns=, its key first, as `name`, then its type, as `column_type`; in a
    list, such as key=, each item naming it."""
    value = keyword.value
    if keyword.arg == "columns" and isinstance(value, ast.Dict):
        for key, kind in zip(value.keys, value.values, strict=True):
            if isinstance(key, ast.Constant) and key.value == column:
                found = [(key, python_literal(name))]
                if isinstance(kind, ast.Constant):
                    found.append((kind, python_literal(column_type)))
                return found
        return []
    if isinstance(value, (ast.List, ast.Tuple)):
        return [(item, python_literal(name)) for item in value.elts
                if isinstance(item, ast.Constant) and item.value == column]
    return []


def write_reference_sheet(root: Path, sheet: Path, paths: list[Path], name: str | None
                          ) -> list[str]:
    """Write the Reference sheet from the given paths, replacing just one table's rows
    when named."""
    now = unchecked.now().strftime(unchecked.TIME_SHOWN)
    rows_before = [] if name is None else _reference_sheet_rows(root / sheet)
    had_rows = any(row["table"] == name for row in rows_before)
    rows, left_out = [], []
    for path in paths:
        table_rows = _reference_rows(path, now)
        if not table_rows:
            left_out.append(path.relative_to(root).as_posix())
        else:
            # The table's rows before, by the name it is called by or the one its file gives.
            names = (name, table_rows[0]["table"])
            rows_before = [row for row in rows_before if row["table"] not in names]
            rows += table_rows
    rows = sorted(rows_before + rows, key=lambda row: row["table"])
    with open(root / sheet, "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, SHEET_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tables = len({row["table"] for row in rows})
    report = [f"Wrote {sheet.as_posix()}: {counted(len(rows), 'row')}, "
              f"{counted(tables, 'table')}."]
    if left_out:
        report.append(_left_out_of_sheet(left_out, had_rows))
    return report


def _left_out_of_sheet(files: list[str], had_rows: bool) -> str:
    """What to check in files whose columns the Reference sheet couldn't read."""
    kept = " The sheet kept this table's previous rows." if had_rows else ""
    return (f"The Reference sheet left out {in_words(files)}.{kept} "
            "Fill in every <...>, answer a COLUMNS line still None, and check that both names "
            "match the file. "
            'For example, in tables/ops/jobs.py write jobs = Table("ops.jobs", ...) '
            'or jobs = SavedTable("ops.jobs", ...). Then refresh again.')


def _reference_sheet_rows(path: Path) -> list[dict[str, str]]:
    """The Reference sheet's rows, or none when it hasn't been written yet."""
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as sheet:
        reader = csv.DictReader(sheet)
        columns = reader.fieldnames
        rows = list(reader)
    # A partial refresh must be able to keep every other table's rows before writing.
    if (not columns or sorted(columns) != sorted(SHEET_COLUMNS)
            or any(None in row or None in row.values() for row in rows)):
        refuse(what="The Reference sheet's columns have changed. The refresh stopped "
               "before writing the CSV.",
               why="To keep the other tables' rows, the Project needs each original "
               "column heading exactly once and one field per column in every row.",
               fix="Save any edits elsewhere, then run project.refresh_reference_sheet() "
               "to rebuild the whole sheet.", error=ValueError)
    return rows


def read_reference(path: Path, *, table_file: bool = False
                   ) -> tuple[ast.Module, str, dict[str, ast.expr], dict[str, object]] | None:
    """Read a Table reference or table file without running it. Give its tree, the name
    assigned the table, the call's arguments and its values written out. In 9 the assignment
    and table must match the file, whatever the table's capitals, so an unfinished copy can't
    replace another table's rows.
    A Decision line's name is read as its value, as importing the file does: a column written
    COLUMN_1_NAME or "sum_minutes" is the answer, or the proposed name until there is one.
    Return None if the file doesn't parse or the name and columns aren't written out."""
    from . import project  # it imports this file

    try:
        tree = ast.parse(python_text(path))
    except (SyntaxError, ValueError):
        return None
    found = _table_call(tree, path.stem if table_file else None)
    if found is None:
        return None
    variable, table_call = found
    arguments = dict(zip(("name", "columns"), table_call.args))
    arguments |= {given.arg: given.value for given in table_call.keywords
                  if given.arg is not None}
    decisions = DecisionsRead(dict(values_named(tree)))
    try:
        values = {argument: ast.literal_eval(decisions.visit(copy.deepcopy(node)))
                  for argument, node in arguments.items()
                  if argument in ("name", "columns", "partitioned_by", "key", "descriptions")}
    except ValueError:
        return None
    if not isinstance(values.get("name"), str) or not isinstance(values.get("columns"), dict):
        return None
    if table_file and (project.in_small_letters(values["name"])
                       != project.in_small_letters(table_name_from_file(path))):
        return None
    return tree, variable, arguments, values


class DecisionsRead(ast.NodeTransformer):
    """Write a Decision line's value in place of its name, and the value `or` gives in place
    of a choice such as COLUMN_1_NAME or "sum_minutes"."""

    def __init__(self, assigned: dict[str, ast.expr]) -> None:
        self.assigned = assigned

    def visit_Name(self, node: ast.Name) -> ast.expr:
        value = self.assigned.get(node.id)
        return node if value is None or not _is_written_out(value) else value

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.expr:
        self.generic_visit(node)
        if not isinstance(node.op, ast.Or):
            return node
        for value in node.values:
            if not _is_written_out(value):
                return node
            if ast.literal_eval(value):
                return value
        return node.values[-1]


def _is_written_out(value: ast.expr) -> bool:
    """Whether a value is one written in the file, such as "mins" or {"job_id": "bigint"}."""
    try:
        ast.literal_eval(value)
    except ValueError:
        return False
    return True


def _table_call(tree: ast.Module, table: str | None) -> tuple[str, ast.Call] | None:
    """The first top-level Table assignment, or the Table or SavedTable named `table`."""
    calls = ("Table", "SavedTable") if table is not None else ("Table",)
    for target, value in values_named(tree):
        if table is not None and target != table:
            continue
        if isinstance(value, ast.Call) and function_called(value) in calls:
            return target, value
    return None


def saved_table_call(tree: ast.Module, table: str) -> ast.Call | None:
    """The call that makes the table named `table` in its own file; None for none."""
    found = _table_call(tree, table)
    return found[1] if found is not None else None


def reference_columns(path: Path) -> tuple[str, dict[str, str]] | None:
    """A Table reference file's table, by its name, and its columns with their types, read
    without running it, as the Reference sheet reads them: None for a file the sheet leaves
    out, one that doesn't parse, has no Table(...), or whose columns are still 8.x's
    <COLUMNS>. The Lineage state reads it (Toolbox 8.8, ticket 01)."""
    read = read_reference(path)
    if read is None or not has_columns_written(python_text(path)):
        return None
    values = read[3]
    return values["name"], {column: kind or "" for column, kind in values["columns"].items()}


def _reference_rows(path: Path, now: str
                    ) -> list[dict[str, object]] | None:
    """The Reference sheet's rows for one file, read without running it. Take the columns
    from Table(...) or SavedTable(...) and the Aliases that read one column.
    Return None for a file that doesn't parse or doesn't give its columns yet."""
    read = read_reference(path, table_file=True)
    if read is None:
        return None
    tree, variable, _, values = read
    if not has_columns_written(python_text(path)):
        return None
    # convert's stand-in for the columns, until its COLUMNS line is answered.
    if any(column.startswith("<") for column in values["columns"]):
        return None
    assigned = values_named(tree)
    aliases: dict[str, list[str]] = {}
    for target, value in assigned:
        columns_read = {node.attr for node in ast.walk(value)
                        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                        and node.value.id == variable}
        if len(columns_read) == 1:  # an Alias of one column, or a condition on it alone
            shown = target if isinstance(value, ast.Attribute) else f"{target} (a condition)"
            aliases.setdefault(columns_read.pop(), []).append(shown)
    key = values.get("key") or []
    key = [key] if isinstance(key, str) else list(key)
    partitions = values.get("partitioned_by") or []
    partitions = [partitions] if isinstance(partitions, str) else list(partitions)
    descriptions = values.get("descriptions") or {}
    rows = []
    for column, kind in values["columns"].items():
        rows.append({"table": values["name"], "column": column, "type": kind or "",
                     "partition": "yes" if column in partitions else "",
                     "in_key": "yes" if column in key else "",
                     "aliases": "; ".join(aliases.get(column, [])),
                     "description": descriptions.get(column, ""), "exported_at": now})
    return rows


def values_named(tree: ast.Module) -> list[tuple[str, ast.expr]]:
    """Each top-level `name = value` line of a file, as (name, value), in order."""
    return [(node.targets[0].id, node.value) for node in tree.body
            if isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)]


def function_called(call: ast.Call) -> str | None:
    """The name a call calls, such as Table for Table(...) or sqlglot_composer.Table(...)."""
    function = call.func
    if isinstance(function, ast.Name):
        return function.id
    return getattr(function, "attr", None)
