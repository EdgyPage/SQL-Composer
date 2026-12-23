"""A Table reference's file read as text, its code never run: its columns, their types and what
each says, the Reference sheet of every table's columns, and a column's line written again.
"""

from __future__ import annotations

import ast
import csv
import re
from pathlib import Path

from . import unchecked
from .core.refusals import refuse
from .core.shared import counted, in_words, python_literal, singular_or_plural, split_table_name
from .core.tables import Table
from .decision_types import has_columns_written
from .notebooks import read_cells_if_readable
from .project_files import (
    BUILDING_BLOCK, REFERENCE, SCHEDULED_RUN, TABLE_FOLDER, project_folder, table_references,
    table_stem, working_folder,
)
from .project_shared import table_name_from_file, unrecorded_lines

# The Reference sheet: one row per column of every Table reference in references/.
REFERENCE_SHEET = Path("references") / "reference_sheet.csv"
# The Reference sheet's columns, the sheet being REFERENCE_SHEET: one row per column
# of every Table reference, "yes" in partition and in_key for its partition columns and the
# Key's columns, and the column's Aliases and description.
SHEET_COLUMNS = ["table", "column", "type", "partition", "in_key", "aliases",
                 "description", "exported_at"]
# What warehouse.py's query and execute say first, as a RuntimeError, when called before the
# notebook connected (Toolbox 8.6): a Project action that adds a Table reference for you reads
# it as no connection given, and stops before it writes anything.
NO_CONNECTION = "No connection: call connect(...) first."


def files_holding_logic(root: Path) -> list[Path]:
    """Each file of the Project that holds a table's logic, in path order: each Table notebook
    and its Hive, each Building block, and each Scheduled run and its Hive."""
    return sorted([*root.glob(f"{TABLE_FOLDER.folder}/*/*.ipynb"),
                   *root.glob(f"{TABLE_FOLDER.folder}/*/*.hql"),
                   *root.glob(f"{BUILDING_BLOCK.folder}/*.py"),
                   *root.glob(f"{SCHEDULED_RUN.folder}/*/*.ipynb"),
                   *root.glob(f"{SCHEDULED_RUN.folder}/*/*.hql")])


def write_column_changed(t: Table, column: str, name: str, column_type: str,
                         call: str) -> list[str]:
    """For admin.change_column, as `call`: in the Project you're working in, write the
    column's line in the table's Table reference again, as `name` of `column_type`, the column
    named so in the rest of its Table(...) call and in its Aliases too, and record the Lineage
    state; then name each notebook, Building block and Scheduled run whose logic names the old
    column, writing none. A line saying each, for show_hive to print; outside a Project, the
    line to write by hand."""
    line = f"{python_literal(name)}: {python_literal(column_type)}"
    root = project_folder(working_folder())
    if root is None or not REFERENCE.path(root, table_stem(t._name)).is_file():
        return [f"Change the column in its Table reference to match, its line as {line}."]
    path = REFERENCE.path(root, table_stem(t._name))
    shown = REFERENCE.shown(table_stem(t._name))
    text = path.read_text(encoding="utf-8")
    written = _reference_with_column_changed(text, t, column, name, column_type)
    if written is None and f"{python_literal(name)}:" in text:
        lines = [f"{shown}'s line for {name} is there already: check it says {line}."]
    elif written is None:
        lines = [f"{shown} has no line for {column} in its columns: change it by hand, its "
                 f"line as {line}."]
    else:
        path.write_text(written, encoding="utf-8")
        lines = [f"Wrote {shown}'s line for {column} again, as {line}, so it matches the "
                 "table once this is sent.", *unrecorded_lines(root, call)]
    naming = _logic_naming_column(root, t, column)
    if naming:
        lines.append(f"{in_words(naming)} name {column} in their logic, which this doesn't "
                     "change: change each by hand, or its next run stops at the old name.")
    return lines


def _reference_with_column_changed(text: str, t: Table, column: str, name: str,
                                   column_type: str) -> str | None:
    """A Table reference's text with `column` written as `name` of `column_type`: its key and
    value in columns=, each item naming it in the Table(...) call's other lists, such as key=,
    and each Alias naming it, as daily_runs.runs; None when columns= has no key `column`."""
    call = _table_call_in(text, t._name)
    if call is None:
        return None
    data = text.encode("utf-8")
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    edits = []
    is_in_columns = False
    for argument in call.keywords:
        constants = column_constants(argument, column, name, column_type)
        if argument.arg == "columns" and constants:
            is_in_columns = True
        for constant, written in constants:
            edits.append((starts[constant.lineno - 1] + constant.col_offset,
                          starts[constant.end_lineno - 1] + constant.end_col_offset, written))
    if not is_in_columns:
        return None
    for start, end, written in sorted(edits, reverse=True):
        data = data[:start] + written.encode("utf-8") + data[end:]
    variable = re.escape(split_table_name(t._name)[1])
    return re.sub(rf"(?<![\w.])({variable})\.{re.escape(column)}(?!\w)", rf"\1.{name}",
                  data.decode("utf-8"))


def _table_call_in(text: str, name: str) -> ast.Call | None:
    """The Table(...) call of a Table reference's text that makes the table `name`, or None."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        is_table = (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "Table")
        if is_table and node.args and isinstance(node.args[0], ast.Constant) and (
                node.args[0].value == name):
            return node
    return None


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


def _logic_naming_column(root: Path, t: Table, column: str) -> list[str]:
    """Each Table notebook, Building block and Scheduled run of the Project whose code names
    the column of `t`: as daily_runs.runs or mart.daily_runs.runs, or, in the table's own
    notebook, which writes it, by its name in quotes. By their paths in the Project."""
    database, short = split_table_name(t._name)
    attribute = re.compile(rf"(?<![\w.])(?:{re.escape(database)}\.)?{re.escape(short)}\."
                           rf"{re.escape(column)}(?!\w)")
    quoted = re.compile(rf"([\"']){re.escape(column)}\1")
    own = TABLE_FOLDER.path(root, table_stem(t._name))
    found = []
    for path in files_holding_logic(root):
        if path.suffix == ".hql":
            # The Hive export_hive wrote from the notebook beside it, which it writes again.
            continue
        code = path.read_text(encoding="utf-8")
        if path.suffix == ".ipynb":
            cells = read_cells_if_readable(path)
            if cells is None:
                # A notebook Jupyter can't open, which the search passes over.
                continue
            code = "\n".join(text for kind, text in cells if kind == "code")
        if attribute.search(code) or (path.parent == own and quoted.search(code)):
            found.append(path.relative_to(root).as_posix())
    return found


def types_by_reference(root: Path) -> dict[str, dict[str, str]]:
    """Each Table reference's columns and types, by its table's name."""
    types = {}
    for path in table_references(root):
        read = read_reference(path)
        if read is not None:
            _, _, _, values = read
            types[values["name"]] = dict(values["columns"])
    return types


def write_reference_sheet(root: Path, sheet: Path, paths: list[Path], name: str | None, *,
                          table_files: bool = False) -> list[str]:
    """Write the Reference sheet from the given paths, replacing just one table's rows
    when named. In 9, read table files (Table or SavedTable) in place of Table references."""
    now = unchecked.now().strftime(unchecked.TIME_SHOWN)
    rows_before = [] if name is None else _reference_sheet_rows(root / sheet)
    had_rows = any(row["table"] == name for row in rows_before)
    rows, left_out = [], []
    for path in paths:
        table_rows = _reference_rows(path, now, table_file=table_files)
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
        report.append(_left_out_of_sheet(left_out, table_files, had_rows))
    return report


def _left_out_of_sheet(files: list[str], table_files: bool, had_rows: bool) -> str:
    """What to check in files whose columns the Reference sheet couldn't read."""
    if table_files:
        kept = " The sheet kept this table's previous rows." if had_rows else ""
        return (f"The Reference sheet left out {in_words(files)}.{kept} "
                "Fill in every <...> and check that both names match the file. "
                'For example, in tables/ops/jobs.py write jobs = Table("ops.jobs", ...) '
                'or jobs = SavedTable("ops.jobs", ...). Then refresh again.')
    until_then = "."
    if had_rows:
        until_then = ", and its rows from before are kept until then."
    return ("Left out, since "
            f"{singular_or_plural(len(files), 'it', 'each')} can't be read "
            f"yet: {', '.join(files)}. Fill in every <...> in it, and check it "
            f"holds a Table(...) call, then refresh again{until_then}")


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
    and table must match the file, so an unfinished copy can't replace another table's rows.
    Return None if the file doesn't parse or the name and columns aren't written out."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError):
        return None
    found = _table_call(tree, path.stem if table_file else None)
    if found is None:
        return None
    variable, table_call = found
    arguments = dict(zip(("name", "columns"), table_call.args))
    arguments |= {given.arg: given.value for given in table_call.keywords
                  if given.arg is not None}
    try:
        values = {argument: ast.literal_eval(node) for argument, node in arguments.items()
                  if argument in ("name", "columns", "partitioned_by", "key", "descriptions")}
    except ValueError:
        return None
    if not isinstance(values.get("name"), str) or not isinstance(values.get("columns"), dict):
        return None
    if table_file and values["name"] != table_name_from_file(path):
        return None
    return tree, variable, arguments, values


def _table_call(tree: ast.Module, table: str | None) -> tuple[str, ast.Call] | None:
    """The first top-level Table assignment, or the named Table or SavedTable in 9."""
    calls = ("Table", "SavedTable") if table is not None else ("Table",)
    for target, value in _simple_assignments(tree):
        if table is not None and target != table:
            continue
        if isinstance(value, ast.Call) and function_called(value) in calls:
            return target, value
    return None


def reference_columns(path: Path) -> tuple[str, dict[str, str]] | None:
    """A Table reference file's table, by its name, and its columns with their types, read
    without running it, as the Reference sheet reads them: None for a file the sheet leaves
    out, one that doesn't parse, has no Table(...), or whose columns are still new_table's
    <COLUMNS>. The Lineage state reads it (Toolbox 8.8, ticket 01)."""
    read = read_reference(path)
    if read is None or not has_columns_written(path.read_text(encoding="utf-8")):
        return None
    values = read[3]
    return values["name"], {column: kind or "" for column, kind in values["columns"].items()}


def _reference_rows(path: Path, now: str, *, table_file: bool
                    ) -> list[dict[str, object]] | None:
    """The Reference sheet's rows for one file, read without running it. Take the columns
    from Table(...) or, in 9, SavedTable(...) and the Aliases that read one column.
    Return None for a file that doesn't parse or doesn't give its columns yet."""
    read = read_reference(path, table_file=table_file)
    if read is None:
        return None
    tree, variable, _, values = read
    if not has_columns_written(path.read_text(encoding="utf-8")):
        return None
    assigned = _simple_assignments(tree)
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


def _simple_assignments(tree: ast.Module) -> list[tuple[str, ast.expr]]:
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
