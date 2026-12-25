"""The rows a wrongly converted table saved before its file was made again.

An older `convert` made some tables add rows twice, or put a value in another column. Making
such a table again mends its code alone: the rows its older runs saved stay in the warehouse as
they are until they are written again. `convert` notes each such table in admin/log.csv, and
project.check() says what to run for it until the log holds a write of it.
"""

from __future__ import annotations

import ast
import keyword
import re
from pathlib import Path
from typing import NamedTuple

from . import converting, script_events
from .carried import SETTLED_BY, LogicToday, logic_today
from .. import project, saved_tables
from ..core.tables import Table
from ..project_log import ACTION, ROWS_FROM_BEFORE, logged_rows, writes_that_reached_a_table
from ..sql_builder.core.shared import (
    escaped_literal, in_words, python_literal, split_table_name,
)

# What convert writes in the log: the original the script writes, and for a prod copy the dev
# table it is promoted from.
_NOTED = re.compile(rf"{ROWS_FROM_BEFORE}(?: Its original is (?P<original>[\w.]+)\.)?"
                    r"(?P<is_prod> It is the prod copy of [\w.]+\.)?")
_WHERE = "in admin/workbench.ipynb, once its connect(...) is filled in"
_HOW_TO = 'the how-to "Load a table\'s past days"'


class ToRun(NamedTuple):
    """What puts a table's saved rows right: why, in sentences, and the lines to copy."""

    why: str
    code: list[str]

    def in_words(self) -> str:
        """The sentences, then the lines to copy and where to run them."""
        lines = "\n".join(f"    {line}" for line in self.code)
        return f"{self.why} Run this {_WHERE}:\n{lines}"


def note_of(original: str | None, dev: str = "") -> str:
    """What convert writes in admin/log.csv of a table it made again: `original`, the table its
    script writes; and for a prod copy, `dev`, the table it is promoted from."""
    note = ROWS_FROM_BEFORE
    if original:
        note += f" Its original is {original}."
    if dev:
        note += f" It is the prod copy of {dev}."
    return note


def lines_of_rows_from_before(root: Path, tables: list[Table]) -> list[str]:
    """A line for each table made again whose rows are still those from before, with what to
    run."""
    originals = _originals_waiting(root)
    waiting = [table for table in tables if table._name in originals
               and isinstance(table, saved_tables.SavedTable)
               and not is_right_as_it_is(root / project.table_file_path(table._name))]
    names = {table._name for table in waiting}
    lines = []
    for table in waiting:
        relative = project.table_file_path(table._name)
        logic = logic_today(table)
        first = _tables_read(logic) & names - {table._name}
        to_run = to_write_again(table, originals[table._name],
                                is_whole=_replaces_every_row(table, logic), first=first)
        lines.append(f"{relative} was made again, which mended its code alone. The rows saved "
                     "before stay as they are until they are written again, and this line "
                     "stays until admin/log.csv holds a write of it. If they are right as "
                     f"they are, add the line {SETTLED_BY} = True to that file. "
                     f"{to_run.in_words()}")
    return lines


def is_right_as_it_is(path: Path) -> bool:
    """Whether a table's file holds your line that says the table is right as it is."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except SyntaxError:
        return False
    answer = project.decision_value(tree, SETTLED_BY)
    return isinstance(answer, ast.Constant) and answer.value is True


def _originals_waiting(root: Path) -> dict[str, str]:
    """Each table the log says was made again and holds no write of since, with the original
    its script writes, "" for a query alone. A prod copy was made again when it was promoted
    after its dev table was."""
    since: dict[str, int] = {}
    originals: dict[str, str] = {}
    for number, row in enumerate(logged_rows(root), start=1):
        if row["kind"] != ACTION:
            continue
        noted = _NOTED.search(row["what"])
        if noted is not None:
            originals[row["table"]] = noted["original"] or ""
            since.pop(row["table"], None)
            if noted["is_prod"] is None:
                since[row["table"]] = number
        elif row["what"].startswith("promote: ") and row["table"] in originals:
            since.setdefault(row["table"], number)
    if not since:
        return {}
    for write in writes_that_reached_a_table(root):
        for table in list(since):
            if table.lower() == write.table.lower() and write.number > since[table]:
                del since[table]
    return {table: originals[table] for table in since}


def to_write_again(table: saved_tables.SavedTable, original: str, *, is_whole: bool,
                   first: set[str]) -> ToRun:
    """What puts the rows a table holds right. `is_whole` says that one write() replaces every
    row; `first` names the tables it reads whose rows are from before too."""
    if is_whole:
        return _one_write(table, first)
    kinds = {column: table._columns[column] or "" for column in table._partitioned_by}
    drops = script_events.lines_that_drop_every_partition(table._name, kinds)
    history = ("It is a History table, whose write() keeps rows of the writes before, so one "
               "write isn't enough.")
    if not original:
        return _days_again(table, history, drops)
    return ToRun(f"{history} Start it afresh from the original, {original}, which holds what "
                 "your script gave on each day: every row is replaced, so any extra ones go "
                 f"with it. If {original} is no longer filled, then write the days since, as "
                 f"{_HOW_TO} shows.",
                 _copy_of_the_original(table, original, drops))


def _one_write(table: saved_tables.SavedTable, first: set[str]) -> ToRun:
    before = f" Write {in_words(sorted(first))} first, which it reads." if first else ""
    return ToRun("Its write() replaces every row, so its next write() makes it right, and any "
                 f"extra rows go with it.{before} Then write each table that reads it.",
                 ["from warehouse import execute",
                  f"project.table({python_literal(table._name)}).write(execute)"])


def _days_again(table: saved_tables.SavedTable, history: str, drops: list[str]) -> ToRun:
    """For a table whose script names no original: empty it, then write each day again."""
    short = python_literal(split_table_name(table._name)[1])
    return ToRun(f"{history} Its script names no table to copy the rows from, so empty it, "
                 f"then write each past day again in a Scheduled run, as {_HOW_TO} shows.",
                 [*_emptied(table, drops), f"project.new_scheduled_run({short})"])


def _emptied(table: saved_tables.SavedTable, drops: list[str]) -> list[str]:
    """The lines that empty a table: its Partitions dropped, or, with none to name them all by,
    the table dropped with its rows and made again."""
    if drops:
        return ["from warehouse import execute", *drops]
    return ["from warehouse import execute",
            f"table = project.table({python_literal(table._name)})",
            "table.change(execute, drop_table=True)", "table.create(execute)"]


def _copy_of_the_original(table: saved_tables.SavedTable, original: str, drops: list[str]
                          ) -> list[str]:
    """The lines that replace a table's rows with those of the original."""
    columns = ", ".join(f"{escaped_literal(name)}: {python_literal(kind)}"
                        for name, kind in table._columns.items())
    selected = ", ".join(map(_read_from_the_original, table._columns))
    partitions = ", ".join(map(escaped_literal, table._partitioned_by))
    read = "FROM(original)"
    if table._partitioned_by:
        read = "FROM(original, reads_all_partitions=True)"
    lines = ["from sqlglot_composer import AS, FROM, INSERT_OVERWRITE, SELECT, Table, "
             "count_rows, run_execute, run_query, statement",
             f"original = Table({python_literal(original)}, columns={{{columns}}}"
             + (f", partitioned_by=[{partitions}])" if partitions else ")"),
             "# This stops here, with nothing changed, if the original can't be read.",
             f'print(run_query(statement(SELECT(AS(count_rows(), "its_rows")), {read}), '
             "query))"]
    emptied = [] if not table._partitioned_by else _emptied(table, drops)
    lines += emptied or ["from warehouse import execute",
                         f"table = project.table({python_literal(table._name)})"]
    if table._partitioned_by:
        lines += ["from sqlglot_composer import hive_settings",
                  'run_execute(hive_settings("dynamic_partitions"), execute)']
    return [*lines, f"run_execute(statement(INSERT_OVERWRITE(table), SELECT({selected}), "
                    f"{read}), execute)"]


def _read_from_the_original(column: str) -> str:
    if column.isidentifier() and not keyword.iskeyword(column):
        return f"original.{column}"
    return f"getattr(original, {python_literal(column)})"


def _replaces_every_row(table: saved_tables.SavedTable, logic: LogicToday) -> bool:
    """Whether one write() leaves a table with its own rows alone, by its Hive, or by its KIND
    where that can't be read."""
    insert = converting.one_insert(logic.hive) if logic.hive else None
    if insert is None:
        return table._logic._file_names.get("KIND") == "rebuilt"
    return (bool(insert.args.get("overwrite")) and not table._partitioned_by
            and table._name.lower() not in _tables_read(logic))


def _tables_read(logic: LogicToday) -> set[str]:
    insert = converting.one_insert(logic.hive) if logic.hive else None
    return converting.tables_read(insert) if insert is not None else set()
