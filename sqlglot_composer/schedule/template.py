"""The Scheduled run Template, and the Days and Loop cells the Upgrade's step to 8.13 writes."""

# What the step to 8.13 writes into an older run's notebook. The step to 9.0 then changes the
# import its comment names.
DAYS = '''# %%
# Days: where the loop starts and ends
# Each Run day from first_day to last_day, both included. Each may be a date, digits such as
# 20260923, or text such as "2026-09-23". As written, the run runs today alone, daily. To
# catch up, give a wide range: write first_day = earliest_partition(job_events.dt, query),
# the oldest Partition of the table the days start from, its Table reference imported in
# the # scheduled cell, such as from references.ops__job_events import job_events. Once
# caught up, put back first_day = last_day.
last_day = today_in("America/Chicago")  # your zone's today; or a parameter, or a date
first_day = last_day  # daily; to catch up: earliest_partition(job_events.dt, query)
days = days_between(first_day, last_day)

'''

_LOOP_BODY = '''results = {}
log = run_log()
for day in days:
    with log.day(day):  # as of day; a failure printed and logged, the next day run
        built = project.build_run(statements, run_values={}, leave_out=[])
        results[day] = built.run(query, execute)
log.done()  # the failed days, as days = [...], to paste into the Days cell
'''

LOOP = '''# %%
# Loop: each Run day built and sent
# Each Run day runs as of that day. A day that fails prints its error, is written in
# run_log.csv beside this notebook, and the next day runs. run_values={"period_end":
# RUN_DATE} gives a parameter of yours, RUN_DATE, to each Run value whose function is named
# period_end, in the writes added too; leave_out=["mart.daily_job_runs"] leaves out that
# table's write, and what only it reads. Each SELECT's rows are kept by day and name, such
# as results[day]["week_totals"], day as days lists it: a date, or text you pasted.
''' + _LOOP_BODY

SCHEDULED_RUN_NOTEBOOK = '''# %% [markdown]
# # Scheduled run for <NAME>
#
# Run this notebook from its own folder. A scheduler runs the cells from top to bottom.
# The Loop treats each date in `days` as today. Each such Run day gets its own results
# and a line in the Run log, `run_log.csv`, beside this notebook.
# The scheduler's account needs permission to write here and append to `admin/log.csv`,
# where the Project records each send to the warehouse.
#
# ## Set up the run
#
# 1. If the scheduler passes values, name each one in **parameters** with its type and
#    default, for example `RUN_DATE: datetime.date | None = None`. Otherwise leave the
#    cell as it is. Run **parameters** to set the defaults.
# 2. Fill in `connect(...)` and run **Setup**. Check that the connection opens.
# 3. In **scheduled**, replace the import and the SELECT with yours. For example, import
#    `job_runs` from `tables.ops.job_runs` to read `tables/ops/job_runs.py`. Name each
#    SELECT so you can find its rows in `results[day]`. Run **scheduled** to check the
#    imports and define `statements()`.
# 4. For a daily run, set `last_day = today_in("America/Chicago")` with your time zone,
#    then `first_day = last_day`. To catch up instead, try `last_day = "2026-09-24"`
#    and `first_day = "2026-09-23"`. Run **Days** and check the printed list.
# 5. Check which Saved tables your Statements read. The Loop adds their writes and
#    the writes those depend on. If another run supplies a table, use, for example,
#    `leave_out=["mart.daily_job_runs"]` in **Loop**. The Loop reads the rows already
#    there. It skips that table's write and any writes needed only for it. It keeps
#    writes a second table still needs. Otherwise keep `leave_out=[]`.
# 6. Run **Loop** to send the Statements. Check `log.done()` even if the scheduler
#    reports success. If one day fails, the Loop still runs the next day.
#
# ## If a day fails
#
# 1. Read the error in **Loop**. To check earlier attempts, open `admin/run_logs.ipynb`.
#    It prints every failure, even after a successful retry. In `admin/run_log.csv`,
#    check the latest `run_started` for that Scheduled run and Run day.
# 2. **Check what was written before retrying.** A retry runs the whole day. An
#    `append` write (`INSERT INTO`) can add the same rows again. If the table already
#    holds those rows, stop and check the write before sending it again.
# 3. Once safe to retry, replace the `days =` line in **Days** with the `days = [...]`
#    line from `log.done()`. Run **Days**, check the list, then run **Loop** again.
#
# Before scheduling daily, restore `last_day = today_in("America/Chicago")` with
# your time zone, `first_day = last_day` and
# `days = days_between(first_day, last_day)`. Run **Days** and check that it lists
# today alone. Check that the connection and imports worked and each SELECT gave
# the rows you expected.

# %%
# parameters
import datetime

# RUN_DATE: datetime.date | None = None
# A scheduler can pass "2026-09-24" as text. build_run reads it as a date in the Loop.
# To use it in Days too, set last_day = RUN_DATE or today_in("America/Chicago") there.

# %%
# Setup
import pathlib
import sys

root = pathlib.Path.cwd().parents[1]  # two folders up from this notebook
sys.path.insert(0, str(root))

from sqlglot_composer import (
    FROM, SELECT, WHERE, Project, Statement, days_between, earliest_partition, equals,
    run_log, run_value, statement, today, today_in,
)
from warehouse import connect, execute, query
<CONNECT_LINES>

project = Project(root)

# %%
# scheduled
from tables.ops.job_runs import job_runs


def statements() -> dict[str, Statement]:
    # Pass the function today to run_value. It calls today() for each Run day and
    # puts that date into the Hive as it builds the Statement.
    return {"runs": statement(SELECT(job_runs.run_id), FROM(job_runs),
                              WHERE(equals(job_runs.dt, run_value(today))))}

# %%
# Days: include both dates. To start at the oldest Partition of job_runs, set
# first_day = earliest_partition(job_runs.dt, query) below.
last_day = today_in("America/Chicago")
first_day = last_day
days = days_between(first_day, last_day)
print(days)

# %%
# Loop: results[day]["runs"] holds that day's rows. If the first day succeeded,
# read its rows with results[days[0]]["runs"].
''' + _LOOP_BODY
