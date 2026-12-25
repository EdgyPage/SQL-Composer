"""Write a column change in Lineage order with the catch-up loop's Run days and Run log."""
from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .. import project, saved_tables
from ..core import conditions, kinds
from ..core.calculations import count_rows
from ..core.clauses import AS, FROM, SELECT, Statement, derived, derived_tables, statement
from ..core.refusals import refuse
from ..sql_builder.core.hive_types import hive_type_name
from ..sql_builder.core.shared import day_written, escaped_literal, in_words
from ..core.tables import Table, _same_type, is_unchecked, type_family
from ..sql_builder.core.trees import Node, and_parts
from ..sql_builder.core.writing import hive_text
from ..lineage import effective_logic, graph
from ..python_steps import PythonStep
from ..running import run_query, statements_within, to_hive
from ..unchecked import TIME_SHOWN, SessionSettings, UncheckedStatement
from .logs import RUN_LOG, RunLog

if TYPE_CHECKING:  # column_changes imports this loop.
    from .. import column_changes


def checked_write(table: saved_tables.SavedTable,
                  writes: list[Statement | UncheckedStatement | PythonStep]) -> Statement:
    """The exact write that can be retried as one step without running any Admin statement."""
    if (len(writes) != 1 or not isinstance(writes[0], Statement)
            or kinds.kind(writes[0]) != kinds.WRITE or writes[0]._write is not table):
        refuse(what=f"Check write() in {table._logic.file_path().name}.",
               why="To rewrite rows, the Project needs one INSERT for the named table.",
               fix=f"Return a Statement that writes {table._name} alone.", error=ValueError)
    if not writes[0]._replaces_rows:
        refuse(what=f"INSERT_INTO cannot rewrite existing rows of {table._name}.",
               why="An append can repeat rows or leave old rows unchanged.",
               fix=f"Check write() in {table._logic.file_path().name}. Use INSERT_OVERWRITE "
               "only if the SELECT returns every row to keep in each Partition or table.",
               error=ValueError)
    return writes[0]


def checked_settings(table: saved_tables.SavedTable) -> SessionSettings | None:
    """Keep a misplaced Admin statement out of a column change."""
    settings = table._logic.session_settings
    if settings is None:
        return None
    result = settings()
    if not isinstance(result, SessionSettings):
        refuse(what=f"Check session_settings() in {table._logic.file_path().name}.",
               why="Before writing the rows, the Project sends only Session settings.",
               fix="Return hive_settings(...) or remove the function.", error=ValueError)
    return result


def _goes_with(actual: str | None, asked: str) -> bool:
    """Whether what a SELECT gives goes with the type asked for: the same type, or one untold.
    A number goes with any decimal, and a decimal with any number, as Hive rounds one it saves
    in the other: price * rate is a decimal(21,4), and you may keep it as a decimal(10,2)."""
    if actual is None or _same_type(actual, asked):
        return True
    is_number = type_family(actual) == type_family(asked) == "number"
    names = [hive_type_name(actual), hive_type_name(asked)]
    return is_number and any(name.startswith("decimal") for name in names)


def _check_outputs(statement: Statement, change: column_changes.TableChange,
                   request: column_changes.Request, expected: set[str]) -> None:
    outputs = {name: column for column, name in statement._outputs}
    column = request.column
    right_type = True
    if request.column_type is not None and column in outputs:
        right_type = _goes_with(outputs[column]._type, request.column_type)
    if set(outputs) != expected or not right_type:
        refuse(what=f"Check {column} in preview() and write() in {change.file}.",
               why="Both SELECTs must give the changed table's columns with their types.",
               fix="In both SELECTs, use the names and types in columns= and leave out "
               "any column supplied by partition=. Then repeat the two cells.",
               error=ValueError)
    if request.column_type is not None and change.name != request.first:
        reads = effective_logic.output_reads(statement, column)
        if not any(f"{source}.{column}" in reads for source in change.column_inputs):
            refuse(what=f"Check where {column} comes from in {change.file}.",
                   why="The new column needs to read the column on the chosen path.",
                   fix=f"Use {column} from its input in both SELECTs.", error=ValueError)
    to_hive(statement)


def check_inputs(statement: Statement, change: column_changes.TableChange) -> None:
    # The preview already checked the order and refused loops. Even one extra
    # dependency can invalidate that order or introduce a loop after a Decision.
    if graph.tables_read(statement) - {change.name} != set(change.read_tables):
        refuse(what=f"Check the tables read in {change.file}.",
               why="The inputs changed after the preview, so the order may be wrong.",
               fix="Keep the same inputs in preview() and write(), or run "
               "project.cancel_column_change() to preview the change again without them.",
               error=ValueError)


def checked_logic(table: saved_tables.SavedTable, change: column_changes.TableChange,
                  request: column_changes.Request) -> tuple[Statement, SessionSettings | None]:
    """Check the exact write and settings to send, including this day's inputs."""
    write = checked_write(table, table._writes("change.run()"))
    settings = checked_settings(table)
    preview = table._logic.preview()
    if not isinstance(preview, Statement) or kinds.kind(preview) != kinds.READ:
        refuse(what=f"Check preview() in {change.file}.",
               why="It shows the rows that write() will save.",
               fix="Return the SELECT that gives those rows.", error=ValueError)
    expected = set(table._columns) - set(write._partitions.values)
    for built in (preview, write):
        _check_outputs(built, change, request, expected)
        check_inputs(built, change)
    return write, settings


def _conditions_within(step: Statement) -> list[Node]:
    """Each condition on the rows a step reads, one entry for each part an AND joins."""
    found = [*step._where, *step._having]
    found += [read.on for read in step._reads if read.on is not None]
    parts = []
    for condition in found:
        parts += and_parts(condition._tree)
    return parts


def limits_on_inputs(write: Statement) -> list[str]:
    """The Hive that decides which rows a write reads from tables other than its own."""
    limits = []
    for step in statements_within(write):
        own = {read.table._alias for read in step._reads
               if read.table._name == write._write._name}
        for part in _conditions_within(step):
            if {column.table for column in part.find_all("Column")} - own:
                limits.append(hive_text(part))
            if any("failed" in node.meta for node in part.walk()):
                # Its function may still give this day. If it fails again, no write is sent.
                limits.append(conditions.today().isoformat())
    limits += [table._statement._text for table in derived_tables(write) if is_unchecked(table)]
    return limits


def _is_limited_to(day: str, table: Table, parts: list[Node]) -> bool:
    """Whether one of the conditions keeps just the Run day's Partition of a table."""
    for part in parts:
        if part.kind != "EQ":
            continue
        column, value = part.parts["this"], part.parts["expression"]
        if value.kind == "Cast":
            value = value.parts["this"]
        if column.kind != "Column" or value.kind != "Literal":
            continue
        written = day_written(str(value.parts["this"]))
        if (column.table == table._alias and column.name in table._partitioned_by
                and written is not None and written.isoformat() == day):
            return True
    return False


def _other_days_read(write: Statement, day: str, histories: list[str]) -> list[str]:
    """The History tables whose rows a write reads from days other than the Run day."""
    found = []
    for step in statements_within(write):
        parts = _conditions_within(step)
        for read in step._reads:
            table = read.table
            if (table._statement is None and table._name in histories
                    and not _is_limited_to(day, table, parts)):
                found.append(table._name)
    # The Toolbox can't tell which days Hive written by hand reads.
    for table in derived_tables(write):
        if is_unchecked(table):
            found += [name for name in table._statement._tables if name in histories]
    return sorted(set(found))


def _count_rows_to_write(write: Statement, query: Callable[[str], pd.DataFrame]) -> int:
    """Count the rows the write's SELECT gives, without writing them."""
    rows = copy.copy(write)
    rows._kind = kinds.READ
    rows._write = None
    rows._partitions = None
    rows._newest_version = None
    if rows._limit is None:
        rows._order_by = []  # the order changes no count
    rows_to_write = derived("rows_to_write", rows)
    counted = run_query(statement(SELECT(AS(count_rows(), "row_count")), FROM(rows_to_write)),
                        query)
    return int(counted.iloc[0, 0])


def _check_day_has_rows(name: str, day: str, count: int) -> None:
    """Refuse to replace a day's rows with none, as they may be held nowhere else."""
    if count:
        return
    refuse(what=f"{name} wasn't written for {day}: its SELECT gives no rows for that day.",
           why="The write replaces the rows the table holds for the day. If the source no "
           "longer has them, they can't be made again.",
           fix=f"Check what the tables it reads hold for {day}, then repeat the two cells.",
           opt_out="to write the day with no rows, repeat the two cells and add "
           f"empty_days={escaped_literal([day])} to the second, change.run(...).",
           error=ValueError)


def _mark_later_days_old(progress: column_changes.Progress,
                         written: column_changes.TableChange, day: str) -> set[str]:
    """Take out of the record each later day built from the rows `day` held before. Give back
    those days. Lineage order puts each table after the tables it reads."""
    rewritten_days = {written.name: {day}}  # each table's days whose rows changed
    for reader in progress.changes:
        if reader.kind != "history":
            continue
        outdated_days: set[str] = set()
        for source in reader.read_tables:
            source_days = rewritten_days.get(source, set())
            if source_days and source in reader.reads_other_days_of:
                outdated_days.update(later for later in reader.written
                                     if later > min(source_days))
            elif reader is not written:
                outdated_days.update(source_days.intersection(reader.written))
        changed_days = outdated_days | rewritten_days.get(reader.name, set())
        if changed_days and reader.name in reader.reads_other_days_of:
            outdated_days.update(later for later in reader.written if later > min(changed_days))
        if outdated_days:
            reader.written = [each for each in reader.written if each not in outdated_days]
            rewritten_days[reader.name] = changed_days | outdated_days
            print(f"{reader.name} used the old rows of {written.name} for {day}, so the "
                  f"Project writes {in_words(sorted(outdated_days))} again.")
    return set().union(*rewritten_days.values()) - {day}


def _write_once(root: Path, progress: column_changes.Progress,
                change: column_changes.TableChange, day: str,
                query: Callable[[str], pd.DataFrame], execute: Callable[[str], None],
                empty_days: list[str]) -> set[str]:
    """Mark a write complete only after the warehouse call returned. Give back each later day
    to write again."""
    try:
        table = progress.load_table(root, change)
        write, settings = checked_logic(table, change, progress.request)
        if change.kind == "history":
            if day not in empty_days:
                send = project.LoggedSend(root, change.name, query)
                count = _count_rows_to_write(write, send)
                _check_day_has_rows(change.name, day, count)
            histories = [each.name for each in progress.changes if each.kind == "history"]
            other_days = _other_days_read(write, day, histories)
            change.reads_other_days_of = sorted({*change.reads_other_days_of, *other_days})
        table._send_writes([write], settings, execute)
    except BaseException as error:
        project.log_action(root, "change_column", change.name,
                             f"{day} failed with {type(error).__name__}")
        raise
    project.log_action(root, "change_column", change.name, f"wrote {day}")
    recorded = [list(each.written) for each in progress.changes]
    change.written.append(day)
    try:
        later_days = _mark_later_days_old(progress, change, day)
        progress.save(root)
    except BaseException:
        # RunLog.day continues to the next day. Its save must not include this one.
        for each, days in zip(progress.changes, recorded):
            each.written = days
        raise
    return later_days


def _write_history_days(root: Path, progress: column_changes.Progress,
                        changes: list[column_changes.TableChange], days: set[str],
                        query: Callable[[str], pd.DataFrame], execute: Callable[[str], None],
                        empty_days: list[str]) -> bool:
    """Write each missing day in order, and add to `days` those a write made old."""
    log = RunLog(root / "admin/change_column" / RUN_LOG,
                 conditions.utc_now().strftime(TIME_SHOWN), show_fixes=True,
                 about=f"Column change of {progress.request.column}")
    for day in progress.days:
        missing = [change for change in changes if day not in change.written]
        if missing and day in days:
            # A day worked out in a table's file, or in a Building block, is this Run day's.
            with log.day(day), project.files_read_afresh(root):
                progress.check_files(root)
                for change in missing:
                    days |= _write_once(root, progress, change, day, query, execute, empty_days)
    # A failed day is in the cells change.run() prints last. log.done() names a Days cell.
    if log.days_started and not log.failed_days:
        log.done()
    return not log.failed_days and all(set(progress.days).issubset(change.written)
                                       for change in changes)


def run(root: Path, progress: column_changes.Progress, days: list[str],
        query: Callable[[str], pd.DataFrame], execute: Callable[[str], None],
        empty_days: list[str]) -> bool:
    """Group History writes by Run day. Finish each group before rebuilding its readers."""
    histories = []
    days_to_write = set(days)
    for change in progress.changes:
        if change.kind == "history":
            histories.append(change)
        elif change.kind == "rebuilt" and not change.written:
            if not _write_history_days(root, progress, histories, days_to_write, query, execute,
                                       empty_days):
                return False
            histories = []
            with project.files_read_afresh(root):
                progress.check_files(root)
                _write_once(root, progress, change, "rebuilt", query, execute, empty_days)
    return _write_history_days(root, progress, histories, days_to_write, query, execute,
                               empty_days)
