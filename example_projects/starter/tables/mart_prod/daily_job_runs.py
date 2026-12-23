"""mart_prod.daily_job_runs - one row per job and day: runs, failed runs and minutes.

Why: it saves these numbers once a day, so mart_prod.team_day and anyone else can read them
without counting every run again.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, Clause, SavedTable, Statement, create_table, equals,
    statement,
)
from building_blocks.prod.runs_per_job import runs_per_job
from tables.ops.job_runs import job_runs

daily_job_runs = SavedTable(
    "mart_prod.daily_job_runs",
    columns={
        "job_id": "bigint",
        "runs": "bigint",
        "failed_runs": "bigint",
        "minutes": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/prod/mart_prod.db/daily_job_runs",  # its own folder
    descriptions={
        "runs": "every run of the job that day, TEST runs among them",
        "failed_runs": "its runs whose status is FAILED",
        "minutes": "the minutes of all the job's runs that day",
        "dt": "the day of the runs, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The rows write() reads: change it to write others.
READS = equals(job_runs.dt, "2026-09-24")


def create() -> Statement:
    """Create mart_prod.daily_job_runs, if it isn't there yet:
    may_exist=True writes CREATE EXTERNAL TABLE IF NOT EXISTS, so it never changes a table
    that is there."""
    return create_table(daily_job_runs, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share: each job's numbers for each dt of the rows READS
    picks, from the Building block. dt comes last in SELECT: INSERT_OVERWRITE(daily_job_runs)
    writes the rows into the Partitions their dt names, PARTITION(dt), and replaces only
    those. The workbench's hive() cell prints the Hive it makes."""
    per_job = runs_per_job(READS)
    return [
        SELECT(per_job.job_id, per_job.runs, per_job.failed_runs, per_job.minutes, per_job.dt),
        FROM(per_job),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the rows, replacing whatever the Partitions they fill held, so sending it
    twice leaves the same rows, not twice as many."""
    return statement(INSERT_OVERWRITE(daily_job_runs), *rows())
