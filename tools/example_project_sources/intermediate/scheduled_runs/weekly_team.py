# %% [markdown]
# # Scheduled run weekly_team
#
# Adds up a week of `mart_prod.team_days`. The SELECT reads that table, so the Loop writes it
# first, after the two tables it reads: `mart_prod.job_day_costs` and
# `mart_prod.job_day_facts`. Each write replaces the days it holds, so a failed day is safe to
# run again.
#
# The scheduler can pass `WEEK`, a day of the week to add up, such as `"2026-09-23"`. Without
# it, the run takes the week of the latest day `ops.job_events` holds.
#
# The Loop runs 7 days, each writing its own 3, so every day of the week is written before the
# last day's total reads it.
#
# Each Run day gets a line in `run_log.csv` beside this notebook. If one fails, read its error
# in the Loop cell, replace the `days =` line with the `days = [...]` that `log.done()` prints,
# then run the Days and Loop cells again.

# %%
# parameters
WEEK: str | None = None  # a day of the week to add up; None for the latest week

# %%
# scheduled
import datetime

from sqlglot_composer import latest_partition, run_value
from tables.mart_prod.team_days import week_totals
from tables.ops.job_events import job_events


def week_first_day() -> datetime.date:
    """The Monday that starts WEEK's week or, when WEEK is None, the week of the latest day
    ops.job_events holds."""
    if WEEK is None:
        day = latest_partition(job_events.dt, query)
    else:
        day = datetime.date.fromisoformat(WEEK)
    return day - datetime.timedelta(days=day.weekday())


def week_last_day() -> datetime.date:
    """The Sunday that ends the week week_first_day starts."""
    return week_first_day() + datetime.timedelta(days=6)


def statements() -> dict[str, Statement]:
    """What each Run day sends, by name. In the Loop, project.build_run finds the tables this
    SELECT reads and adds their writes before it."""
    return {"week_totals": week_totals(run_value(week_first_day), run_value(week_last_day))}

# %%
# Days: the last 7 Run days, up to the end of WEEK's week, or today when the week isn't over.
# Each Run day writes its own day and the 2 before it, so every day of the total is written.
# Each adds the week up again: the last day's total is the whole one.
last_day = min(week_last_day(), today_in("America/Chicago"))  # your time zone's today
first_day = last_day - datetime.timedelta(days=6)
days = days_between(first_day, last_day)
print(days)
