# %% [markdown]
# # Scheduled run daily_team
#
# Counts each team's day from `ops.job_events` itself, once for each Run day in `days`. It
# writes no table, so a failed day is safe to run again.
#
# It catches up: the first time, `days` starts at the oldest Partition of `ops.job_events`, so
# every day the table holds runs. Once caught up, set `first_day = last_day` in the Days cell,
# so each run takes today alone.
#
# Each Run day gets a line in `run_log.csv` beside this notebook. If one fails, read its error
# in the Loop cell, replace the `days =` line with the `days = [...]` that `log.done()` prints,
# then run the Days and Loop cells again.

# %%
# scheduled
import datetime

from sqlglot_composer import run_value, today
from tables.mart_prod.team_days import team_day_from_job_events
from tables.ops.job_events import job_events


def run_day() -> datetime.date:
    """The Run day: inside the Loop, today() gives the day being run. run_value(today) would
    give the same. This function only gives it a name, so the lineage calls the Run value
    run_day. run_value takes the function itself, run_day with no brackets, and calls it."""
    return today()


def statements() -> dict[str, Statement]:
    """What each Run day sends, by name."""
    return {"team_day": team_day_from_job_events(run_value(run_day))}

# %%
# Days: every day from the oldest Partition of ops.job_events to today, both included.
last_day = today_in("America/Chicago")  # your time zone's today
first_day = earliest_partition(job_events.dt, query)  # once caught up: last_day
days = days_between(first_day, last_day)
print(days)
