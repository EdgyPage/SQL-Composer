"""mart_dev.job_events_checks - one row per day: ops.job_events' row count that day.

Why: it saves each day's count, so a day of ops.job_events that came in short shows beside the
days around it.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, HAVING, INSERT_OVERWRITE, SELECT, WHERE, Clause, Column, SavedTable,
    Statement, all_columns, count_rows, create_table, equals, is_null, more_than, statement,
)
from tables.ops.job_events import job_events

job_events_checks = SavedTable(
    "mart_dev.job_events_checks",
    columns={
        "row_count": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/job_events_checks",  # its own folder
    descriptions={
        "row_count": "ops.job_events' rows that day",
        "dt": "the day counted, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The rows checked: the Example database's last dt. Change it to check others.
READS = equals(job_events.dt, "2026-09-24")


def create() -> Statement:
    """Create mart_dev.job_events_checks, if it isn't there yet."""
    return create_table(job_events_checks, may_exist=True)


def rows() -> list[Clause]:
    """The row count of each dt READS picks: the clauses preview and write share. dt comes
    last in SELECT: INSERT_OVERWRITE writes each count into the Partition of the same dt."""
    return [
        SELECT(AS(count_rows(), "row_count"), job_events.dt),
        FROM(job_events),
        WHERE(READS),
        GROUP_BY(job_events.dt),
    ]


def preview() -> Statement:
    """The row write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the row counts, replacing the Partitions they fill."""
    return statement(INSERT_OVERWRITE(job_events_checks), *rows())


def repeated_keys() -> Statement:
    """Each event_id that picks out more than one of the rows READS picks: it should find no
    rows."""
    return statement(
        SELECT(job_events.event_id, AS(count_rows(), "times_seen")),
        FROM(job_events),
        WHERE(READS),
        GROUP_BY(job_events.event_id),
        HAVING(more_than(count_rows(), 1)),  # tested once the rows of each key are counted
    )


def column_name(column: Column) -> str:
    """A column's own name: a column prints as its table and its name, such as
    job_events.minutes, and this keeps the part after the dot."""
    return str(column).split(".")[-1]


def null_counts() -> Statement:
    """How many of the rows READS picks hold NULL in each column, as one row: null_minutes
    counts the rows whose minutes is NULL, and so on."""
    counts = [AS(count_rows(where=is_null(column)), f"null_{column_name(column)}")
              for column in all_columns(job_events)]
    return statement(
        SELECT(*counts),
        FROM(job_events),
        WHERE(READS),
    )
