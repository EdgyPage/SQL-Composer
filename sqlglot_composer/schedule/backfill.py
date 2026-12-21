"""Write a column change in Lineage order with the catch-up loop's Run days and Run log."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from .. import project_9, tables_9
from ..core import conditions, kinds
from ..core.clauses import Statement
from ..core.refusals import refuse
from ..core.tables import _same_type
from ..lineage import effective_logic, graph
from ..python_steps import PythonStep
from ..running import to_hive
from ..unchecked import TIME_SHOWN, SessionSettings, UncheckedStatement
from .logs import RUN_LOG, RunLog

if TYPE_CHECKING:  # column_changes imports this loop.
    from .. import column_changes


def checked_write(table: tables_9.SavedTable,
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


def checked_settings(table: tables_9.SavedTable) -> SessionSettings | None:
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


def _check_outputs(statement: Statement, change: column_changes.TableChange,
                   request: column_changes.Request, expected: set[str]) -> None:
    outputs = {name: column for column, name in statement._outputs}
    column = request.column
    right_type = True
    if request.column_type is not None and column in outputs:
        actual = outputs[column]._type
        right_type = actual is None or _same_type(actual, request.column_type)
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
               fix="Keep the same inputs in preview() and write().", error=ValueError)


def checked_logic(table: tables_9.SavedTable, change: column_changes.TableChange,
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
    for statement in (preview, write):
        _check_outputs(statement, change, request, expected)
        check_inputs(statement, change)
    return write, settings


def _write_once(root: Path, progress: column_changes.Progress,
                change: column_changes.TableChange,
                day: str, execute: Callable[[str], None]) -> None:
    """Mark a write complete only after the warehouse call returned."""
    try:
        table = progress.load_table(root, change)
        write, settings = checked_logic(table, change, progress.request)
        table._send_writes([write], settings, execute)
    except BaseException as error:
        project_9.log_action(root, "change_column", change.name,
                             f"{day} failed with {type(error).__name__}")
        raise
    project_9.log_action(root, "change_column", change.name, f"wrote {day}")
    change.written.append(day)
    try:
        progress.save(root)
    except BaseException:
        # RunLog.day continues to the next day. Its save must not include this one.
        change.written.pop()
        raise


def _write_history_days(root: Path, progress: column_changes.Progress,
                        changes: list[column_changes.TableChange],
                        days: list[str], execute: Callable[[str], None]) -> bool:
    log = RunLog(root / "admin/change_column" / RUN_LOG,
                 conditions.utc_now().strftime(TIME_SHOWN), show_fixes=True)
    for day in days:
        missing = [change for change in changes if day not in change.written]
        if missing:
            with log.day(day):
                progress.refresh_tables(root)
                for change in missing:
                    _write_once(root, progress, change, day, execute)
    if log.days_started:
        log.done()
    return not log.failed_days and all(set(progress.days).issubset(change.written)
                                       for change in changes)


def run(root: Path, progress: column_changes.Progress,
        days: list[str], execute: Callable[[str], None]) -> bool:
    """Group History writes by Run day. Finish each group before rebuilding its readers."""
    histories = []
    for change in progress.changes:
        if change.kind == "history":
            histories.append(change)
        elif change.kind == "rebuilt" and not change.written:
            if not _write_history_days(root, progress, histories, days, execute):
                return False
            histories = []
            progress.refresh_tables(root)
            _write_once(root, progress, change, "rebuilt", execute)
    return _write_history_days(root, progress, histories, days, execute)
