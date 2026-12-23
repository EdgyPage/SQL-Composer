"""mart_prod.team_days - one row per team and day: its events, runs, minutes and cost.

Why: it saves each team's day, made from what mart_prod.job_day_costs and
mart_prod.job_day_facts saved, and week_totals adds its days up into weeks.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, LEFT_JOIN, SELECT, WHERE, Clause, Column,
    SavedTable, Statement, all_of, between, create_table, equals, statement, sum_of,
    week_start,
)
from building_blocks.prod.days_rewritten import first_day_written, last_day_written
from building_blocks.prod.events_per_job import events_per_job
from building_blocks.prod.owner_on_day import owner_on_day
from tables.mart_prod.job_day_costs import job_day_costs
from tables.mart_prod.job_day_facts import job_day_facts
from tables.ops.job_owners import job_owners

team_days = SavedTable(
    "mart_prod.team_days",
    columns={
        "team": "string",
        "events": "bigint",
        "runs": "bigint",
        "minutes": "bigint",
        "cost_cents": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["team", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/prod/mart_prod.db/team_days",  # its own folder
    descriptions={
        "team": "NULL for the jobs whose day had no snapshot to say",
        "cost_cents": "NULL while none of the team's bills for the day has come in",
        "dt": "the day, as yyyy-MM-dd",
    },
)

KIND = "history"  # the days a write doesn't hold stay as they were
WRITE = "replace_partition"  # the days it holds are replaced


# The last day write() writes: the Run day, or the Example database's last day once today is
# past it. A Scheduled run's Loop reads this file again for each Run day, so each gets its own.
DAY = last_day_written()


def create() -> Statement:
    """Create mart_prod.team_days, if it isn't there yet."""
    return create_table(team_days, may_exist=True)


def rows(first_day: str, last_day: str) -> list[Clause]:
    """The clauses every step below shares: each team's numbers per day of job_day_facts, the
    table in FROM. The costs are joined on their day as well as their job, so each day's facts
    meet only that day's costs; their days go in LEFT_JOIN's ON=, since a WHERE on
    job_day_costs would drop the days LEFT_JOIN keeps. The day comes last in SELECT:
    INSERT_OVERWRITE writes each day's rows into that day's Partition."""
    return [
        SELECT(
            job_day_facts.team,
            AS(sum_of(job_day_facts.events), "events"),
            AS(sum_of(job_day_facts.runs), "runs"),
            AS(sum_of(job_day_facts.minutes), "minutes"),
            AS(sum_of(job_day_costs.cost_cents), "cost_cents"),
            job_day_facts.dt,
        ),
        FROM(job_day_facts),
        LEFT_JOIN(job_day_costs,
                  ON=all_of(equals(job_day_costs.job_id, job_day_facts.job_id),
                            equals(job_day_costs.dt, job_day_facts.dt),
                            between(job_day_costs.dt, first_day, last_day))),
        WHERE(between(job_day_facts.dt, first_day, last_day)),
        GROUP_BY(job_day_facts.dt, job_day_facts.team),
    ]


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(*rows(first_day_written(DAY), DAY))


def write_days(first_day: str, last_day: str) -> Statement:
    """Every day from first_day to last_day, in one write."""
    return statement(INSERT_OVERWRITE(team_days), *rows(first_day, last_day))


def write() -> Statement:
    """The last 3 days, ending on DAY, in one write, once the two tables it reads have written
    the same days."""
    return write_days(first_day_written(DAY), DAY)


def week_totals(first_day: str | Column, last_day: str | Column) -> Statement:
    """Each team's events, runs, minutes and cost per week, from the days this table saved.
    A week that first_day or last_day cuts through counts only its days in between. Each is a
    day such as "2026-09-24", or a Run value, run_value(...), as a Scheduled run gives."""
    return statement(
        SELECT(
            AS(week_start(team_days.dt), "week"),
            team_days.team,
            AS(sum_of(team_days.events), "events"),
            AS(sum_of(team_days.runs), "runs"),
            AS(sum_of(team_days.minutes), "minutes"),
            AS(sum_of(team_days.cost_cents), "cost_cents"),
        ),
        FROM(team_days),
        WHERE(between(team_days.dt, first_day, last_day)),
        # GROUP_BY takes the SELECT's name for the week, "week"; the Hive writes the
        # week_start(...) calculation out again there, as Hive needs it
        GROUP_BY("week", team_days.team),
    )


def team_day_from_job_events(day: str | Column) -> Statement:
    """Each team's events, runs and minutes for a day, from ops.job_events and ops.job_owners
    themselves, through the Building blocks mart_prod.job_day_facts reads: so it runs on the
    Example database. The costs are left out: ops.region_costs writes its days like 20260924,
    so it can't be joined on the day to ops.job_events. day is a day such as "2026-09-24",
    or a Run value, run_value(...)."""
    events = events_per_job(day, day)
    return statement(
        SELECT(
            job_owners.team,
            AS(sum_of(events.events), "events"),
            AS(sum_of(events.runs), "runs"),
            AS(sum_of(events.minutes), "minutes"),
        ),
        FROM(events),
        owner_on_day(events.job_id, events.dt, first_day=day, last_day=day),
        GROUP_BY(job_owners.team),
    )
