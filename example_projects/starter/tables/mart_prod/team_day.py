"""mart_prod.team_day - one row per team and day: runs, failed runs and minutes.

Why: it saves each team's day, made from what mart_prod.daily_job_runs saved, so a Statement
about teams reads a few rows instead of every run.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Clause, Condition,
    SavedTable, Statement, create_table, equals, statement, sum_of,
)
from building_blocks.prod.runs_per_job import runs_per_job
from tables.mart_prod.daily_job_runs import daily_job_runs
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

team_day = SavedTable(
    "mart_prod.team_day",
    columns={
        "team": "string",
        "runs": "bigint",
        "failed_runs": "bigint",
        "minutes": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["team", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/prod/mart_prod.db/team_day",  # its own folder
    descriptions={
        "team": "the team that owns the jobs",
        "dt": "the day, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The rows write() reads: change it to write others.
READS = equals(daily_job_runs.dt, "2026-09-24")


def create() -> Statement:
    """Create mart_prod.team_day, if it isn't there yet."""
    return create_table(team_day, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share: each team's numbers for each dt of the rows READS
    picks, from daily_job_runs, the table in FROM, whose dt comes last in SELECT:
    INSERT_OVERWRITE writes the rows into the Partitions their dt names."""
    return [
        SELECT(
            jobs.team,
            AS(sum_of(daily_job_runs.runs), "runs"),
            AS(sum_of(daily_job_runs.failed_runs), "failed_runs"),
            AS(sum_of(daily_job_runs.minutes), "minutes"),
            daily_job_runs.dt,
        ),
        FROM(daily_job_runs),
        JOIN(jobs, ON=equals(jobs.job_id, daily_job_runs.job_id)),
        WHERE(READS),
        GROUP_BY(jobs.team, daily_job_runs.dt),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Save the rows, once mart_prod.daily_job_runs has written them."""
    return statement(INSERT_OVERWRITE(team_day), *rows())


def team_runs_from_job_runs(reads: Condition) -> Statement:
    """Each team's runs, failed runs and minutes for the rows of ops.job_runs `reads` picks,
    such as equals(job_runs.dt, "2026-09-24"), through the Building block mart_prod.daily_job_runs
    reads: so it runs on the Example database, and at work checks a day that table hasn't
    saved yet."""
    per_job = runs_per_job(reads)
    return statement(
        SELECT(
            jobs.team,
            AS(sum_of(per_job.runs), "runs"),
            AS(sum_of(per_job.failed_runs), "failed_runs"),
            AS(sum_of(per_job.minutes), "minutes"),
        ),
        FROM(per_job),
        JOIN(jobs, ON=equals(jobs.job_id, per_job.job_id)),
        GROUP_BY(jobs.team),
    )
