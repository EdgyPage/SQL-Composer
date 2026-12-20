# %%
# parameters
# The values a scheduler passes in, each a name, its type hint and its default. A scheduler
# passes text, which each Run day's build reads by the hint, and refuses a value it can't
# read. The hints it reads: datetime.date, int, float, bool, str, each alone, in list[...] or
# with | None, such as list[datetime.date] for "2026-11-01,2026-11-08".
import datetime  # for a datetime.date hint

START_FROM: str = ""  # a table or SELECT to start from; "" sends all

# %%
# scheduled
# The Statements this run sends, each by its name, which the build prints it by: each team's
# day, from ops.job_events itself, for the Run day. run_value(run_day) is worked out as each
# Run day is built, so each day reads its own Partition of ops.job_events.
from sqlglot_composer import run_value, today
from references.ops__job_events import job_events


def run_day() -> datetime.date:
    """The day this pass of the loop runs as of: today() gives the Run day inside the loop.
    run_value(today) would give the same; this function names it, so the lineage's box for
    the Run value says run_day."""
    return today()


def statements() -> dict[str, Statement]:
    """What this run sends, by name: the build adds the writes of each table they read."""
    team_days = project.load("mart.team_days")
    return {
        "team_day": team_days.team_day_from_job_events(run_value(run_day)),
    }

# %%
# Days: where the loop starts and ends
# Each Run day from first_day to last_day, both included. This run catches up: its days start
# at the oldest Partition of ops.job_events, so its first run runs every day the table holds.
# Once caught up, write first_day = last_day, so each run runs today alone, daily.
last_day = today_in("America/Chicago")  # your zone's today; or a parameter, or a date
first_day = earliest_partition(job_events.dt, query)  # daily, once caught up: last_day
days = days_between(first_day, last_day)
