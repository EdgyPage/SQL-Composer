"""One Project action to change a column from a table through its readers, and what a Saved
table needs whose columns in the warehouse aren't its file's.

Plan from the writes, not the imports. Only run() can install a plan. Keep the outstanding
steps beside the Run log so that another session can finish the same request.

project.check(query) and a Conversion compare a table's columns with the warehouse's here, so
both say the same: the ALTERs to run, or to drop the table only where no ALTER would do.
"""
from __future__ import annotations

import ast
import contextlib
import datetime
import difflib
import hashlib
import json
import keyword
import os
import re
import sys
import warnings
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import NamedTuple, NoReturn

import pandas as pd

from . import lineage, project, scheduled_runs, saved_tables, unchecked
from .core import conditions, describe, kinds
from .core.clauses import Statement, derived_tables
from .core.refusals import refuse
from .core.run_values import as_day, stand_ins
from .sql_builder.core.hive_types import hive_type_name, is_type_change_allowed
from .sql_builder.core.shared import (escaped_literal, in_words, items_of, possessive,
                                      python_literal, singular_or_plural, split_table_name)
from .core.tables import TABLE_NAME, Table, _same_type, is_unchecked
from .sql_builder.core.trees import SIMPLE_NAME, is_hive_type
from .lineage import graph, project_lineage
from .notebooks import read_cells_if_readable
from .project_files import (
    REMOVED, SCHEDULED_RUN, blocks_read, bytes_to_write, modules_imported, new_archive_path,
    python_text, replace_file, text_to_edit,
)
from .project_log import what_it_does
from .python_steps import PythonStep
from .running import statements_within, to_hive
from .schedule import backfill
from .unchecked import UncheckedStatement
from .project_shared import ProjectReport, one_line_message

_ACTION = "change_column"
_PENDING = Path("admin/change_column/pending.json")
_CANCEL = "project.cancel_column_change()"


def _stop_change(what: str, why: str, fix: str, opt_out: str | None = None) -> NoReturn:
    refuse(what=f"project.change_column: {what}", why=why, fix=fix, opt_out=opt_out,
           error=ValueError)


@dataclass
class Request:
    column: str
    column_type: str | None
    first: str
    finals: list[str]
    leave_out: list[str]

    def cell(self) -> str:
        column = python_literal(self.column)
        how = "remove=True" if self.column_type is None else python_literal(self.column_type)
        to = escaped_literal(self.finals[0] if len(self.finals) == 1 else self.finals)
        skip = f", leave_out={escaped_literal(self.leave_out)}" if self.leave_out else ""
        return (f"change = project.change_column({column}, {how}, "
                f"from_table={python_literal(self.first)}, to={to}{skip})")


@dataclass
class TableChange:
    name: str
    kind: str
    column_inputs: list[str]
    read_tables: list[str]
    before: dict[str, str | None]
    partitions: list[str]
    decision: str
    # The file before the change, as the Project proposes it, and as the change last read it,
    # which is "" until the Project has edited the file.
    original_text: str
    proposed_text: str
    edited_text: str = ""
    alter: str = "waiting"
    written: list[str] = field(default_factory=list)
    # The History tables on the path, itself among them, whose other days its write reads.
    reads_other_days_of: list[str] = field(default_factory=list)

    @property
    def file(self) -> str:
        return project.table_file_path(self.name)

    def columns(self, request: Request) -> dict[str, str | None]:
        columns = {key: value for key, value in self.before.items()
                   if key not in self.partitions and key != request.column}
        if request.column_type is not None:
            columns[request.column] = request.column_type
        for name in self.partitions:
            columns[name] = self.before[name]
        return columns


@dataclass
class Progress:
    request: Request
    changes: list[TableChange]
    days: list[str]
    # The file of each table the changed tables read that keeps its columns.
    input_texts: dict[str, str]
    ready: bool = False
    # The History tables you said give the same rows on every Run day.
    same_rows_each_day: list[str] = field(default_factory=list)
    # Each Building block those tables' files import, and each one that block imports, by its
    # path from the Project's folder, with its text as the change last read it.
    block_texts: dict[str, str] = field(default_factory=dict)

    def save(self, root: Path) -> None:
        replace_file(root / _PENDING, json.dumps(asdict(self), indent=2).encode("utf-8"))

    def files(self) -> list[str]:
        """Each table whose file decides what the change writes."""
        return [*self.input_texts, *(change.name for change in self.changes)]

    def forget_tables(self, root: Path) -> None:
        """Have the notebook's next import read the tables, and each Building block, afresh,
        including values built at import time."""
        saved_tables.forget_written_modules(root / project.table_file_path(name)
                                        for name in self.files())
        for module in list(sys.modules):
            if module.split(".")[0] == project.BLOCKS:
                del sys.modules[module]

    def check_files(self, root: Path) -> None:
        """Refuse to write from a table's file, or a Building block, edited since this run
        checked it."""
        texts = dict(self.input_texts)
        for change in self.changes:
            texts[change.name] = change.edited_text
        _check_unchanged(root, texts, self.block_texts)

    def take_edits(self, root: Path) -> list[str]:
        """Read each file edited since the change last read it. Give back the lines that
        differ. The rows written with the old file, and those of its readers, wait again."""
        lines = self.take_block_edits(root)
        for name, before in self.input_texts.items():
            now = text_to_edit(_safe_path(root, name))
            if now != before:
                lines += _edit_lines(project.table_file_path(name), before, now)
                self.input_texts[name] = now
                self._write_again({name})
        for change in self.changes:
            if not change.edited_text:
                continue
            now = text_to_edit(_safe_path(root, change.name))
            if now != change.edited_text:
                lines += _edit_lines(change.file, change.edited_text, now)
                change.edited_text = now
                self._write_again({change.name})
        return lines

    def take_block_edits(self, root: Path) -> list[str]:
        """Read each Building block the tables' files import. Give back the lines that differ
        in one edited since the change last read it. The rows written with the old block wait
        again. A block that is new here has none: a file edited to import it."""
        blocks_by_table = {}
        texts = {}
        for name in self.files():
            blocks = blocks_read(root, _safe_path(root, name), with_prod_copies=True)
            blocks_by_table[name] = {block.relative_to(root).as_posix() for block in blocks}
            for block in blocks:
                texts[block.relative_to(root).as_posix()] = python_text(block)
        edited = {block for block, before in self.block_texts.items()
                  if block in texts and texts[block] != before}
        lines = []
        for block in sorted(edited):
            lines += _edit_lines(block, self.block_texts[block], texts[block])
        self._write_again({name for name, blocks in blocks_by_table.items()
                           if not edited.isdisjoint(blocks)})
        self.block_texts = texts
        return lines

    def _write_again(self, edited: set[str]) -> None:
        """Clear the writes of each edited table and each reader. Lineage order puts a reader
        after what it reads."""
        for change in self.changes:
            if change.name in edited or not edited.isdisjoint(change.read_tables):
                change.written = []
                edited.add(change.name)

    def load_table(self, root: Path, change: TableChange) -> Table:
        """Read the proposed columns from disk and check them before any send."""
        table = project.Project(root).table(change.name)
        expected = change.columns(self.request)
        if (table._name != change.name or table._partitioned_by != change.partitions
                or list(table._columns.items()) != list(expected.items())):
            _stop_change(f"Check the Table reference in {change.file}.",
                         "The columns differ from the preview.",
                         f"Keep the proposed columns in the same order, or run {_CANCEL}.")
        if change.kind != "source" and (
                not isinstance(table, saved_tables.SavedTable)
                or table._logic._file_names.get("KIND") != change.kind
                or table._logic.file_path() != root / change.file):
            _stop_change(f"Check {change.file}.", "The Saved table or its KIND changed.",
                         f"Keep its name and KIND as in the preview, or run {_CANCEL}.")
        return table

    def remaining_days(self) -> list[str]:
        missing: set[str] = set()
        for change in self.changes:
            if change.kind == "history":
                missing.update(set(self.days) - set(change.written))
        return sorted(missing)

    def waiting(self, root: Path) -> str:
        for change in self.open_decisions(root):
            if change.edited_text:
                return (f"open {change.file} and edit the SELECT in preview() and write(). "
                        f"Set {change.decision} = True to confirm both reflect your choice, "
                        "then repeat the two cells below")
        for change in self.changes:
            if not change.edited_text:
                return (f"repeat the two cells below so the Project can finish editing "
                        f"{change.file}")
        for change in self.changes:
            if change.alter == "checking":
                return (f"repeat the two cells below. The Project reads DESCRIBE to check "
                        f"whether {change.name} still needs the ALTER")
            if change.kind != "source" and change.alter != "done":
                return (f"repeat the two cells below. The Project checks the logic "
                        f"and handles the ALTER for {change.name}")
        return f"repeat the two cells below so the Project can {self.next_write()}"

    def open_decisions(self, root: Path) -> list[TableChange]:
        """The changes that still need the user's own SELECT."""
        if self.ready:
            return []
        return [change for change in self.changes if change.decision
                and not (change.edited_text and _answered(root / change.file, change.decision))]

    def next_write(self) -> str:
        for day in self.remaining_days():
            for change in self.changes:
                if change.kind == "history" and day not in change.written:
                    return f"write {change.name} for {day}"
        for change in self.changes:
            if change.kind == "rebuilt" and not change.written:
                return f"write {change.name} once"
        return "finish recording the change"

    def instructions(self, root: Path) -> list[str]:
        days = self.remaining_days() or self.days
        return [f"Column {self.request.column} still waits. Next, {self.waiting(root)}.",
                self.request.cell(),
                f"change.run(query, execute, days={escaped_literal(days)})",
                "Until this is finished or cancelled, a Scheduled run that writes these tables "
                "stops.",
                f"To give up the change, run {_CANCEL}."]


def _changed_lines(before: str, after: str) -> list[str]:
    lines = difflib.unified_diff(before.splitlines(), after.splitlines(), n=0, lineterm="")
    return [line for line in lines
            if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]


def _edit_lines(shown: str, before: str, now: str) -> list[str]:
    return [f"{shown} was edited while the change waited. "
            "The Project uses it as it is now:", *_changed_lines(before, now)]


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_progress(root: Path) -> Progress | None:
    path = root / _PENDING
    if not path.exists():
        return None
    values = json.loads(path.read_text(encoding="utf-8"))
    request = Request(**values.pop("request"))
    changes = [TableChange(**entry) for entry in values.pop("changes")]
    return Progress(request, changes, **values)


def pending_lines(root: Path) -> list[str]:
    try:
        pending = _read_progress(root)
        if pending is None:
            return []
        pending.take_edits(root)
        return pending.instructions(root)
    except (OSError, SyntaxError, ValueError, TypeError, KeyError, AttributeError) as error:
        return [f"Check {_PENDING.as_posix()} before resuming the column change. "
                f"{one_line_message(error)}"]


def tables_waiting(root: Path, *, edited_too: bool = False) -> list[str]:
    """The tables of a change that still waits for an answer or an edit. Their files don't
    agree with each other until change.run() finishes the edits. With `edited_too`, those of a
    change that waits for no more than its ALTERs or its writes as well."""
    with contextlib.suppress(OSError, ValueError, TypeError, KeyError, AttributeError):
        pending = _read_progress(root)
        if pending and (edited_too or not pending.ready):
            return [change.name for change in pending.changes]
    return []


def _answered(path: Path, decision: str) -> bool:
    try:
        tree = ast.parse(path.read_bytes())
    except (SyntaxError, OSError):
        return False
    value = project.decision_value(tree, decision)
    return isinstance(value, ast.Constant) and value.value is True


def _check_request(request: Request, remove: bool) -> None:
    column = request.column
    if not isinstance(column, str) or not SIMPLE_NAME.fullmatch(column):
        _stop_change(f"{column!r} isn't a column name.",
                     "Use letters, digits and underscores, starting with a letter.",
                     'Give a name like "status".')
    kind = request.column_type
    if not isinstance(remove, bool) or (remove and kind is not None):
        _stop_change(f"Check remove= and the type for {column}.",
                     "Only a new column needs a type.",
                     "Give remove=True alone to take a column out.")
    if not remove and (not isinstance(kind, str) or not is_hive_type(kind)):
        _stop_change(f"{column} needs its Hive type.", "Hive adds a column with its type.",
                     'Give a type such as "string", or remove=True to take the column out.')
    names = [request.first, *request.finals, *request.leave_out]
    if not request.finals or not all(_table_name_ok(name) for name in names):
        _stop_change("Check from_table=, to= and leave_out=.",
                     "Each name identifies a table in its Database.",
                     'Use names like "mart.job_days" and give at least one final table.')


def _table_name_ok(name: object) -> bool:
    return isinstance(name, str) and "." in name and TABLE_NAME.fullmatch(name) is not None


class _TableReads:
    """The Project tables and the inputs of each write that builds now."""

    def __init__(self, root: Path) -> None:
        # A write() may import a Building block as it runs, so it is built within this too.
        with stand_ins(), project.files_read_afresh(root):
            files = project_lineage.table_files(root)
            self.tables = {table._name: table for table in files.tables}
            self.errors = files.not_imported
            # Each table's writes as its file gives them, and the one write a change can send.
            self.all_writes: dict[str, list[Statement | UncheckedStatement | PythonStep]] = {}
            self.writes: dict[str, Statement] = {}
            self.reads: dict[str, set[str]] = {}
            for table in files.tables:
                if not isinstance(table, saved_tables.SavedTable):
                    continue
                try:
                    writes = table._writes("project.change_column()")
                    self.all_writes[table._name] = writes
                    inputs = set()
                    for write in writes:
                        inputs.update(graph.tables_read(write))
                    self.reads[table._name] = inputs - {table._name}
                    self.writes[table._name] = backfill.checked_write(table, writes)
                except Exception as error:  # Unrelated tables can still be changed.
                    self.errors[table._name] = error

    def downstream(self, first: str, leave_out: list[str]) -> set[str]:
        found = {first}
        more = True
        while more:
            more = False
            for name, inputs in self.reads.items():
                if name not in found and name not in leave_out and not inputs.isdisjoint(found):
                    found.add(name)
                    more = True
        return found

    def finals(self, source: str) -> list[str]:
        readers = self.downstream(source, [])
        for name in list(readers):
            readers -= self.reads.get(name, set())
        return sorted(readers) or [source]

    def path(self, request: Request) -> list[str]:
        first = request.first
        for name in [first, *request.finals, *request.leave_out]:
            if name in self.errors:
                raise self.errors[name]
            if name not in self.tables:
                _stop_change(f"The Project has no table {name}.",
                             "The change follows the writes in the Project.",
                             "Check the Database and table name.")
        all_paths = self._paths_to(request, [])
        for name in request.leave_out:
            if name not in all_paths or name == first or name in request.finals:
                _stop_change(f"Cannot leave out {name}.",
                             "Only a table between the first and last can be skipped.",
                             "Check leave_out= and the final tables in to=.")
        chosen = self._paths_to(request, request.leave_out)
        for name in chosen:
            if name in self.errors:
                raise self.errors[name]
        writes = [(write, name) for name, write in self.writes.items() if name in chosen]
        # Prefer History among ready tables. A History table that reads a Rebuilt
        # table still has to wait for it, which in_order enforces.
        writes.sort(key=lambda pair: self.tables[pair[1]]._logic._file_names.get("KIND")
                    == "rebuilt")
        ordered = [name for _, name in graph.in_order(writes, "project.change_column()")]
        if first not in ordered:
            ordered.insert(0, first)
        return ordered

    def _paths_to(self, request: Request, skip: list[str]) -> set[str]:
        possible = self.downstream(request.first, skip)
        found: set[str] = set()
        todo = list(request.finals)
        while todo:
            name = todo.pop()
            if name not in possible:
                _stop_change(f"No path from {request.first} to {name}.",
                             "Each final table must read the column through its inputs.",
                             "Check the writes, to= and leave_out=.")
            if name in found:
                continue
            found.add(name)
            if name != request.first:
                todo.extend(self.reads[name] & possible)
        return found


def source_suggestions(root: Path, table: Table, answer: pd.DataFrame) -> list[str]:
    """Offer the actual cells for new warehouse columns, reusing check()'s DESCRIBE."""
    described = describe.description_from_printed(table._name, answer)
    added = [name for name in described.columns
             if name not in table._columns and name not in described.partitioned_by]
    if not added:
        return []
    tables = _TableReads(root)
    readers = tables.downstream(table._name, [])
    finals = tables.finals(table._name)
    # A prod copy whose dev table changes here gets the column when you promote that again.
    finals = [name for name in finals
              if project.dev_table_of(root, name) not in readers] or finals
    lines = ["Optional. To use the two cells, leave the local file alone. "
             "Skip the edit suggested above."]
    if finals != [table._name]:
        lines.append("Choose the final Saved tables in to=. The Project carries "
                     "the column through to those tables.")
    lines.append("Preview one new column below. The second cell adds its entry for you.")
    for name in added:
        lines.append(Request(name, described.columns[name], table._name, finals, []).cell())
    return lines


def _offset(data: bytes, node: ast.AST, *, end: bool = False) -> int:
    """Offsets in the original UTF-8, including its own line endings."""
    line = node.end_lineno if end else node.lineno
    column = node.end_col_offset if end else node.col_offset
    return sum(len(part) for part in data.splitlines(keepends=True)[:line - 1]) + column


def _without_item(data: bytes, starts: list[ast.expr], ends: list[ast.expr],
                  position: int) -> bytes:
    """Remove just the item and its separating comma. Keep neighbouring comments."""
    start = _offset(data, starts[position])
    end = _offset(data, ends[position], end=True)
    if position + 1 < len(starts):
        comma = data.index(b",", end, _offset(data, starts[position + 1]))
    else:
        comma = data.index(b",", _offset(data, ends[position - 1], end=True), start)
    if comma >= end:
        return data[:start] + data[end:comma] + data[comma + 1:]
    return data[:comma] + data[comma + 1:start] + data[end:]


def _checked_reference_columns(t: Table, text: str, path: str) -> ast.Dict:
    """A single, literal, top-level Table or SavedTable assigned to this file's name."""
    call, columns = saved_tables.table_columns_call(text, t, path)
    assignments = [node for node in ast.parse(text).body
                   if isinstance(node, (ast.Assign, ast.AnnAssign))]
    matching = [node for node in assignments if getattr(node.value, "lineno", 0) == call.lineno]
    if len(matching) == 1:
        node = matching[0]
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        names = [target.id for target in targets if isinstance(target, ast.Name)]
        if (names == [t._alias] and ast.dump(node.value) == ast.dump(call)
                and all(isinstance(key, ast.Constant) for key in columns.keys)
                and [key.value for key in columns.keys] == list(t._columns)
                and all(isinstance(value, ast.Constant) for value in columns.values)
                and [value.value for value in columns.values] == list(t._columns.values())):
            return columns
    _stop_change(f"Cannot identify the columns of {t._name} in {path}.",
                 "A change edits only the table's own columns= dictionary.",
                 "Assign the table directly to its name and write out its columns and types.")


def _reference_edit(t: Table, text: str, path: str, request: Request) -> str:
    columns = _checked_reference_columns(t, text, path)
    column = request.column
    if request.column_type is not None:
        if column.lower() in {name.lower() for name in t._columns}:
            _stop_change(f"{t._name} already has {column}.", "Hive ignores letter case.",
                         "Choose a new column name or start at a table without that column.")
        return saved_tables.file_with_columns_changed(text, t, {column: request.column_type},
                                                  {}, path)
    if column not in t._columns:
        _stop_change(f"{t._name} has no {column}.", "The change removes it along the path.",
                     "Check the column name and which tables to include.")
    if column in t._partitioned_by:
        _stop_change(f"{column} partitions {t._name}.",
                     "REPLACE COLUMNS can only change data columns.",
                     "Keep the Partition columns and choose a data column.")
    uses = [t._key or [], t._bucketed_by, t._sorted_by, t._does_not_add_up, t._descriptions]
    if any(column in use for use in uses) or len(columns.keys) == 1:
        _stop_change(f"{t._name} needs {column} in {path}.",
                     "The table must keep its other settings and at least one column.",
                     "Check the Key, sorting, buckets and column descriptions first.")
    position = list(t._columns).index(column)
    return _without_item(text.encode(), columns.keys, columns.values, position).decode()


def _simple_select_arguments(function: ast.FunctionDef) -> list[ast.expr] | None:
    """Only the direct SELECT of the returned statement, never one nested in a query."""
    body = function.body[1:] if ast.get_docstring(function) else function.body
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        return None
    statement = body[0].value
    if not isinstance(statement, ast.Call) or not isinstance(statement.func, ast.Name):
        return None
    if statement.func.id != "statement":
        return None
    selects = [call for call in statement.args if _named_call(call, "SELECT")]
    if len(selects) != 1 or not selects[0].args or selects[0].keywords:
        return None
    arguments = selects[0].args
    if len(arguments) == 1 and isinstance(arguments[0], ast.List):
        return arguments[0].elts
    return arguments


def _named_call(node: ast.expr, name: str) -> bool:
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == name)


def _pass_through(arguments: list[ast.expr], statement: Statement,
                  inputs: list[str], table: saved_tables.SavedTable) -> str | None:
    """Every SELECT argument must come by name from the same identified input."""
    if statement._group_by or statement._distinct or len(inputs) != 1:
        return None
    if len(arguments) != len(statement._outputs):
        return None
    variables = set()
    for argument, (column, name) in zip(arguments, statement._outputs):
        if not isinstance(argument, ast.Attribute) or not isinstance(argument.value, ast.Name):
            return None
        variable = argument.value.id
        source = table._logic._file_names.get(variable)
        if (column._table is None or source is not column._table or source._name != inputs[0]
                or column._name != name or name != argument.attr):
            return None
        variables.add(variable)
    if len(variables) == 1:
        return variables.pop()
    return None


def _select_edit(data: bytes, function: ast.FunctionDef, statement: Statement,
                 t: saved_tables.SavedTable, change: TableChange, request: Request
                 ) -> bytes | None:
    arguments = _simple_select_arguments(function)
    if not arguments:
        return None
    variable = _pass_through(arguments, statement, change.column_inputs, t)
    if not variable:
        return None
    column = request.column
    names = [name for _, name in statement._outputs]
    if request.column_type is None:
        uses = [node for node in ast.walk(function)
                if isinstance(node, ast.Attribute) and node.attr == column]
        if len(uses) != 1 or column not in names or len(names) < 2:
            return None
        return _without_item(data, arguments, arguments, names.index(column))
    return _with_new_output(data, arguments, names, variable, t, request)


def _with_new_output(data: bytes, arguments: list[ast.expr], names: list[str],
                     variable: str, t: saved_tables.SavedTable, request: Request
                     ) -> bytes | None:
    column = request.column
    if keyword.iskeyword(column) or column.startswith("_"):
        return None
    source = t._logic._file_names[variable]
    if t._name == request.first and column not in source._columns:
        return None
    if column in source._columns and not _same_type(source._columns[column] or "",
                                                   request.column_type):
        return None
    value = f"{variable}.{column}".encode()
    for arg, name in zip(arguments, names):
        if name in t._partitioned_by:
            at = _offset(data, arg)
            return data[:at] + value + b", " + data[at:]
    at = _offset(data, arguments[-1], end=True)
    return data[:at] + b", " + value + data[at:]


def _edit_logic(t: saved_tables.SavedTable, write: Statement, text: str, change: TableChange,
                request: Request) -> str:
    functions = [node for node in ast.parse(text).body
                 if isinstance(node, ast.FunctionDef) and node.name in ("preview", "write")]
    if sorted(node.name for node in functions) == ["preview", "write"]:
        preview = t._logic.preview()
        if (kinds.kind(preview) == kinds.READ
                and graph.tables_read(preview) - {change.name} == set(change.read_tables)):
            data = text.encode()
            for function in reversed(functions):
                statement = preview if function.name == "preview" else write
                data = _select_edit(data, function, statement, t, change, request)
                if data is None:
                    break
            else:
                return data.decode()
    column = request.column
    prefix = "REMOVE" if request.column_type is None else "ADD"
    decision = f"{prefix}_{column.upper()}"
    while decision in t._logic._file_names:
        decision += "_HERE"
    change.decision = decision
    sources = in_words([f"{name}.{column}" for name in change.column_inputs])
    if request.column_type is None:
        action = f"remove {column} from both SELECTs"
        if sources:
            action += f" and check uses of {sources}"
    else:
        action = f"choose how to give {column}"
        if sources:
            action += f" from {sources}"
    line = (f"{decision} = None  # Decision: In preview() and write(), {action}. "
            "For totals, decide which rows go together in GROUP_BY. "
            "Set True to confirm both SELECTs match your choice.")
    call, _ = saved_tables.table_columns_call(text, t, change.file)
    lines = text.splitlines(keepends=True)
    lines.insert(call.end_lineno, line + ("\r\n" if "\r\n" in text else "\n"))
    return "".join(lines)


def _safe_path(root: Path, name: str) -> Path:
    if _table_name_ok(name):
        path = root / project.table_file_path(name)
        if path.resolve() == path and path.is_file():
            return path
    _stop_change(f"Check the file for {name}.",
                 "Only a table's own file under tables/ can change.",
                 "Check its name, Database folder and any links.")


def _proposed_change(root: Path, tables: _TableReads, name: str, path: list[str],
                     request: Request) -> TableChange:
    t = tables.tables[name]
    file = _safe_path(root, name)
    text = text_to_edit(file)
    read_tables = tables.reads.get(name, set())
    inputs = read_tables
    kind = "source"
    if isinstance(t, saved_tables.SavedTable):
        kind = t._logic._file_names.get("KIND")
        if kind not in ("history", "rebuilt") or t._logic.file_path() != file:
            _stop_change(f"Check {possessive(name)} KIND and file.",
                         "KIND tells the Project how often to write the table.",
                         'Set KIND to "history" or "rebuilt" in its own file.')
        if name != request.first:
            inputs = inputs.intersection(path)
    change = TableChange(name, kind, sorted(inputs), sorted(read_tables), t._columns,
                         t._partitioned_by, "", text, "")
    open_lines = project.open_decision_lines(file, change.file)
    if open_lines:
        _stop_change(open_lines[0], "The table has an open Decision.",
                     "Answer it before changing a column.")
    proposed = _reference_edit(t, text, change.file, request)
    if isinstance(t, saved_tables.SavedTable):
        backfill.checked_settings(t)
        proposed = _edit_logic(t, tables.writes[name], proposed, change, request)
    _, columns = saved_tables.table_columns_call(proposed, t, change.file)
    if [key.value for key in columns.keys] != list(change.columns(request)):
        _stop_change(f"Check the order of columns in {change.file}.",
                     "Hive lists the data columns first and the Partition columns last.",
                     "Move the Partition columns to the end of columns= in the order in "
                     "partitioned_by=, then preview the change again.")
    change.proposed_text = proposed
    return change


def _new_progress(root: Path, request: Request, tables: _TableReads) -> Progress:
    path = tables.path(request)
    if request.column_type is None:
        _check_no_orc_table(tables, path, request.column)
    changes = []
    input_texts = {}
    with stand_ins(), project.files_read_afresh(root):
        for name in path:
            changes.append(_proposed_change(root, tables, name, path, request))
            for source in tables.reads.get(name, set()) - set(path):
                if source in tables.tables:
                    input_texts[source] = text_to_edit(_safe_path(root, source))
    progress = Progress(request, changes, [], input_texts)
    # Hold each Building block as it is now, so a later edit is seen.
    progress.take_block_edits(root)
    return progress


def _check_no_orc_table(tables: _TableReads, path: list[str], column: str) -> None:
    """Refuse before any edit what Hive refuses after the files have changed."""
    stored_as_orc = []
    for name in path:
        table = tables.tables[name]
        if isinstance(table, saved_tables.SavedTable) and table._stored_as == "ORC":
            stored_as_orc.append(name)
    if not stored_as_orc:
        return
    column_type = tables.tables[stored_as_orc[0]]._columns.get(column) or "string"
    no_value = python_literal(f"CAST(NULL AS {column_type})")
    _stop_change(f"Hive can't take {column} out of {in_words(stored_as_orc)}, stored as ORC.",
                 "A table is stored as ORC unless its file gives another format in "
                 "stored_as=. Hive refuses ALTER TABLE ... REPLACE COLUMNS with fewer columns "
                 "on an ORC table while its schema evolution setting is on. The setting is on "
                 "unless your warehouse turned it off.",
                 f"Keep {column} in columns= and write NULL in it. In the SELECT of preview() "
                 f"and write(), give AS(unchecked_column({no_value}), "
                 f"{python_literal(column)}) in its place. Import AS and unchecked_column from "
                 "sqlglot_composer. The table keeps its columns, so no ALTER is needed.")


def _reads_column(write: Statement | UncheckedStatement | PythonStep, changed: list[str],
                  column: str) -> bool:
    """Whether a write reads the column from one of the changed tables. The Toolbox can't look
    inside a Python step, so one that reads a changed table counts."""
    if kinds.kind(write) == kinds.PYTHON:
        return not graph.tables_read(write).isdisjoint(changed)
    if kinds.kind(write) == kinds.UNCHECKED:
        return (not graph.tables_read(write).isdisjoint(changed)
                and _names_column(write._text, column))
    for table in derived_tables(write):
        if (is_unchecked(table) and not set(table._statement._tables).isdisjoint(changed)
                and _names_column(table._statement._text, column)):
            return True
    for step in statements_within(write):
        aliases = {read.table._alias for read in step._reads if read.table._name in changed}
        trees = [output._tree for output, _ in step._outputs]
        trees += [each._tree for each in [*step._where, *step._having, *step._group_by]]
        trees += [read.on._tree for read in step._reads if read.on is not None]
        for tree in [*trees, *step._order_by]:
            for used in tree.find_all("Column"):
                if used.table in aliases and used.name == column:
                    return True
    return False


def _names_column(hive: str, column: str) -> bool:
    """Whether Hive written by hand names the column or takes every column with a *."""
    return re.search(rf"\b{re.escape(column)}\b|\bSELECT\s+\*|\.\*", hive,
                     re.IGNORECASE) is not None


def _run_names_column(root: Path, notebook: Path, changed: list[str], column: str) -> bool:
    """Whether a Scheduled run, or a Building block it imports, names a changed table and the
    column. Its text is enough, so an unfinished notebook is read too."""
    cells = read_cells_if_readable(notebook) or []
    to_read = [text for kind, text in cells if kind == "code"]
    texts_read = []
    modules: set[str] = set()
    while to_read:
        text = to_read.pop()
        texts_read.append(text)
        imported: set[str] = set()
        with contextlib.suppress(SyntaxError):
            imported.update(modules_imported(text))
        for module in imported - modules:
            block = root.joinpath(*module.split(".")).with_suffix(".py")
            if module.startswith(f"{project.BLOCKS}.") and block.is_file():
                to_read.append(python_text(block))
        modules |= imported
    code = "\n".join(texts_read)
    named = [name for name in changed
             if f"tables.{name}" in modules or re.search(rf"\b{re.escape(name)}\b", code)]
    return bool(named) and re.search(rf"\b{re.escape(column)}\b", code) is not None


def _show_readers_outside(root: Path, tables: _TableReads, progress: Progress) -> None:
    """Name what still reads the column after the change, while no file has changed yet."""
    column = progress.request.column
    changed = [change.name for change in progress.changes]
    readers = []
    for name, writes in tables.all_writes.items():
        if name not in changed and any(_reads_column(write, changed, column)
                                       for write in writes):
            readers.append(f"{name}, in {project.table_file_path(name)}")
    for notebook in sorted((root / SCHEDULED_RUN.folder).glob("*/*.ipynb")):
        if _run_names_column(root, notebook, changed, column):
            readers.append(f"Scheduled run {notebook.parent.name}, in "
                           f"{notebook.relative_to(root).as_posix()}")
    if readers:
        print(f"Outside this change, these read {column} and stop working without it. "
              "Take it out of each one before you run the second cell:")
        print("\n".join(f"  {reader}" for reader in readers))
    not_built = [name for name in tables.errors
                 if name not in changed and name not in tables.all_writes]
    if not_built:
        print(f"The Project couldn't build {in_words(not_built)}. Check there for {column} "
              "yourself.")


def _show_change(root: Path, change: TableChange, request: Request, table: Table) -> None:
    print(change.file)
    if not change.edited_text:
        for line in _changed_lines(text_to_edit(root / change.file), change.proposed_text):
            print(line)
        if change.decision:
            print("Wait for the second cell to pause before editing this file.")
    if change.kind == "source":
        print("The Project edits the local Table reference. "
              "The source stays unchanged in the warehouse.")
    elif change.alter != "done":
        if change.alter == "checking":
            print("In the second cell the Project checks the columns with DESCRIBE.")
            print("The Project sends this ALTER only if the old columns remain.")
        print(to_hive(saved_tables.column_alter(table, request.column, request.column_type)))
    if change.kind == "history":
        print("History table. The Project runs write() for each day in days= not written yet, "
              "as if that day were today.")
        print("Each write replaces the rows the table holds for that day with what its SELECT "
              "gives now.")
    elif change.kind == "rebuilt":
        print("Rebuilt table. The Project replaces the whole table once, "
              "after its inputs are ready.")


def _check_unchanged(root: Path, table_texts: dict[str, str], block_texts: dict[str, str]
                     ) -> None:
    """Refuse when a table's file, by the table's name, or a Building block, by its path, no
    longer holds the text given for it."""
    changed = [f"{possessive(name)} file" for name, text in table_texts.items()
               if text_to_edit(_safe_path(root, name)) != text]
    changed += [block for block, text in block_texts.items()
                if python_text(root / block) != text]
    if changed:
        _stop_change(f"{in_words(changed)} changed.",
                     "The edits and writes were built from another copy.",
                     f"Check {singular_or_plural(len(changed), 'the file', 'each file')} and "
                     "preview the change again.")


def _propose_again(root: Path, tables: _TableReads, progress: Progress) -> list[str]:
    """Build the edit afresh for a file the user edited before the Project did. Give back the
    lines that differ."""
    path = [change.name for change in progress.changes]
    lines = []
    for position, change in enumerate(progress.changes):
        now = text_to_edit(_safe_path(root, change.name))
        if change.edited_text or now in (change.original_text, change.proposed_text):
            continue
        if change.name in tables.errors:
            raise tables.errors[change.name]
        with stand_ins(), project.files_read_afresh(root):
            proposed = _proposed_change(root, tables, change.name, path, progress.request)
        if proposed.read_tables != change.read_tables:
            _stop_change(f"Check the tables read in {change.file}.",
                         "The inputs changed after the preview, so the order may be wrong.",
                         f"Keep the same inputs, or run {_CANCEL} and preview it again.")
        lines += _edit_lines(change.file, change.original_text, now)
        progress.changes[position] = proposed
    return lines


@contextlib.contextmanager
def _try_edits(root: Path, progress: Progress) -> Iterator[None]:
    """Hold the proposed files in place while the block checks them, then put back the old
    ones, so a refused change leaves no table's file ahead of the warehouse."""
    before = {}
    for change in progress.changes:
        if not change.edited_text:
            path = _safe_path(root, change.name)
            before[path] = (path.read_bytes(), path.stat())
    try:
        for change in progress.changes:
            if not change.edited_text:
                replace_file(root / change.file, bytes_to_write(change.proposed_text))
        yield
    finally:
        for path, (data, times) in before.items():
            replace_file(path, data)
            # check() compares a table's .hql with the time of its file.
            os.utime(path, ns=(times.st_atime_ns, times.st_mtime_ns))
        progress.forget_tables(root)


def _install_edits(root: Path, progress: Progress, changes: list[TableChange]) -> None:
    for change in changes:
        if change.edited_text:
            continue
        path = _safe_path(root, change.name)
        # A crash after the file replacement can precede its Lineage recording.
        if text_to_edit(path) != change.proposed_text:
            _check_unchanged(root, {change.name: change.original_text}, {})
            replace_file(path, bytes_to_write(change.proposed_text))
        saved_tables.forget_written_modules([path])
        project.log_action(root, _ACTION, change.name, f"edited {change.file}")
        lineage.record_lineage_state(root, f"{_ACTION} {change.file}")
        change.edited_text = change.proposed_text
        progress.save(root)


def _check_history_writes(root: Path, changes: list[TableChange], days: list[str]) -> None:
    """Catch a write that appends or changes inputs on just one of the chosen days."""
    histories = [change for change in changes if change.kind == "history"]
    if not histories:
        return
    for day in days:
        with conditions.as_of(day), stand_ins(), project.files_read_afresh(root):
            files = project_lineage.table_files(root)
            tables = {table._name: table for table in files.tables}
            for change in histories:
                if change.name in files.not_imported:
                    raise files.not_imported[change.name]
                table = tables[change.name]
                write = backfill.checked_write(table, table._writes("change.run()"))
                backfill.check_inputs(write, change)


def _check_reads_the_run_day(root: Path, changes: list[TableChange], day: str,
                             same_rows_each_day: list[str]) -> None:
    """Refuse a History table whose SELECT gives every day the same rows. Its past days would
    each be replaced with the rows the source holds now."""
    limits: dict[str, list[list[str]]] = {}
    # Over a year apart, so a Run value such as the last Sunday gives another value. The Run
    # values are worked out here, since a stand-in gives the same one on both days.
    for run_day in (as_day(day), as_day(day) - datetime.timedelta(days=400)):
        with (conditions.as_of(run_day), warnings.catch_warnings(),
              project.files_read_afresh(root)):
            warnings.simplefilter("ignore")  # the write itself warns again
            files = project_lineage.table_files(root, works_out_run_values=True)
            tables = {table._name: table for table in files.tables}
            for change in changes:
                if change.kind != "history" or change.name in same_rows_each_day:
                    continue
                # A file that needs the real day to build reads something by it.
                with contextlib.suppress(Exception):
                    write = backfill.checked_write(
                        tables[change.name], tables[change.name]._writes("change.run()"))
                    limits.setdefault(change.name, []).append(backfill.limits_on_inputs(write))
    tables_ignoring_the_day = [name for name, found in limits.items()
                               if len(found) == 2 and found[0] == found[1]]
    if tables_ignoring_the_day:
        accepted = escaped_literal([*same_rows_each_day, *tables_ignoring_the_day])
        _stop_change(f"The write of {in_words(tables_ignoring_the_day)} has no condition on "
                     "the Run day, the day being written.",
                     "It gives the same rows for every day, so each past day's rows would be "
                     "replaced with the rows its source holds now.",
                     "Limit an input by the day, such as "
                     "WHERE(equals(job_runs.dt, run_value(today))).",
                     "if every day should get these rows, add "
                     f"same_rows_each_day={accepted} to change.run(...).")


def _checked_tables(root: Path, progress: Progress) -> dict[str, saved_tables.SavedTable]:
    """Validate every file and both SELECTs before the first ALTER, even on a retry."""
    saved = {}
    progress.forget_tables(root)
    with stand_ins(), project.files_read_afresh(root):
        for change in progress.changes:
            table = progress.load_table(root, change)
            if change.kind != "source":
                backfill.checked_logic(table, change, progress.request)
                saved[change.name] = table
    return saved


def _check_days(root: Path, progress: Progress, days: list[str]) -> None:
    """Check what each History write reads and replaces on the chosen days."""
    _check_history_writes(root, progress.changes, days)
    _check_reads_the_run_day(root, progress.changes, days[0], progress.same_rows_each_day)


def _record_ready(root: Path, progress: Progress) -> None:
    """Every file is edited and checked, so the ALTERs can start or go on."""
    for change in progress.changes:
        if change.decision and not progress.ready:
            project.log_action(root, _ACTION, change.name,
                                 f"checked the answer in {change.file}")
    lineage.record_lineage_state(root, f"{_ACTION} before rewriting rows")
    progress.ready = True
    progress.save(root)


def _matches_columns(actual: dict[str, str], expected: dict[str, str | None]) -> bool:
    return (list(actual) == list(expected)
            and all(_same_type(actual[name], expected[name] or "") for name in actual))


def _has_proposed_columns(root: Path, query: Callable[[str], pd.DataFrame],
                          change: TableChange, request: Request) -> bool:
    """Whether the warehouse holds the proposed columns. Refuse any unexpected schema."""
    send = project.LoggedSend(root, change.name, query)
    found = describe.describe_table(change.name, send, "change.run()")
    if found.partitioned_by == change.partitions:
        if _matches_columns(found.columns, change.columns(request)):
            return True
        if _matches_columns(found.columns, change.before):
            return False
    why = "DESCRIBE matches neither the old nor the proposed columns."
    if request.column_type is None:
        why += " REPLACE COLUMNS would remove any data column missing from the list."
    _stop_change(f"Check the columns of {change.name}.", why,
                 "Check the warehouse connection, column names, order, types and Partitions.")


def _confirmed_alters(root: Path, progress: Progress,
                      query: Callable[[str], pd.DataFrame]) -> set[str]:
    """Check every removal together. REPLACE COLUMNS omits any unlisted data column."""
    request = progress.request
    confirmed = set()
    for change in progress.changes:
        if change.kind == "source":
            continue
        if change.alter != "checking" and request.column_type is not None:
            continue
        changed = _has_proposed_columns(root, query, change, request)
        if change.alter != "checking" and changed != (change.alter == "done"):
            _stop_change(f"Check the columns of {change.name}.",
                         "DESCRIBE differs from the columns the Project recorded.",
                         "Check the warehouse connection and the table before resuming.")
        if changed:
            confirmed.add(change.name)
    return confirmed


def _alter_tables(root: Path, progress: Progress, tables: dict[str, saved_tables.SavedTable],
                  confirmed: set[str], execute: Callable[[str], None]) -> None:
    request = progress.request
    for change in progress.changes:
        if change.kind == "source" or change.alter == "done":
            continue
        if change.name not in confirmed:
            table = tables[change.name]
            alter = saved_tables.column_alter(table, request.column, request.column_type)
            change.alter = "checking"
            progress.save(root)
            try:
                project.LoggedSend(root, change.name, execute)(to_hive(alter))
            except BaseException:
                project.log_action(root, _ACTION, change.name, "ALTER outcome unknown")
                raise
        project.log_action(root, _ACTION, change.name, "ALTER completed")
        change.alter = "done"
        progress.save(root)


class ColumnChange:
    """A preview. Only run() edits the Project and sends the changes."""

    def __init__(self, root: Path, progress: Progress) -> None:
        self._root = root
        self._progress = progress
        self._files = {name: text_to_edit(_safe_path(root, name)) for name in progress.files()}
        self._pending = self._pending_digest()

    def _record_request(self, selected: list[str]) -> None:
        root, progress = self._root, self._progress
        if (root / _PENDING).resolve() != root / _PENDING:
            _stop_change("Check admin/change_column.", "The folder points elsewhere.",
                         "Keep the change records inside the Project's admin folder.")
        (root / _PENDING).parent.mkdir(exist_ok=True)
        progress.days = selected
        progress.save(root)
        project.log_action(root, _ACTION, progress.request.first,
                             f"{progress.request.cell()} for {escaped_literal(selected)}")

    def _pending_digest(self) -> str:
        path = self._root / _PENDING
        return _file_digest(path) if path.exists() else ""

    def _check_days_given(self, selected: list[str], empty_days: list[str],
                          same_rows_each_day: list[str]) -> None:
        """Check each day and table the call names against the change."""
        recorded = self._progress.days
        if (not selected or sorted(set(selected)) != selected
                or (recorded and not set(selected).issubset(recorded))):
            _stop_change("Check the Run days.",
                         "The change needs its original days or some of them, in order.",
                         "Give days_between(first, last) or the days project.check() shows.")
        if not set(empty_days).issubset(recorded or selected):
            _stop_change("Check empty_days=.", "It names days this change writes.",
                         "Give only days from days=, such as the one the refusal named.")
        histories = [change.name for change in self._progress.changes
                     if change.kind == "history"]
        if not set(same_rows_each_day).issubset(histories):
            _stop_change("Check same_rows_each_day=.",
                         "It names History tables this change writes.",
                         f"Choose from {escaped_literal(histories)}.")

    def run(self, query: Callable[[str], pd.DataFrame], execute: Callable[[str], None], *,
            days: list[datetime.date | int | str],
            empty_days: list[datetime.date | int | str] | None = None,
            same_rows_each_day: list[str] | None = None) -> None:
        """Apply the file edits, change the columns in the warehouse and rewrite rows.

        If this cell pauses for a Decision, open the file it names. Edit the SELECT in
        preview() and the one in write(). Set the Decision to True to confirm both give
        the rows you want. Save the file and repeat the two cells from project.check().

        Give days_between(first, last) to include both dates. For each day the Project
        runs each History table's write() as of that day, for example to replace that
        day's Partition. It replaces each Rebuilt table in full once, after the tables
        it reads are ready.

        Before each History write, the Project counts the rows its SELECT gives. If there
        are none, it leaves the rows the table holds for that day and names the day. To
        replace those rows with none, repeat the two cells and add
        empty_days=["2026-09-23"] to the second.

        The call stops before any edit if a History table's SELECT has no condition on
        the Run day, the day being written, as each day would then get the rows the source
        holds now. To accept that for a table, give same_rows_each_day=["mart.job_list"].

        If a write fails because its SELECT is wrong, fix the table's file and repeat the
        two cells. The Project shows your edit, then writes that table and its readers
        again for each day. To give the change up, run project.cancel_column_change().

        After an interruption, repeat the two cells from project.check(). If an ALTER
        lost its reply, the Project checks the warehouse columns with DESCRIBE before
        deciding whether to send it again. It skips writes already recorded as complete.
        """
        root, progress = self._root, self._progress
        scheduled_runs.check_query_and_execute("change.run(query, execute, days=days)",
                                               query, execute)
        selected = [as_day(day).isoformat() for day in days]
        accepted_days = [as_day(day).isoformat() for day in empty_days or []]
        self._check_days_given(selected, accepted_days, same_rows_each_day or [])
        if self._pending_digest() != self._pending or not (root / project.LOG).is_file():
            _stop_change("Check the Project's records.",
                         "The pending steps changed or admin/log.csv is missing.",
                         "Run project.check() and preview the change again.")
        _check_unchanged(root, self._files, progress.block_texts)
        progress.same_rows_each_day = sorted({*progress.same_rows_each_day,
                                              *(same_rows_each_day or [])})
        if not progress.days:
            _check_days(root, progress, selected)
        # A Decision must be answered before any warehouse call. Until then only the file
        # that needs the answer changes: a Scheduled run that writes its table stops, and one
        # that writes the others still writes the old columns.
        if progress.open_decisions(root):
            if not progress.days:
                self._record_request(selected)
            _install_edits(root, progress,
                           [change for change in progress.changes if change.decision])
            print("\n".join(progress.instructions(root)))
            return
        confirmed = self._edit_files(query, selected)
        _alter_tables(root, progress, _checked_tables(root, progress), confirmed, execute)
        if backfill.run(root, progress, selected, query, execute, accepted_days):
            project.log_action(root, _ACTION, progress.request.first,
                                 f"completed {progress.request.column}")
            (root / _PENDING).unlink()
            print(f"Finished changing {progress.request.column}.")
        else:
            print("\n".join(progress.instructions(root)))

    def _edit_files(self, query: Callable[[str], pd.DataFrame], selected: list[str]
                    ) -> set[str]:
        """Check the proposed files and the warehouse's columns, then edit the files. Give
        back the tables whose warehouse columns need no ALTER any more."""
        root, progress = self._root, self._progress
        # Once the files are edited, a resumed change checks them as the user left them, since a
        # mended SELECT may have lost its limit on the Run day.
        with _try_edits(root, progress):
            _checked_tables(root, progress)
            if progress.days:
                _check_days(root, progress, progress.days)
        # Catch a stale warehouse schema before installing even the first file edit.
        confirmed = _confirmed_alters(root, progress, query)
        _check_unchanged(root, self._files, progress.block_texts)
        if not progress.days:
            self._record_request(selected)
        _install_edits(root, progress, progress.changes)
        _checked_tables(root, progress)
        _record_ready(root, progress)
        return confirmed


def preview_change(root: Path, column: str, column_type: str | None, first: str,
                   to: str | list[str], remove: bool, leave_out: list[str] | None
                   ) -> ColumnChange:
    request = Request(column, column_type, first, items_of(to), items_of(leave_out or []))
    _check_request(request, remove)
    pending = _read_progress(root)
    if pending and pending.request != request:
        _stop_change(f"A change to {pending.request.column} still waits.",
                     "Finish one change before starting another.",
                     "\n".join(pending.instructions(root)))
    tables = _TableReads(root)
    if pending:
        progress = pending
        edits = progress.take_edits(root) + _propose_again(root, tables, progress)
        if edits:
            print("\n".join(edits))
    else:
        progress = _new_progress(root, request, tables)
    preview = ColumnChange(root, progress)
    if remove:
        _show_readers_outside(root, tables, progress)
        print("Text files are read by position. Removing a column can put values from "
              "existing rows under the wrong headings until you rewrite those rows.")
        print("Hive reads Parquet by name unless your warehouse sets "
              "parquet.column.index.access to true, so this rarely applies to Parquet. The "
              "Project removes no column from a table stored as ORC.")
    for change in progress.changes:
        if change.name not in tables.tables:
            raise tables.errors[change.name]
        _show_change(root, change, request, tables.tables[change.name])
    if pending:
        print("\n".join(pending.instructions(root)))
    else:
        print("To apply these edits, replace the example dates with yours and run this cell.")
        print('change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))')
    return preview


def cancel_change(root: Path) -> ProjectReport:
    """Put back each file whose ALTER wasn't sent, and archive the change that waited."""
    pending = _read_progress(root)
    if pending is None:
        refuse(what=f"{_CANCEL} found no column change to cancel.",
               why="It gives up a change that change.run() started and didn't finish.",
               fix="Run project.check() to see what waits on you.", error=ValueError)
    request = pending.request
    archive = new_archive_path(root, _ACTION, unchecked.now())
    archive.mkdir(parents=True)
    altered = [change.name for change in pending.changes if change.alter != "waiting"]
    lines = []
    for change in pending.changes:
        if change.name in altered:
            lines += _altered_lines(change, pending)
        elif _is_read_by_an_altered_table(change, pending):
            lines.append(f"{change.file} keeps {request.column}, as a table already changed "
                         "reads it there.")
        else:
            lines += _put_back(root, change, archive)
            gone = [name for name in change.column_inputs if name in altered]
            if request.column_type is None and gone:
                lines.append(f"{change.file} reads {request.column} from {in_words(gone)}, "
                             "which no longer has it. Take it out of both SELECTs.")
    pending.forget_tables(root)
    sent = f"ALTERs sent for {in_words(altered)}" if altered else "no ALTER was sent"
    project.log_action(root, "cancel_column_change", request.first,
                         f"cancelled the change to {request.column}; {sent}")
    lines += saved_tables.record_the_tables_lineage_state(root, _CANCEL)
    # Last, so a cancel that stops partway can run again.
    (root / _PENDING).replace(archive / _PENDING.name)
    return ProjectReport([
        f"Cancelled the change to {request.column}: {sent}.", *lines,
        f"Its record is in {REMOVED}/{archive.name}/."])


def _is_read_by_an_altered_table(change: TableChange, pending: Progress) -> bool:
    """Whether an altered table's SELECT needs the new column in this Table reference."""
    if change.kind != "source" or pending.request.column_type is None:
        return False
    return any(reader.alter != "waiting" and change.name in reader.column_inputs
               for reader in pending.changes)


def _altered_lines(change: TableChange, pending: Progress) -> list[str]:
    """What the warehouse and the file hold for a table whose ALTER was sent."""
    line = f"The ALTER of {change.name} was sent, so {change.file} keeps the change."
    if change.alter == "checking":
        line = (f"The ALTER of {change.name} was sent, but no answer says it worked. "
                f"{change.file} keeps the change. Run DESCRIBE {change.name} to check that "
                "the warehouse has the same columns.")
    lines = [line]
    if change.kind == "rebuilt" and not change.written:
        lines.append(f"Its rows weren't written again. Write {change.name} once more.")
    missing = sorted(set(pending.days) - set(change.written))
    if change.kind == "history" and missing:
        lines.append(f"Its rows weren't written again for {in_words(missing)}.")
    return lines


def _put_back(root: Path, change: TableChange, archive: Path) -> list[str]:
    """Give the file its text from before the change, keeping a copy of what it held."""
    path = root / change.file
    if not path.is_file():
        return [f"{change.file} isn't there, so nothing was put back."]
    now = text_to_edit(_safe_path(root, change.name))
    if now == change.original_text or (not change.edited_text and now != change.proposed_text):
        return []
    archived_file = archive / change.file
    archived_file.parent.mkdir(parents=True, exist_ok=True)
    archived_file.write_bytes(path.read_bytes())
    replace_file(path, bytes_to_write(change.original_text))
    return [f"Put {change.file} back as it was before the change. A copy of what it held is "
            f"in {archived_file.relative_to(root).as_posix()}."]


# --- A Saved table's columns, beside the warehouse's ------------------------------------------

# The Decision line you add to a table's file to say that it is right as it is. It is here, as
# onboarding/ may import this file and only upgrade_driver.py may import onboarding/.
SETTLED_BY = "RIGHT_AS_IT_IS"
_WHERE = "in admin/workbench.ipynb, once its connect(...) is filled in"
PAST_DAYS = 'the how-to "Load a table\'s past days"'
# What drops a table and makes it as its file has it, once its Hive is seen to be built.
DROP_AND_CREATE = [
    "table.hive()  # This stops here, with nothing dropped, if its Hive can't be built.",
    "table.change(execute, drop_table=True)", "table.create(execute)"]


class ToRun(NamedTuple):
    """What puts a table in the warehouse right: why, in sentences, and the lines to copy."""

    why: str
    code: list[str]

    def in_words(self) -> str:
        """The sentences, then the lines to copy, if there are any yet, and where to run
        them."""
        if not self.code:
            return self.why
        lines = "\n".join(f"    {line}" for line in self.code)
        return f"{self.why} Run this {_WHERE}:\n{lines}"


class _Altered(NamedTuple):
    """A column of a table in the warehouse, `column`, and what its file gives in its place:
    its `name` and its type, `kind`, each "" where it stays as it is."""

    column: str
    name: str
    kind: str

    def in_words(self) -> str:
        if not self.name:
            return f"make {self.column} {self.kind}"
        renamed = f"rename {self.column} to {self.name}"
        return f"{renamed} and make it {self.kind}" if self.kind else renamed

    def call(self) -> str:
        """The Admin statement that changes it, of `in_warehouse`, the table as it is there."""
        given = [python_literal(self.column)]
        if self.name:
            given.append(f"name={python_literal(self.name)}")
        if self.kind:
            given.append(f"type={python_literal(self.kind)}")
        return f"admin.change_column(in_warehouse, {', '.join(given)})"


def is_in_a_column_change(table: saved_tables.SavedTable) -> bool:
    """Whether a project.change_column() left half done changes the table: it sends the table's
    ALTER itself, and project.check() says how to go on with it."""
    root = table._logic.file_path().parents[2]  # tables/<db>/<table>.py is in the Project
    return table._name in tables_waiting(root, edited_too=True)


def line_of_warehouse_columns(table: saved_tables.SavedTable, held: describe.Description
                              ) -> str:
    """What to do about a Saved table the warehouse holds with the columns `held`, which aren't
    its file's: the ALTERs to run, or, where none would do, how to make it again. "" for a table
    with the same, one whose file waits for its columns, and one of a column change left half
    done, which sends its own ALTERs. A file that says RIGHT_AS_IT_IS = True has one only for a
    column whose name the warehouse's table hasn't got, as a read or a write then fails."""
    if (not held.columns or saved_tables.needs_columns(table)
            or is_in_a_column_change(table)):
        return ""
    differences = how_they_differ(held, table)
    if not differences:
        return ""
    to_run = alters_to_run(table, held, differences)
    if table._logic._file_names.get(SETTLED_BY) is True:
        has_every_name = {name.lower() for name in table._columns} <= {
            name.lower() for name in held.columns}
        if to_run is None or has_every_name:
            return ""
    return (to_run or _refill_to_run(table, differences)).in_words()


def how_they_differ(held: describe.Description, table: Table) -> list[str]:
    """How the columns `held`, those a table has in the warehouse, differ from those its file
    gives, each as a clause; none where a write() by position fills them the same."""
    theirs = {name.lower(): kind for name, kind in held.columns.items()}
    ours = {name.lower(): kind or "" for name, kind in table._columns.items()}
    their_partitions = [name.lower() for name in held.partitioned_by]
    our_partitions = [name.lower() for name in table._partitioned_by]
    found = []
    missing = [name for name in ours if name not in theirs]
    if missing:
        found.append(f"it has no {in_words(missing)}")
    not_ours = [name for name in theirs if name not in ours]
    if not_ours:
        found.append(f"it has {in_words(not_ours)}, which the file doesn't give")
    if not found:
        partitions = {*their_partitions, *our_partitions}
        their_order = [name for name in theirs if name not in partitions]
        our_order = [name for name in ours if name not in partitions]
        if their_order != our_order:
            found.append(f"its columns are in the order {in_words(their_order)}, and the "
                         f"file's {in_words(our_order)}")
    for name, kind in ours.items():
        held_as = theirs.get(name)
        if _is_another_type(held_as, kind):
            found.append(f"{name} is {held_as} there and {kind} in the file")
    if their_partitions != our_partitions:
        found.append(f"its Partitions are by {in_words(their_partitions) or 'no column'}, and "
                     f"the file's by {in_words(our_partitions) or 'no column'}")
    return found


def _is_another_type(held_as: str | None, kind: str) -> bool:
    """Whether a column's type in the warehouse, `held_as`, isn't the `kind` its file gives,
    where both are known."""
    if not held_as or not kind:
        return False
    return "".join(hive_type_name(kind).split()) != "".join(hive_type_name(held_as).split())


def still_has_its_columns(held: describe.Description, had: describe.Description) -> bool:
    """Whether a table with the columns `held` still has those it `had`, each in its place and
    of its type, whatever was added after them since."""
    now, partitions_now = _data_and_partitions(held.columns, held.partitioned_by)
    then, partitions_then = _data_and_partitions(had.columns, had.partitioned_by)
    return (list(now)[:len(then)] == list(then)
            and list(partitions_now) == list(partitions_then)
            and not any(_is_another_type(now[name], kind) for name, kind in then.items()))


def alters_to_run(table: saved_tables.SavedTable, held: describe.Description,
                  differences: list[str], *, only_adds: bool = False) -> ToRun | None:
    """The ALTERs that give a table in the warehouse, its columns `held`, those of its file,
    which keep its rows; None where no ALTER would do, or, with `only_adds`, where it takes more
    than adding columns."""
    found = _altered_and_added(table, held)
    if found is None or only_adds and found[0]:
        return None
    altered, added = found
    relative = project.table_file_path(table._name)
    why = f"The table in the warehouse isn't as {relative} has it: {'; '.join(differences)}."
    waiting = _decisions_waiting(table)
    if waiting:
        return ToRun(f"{why} Don't change it yet: {waiting}. Settle that first. "
                     "project.check(query) then gives what to run.", [])
    done = [each.in_words() for each in altered]
    if added:
        done.append(f"add {in_words(added)}")
    why += (" Until the two match, a write or a read of it can fail. The lines below keep "
            f"every row: they {', then '.join(done)}.")
    renamed = [each.name for each in altered if each.name]
    if renamed:
        why += (f" After them, look at {in_words(renamed)} in a few rows written before. If "
                "they hold NULL, or the old column held something else, write those rows "
                "again.")
    if any(each.kind for each in altered):
        why += " Hive can't make a new type the old one again."
    if added:
        why += (f" The rows already there read NULL in {in_words(added)} until they are "
                "written again.")
    return ToRun(f"{why} If the warehouse has the right columns, correct that file instead.",
                 _alter_lines(table, held, altered, added))


def _altered_and_added(table: saved_tables.SavedTable, held: describe.Description
                       ) -> tuple[list[_Altered], list[str]] | None:
    """Each column to rename or retype, and each to add, so that a table with the columns `held`
    has its file's, in the same order. None where Hive can't: for another order or Partition, a
    column fewer, and a type its rows can't take."""
    theirs, their_partitions = _data_and_partitions(held.columns, held.partitioned_by)
    ours, our_partitions = _data_and_partitions(table._columns, table._partitioned_by)
    if (list(their_partitions) != list(our_partitions) or len(ours) < len(theirs)
            or any(_is_another_type(their_partitions[name], kind)
                   for name, kind in our_partitions.items())):
        return None
    altered = []
    for (column, held_as), (name, kind) in zip(theirs.items(), ours.items()):
        # One of the two names elsewhere in the other list says the order isn't the same.
        if name != column and (name in theirs or column in ours):
            return None
        new_name = "" if name == column else name
        new_kind = kind if _is_another_type(held_as, kind) else ""
        if new_kind and not is_type_change_allowed(held_as, new_kind):
            return None
        if new_name or new_kind:
            altered.append(_Altered(column, new_name, new_kind))
    added = list(ours)[len(theirs):]
    if not all(ours[name] for name in added):  # Hive adds no column without its type.
        return None
    return altered, added


def _data_and_partitions(columns: dict[str, str | None], partitioned_by: list[str]
                         ) -> tuple[dict[str, str], dict[str, str]]:
    """A table's own columns with their types, and its partition columns with theirs, the names
    as Hive reads them, whatever their capitals."""
    own = {name.lower(): kind or "" for name, kind in columns.items()}
    partitions = {}
    for name in partitioned_by:
        partitions[name.lower()] = own.pop(name.lower(), "")
    return own, partitions


def _alter_lines(table: saved_tables.SavedTable, held: describe.Description,
                 altered: list[_Altered], added: list[str]) -> list[str]:
    """The lines to copy for those ALTERs. Each new name comes before any new column, as
    admin.add_columns adds every column the warehouse has by no such name."""
    adds = [f"run_execute({saved_tables.add_columns_call(table._name)}, execute)"]
    if not altered:
        return ["from sqlglot_composer import admin, run_execute",
                "from warehouse import execute", *adds]
    columns = ", ".join(f"{python_literal(name)}: {python_literal(kind)}"
                        for name, kind in held.columns.items())
    given = [python_literal(table._name), f"columns={{{columns}}}"]
    if held.partitioned_by:
        given.append(f"partitioned_by={escaped_literal(held.partitioned_by)}")
    given.append(f"location={python_literal(table._location or held.location)}")
    return ["from sqlglot_composer import Table, admin, run_execute",
            "from warehouse import execute",
            "# The table as the warehouse has it now.",
            f"in_warehouse = Table({', '.join(given)})",
            *[f"run_execute({each.call()}, execute)" for each in altered],
            *(adds if added else [])]


def drop_and_create_to_run(table: saved_tables.SavedTable, differences: list[str]) -> ToRun:
    """Why a table that no ALTER gives its file's columns is dropped and made again, with the
    lines that do that; with none while what comes after the drop would stop."""
    why = (f"The table in the warehouse isn't as {project.table_file_path(table._name)} has "
           f"it: {'; '.join(differences)}. Hive fills a table by position, so it has to be "
           "dropped and made again.")
    why_not = _why_not_ready(table)
    if why_not:
        return ToRun(f"{why} Don't drop it yet: {why_not}. Settle that first. "
                     "project.check(query) then gives what to run.", [])
    return ToRun(why, DROP_AND_CREATE)


def _why_not_ready(table: saved_tables.SavedTable) -> str:
    """What would stop a table's create() or write() once it is dropped, as a clause; "" for
    nothing."""
    waiting = _decisions_waiting(table)
    if waiting:
        return waiting
    logic = table._logic
    try:
        with stand_ins(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            logic.check_tags_answered()
            settings = logic.session_settings
            logic.check_hivevars_set([logic.create(), *table._writes("write(execute)")],
                                     settings() if settings is not None else None)
    # Whatever stops the file's create() or write(), the table stays as it is.
    except Exception as error:  # noqa: BLE001
        return f"its Hive can't be built: {one_line_message(error).rstrip('.')}"
    return ""


def _decisions_waiting(table: saved_tables.SavedTable) -> str:
    """The Decision lines of a table's file that wait on you, as a clause; "" for none. A KIND
    or a WRITE changes neither its columns nor what a write() sends, so neither counts."""
    text = python_text(table._logic.file_path())
    tree = ast.parse(text)
    waiting = [name for name, _, _ in project.decision_lines(tree)
               if name not in ("KIND", "WRITE") and project.is_decision_open(tree, name, text)]
    return f"{in_words(waiting)} in that file still waits on you" if waiting else ""


def _refill_to_run(table: saved_tables.SavedTable, differences: list[str]) -> ToRun:
    """How to drop a table no ALTER mends, make it as its file has it and fill it again."""
    to_drop = drop_and_create_to_run(table, differences)
    if not to_drop.code:
        return to_drop
    code = ["from warehouse import execute",
            f"table = project.table({python_literal(table._name)})", *to_drop.code]
    if one_write_gives_every_row(table, is_empty=True):
        return ToRun(f"{to_drop.why} Its write() gives every row, so the lines below fill it "
                     "again. Then write each table that reads it.",
                     [*code, "table.write(execute)"])
    short = python_literal(split_table_name(table._name)[1])
    return ToRun(f"{to_drop.why} That deletes the rows of every day, and one write() doesn't "
                 "give them all again. So first check that the tables it reads still hold each "
                 "past day. Then make a Scheduled run that writes each past day again, drop "
                 f"the table and make it, then run it, as {PAST_DAYS} shows.",
                 [f"project.new_scheduled_run({short})", *code])


def one_write_gives_every_row(table: saved_tables.SavedTable, *, is_empty: bool) -> bool:
    """Whether one write() leaves a table with every row it should hold, and no other: one that
    replaces the whole table, and doesn't read it. Once the table `is_empty`, as after its drop,
    a Rebuilt table's does whatever its Partitions. Its KIND alone tells where its write()
    doesn't build."""
    is_rebuilt = table._logic._file_names.get("KIND") == "rebuilt"
    try:
        with stand_ins(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            first, *others = table._writes("write()")
            reads_itself = table._name.lower() in {
                name.lower() for name in graph.tables_read(first)}
    # Whatever stops the file's write(), project.check() names it in a line of its own.
    except Exception:  # noqa: BLE001
        return is_rebuilt
    if reads_itself:
        return False
    if is_rebuilt and (is_empty or others):
        return True
    return not others and not table._partitioned_by and _replaces_what_it_fills(first)


def _replaces_what_it_fills(write: Statement | UncheckedStatement | PythonStep) -> bool:
    """Whether a write leaves none of the rows of the table, or the Partitions, it fills: an
    INSERT OVERWRITE, but for a Newest-version write, which keeps some."""
    if kinds.kind(write) == kinds.UNCHECKED:
        return re.search(r"\bINSERT\s+OVERWRITE\b", what_it_does(write._text)) is not None
    return (isinstance(write, Statement) and write._replaces_rows
            and write._newest_version is None)
