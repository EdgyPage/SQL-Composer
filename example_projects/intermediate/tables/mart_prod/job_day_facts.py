"""mart_prod.job_day_facts - one row per job and day: events, runs, minutes and team.

Why: it saves each job's day beside the team that owned the job that day, so mart_prod.team_days
counts each team's day from a few saved rows.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, Clause, SavedTable, Statement, create_table, statement,
)
from building_blocks.prod.days_rewritten import first_day_written, last_day_written
from building_blocks.prod.events_per_job import events_per_job
from building_blocks.prod.owner_on_day import owner_on_day
from tables.ops.job_owners import job_owners

job_day_facts = SavedTable(
    "mart_prod.job_day_facts",
    columns={
        "job_id": "bigint",
        "team": "string",
        "events": "bigint",
        "runs": "bigint",
        "minutes": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/prod/mart_prod.db/job_day_facts",  # its own folder
    descriptions={
        "team": "the team that owned the job that day; NULL if no snapshot says",
        "minutes": "the minutes of the runs that ended that day",
        "dt": "the day, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The last day write() writes: the Run day, or the Example database's last day once today is
# past it. A Scheduled run's Loop reads this file again for each Run day, so each gets its own.
DAY = last_day_written()


def create() -> Statement:
    """Create mart_prod.job_day_facts, if it isn't there yet."""
    return create_table(job_day_facts, may_exist=True)


def rows(first_day: str, last_day: str) -> list[Clause]:
    """The clauses every step below shares: each job's day beside its team that day. The day
    comes last in SELECT: INSERT_OVERWRITE writes each day's rows into that day's Partition."""
    events = events_per_job(first_day, last_day)
    return [
        SELECT(events.job_id, job_owners.team, events.events, events.runs, events.minutes,
               events.dt),
        FROM(events),
        owner_on_day(events.job_id, events.dt, first_day=first_day, last_day=last_day),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows(first_day_written(DAY), DAY))


def write_days(first_day: str, last_day: str) -> Statement:
    """Every day from first_day to last_day, in one write; owner_on_day matches each day to
    that day's snapshot."""
    return statement(INSERT_OVERWRITE(job_day_facts), *rows(first_day, last_day))


def write() -> Statement:
    """The last 3 days, ending on DAY, in one write."""
    return write_days(first_day_written(DAY), DAY)
