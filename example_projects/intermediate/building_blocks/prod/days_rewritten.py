"""days_rewritten - the days each run writes again: its own, and the two before it.

Why: a bill or an event can come in a day or two after its day was saved, so each table of
the project that counts or adds up rows writes its last 3 days on each run, and naming the 3
once here keeps them alike.

A day written again replaces itself, so writing a day twice does no harm.
mart_prod.job_events_checks writes only its day, since a check is of what was in on the day it
ran.
"""

import datetime

from sqlglot_composer import today

DAYS_REWRITTEN = 3  # each run writes its own day and the 2 days before it
EXAMPLE_LAST_DAY = "2026-09-24"  # the last day the Example database holds


def last_day_written() -> str:
    """The last day a write holds, such as "2026-09-24": the day today() gives, which is the
    Run day inside a Scheduled run's Loop. The Example database holds nothing after
    EXAMPLE_LAST_DAY, so a later day gives that one. In a Project of yours, return
    today().isoformat() alone."""
    return min(today().isoformat(), EXAMPLE_LAST_DAY)  # the earlier; yours: today().isoformat()


def first_day_written(day: str) -> str:
    """The first day a run for `day` writes: first_day_written("2026-09-24") is
    "2026-09-22"."""
    first_day = datetime.date.fromisoformat(day) - datetime.timedelta(days=DAYS_REWRITTEN - 1)
    return first_day.isoformat()
