"""events_per_job - each job's events, runs and minutes for each dt it reads.

Why: mart_dev.job_day_facts saves these numbers, and a check in mart_dev.team_days counts a day
from them too, and writing them once here means the two always count them the same way.

A run is counted at its start, and at a restart, the event the scheduler sends from 2026-09-26
on when someone starts a job again by hand. The Example database ends before that day, so it
holds no restart. This was changed an hour after the Project was made, so the Lineage
difference in admin/lineage/ shows what it changed.

A run's minutes are the minutes since it started, on the event that ends it: finish or fail,
which ops.job_events' Alias ends_a_run names. A day with no run ending has 0 minutes, not
NULL.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, SELECT, WHERE, Column, Table, between, count_rows, derived, fill_null,
    is_in, statement, sum_of,
)
from tables.ops.job_events import ends_a_run, job_events  # ends_a_run: an Alias


def events_per_job(first_day: str | Column, last_day: str | Column) -> Table:
    """One row per job and dt from first_day to last_day: its events, runs and minutes.
    first_day and last_day are each a day such as "2026-09-24", or a Run value, run_value(...).

    The day, dt, ops.job_events' partition column, is kept in GROUP_BY, so each day's numbers
    stay apart when first_day and last_day are days apart, and in SELECT, so a Statement that
    reads this can join each row to another table on its day, and a write that reads it fills
    each day's Partition from it.
    """
    return derived(
        "events_per_job",
        statement(
            SELECT(
                job_events.job_id,
                job_events.dt,
                AS(count_rows(), "events"),
                AS(count_rows(where=is_in(job_events.event_type, ["start", "restart"])),
                   "runs"),
                AS(fill_null(sum_of(job_events.minutes, where=ends_a_run), 0), "minutes"),
            ),
            FROM(job_events),
            WHERE(between(job_events.dt, first_day, last_day)),
            GROUP_BY(job_events.job_id, job_events.dt),
        ),
    )
