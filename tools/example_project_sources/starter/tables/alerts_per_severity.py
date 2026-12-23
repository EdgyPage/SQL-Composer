"""mart_dev.alerts_per_severity - one row per severity and day: the alerts raised.

Why: it saves the day's count of low and high alerts, so a dashboard of alerts reads two rows a
day rather than every alert.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, SavedTable, Statement,
    count_rows, create_table, equals, statement,
)
from tables.ops.run_alerts import run_alerts

alerts_per_severity = SavedTable(
    "mart_dev.alerts_per_severity",
    columns={
        "severity": "string",
        "alerts": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["severity", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/alerts_per_severity",  # its own folder
    descriptions={
        "severity": "low / high, as ops.run_alerts holds it",
        "alerts": "the alerts of that severity raised that day",
        "dt": "the day the alerts were raised, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The rows write() reads: change it to write others. A condition that calls something other
# than equals, such as between or is_in, needs it added to the import above.
READS = equals(run_alerts.dt, "2026-09-24")


def create() -> Statement:
    """Create mart_dev.alerts_per_severity, if it isn't there yet."""
    return create_table(alerts_per_severity, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share, so the two can never disagree: a count per group
    of the rows READS picks.

    A partitioned table's partition columns come last in SELECT, in the order partitioned_by=
    gives, named as it names them: INSERT_OVERWRITE fills each Partition from the rows' own
    values, and replaces only the Partitions they fill. They stay in GROUP_BY too, so each
    Partition's rows stay apart.
    """
    return [
        SELECT(
            run_alerts.severity,  # what each row is for
            AS(count_rows(), "alerts"),
            run_alerts.dt,  # this table's partition column, last
        ),
        FROM(run_alerts),
        WHERE(READS),
        GROUP_BY(
            run_alerts.severity,
            run_alerts.dt,  # kept, so each Partition's rows stay apart
        ),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the rows, replacing the Partitions they fill, or the whole table if it
    isn't partitioned: sent twice, it leaves the same rows, not twice as many."""
    return statement(INSERT_OVERWRITE(alerts_per_severity), *rows())
