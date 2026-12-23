"""mart_dev.alerts_per_job - one row per job and day with alerts: alerts, high alerts.

Why: it saves these numbers once a day, so anyone can read them without joining every alert to
its run again.

A job whose runs raised no alert that day has no row.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Clause, SavedTable,
    Statement, all_of, between, count_rows, create_table, equals, statement,
)
from tables.ops.job_runs import job_runs
from tables.ops.run_alerts import high, run_alerts  # high: an Alias, severity is "high"

alerts_per_job = SavedTable(
    "mart_dev.alerts_per_job",
    columns={
        "job_id": "bigint",
        "alerts": "bigint",
        "high_alerts": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/alerts_per_job",  # its own folder
    descriptions={
        "alerts": "every alert the job's runs raised that day",
        "high_alerts": "those whose severity is high",
        "dt": "the day the alerts were raised, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The rows write() reads: change it to write others. It reads two tables, so it filters
# both: the alerts raised on a day, and the runs of that day and the day before, since a run
# can raise an alert after midnight.
READS = all_of(equals(run_alerts.dt, "2026-09-24"),
               between(job_runs.dt, "2026-09-23", "2026-09-24"))


def create() -> Statement:
    """Create mart_dev.alerts_per_job, if it isn't there yet."""
    return create_table(alerts_per_job, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share: each job's alerts for each dt of the alerts READS
    picks. dt comes last in SELECT, as run_alerts.dt, the day each alert was raised:
    INSERT_OVERWRITE writes the rows into the Partitions their dt names."""
    return [
        SELECT(job_runs.job_id, AS(count_rows(), "alerts"),
               AS(count_rows(where=high), "high_alerts"), run_alerts.dt),
        FROM(run_alerts),
        JOIN(job_runs, ON=equals(job_runs.run_id, run_alerts.run_id)),
        WHERE(READS),
        GROUP_BY(job_runs.job_id, run_alerts.dt),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the rows, replacing whatever the Partitions they fill held."""
    return statement(INSERT_OVERWRITE(alerts_per_job), *rows())
