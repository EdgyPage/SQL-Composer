"""The rows a wrongly converted table saved before its file was made again.

An older `convert` made some tables add rows twice, or put a value in another column. Making
such a table again mends its code alone: the rows its older runs saved stay in the warehouse as
they are until they are written again. `convert` notes each such table in admin/log.csv, and
project.check() says what to run for it until the log holds what puts its rows right: a write of
a table whose write() replaces every row; for a History table, whose write() mends its own day
alone, the copy of the original that the line prints.

A file made again may give other columns than the table in the warehouse has: another order,
type or Partition. Hive fills a table by position, so that table is dropped and made again
first. The lines to copy stop before the drop where what comes after it can't be built. A column
added or changed since then needs no drop where an ALTER would do.
"""

from __future__ import annotations

import ast
import functools
import json
import keyword
import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from . import converting, script_events
from .carried import SETTLED_BY, LogicToday, logic_today
from .. import project, saved_tables
from ..column_changes import (
    DROP_AND_CREATE, PAST_DAYS, ToRun, alters_to_run, drop_and_create_to_run, how_they_differ,
    is_in_a_column_change, one_write_gives_every_row, still_has_its_columns,
)
from ..core.describe import Description, describe_table
from ..core.tables import Table
from ..project_log import (
    ACTION, ROWS_FROM_BEFORE, LoggedStatement, logged_rows, statements_that_reached_hive,
    tables_written, what_it_does,
)
from ..sql_builder.core.shared import (
    escaped_literal, in_words, python_literal, singular_or_plural, split_table_name,
)

# What convert writes in the log: the original the script writes; for a prod copy, the dev table
# it is promoted from; and the columns the table had, where the new file gives others.
_NOTED = re.compile(rf"{ROWS_FROM_BEFORE}(?: Its original is (?P<original>[\w.]+)\.)?"
                    r"(?P<is_prod> It is the prod copy of [\w.]+\.)?"
                    r"(?: Its columns were (?P<columns>\{.*\}), and its Partitions "
                    r"(?P<partitions>\[.*\])\.)?")
_DROPS_A_TABLE = re.compile(r"\s*DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?P<table>[\w.]+)")


def _no_columns_of(original: str) -> None:
    """The columns of an original where there is no query to ask: None."""


class _MadeAgain(NamedTuple):
    """A table the log says was made again: the number of the line it is so from; the original
    its script writes, "" for a query alone; and the columns the table had, None where the new
    file gives the same."""

    since: int
    original: str
    had: Description | None


class FromBefore(NamedTuple):
    """A table convert makes again: `original`, the table its script writes, None for a query
    alone; for a prod copy, `dev`, the table it is promoted from; and the columns it `had`."""

    original: str | None
    dev: str
    had: Description

    def note(self, made: Table) -> str:
        """What convert writes in admin/log.csv of it, `made` the table its new file gives, or
        the dev table's: the columns it had too, where the new file gives others."""
        note = ROWS_FROM_BEFORE
        if self.original:
            note += f" Its original is {self.original}."
        if self.dev:
            note += f" It is the prod copy of {self.dev}."
        if how_they_differ(self.had, made):
            note += (f" Its columns were {json.dumps(self.had.columns)}, and its Partitions "
                     f"{json.dumps(self.had.partitioned_by)}.")
        return note


# --- A table's columns, beside its file's -----------------------------------------------------


def columns_given_by(table: Table) -> Description:
    """A table's columns, their types and its Partitions, as its file gives them."""
    columns = {name: kind or "" for name, kind in table._columns.items()}
    return Description(table._name, columns, partitioned_by=table._partitioned_by)


def columns_of_originals(query: Callable[[str], pd.DataFrame] | None
                         ) -> Callable[[str], Description | None]:
    """What DESCRIBE gives of an original, asked once for each; None where it gives nothing,
    or with no `query` to ask with."""

    @functools.cache
    def described(original: str) -> Description | None:
        if query is None:
            return None
        try:
            return describe_table(original, query, "project.check(query)")
        # Your query can raise any type, and the lines to copy stop at that table too.
        except Exception:  # noqa: BLE001
            return None

    return described


def line_of_other_columns(table: saved_tables.SavedTable, held: Description, original: str,
                          otherwise: str = "",
                          columns_of: Callable[[str], Description | None] = _no_columns_of
                          ) -> str:
    """What to do about a table the warehouse holds with other columns than its file gives: the
    ALTERs to run, or, where none would do, how to make it again, `otherwise` saying before the
    lines to copy what else may be right, and `columns_of` giving the columns of its original.
    "" where it has the same, and for a table of a column change left half done, which sends
    its own ALTERs."""
    differences = how_they_differ(held, table)
    if not differences or is_in_a_column_change(table):
        return ""
    to_run = alters_to_run(table, held, differences)
    if to_run is None:
        to_run = _to_write_again(table, original, first=set(), differences=differences,
                                 is_whole=one_write_gives_every_row(table, is_empty=True),
                                 columns_of=columns_of)
        to_run = to_run._replace(why=f"{to_run.why}{otherwise}")
    return to_run.in_words()


# --- The rows from before --------------------------------------------------------------------


class _Waiting(NamedTuple):
    """A table made again whose rows are still those from before: whether one write() replaces
    them all, `is_whole`; how the warehouse's table isn't as the file has it, `differences`,
    where it is to be dropped; and the ALTERs to run in the drop's place, where they do."""

    table: saved_tables.SavedTable
    is_whole: bool
    differences: list[str]
    alters: ToRun | None


def lines_of_rows_from_before(root: Path, tables: list[Table],
                              in_warehouse: dict[str, Description | None] | None = None,
                              columns_of: Callable[[str], Description | None] = _no_columns_of
                              ) -> list[str]:
    """A line for each table made again whose rows are still those from before, with what to
    run. `in_warehouse` has the columns DESCRIBE gives of a table, by its name, where it was
    asked, None for one that isn't there, which has no rows; the log tells of any other.
    `columns_of` gives the columns of an original."""
    made_again = _tables_made_again(root)
    described = in_warehouse or {}
    if not made_again:
        return []
    sent = statements_that_reached_hive(root)
    waiting = []
    for table in tables:
        if (table._name not in made_again or not isinstance(table, saved_tables.SavedTable)
                or is_right_as_it_is(root / project.table_file_path(table._name))
                or table._name in described and described[table._name] is None):
            continue
        made = made_again[table._name]
        after = [each for each in sent if each.number > made.since]
        found = _what_waits(table, made, after, described.get(table._name))
        if found is not None:
            waiting.append(found)
    names = {each.table._name for each in waiting}
    lines = []
    for table, is_whole, differences, alters in waiting:
        relative = project.table_file_path(table._name)
        made_line = f"{relative} was made again, which mended its code alone."
        if alters is not None:
            lines.append(f"{made_line} The rows saved before are still to be written again: "
                         "once the table has its file's columns, project.check(query) gives "
                         f"what to run for them. {alters.in_words()}")
            continue
        original = made_again[table._name].original
        first = _tables_read(logic_today(table)) & names - {table._name}
        to_run = _to_write_again(table, original, is_whole=is_whole, first=first,
                                 differences=differences, columns_of=columns_of)
        ends = _what_ends_it(original, is_whole=is_whole, is_dropped=bool(differences))
        lines.append(f"{made_line} The rows saved before stay as they are until they are "
                     f"written again, and this line stays until {ends}. If they are right as "
                     f"they are, add the line {SETTLED_BY} = True to that file. "
                     f"{to_run.in_words()}")
    return lines


def _what_waits(table: saved_tables.SavedTable, made: _MadeAgain, after: list[LoggedStatement],
                held: Description | None) -> _Waiting | None:
    """What a table made again waits for, by the Statements sent `after` and the columns `held`
    that DESCRIBE gives of it, None where it wasn't asked; None once its rows are mended. A
    column changed since then has a line of its own: line_of_other_columns."""
    was_dropped = made.had is not None and _is_dropped(table, after)
    if held is None and not was_dropped:
        held = made.had
    differences = how_they_differ(held, table) if held is not None else []
    if differences and is_in_a_column_change(table):
        return None  # The change's own lines say how to go on with it.
    alters = None
    if differences:
        # Rows saved in the columns it had are cut to their types: ALTERs would leave them so.
        is_as_it_was = (made.had is not None and not was_dropped
                        and still_has_its_columns(held, made.had))
        alters = alters_to_run(table, held, differences, only_adds=is_as_it_was)
    is_to_drop = bool(differences) and alters is None
    is_whole = one_write_gives_every_row(table, is_empty=is_to_drop or was_dropped)
    if (made.had is not None and not was_dropped and is_to_drop
            or not _are_rows_mended(table, made.original, after, is_whole=is_whole,
                                    is_after_a_drop=was_dropped)):
        return _Waiting(table, is_whole, differences if is_to_drop else [], alters)
    return None


def _is_dropped(table: saved_tables.SavedTable, after: list[LoggedStatement]) -> bool:
    return any(_drops_the_table(each.hive, table._name.lower()) for each in after)


def is_right_as_it_is(path: Path) -> bool:
    """Whether a table's file holds your line that says the table is right as it is."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except SyntaxError:
        return False
    answer = project.decision_value(tree, SETTLED_BY)
    return isinstance(answer, ast.Constant) and answer.value is True


def _what_ends_it(original: str, *, is_whole: bool, is_dropped: bool) -> str:
    """What the log must hold for the line of a table's saved rows to end, as
    `_are_rows_mended` reads it. `is_dropped` says that the table is to be dropped first."""
    drop = "its drop, then " if is_dropped else ""
    if is_whole:
        return f"admin/log.csv holds {drop}a write of it"
    if original:
        return (f"admin/log.csv holds {drop}the copy below, from {original}: another write() "
                "doesn't end it")
    return ("admin/log.csv holds the emptying below, then a write of it: a write() alone "
            "doesn't end it")


def _tables_made_again(root: Path) -> dict[str, _MadeAgain]:
    """Each table the log says was made again, by its name. A prod copy was made again when it
    was promoted after its dev table was."""
    since: dict[str, int] = {}
    originals: dict[str, str] = {}
    had: dict[str, Description | None] = {}
    for number, row in enumerate(logged_rows(root), start=1):
        if row["kind"] != ACTION:
            continue
        noted = _NOTED.search(row["what"])
        if noted is not None:
            originals[row["table"]] = noted["original"] or ""
            had[row["table"]] = _columns_noted(row["table"], noted)
            since.pop(row["table"], None)
            if noted["is_prod"] is None:
                since[row["table"]] = number
        elif row["what"].startswith("promote: ") and row["table"] in originals:
            since.setdefault(row["table"], number)
    return {table: _MadeAgain(number, originals[table], had[table])
            for table, number in since.items()}


def _columns_noted(table: str, noted: re.Match[str]) -> Description | None:
    """The columns a note in the log says a table had, None where it says none."""
    if noted["columns"] is None:
        return None
    try:
        return Description(table, json.loads(noted["columns"]),
                           partitioned_by=json.loads(noted["partitions"]))
    except ValueError:  # A line you edited.
        return None


def _are_rows_mended(table: saved_tables.SavedTable, original: str,
                     after: list[LoggedStatement], *, is_whole: bool, is_after_a_drop: bool
                     ) -> bool:
    """Whether a Statement sent `after` a table was made again put its saved rows right: any
    write, where one replaces every row; for a History table, the copy of its `original`, or,
    with none, a write after every row was taken out. `is_after_a_drop` counts only what was
    sent once the table was dropped, as its columns had to change first."""
    name = table._name.lower()
    drop = "" if is_whole else script_events.hive_that_drops_every_partition(table)
    is_ready, is_empty = not is_after_a_drop, is_whole
    for each in after:
        if _drops_the_table(each.hive, name):
            is_ready = is_empty = True
        if not is_ready:
            continue
        if _writes(each, name) and (
                converting.is_a_copy_of(each.hive, name, original)
                if original and not is_whole else is_empty):
            return True
        is_empty = is_empty or bool(drop) and each.hive.split() == drop.split()
    return False


def _writes(sent: LoggedStatement, name: str) -> bool:
    return name in [table.lower() for table in tables_written(sent)]


def _drops_the_table(hive: str, name: str) -> bool:
    """Whether Hive drops the table `name`."""
    dropped = _DROPS_A_TABLE.match(what_it_does(hive))
    return dropped is not None and dropped["table"].lower() == name


def _to_write_again(table: saved_tables.SavedTable, original: str, *, is_whole: bool,
                    first: set[str], differences: list[str],
                    columns_of: Callable[[str], Description | None]) -> ToRun:
    """What puts the rows a table holds right. `is_whole` says that one write() replaces every
    row; `first` names the tables it reads whose rows are from before too; `differences`
    how the warehouse's table isn't as the file has it: it is then dropped and made again; and
    `columns_of` gives the columns of its original."""
    other_columns = ""
    if differences:
        to_drop = drop_and_create_to_run(table, differences)
        if not to_drop.code:
            return to_drop
        other_columns = f"{to_drop.why} "
    if is_whole:
        return _one_write(table, first, other_columns)
    history = (f"{other_columns}It is a History table, whose write() keeps rows of the writes "
               "before, so one write isn't enough.")
    emptied = DROP_AND_CREATE if differences else _lines_that_empty(table)
    if not original:
        return _days_again(table, history, emptied)
    added = _columns_it_lacks(table, columns_of(original))
    without = ""
    if added:
        without = (f" {original} has no {in_words(added)}, so the copy leaves "
                   f"{singular_or_plural(len(added), 'it', 'them')} NULL.")
    return ToRun(f"{history} Start it afresh from the original, {original}, which holds what "
                 "your script gave on each day: every row is replaced, so any extra ones go "
                 f"with it.{without} If {original} is no longer filled, then write the days "
                 f"since, as {PAST_DAYS} shows.",
                 _copy_of_the_original(table, original, emptied, added))


def _columns_it_lacks(table: saved_tables.SavedTable, original: Description | None
                      ) -> list[str]:
    """The columns a table's file has gained that its original, as DESCRIBE gives it, hasn't
    got. None where the original has one the file doesn't: it may be the same column by another
    name, which a NULL would lose."""
    if original is None:
        return []
    theirs = {name.lower() for name in original.columns}
    ours = {name.lower() for name in table._columns}
    if not theirs <= ours:
        return []
    return [name for name in table._columns
            if name.lower() not in theirs and name not in table._partitioned_by]


def _one_write(table: saved_tables.SavedTable, first: set[str], other_columns: str) -> ToRun:
    before = f" Write {in_words(sorted(first))} first, which it reads." if first else ""
    name = python_literal(table._name)
    code = ["from warehouse import execute", f"project.table({name}).write(execute)"]
    if other_columns:
        code = ["from warehouse import execute", f"table = project.table({name})",
                *DROP_AND_CREATE, "table.write(execute)"]
    return ToRun(f"{other_columns}Its write() replaces every row, so its next write() makes it "
                 f"right, and any extra rows go with it.{before} Then write each table that "
                 "reads it.", code)


def _days_again(table: saved_tables.SavedTable, history: str, emptied: list[str]) -> ToRun:
    """For a table whose script names no original: empty it, then write each day again."""
    short = python_literal(split_table_name(table._name)[1])
    return ToRun(f"{history} Its script names no table to copy the rows from, so make a "
                 "Scheduled run that writes each past day again, empty the table, then run it, "
                 f"as {PAST_DAYS} shows.",
                 [f"project.new_scheduled_run({short})", "from warehouse import execute",
                  *_lines_that_name(table, emptied), *emptied])


def _lines_that_empty(table: saved_tables.SavedTable) -> list[str]:
    """The lines that empty a table: its Partitions dropped, or, with none to name them all by,
    the table dropped with its rows and made again."""
    kinds = {column: table._columns[column] or "" for column in table._partitioned_by}
    return script_events.lines_that_drop_every_partition(table._name, kinds) or DROP_AND_CREATE


def _lines_that_name(table: saved_tables.SavedTable, emptied: list[str]) -> list[str]:
    """The line that names a table for the lines `emptied`, where those don't themselves."""
    named = f"table = project.table({python_literal(table._name)})"
    return [] if named in emptied else [named]


def _copy_of_the_original(table: saved_tables.SavedTable, original: str, emptied: list[str],
                          added: list[str]) -> list[str]:
    """The lines that replace a table's rows with those of the original, NULL in each column of
    `added`, which it hasn't got: all that can stop stands above the first line that takes a
    row out."""
    columns = ", ".join(f"{escaped_literal(name)}: {python_literal(kind)}"
                        for name, kind in table._columns.items() if name not in added)
    selected = ", ".join(
        f"AS(unchecked_column({python_literal(f'CAST(NULL AS {kind})')}), "
        f"{escaped_literal(name)})" if name in added else _read_from_the_original(name)
        for name, kind in table._columns.items())
    for_added = ["from sqlglot_composer import AS, unchecked_column"] if added else []
    partitions = ", ".join(map(escaped_literal, table._partitioned_by))
    read, given = "FROM(original)", "table"
    if table._partitioned_by:
        read = "FROM(original, reads_all_partitions=True)"
    if table._key:
        given = "table, unproven_key=True"  # A Table reference of the original declares no Key.
    lines = ["from sqlglot_composer import FROM, INSERT_OVERWRITE, LIMIT, SELECT, Table, "
             "run_execute, run_query, statement", *for_added,
             f"original = Table({python_literal(original)}, columns={{{columns}}}"
             + (f", partitioned_by=[{partitions}])" if partitions else ")"),
             f"columns = SELECT({selected})",
             "# This stops here, with nothing changed, if the original can't be read.",
             f"print(run_query(statement(columns, {read}, LIMIT(5)), query))",
             "from warehouse import execute",
             f"table = project.table({python_literal(table._name)})",
             f"copy = statement(INSERT_OVERWRITE({given}), columns, {read})"]
    if table._partitioned_by:
        lines += ["from sqlglot_composer import hive_settings",
                  'run_execute(hive_settings("dynamic_partitions"), execute)']
    if table._partitioned_by or emptied == DROP_AND_CREATE:
        lines += [each for each in emptied if each not in lines]
    return [*lines, "run_execute(copy, execute)"]


def _read_from_the_original(column: str) -> str:
    if column.isidentifier() and not keyword.iskeyword(column):
        return f"original.{column}"
    return f"getattr(original, {python_literal(column)})"


def _tables_read(logic: LogicToday) -> set[str]:
    insert = converting.one_insert(logic.hive) if logic.hive else None
    return converting.tables_read(insert) if insert is not None else set()
