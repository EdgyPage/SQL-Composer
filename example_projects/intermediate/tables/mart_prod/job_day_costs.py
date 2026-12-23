"""mart_prod.job_day_costs - one row per job and day it was billed: its cost in cents.

Why: it saves each job's cost per day, written like 2026-09-24, so mart_prod.team_days can join it
on the day to the project's other tables; ops.region_costs writes its days like 20260924.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, Clause, SavedTable, Statement, create_table, statement,
)
from building_blocks.prod.costs_per_job import costs_per_job
from building_blocks.prod.days_rewritten import first_day_written, last_day_written

job_day_costs = SavedTable(
    "mart_prod.job_day_costs",
    columns={
        "job_id": "bigint",
        "cost_cents": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/prod/mart_prod.db/job_day_costs",  # its own folder
    descriptions={
        "cost_cents": "every region's cost added up; NULL until the bill comes in",
        "dt": "the day the cost is for, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The last day write() writes: the Run day, or the Example database's last day once today is
# past it. A Scheduled run's Loop reads this file again for each Run day, so each gets its own.
DAY = last_day_written()


def create() -> Statement:
    """Create mart_prod.job_day_costs, if it isn't there yet."""
    return create_table(job_day_costs, may_exist=True)


def rows(first_day: str, last_day: str) -> list[Clause]:
    """The clauses every step below shares: each job's cost per day. The day comes last in
    SELECT: INSERT_OVERWRITE writes each day's rows into that day's Partition, and replaces
    only the days the rows hold."""
    costs = costs_per_job(first_day, last_day)
    return [SELECT(costs.job_id, costs.cost_cents, costs.dt), FROM(costs)]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows(first_day_written(DAY), DAY))


def write_days(first_day: str, last_day: str) -> Statement:
    """Every day from first_day to last_day, in one write: also a backfill, given an earlier
    first_day."""
    return statement(INSERT_OVERWRITE(job_day_costs), *rows(first_day, last_day))


def write() -> Statement:
    """The last 3 days, ending on DAY, in one write."""
    return write_days(first_day_written(DAY), DAY)
