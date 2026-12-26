"""The rows a wrongly converted table saved before its file was made again.

An older `convert` made some tables add rows twice, or put a value in another column. Making
such a table again mends its code alone: the rows its older runs saved stay in the warehouse as
they are until they are written again. `convert` notes each such table in admin/log.csv, and
project.check() says what to run for it until the log holds what puts its rows right: a write of
a table whose write() replaces every row; for a History table, whose write() mends its own day
alone, the copy of the original that the line prints.

A file made again may give other columns than the table in the warehouse has: another order,
type or Partition. Hive fills a table by position, so that table is dropped and made again
first. The lines to copy stop before the drop where what comes after it can't be built.
"""

from __future__ import annotations

import ast
import functools
import json
import keyword
import re
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from . import converting, script_events
from .carried import SETTLED_BY, LogicToday, logic_today
from .. import project, saved_tables
from ..core.describe import Description, describe_table
from ..core.run_values import stand_ins
from ..core.tables import Table
from ..project_log import (
    ACTION, ROWS_FROM_BEFORE, LoggedStatement, logged_rows, statements_that_reached_hive,
    tables_written, what_it_does,
)
from ..project_shared import one_line_message
from ..sql_builder.core.hive_types import hive_type_name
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
_WHERE = "in admin/workbench.ipynb, once its connect(...) is filled in"
_HOW_TO = 'the how-to "Load a table\'s past days"'
# What drops a table and makes it as its file has it, once its Hive is seen to be built.
_DROP_AND_CREATE = [
    "table.hive()  # This stops here, with nothing dropped, if its Hive can't be built.",
    "table.change(execute, drop_table=True)", "table.create(execute)"]


def _no_columns_of(original: str) -> None:
    """The columns of an original where there is no query to ask: None."""


class _MadeAgain(NamedTuple):
    """A table the log says was made again: the number of the line it is so from; the original
    its script writes, "" for a query alone; and the columns the table had, None where the new
    file gives the same."""

    since: int
    original: str
    had: Description | None


class ToRun(NamedTuple):
    """What puts a table's saved rows right: why, in sentences, and the lines to copy."""

    why: str
    code: list[str]

    def in_words(self) -> str:
        """The sentences, then the lines to copy, if there are any yet, and where to run
        them."""
        if not self.code:
            return self.why
        lines = "\n".join(f"    {line}" for line in self.code)
        return f"{self.why} Run this {_WHERE}:\n{lines}"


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


def how_they_differ(held: Description, table: Table) -> list[str]:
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
        if held_as and kind and _spelled_one_way(kind) != _spelled_one_way(held_as):
            found.append(f"{name} is {held_as} there and {kind} in the file")
    if their_partitions != our_partitions:
        found.append(f"its Partitions are by {in_words(their_partitions) or 'no column'}, and "
                     f"the file's by {in_words(our_partitions) or 'no column'}")
    return found


def _spelled_one_way(kind: str) -> str:
    return "".join(hive_type_name(kind).split())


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
    """What to do about a table the warehouse holds with other columns than its file gives, ""
    where it has the same. `otherwise` says what else may be right, before the lines to copy,
    and `columns_of` gives the columns of its original."""
    differences = how_they_differ(held, table)
    if not differences:
        return ""
    is_whole = _replaces_every_row(table, logic_today(table))
    to_run = _to_write_again(table, original, is_whole=is_whole, first=set(),
                             differences=differences, columns_of=columns_of)
    return to_run._replace(why=f"{to_run.why}{otherwise}").in_words()


# --- The rows from before --------------------------------------------------------------------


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
        logic = logic_today(table)
        is_whole = _replaces_every_row(table, logic)
        made = made_again[table._name]
        after = [each for each in sent if each.number > made.since]
        differences = _differences_left(table, made.had, after, described.get(table._name))
        was_dropped = made.had is not None and _is_dropped(table, after)
        if differences or not _are_rows_mended(table, made.original, after, is_whole=is_whole,
                                               is_after_a_drop=was_dropped):
            waiting.append((table, logic, is_whole, differences))
    names = {table._name for table, *_ in waiting}
    lines = []
    for table, logic, is_whole, differences in waiting:
        relative = project.table_file_path(table._name)
        original = made_again[table._name].original
        first = _tables_read(logic) & names - {table._name}
        to_run = _to_write_again(table, original, is_whole=is_whole, first=first,
                                 differences=differences, columns_of=columns_of)
        ends = _what_ends_it(original, is_whole=is_whole, is_dropped=bool(differences))
        lines.append(f"{relative} was made again, which mended its code alone. The rows saved "
                     "before stay as they are until they are written again, and this line "
                     f"stays until {ends}. If they are "
                     f"right as they are, add the line {SETTLED_BY} = True to that file. "
                     f"{to_run.in_words()}")
    return lines


def _differences_left(table: saved_tables.SavedTable, had: Description | None,
                      after: list[LoggedStatement], held: Description | None) -> list[str]:
    """How the table in the warehouse still differs from its file: by `held`, what DESCRIBE
    gives of it, or else by the columns it `had`, until the log holds its drop."""
    if held is not None:
        return how_they_differ(held, table)
    if had is None or _is_dropped(table, after):
        return []
    return how_they_differ(had, table)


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
        relative = project.table_file_path(table._name)
        other_columns = (f"The table in the warehouse isn't as {relative} has it: "
                         f"{'; '.join(differences)}. Hive fills a table by position, so it has "
                         "to be dropped and made again. ")
        why_not = _why_not_ready(table)
        if why_not:
            return ToRun(f"{other_columns}Don't drop it yet: {why_not}. Settle that first. "
                         "project.check() then gives what to run.", [])
    if is_whole:
        return _one_write(table, first, other_columns)
    history = (f"{other_columns}It is a History table, whose write() keeps rows of the writes "
               "before, so one write isn't enough.")
    emptied = _DROP_AND_CREATE if differences else _lines_that_empty(table)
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
                 f"since, as {_HOW_TO} shows.",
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


def _why_not_ready(table: saved_tables.SavedTable) -> str:
    """What would stop a table's create() or write() once it is dropped, as a clause; "" for
    nothing. A KIND or WRITE that waits on you stops neither."""
    path = table._logic.file_path()
    text = path.read_text(encoding="utf-8-sig")
    tree = ast.parse(text)
    waiting = [name for name, _, _ in project.decision_lines(tree)
               if name not in ("KIND", "WRITE") and project.is_decision_open(tree, name, text)]
    if waiting:
        return f"{in_words(waiting)} in that file still waits on you"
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


def _one_write(table: saved_tables.SavedTable, first: set[str], other_columns: str) -> ToRun:
    before = f" Write {in_words(sorted(first))} first, which it reads." if first else ""
    name = python_literal(table._name)
    code = ["from warehouse import execute", f"project.table({name}).write(execute)"]
    if other_columns:
        code = ["from warehouse import execute", f"table = project.table({name})",
                *_DROP_AND_CREATE, "table.write(execute)"]
    return ToRun(f"{other_columns}Its write() replaces every row, so its next write() makes it "
                 f"right, and any extra rows go with it.{before} Then write each table that "
                 "reads it.", code)


def _days_again(table: saved_tables.SavedTable, history: str, emptied: list[str]) -> ToRun:
    """For a table whose script names no original: empty it, then write each day again."""
    short = python_literal(split_table_name(table._name)[1])
    return ToRun(f"{history} Its script names no table to copy the rows from, so make a "
                 "Scheduled run that writes each past day again, empty the table, then run it, "
                 f"as {_HOW_TO} shows.",
                 [f"project.new_scheduled_run({short})", "from warehouse import execute",
                  *_lines_that_name(table, emptied), *emptied])


def _lines_that_empty(table: saved_tables.SavedTable) -> list[str]:
    """The lines that empty a table: its Partitions dropped, or, with none to name them all by,
    the table dropped with its rows and made again."""
    kinds = {column: table._columns[column] or "" for column in table._partitioned_by}
    return script_events.lines_that_drop_every_partition(table._name, kinds) or _DROP_AND_CREATE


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
    if table._partitioned_by or emptied == _DROP_AND_CREATE:
        lines += [each for each in emptied if each not in lines]
    return [*lines, "run_execute(copy, execute)"]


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
