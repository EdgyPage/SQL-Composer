"""Schedule a run

For: Intermediate

## Goal

Make a Scheduled run: a notebook in your Project that an outside scheduler, such as papermill or
your team's, runs top to bottom, writing the tables it needs in order and reading back what you
asked for. You name the Statements it is for, from your Table notebooks' logic. Its Days cell
lists its Run days, each a day the run takes as today, and its Loop cell builds and sends the
Statements once for each, adding the writes of each table they read, all the way up. Each Run
day is a line of its Run log, `run_log.csv` beside the notebook: ok, or failed and why. Catch it
up on a wide range of days first, then set it to run daily.

## When you'd use it

- If one job of your scheduler should write a few tables and read back one result, not run the
  whole Project, make a Scheduled run for it, as the steps below do.
- If the run should first catch up on every day a table holds, then run daily, set its Days
  cell as step 5 does.
- If a Run day failed, run that day again with the `days = [...]` line the run printed, as
  step 7 says.
- If you want the run's lineage, or its Hive in a file to commit, export them by hand, as step
  9 does: a Scheduled run writes neither when it runs.
- If your Scheduled run was made before 8.13, with a Build cell and a Run cell, add the loop to
  it by hand, as "A run made before 8.13", after the steps, shows.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project with Saved tables for a run to write. Work in your own Project, at its top. This
page works in a copy of the Intermediate Example project, which the download's Example projects
page shows file by file: `example_project("intermediate")` makes that copy in the folder the
page runs in. It is a line of this page alone, not a Toolbox name, as `conn` is this page's
connection: in your own Project leave it out.

>>> example_project("intermediate")
>>> from sqlglot_composer import project, statement
>>> from warehouse import connect, execute, query
>>> connect(conn)

Done when the folder you work in holds the Project's scheduled_runs/ folder. Then step 2.

### 2. See what a table's logic offers

Goal: the functions a run can call. A Saved table's Table notebook has a logic cell, the cell
that starts `# logic`, whose functions each give a Statement. `project.describe_logic` lists
them, each with what it takes and the first sentence of what it does, and runs nothing:

>>> print(project.describe_logic("mart.team_days"))
# mart.team_days: project.load("mart.team_days"), from the # logic cell of tables/mart__team_days/mart__team_days.ipynb
def create() -> Statement:
    \"\"\"Step 1: create mart.team_days from its Table reference, if it isn't there yet.\"\"\"
def rows(first_day: str, last_day: str) -> list[Clause]:
    \"\"\"The clauses every step below shares: each team's numbers per day of job_day_facts, the table in FROM.\"\"\"
def preview() -> Statement:
    \"\"\"Step 2: the rows write() would save, as a SELECT to run and check first.\"\"\"
def write_days(first_day: str, last_day: str) -> Statement:
    \"\"\"Every day from first_day to last_day, in one write.\"\"\"
def write() -> Statement:
    \"\"\"Step 3, every run, once the two tables it reads have written the same days: the last 3 days, ending on DAY, in one write.\"\"\"
def week_totals(first_day: str, last_day: str) -> Statement:
    \"\"\"Each team's events, runs, minutes and cost per week, from the days this table saved.\"\"\"
def team_day_from_job_events(day: str) -> Statement:
    \"\"\"Each team's events, runs and minutes for a day, from ops.job_events and ops.job_owners themselves, through the Building blocks mart.job_day_facts saves: so it runs on the Example database.\"\"\"

This run calls two of them: write_days(first_day, last_day), which saves mart.team_days's days
from first_day to last_day, and team_day_from_job_events(day), a SELECT of each team's numbers
for the day you give it. Each Run day gives both its own day. write()'s DAY is a day each of
these Table notebooks' logic cell sets, `DAY = "2026-09-24"`, the Example database's last day.
At work a run would read back the
table it just wrote; here the SELECT reads ops tables, since the Example database holds no mart
table to read. Paste the same list into a Copilot chat, after Copilot file 18, and Copilot
fills in the run for you. In your Project, the `TABLES = ["mart.team_days"]` cell of
admin/scheduled_runs.ipynb runs `project.describe_logic` the same way.

Done when you know the functions the run calls. Then step 3.

### 3. Make the run

Goal: the run's notebook. `project.new_scheduled_run` makes it from the scheduled_run
Template in admin/templates/, in a folder of its own under scheduled_runs/, and registers it:

>>> print(project.new_scheduled_run("team_day"))
Made scheduled_runs/team_day/: team_day.ipynb, from admin/templates/scheduled_run.py.
Fill in its <...>: its parameters, its connection and the Statements it runs.

In your Project, the schedule Workflow's notebook, admin/workflows/schedule/schedule.ipynb,
makes the same call: name the run in its names cell, `NAME = "team_day"`, save the
notebook, and run its cells down to the one under step 1, which gives that name to
`project.new_scheduled_run`.

Done when scheduled_runs/team_day/team_day.ipynb is there. Then step 4.

### 4. Fill in its cells

Goal: a run that builds. Open team_day.ipynb in Jupyter. Its cells run top to bottom:

- `# parameters`, tagged "parameters", papermill's tag: each value the scheduler passes in, a
  name, its type hint and its default. A scheduler passes text, so each is read by its hint:
  `datetime.date` from `"2026-09-24"`, `int`, `float`, `bool` from "true" or "false", and
  `str`, each alone, in `list[...]` (its items split at commas) or with `| None`. Keep
  `START_FROM` as `""`: a run with no loop names a table in it to start a rerun there, but in
  the loop each Run day's build would pass over the same steps, so a failed day is run again
  by `days = [...]` instead (step 7).
- the setup cell: the Project on Python's path, the Toolbox, and your connection in its
  `connect(...)` line.
- `# scheduled`: `statements()`, which gives the Statements the run is for, each by its name;
  a SELECT's rows come back by it.
- the Days cell: `first_day` and `last_day`, and `days = days_between(first_day, last_day)`,
  each Run day from one to the other, both included.
- the Loop cell: `log = run_log()`, this notebook's Run log, then for each day of `days`,
  `with log.day(day):`, which builds the Statements and sends them as of that day, and last
  `log.done()`, which prints the days that failed.

Fill in the connection, the two Statements and the days, by these rules:

- A Run value, `run_value(run_day)`, is worked out each time the Statements are built: inside
  `log.day(day)`, `today()` gives the Run day, so `run_day()` gives each pass its own day.
- team_day_from_job_events and write_days take their days as text, `day: str`, and a Run value
  is written in the Hive as the date it gives, as '2026-09-23'.
- Each Statement's name is the key of the dict: a SELECT's rows come back by it, and a write's
  is only a label, since the build heads each write by its table.

Once every `<...>` is gone, you may cut its text cell down to what the run is for, as here:

The file `scheduled_runs/team_day/team_day.ipynb`, after you fill it in:

    # %% [markdown]
    # # Scheduled run: team_day
    #
    # Each Run day: mart.team_days written for that day, with the tables it reads, then each
    # team's numbers for that day read back, as results[day]["team_day"].

    # %%
    # parameters
    # The values a scheduler passes in, each a name, its type hint and its default. A scheduler
    # passes text, which each Run day's build reads by the hint, and refuses a value it can't
    # read. The hints it reads: datetime.date, int, float, bool, str, each alone, in list[...] or
    # with | None, such as list[datetime.date] for "2026-11-01,2026-11-08".
    import datetime  # for a datetime.date hint

    START_FROM: str = ""  # a table or SELECT to start from; "" sends all

    # %%
    # Setup: the Project on Python's path, the Toolbox and your connection
    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

    from sqlglot_composer import (Statement, days_between, earliest_partition, project, run_log,
                                  statement, today_in)
    from warehouse import connect, execute, query

    from team_connection import conn  # your team's connection
    connect(conn)

    # %%
    # scheduled
    # The Statements this run sends, each by its name, which the build prints it by.
    from sqlglot_composer import run_value, today
    from references.ops__job_events import job_events


    def run_day() -> datetime.date:
        \"\"\"The Run day: inside the loop, today() gives the day it runs as of.\"\"\"
        return today()


    def statements() -> dict[str, Statement]:
        \"\"\"What this run sends, by name: the build adds the writes of each table they read.\"\"\"
        team_days = project.load("mart.team_days")
        return {
            "team_days": team_days.write_days(run_value(run_day), run_value(run_day)),
            "team_day": team_days.team_day_from_job_events(run_value(run_day)),
        }

    # %%
    # Days: where the loop starts and ends
    # Each Run day from first_day to last_day, both included. Its first run catches up, from
    # the oldest Partition of ops.job_events; once caught up, write first_day = last_day.
    last_day = today_in("America/Chicago")  # your zone's today; or a parameter, or a date
    first_day = earliest_partition(job_events.dt, query)  # daily, once caught up: last_day
    days = days_between(first_day, last_day)

    # %%
    # Loop: each Run day built and sent
    # Each Run day runs as of that day. A day that fails prints its error, is written in
    # run_log.csv beside this notebook, and the next day runs.
    results = {}
    log = run_log()
    for day in days:
        with log.day(day):  # as of day; a failure printed and logged, the next day run
            built = project.build_run(statements, run_values={}, leave_out=[])
            results[day] = built.run(query, execute)
    log.done()  # the failed days, as days = [...], to paste into the Days cell

The setup cell's last two lines give your team's connection, `conn`, here from a file
team_connection.py on Python's path, as [Start a Project](#start_a_project) shows; on the rest
of this page `conn` is the Example database's. Done when no code cell holds a `<...>`. Then
step 5.

### 5. Set the days

Goal: the Run days the loop runs. Jupyter runs a notebook in its own folder, so the lines below
move there first, as opening the notebook would, then run its cells, the setup cell's
connection already made above. `earliest_partition` gives the oldest Partition of a table, as
latest_partition gives its newest, and `today_in` gives today on a named zone's clock:

>>> import datetime
>>> import os
>>> os.chdir("scheduled_runs/team_day")
>>> from sqlglot_composer import (Statement, days_between, earliest_partition, run_log,
...                               run_value, today, today_in)
>>> from references.ops__job_events import job_events
>>> last_day = today_in("America/Chicago")
>>> first_day = earliest_partition(job_events.dt, query)
>>> first_day, last_day
(datetime.date(2026, 9, 11), datetime.date(2026, 9, 25))
>>> len(days_between(first_day, last_day))
15

The first run catches up on a wide range, every day ops.job_events holds up to today, so the run
catches up on each of them. Once it has, change the Days cell's `first_day` line to
`first_day = last_day`, and each run after runs today alone, daily. A day may be a date,
digits such as 20260923, or text such as "2026-09-23", as as_day reads them. So the printout
below stays short, this page runs two of those days alone, the 23rd and 24th, as a `days = [...]` line pasted
into the Days cell would:

>>> days = days_between("2026-09-23", "2026-09-24")

Done when `days` lists the days to run. Then step 6.

### 6. Run the loop

Goal: each Run day built and sent, and its rows back. Run the `# scheduled` cell and the Loop
cell. For each Run day, the build prints the day, each parameter as used, then each Statement
under a heading, in the order the run sends them, and its Hive; then each is sent, each write
through your `execute` and each SELECT through your `query`, with a line as each works. The
Example database prints the first line of each change it is given, `execute: ...`, and writes
nothing:

>>> START_FROM: str = ""
>>> def run_day() -> datetime.date:
...     return today()
>>> def statements() -> dict[str, Statement]:
...     team_days = project.load("mart.team_days")
...     return {
...         "team_days": team_days.write_days(run_value(run_day), run_value(run_day)),
...         "team_day": team_days.team_day_from_job_events(run_value(run_day)),
...     }
>>> results = {}
>>> log = run_log()
>>> for day in days:
...     with log.day(day):
...         built = project.build_run(statements, run_values={}, leave_out=[])
...         results[day] = built.run(query, execute)
Run day 2026-09-23:
Parameters, as this run uses them:
  START_FROM = ""
-- 1 of 4: team_day
WITH events_per_job AS (
  SELECT
    job_events.job_id,
    job_events.dt,
    COUNT(*) AS events,
    COUNT(CASE WHEN job_events.event_type IN ('start', 'restart') THEN 1 END) AS runs,
    COALESCE(
      SUM(
        CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
      ),
      0
    ) AS minutes
  FROM ops.job_events AS job_events
  WHERE
    job_events.dt BETWEEN '2026-09-23' AND '2026-09-23'
  GROUP BY
    job_events.job_id,
    job_events.dt
)
SELECT
  job_owners.team,
  SUM(events_per_job.events) AS events,
  SUM(events_per_job.runs) AS runs,
  SUM(events_per_job.minutes) AS minutes
FROM events_per_job
LEFT JOIN ops.job_owners AS job_owners
  ON job_owners.job_id = events_per_job.job_id
  AND job_owners.dt = events_per_job.dt
  AND job_owners.dt BETWEEN '2026-09-23' AND '2026-09-23'
GROUP BY
  job_owners.team;
-- 2 of 4: mart.job_day_costs (read by mart.team_days)
-- Session settings: dynamic_partitions, sent one line at a time
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
WITH costs_per_job AS (
  SELECT
    region_costs.job_id,
    SUM(region_costs.cost_cents) AS cost_cents,
    CONCAT(
      SUBSTRING(region_costs.dt, 1, 4),
      '-',
      SUBSTRING(region_costs.dt, 5, 2),
      '-',
      SUBSTRING(region_costs.dt, 7, 2)
    ) AS dt
  FROM ops.region_costs AS region_costs
  WHERE
    region_costs.dt BETWEEN '20260922' AND '20260924'
  GROUP BY
    region_costs.job_id,
    CONCAT(
      SUBSTRING(region_costs.dt, 1, 4),
      '-',
      SUBSTRING(region_costs.dt, 5, 2),
      '-',
      SUBSTRING(region_costs.dt, 7, 2)
    )
)
INSERT OVERWRITE TABLE mart.job_day_costs PARTITION(dt)
SELECT
  costs_per_job.job_id,
  costs_per_job.cost_cents,
  costs_per_job.dt
FROM costs_per_job;
-- 3 of 4: mart.job_day_facts (read by mart.team_days)
WITH events_per_job AS (
  SELECT
    job_events.job_id,
    job_events.dt,
    COUNT(*) AS events,
    COUNT(CASE WHEN job_events.event_type IN ('start', 'restart') THEN 1 END) AS runs,
    COALESCE(
      SUM(
        CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
      ),
      0
    ) AS minutes
  FROM ops.job_events AS job_events
  WHERE
    job_events.dt BETWEEN '2026-09-22' AND '2026-09-24'
  GROUP BY
    job_events.job_id,
    job_events.dt
)
INSERT OVERWRITE TABLE mart.job_day_facts PARTITION(dt)
SELECT
  events_per_job.job_id,
  job_owners.team,
  events_per_job.events,
  events_per_job.runs,
  events_per_job.minutes,
  events_per_job.dt
FROM events_per_job
LEFT JOIN ops.job_owners AS job_owners
  ON job_owners.job_id = events_per_job.job_id
  AND job_owners.dt = events_per_job.dt
  AND job_owners.dt BETWEEN '2026-09-22' AND '2026-09-24';
-- 4 of 4: mart.team_days
INSERT OVERWRITE TABLE mart.team_days PARTITION(dt)
SELECT
  job_day_facts.team,
  SUM(job_day_facts.events) AS events,
  SUM(job_day_facts.runs) AS runs,
  SUM(job_day_facts.minutes) AS minutes,
  SUM(job_day_costs.cost_cents) AS cost_cents,
  job_day_facts.dt
FROM mart.job_day_facts AS job_day_facts
LEFT JOIN mart.job_day_costs AS job_day_costs
  ON job_day_costs.job_id = job_day_facts.job_id
  AND job_day_costs.dt = job_day_facts.dt
  AND job_day_costs.dt BETWEEN '2026-09-23' AND '2026-09-23'
WHERE
  job_day_facts.dt BETWEEN '2026-09-23' AND '2026-09-23'
GROUP BY
  job_day_facts.dt,
  job_day_facts.team;
Built 4 Statements in order, and sent nothing: results[day] = built.run(query, execute) sends them.
1 of 4: team_day            worked: 2 rows, in results[day]["team_day"]
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: WITH costs_per_job AS (
2 of 4: mart.job_day_costs  worked
execute: WITH events_per_job AS (
3 of 4: mart.job_day_facts  worked
execute: INSERT OVERWRITE TABLE mart.team_days PARTITION(dt)
4 of 4: mart.team_days      worked
Sent 4 Statements in order. results[day] holds the rows of team_day, by name, as results[day]["team_day"].
Run day 2026-09-23 ran.
Run day 2026-09-24:
Parameters, as this run uses them:
  START_FROM = ""
-- 1 of 4: team_day
WITH events_per_job AS (
  SELECT
    job_events.job_id,
    job_events.dt,
    COUNT(*) AS events,
    COUNT(CASE WHEN job_events.event_type IN ('start', 'restart') THEN 1 END) AS runs,
    COALESCE(
      SUM(
        CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
      ),
      0
    ) AS minutes
  FROM ops.job_events AS job_events
  WHERE
    job_events.dt BETWEEN '2026-09-24' AND '2026-09-24'
  GROUP BY
    job_events.job_id,
    job_events.dt
)
SELECT
  job_owners.team,
  SUM(events_per_job.events) AS events,
  SUM(events_per_job.runs) AS runs,
  SUM(events_per_job.minutes) AS minutes
FROM events_per_job
LEFT JOIN ops.job_owners AS job_owners
  ON job_owners.job_id = events_per_job.job_id
  AND job_owners.dt = events_per_job.dt
  AND job_owners.dt BETWEEN '2026-09-24' AND '2026-09-24'
GROUP BY
  job_owners.team;
-- 2 of 4: mart.job_day_costs (read by mart.team_days)
-- Session settings: dynamic_partitions, sent one line at a time
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
WITH costs_per_job AS (
  SELECT
    region_costs.job_id,
    SUM(region_costs.cost_cents) AS cost_cents,
    CONCAT(
      SUBSTRING(region_costs.dt, 1, 4),
      '-',
      SUBSTRING(region_costs.dt, 5, 2),
      '-',
      SUBSTRING(region_costs.dt, 7, 2)
    ) AS dt
  FROM ops.region_costs AS region_costs
  WHERE
    region_costs.dt BETWEEN '20260922' AND '20260924'
  GROUP BY
    region_costs.job_id,
    CONCAT(
      SUBSTRING(region_costs.dt, 1, 4),
      '-',
      SUBSTRING(region_costs.dt, 5, 2),
      '-',
      SUBSTRING(region_costs.dt, 7, 2)
    )
)
INSERT OVERWRITE TABLE mart.job_day_costs PARTITION(dt)
SELECT
  costs_per_job.job_id,
  costs_per_job.cost_cents,
  costs_per_job.dt
FROM costs_per_job;
-- 3 of 4: mart.job_day_facts (read by mart.team_days)
WITH events_per_job AS (
  SELECT
    job_events.job_id,
    job_events.dt,
    COUNT(*) AS events,
    COUNT(CASE WHEN job_events.event_type IN ('start', 'restart') THEN 1 END) AS runs,
    COALESCE(
      SUM(
        CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
      ),
      0
    ) AS minutes
  FROM ops.job_events AS job_events
  WHERE
    job_events.dt BETWEEN '2026-09-22' AND '2026-09-24'
  GROUP BY
    job_events.job_id,
    job_events.dt
)
INSERT OVERWRITE TABLE mart.job_day_facts PARTITION(dt)
SELECT
  events_per_job.job_id,
  job_owners.team,
  events_per_job.events,
  events_per_job.runs,
  events_per_job.minutes,
  events_per_job.dt
FROM events_per_job
LEFT JOIN ops.job_owners AS job_owners
  ON job_owners.job_id = events_per_job.job_id
  AND job_owners.dt = events_per_job.dt
  AND job_owners.dt BETWEEN '2026-09-22' AND '2026-09-24';
-- 4 of 4: mart.team_days
INSERT OVERWRITE TABLE mart.team_days PARTITION(dt)
SELECT
  job_day_facts.team,
  SUM(job_day_facts.events) AS events,
  SUM(job_day_facts.runs) AS runs,
  SUM(job_day_facts.minutes) AS minutes,
  SUM(job_day_costs.cost_cents) AS cost_cents,
  job_day_facts.dt
FROM mart.job_day_facts AS job_day_facts
LEFT JOIN mart.job_day_costs AS job_day_costs
  ON job_day_costs.job_id = job_day_facts.job_id
  AND job_day_costs.dt = job_day_facts.dt
  AND job_day_costs.dt BETWEEN '2026-09-24' AND '2026-09-24'
WHERE
  job_day_facts.dt BETWEEN '2026-09-24' AND '2026-09-24'
GROUP BY
  job_day_facts.dt,
  job_day_facts.team;
Built 4 Statements in order, and sent nothing: results[day] = built.run(query, execute) sends them.
1 of 4: team_day            worked: 2 rows, in results[day]["team_day"]
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: WITH costs_per_job AS (
2 of 4: mart.job_day_costs  worked
execute: WITH events_per_job AS (
3 of 4: mart.job_day_facts  worked
execute: INSERT OVERWRITE TABLE mart.team_days PARTITION(dt)
4 of 4: mart.team_days      worked
Sent 4 Statements in order. results[day] holds the rows of team_day, by name, as results[day]["team_day"].
Run day 2026-09-24 ran.
>>> log.done()
No Run day failed: 2 Run days ran.
>>> results[datetime.date(2026, 9, 24)]["team_day"]
      team  events  runs  minutes
0     data       2     1       10
1  finance       1     1        0

You named two Statements; the build added the writes of mart.job_day_costs and
mart.job_day_facts, the two Saved tables mart.team_days's write reads, before it, each as its
own Table notebook's write() writes it, on its own days: the Run day reaches only the
Statements you built on it. Each table is written after the tables it reads. The Session
setting "dynamic_partitions" goes once, before the first write that fills its Partitions from
its rows. Here mart.job_day_facts and mart.job_day_costs write the same 3 days on both Run days,
as the Common mistake below says. Each SELECT's rows are kept by day and name, as
`results[day]["team_day"]`, its day as `days` lists it: a date from days_between, or the text
you pasted, such as `"2026-09-24"`, as the build's own lines name them: after a pasted line,
look a day up as `results["2026-09-24"]`.

Done when `log.done()` prints that no Run day failed. Then step 7.

### 7. Read the Run log

Goal: what each Run day did. Each `with log.day(day):` adds a line to run_log.csv beside the
notebook, after the lines of the runs before: when the run started, the Run day, ok or failed,
and a failed day's error, its type and its first line. Read it with pandas, here without the
time the run started, which differs each run, and with `keep_default_na=False`, so an ok day's
empty error reads as "" rather than NaN:

>>> import pandas as pd
>>> pd.read_csv("run_log.csv", keep_default_na=False).drop(columns="run_started")
      run_day result error_type error
0  2026-09-23     ok
1  2026-09-24     ok

A failed day doesn't fail the notebook: your scheduler sees the run end as a success, so the
Run log, or what `log.done()` printed, is where you find the days that failed.

- If a day fails, it prints a line such as `Scheduled run team_day, Run day 2026-09-24,
  failed: RuntimeError: The warehouse lost a node.` and adds it to the Run log. The rest of
  that day is skipped, and the next day runs.
- If any day failed, `log.done()` prints them as a line to paste, such as
  `days = ["2026-09-24"]`. Paste it into the Days cell in place of its `days = ` line, and run
  the Loop cell again.
- Once those days have run, put back `days = days_between(first_day, last_day)`, so the next
  run runs its own days.

`project.collate_run_logs()` reads every Scheduled run's Run log and writes them into one,
admin/run_log.csv, each line naming its Scheduled run, sorted by Run day, and prints the days
that failed. In your Project, admin/run_logs.ipynb runs it, from the Project's top. Here only
team_day has run, so its Run log is the only one:

>>> os.chdir("../..")
>>> project.collate_run_logs()
Wrote admin/run_log.csv: 2 lines, from 1 Scheduled run; 0 failed.

Done when admin/run_log.csv holds a line for each Run day. Then step 8.

### 8. Schedule it

Goal: the scheduler runs the notebook. Have your scheduler run team_day.ipynb top to bottom,
from its own folder, passing each parameter as text. With papermill, which runs a notebook and
saves a copy of it with each cell's output, that is a command such as
"papermill team_day.ipynb runs/team_day_2026-09-25.ipynb", typed in a terminal opened in
scheduled_runs/team_day/; "-p NAME value" passes a parameter as text. papermill finds the
parameters cell by its tag: in JupyterLab, the cell's tags are in the right sidebar's Property
Inspector; the Template's cell has it already. The saved copy is the run's record: what each
Run day's build printed and each line the run printed, beside the Run log.

Its first run catches up, from the oldest Partition. Then change the Days cell to `first_day =
last_day`, commit the notebook, and schedule it daily. Running a day again is safe here: each
write is an INSERT_OVERWRITE, as each `INSERT OVERWRITE TABLE` line the build printed in step 6
shows, which replaces the Partitions it fills. A write made with INSERT_INTO, printed as
`INSERT INTO TABLE`, adds its rows each time it is sent, so a day holding one runs again only
once its rows are taken out.

Done when your scheduler runs it daily with the parameters it needs. Then step 9.

### 9. Export its Hive and lineage by hand

Goal: the run's Hive in a file to read and commit, and its lineage. Neither is written as the
run runs, since that would be work for nothing each time: admin/scheduled_runs.ipynb holds
the cells that write them, by hand, from the Project's top. `project.export_run_hive` builds
the run once, as of today, with its parameters' defaults, and writes its Hive into
team_day.hql beside its notebook, to read, never to edit or to send:

>>> print(project.export_run_hive("team_day"))
Wrote scheduled_runs/team_day/team_day.hql: the Hive of 4 Statements, in the order the run sends them, built as its project.build_run(...) call builds them, as of today, with the defaults of its # parameters cell, sending nothing. It is to read, never to edit: the notebook builds its Hive again each time it runs.

`project.export_run_lineage("team_day")` writes its lineage into the run's lineage/ folder the same
way, and `project.export_project_lineage()` draws every Saved table of the Project, with the
Scheduled runs that write each.

Done when scheduled_runs/team_day/ holds team_day.hql. Then check it worked, below.

### A run made before 8.13

Goal: the loop in a Scheduled run made before 8.13. Such a run has no Days or Loop cell. Its
Build cell, `built = project.build_run(statements, ...)`, builds once, as of today, and its Run
cell, `results = built.run(query, execute)`, sends, stopping at the first Statement that fails.
An Upgrade leaves it as it is, and it runs as before. To add the loop to it, by hand, open its
notebook in Jupyter, then:

1. In its setup cell, import `days_between`, `earliest_partition`, `run_log` and `today_in`
   from sqlglot_composer, beside what it imports. To catch up, import in its `# scheduled`
   cell the Table reference of the table the days start from, such as
   `from references.ops__job_events import job_events`. Then 2.
2. In place of its Build cell, write a Days cell. Then 3.

       # Days: where the loop starts and ends
       last_day = today_in("America/Chicago")  # your zone's today; or a parameter, or a date
       first_day = last_day  # daily; to catch up: earliest_partition(job_events.dt, query)
       days = days_between(first_day, last_day)

3. In place of its Run cell, write a Loop cell, its `project.build_run(...)` line as the Build
   cell had it. Then 4.

       # Loop: each Run day built and sent
       results = {}
       log = run_log()
       for day in days:
           with log.day(day):  # as of day; a failure printed and logged, the next day run
               built = project.build_run(statements, run_values={}, leave_out=[])
               results[day] = built.run(query, execute)
       log.done()  # the failed days, as days = [...], to paste into the Days cell

4. Wherever the notebook reads `results["team_day"]`, read `results[day]["team_day"]`.

What changes with the loop:

- A Run value of its own that reads `today()` now gives each Run day.
- One that reads a table, such as the latest Partition of ops.job_events, gives the same on
  every Run day.
- A failed day no longer stops the notebook, so the scheduler no longer sees it fail: read its
  Run log, as step 7 shows.

Done when the notebook runs top to bottom, `log.done()` prints that no Run day failed, and
run_log.csv beside it holds a line for each Run day.

## Check it worked

Before you go on, check that:

- scheduled_runs/team_day/ holds team_day.ipynb, and no code cell holds a `<...>`;
- its Days cell lists the Run days to run, and its Loop cell prints each one's Statements,
  each sent, then that no Run day failed;
- run_log.csv beside it holds a line for each Run day, and admin/run_log.csv collates them;
- `project.check()` says every Scheduled run is registered.

## Common mistakes

### A parameter with no type hint

Each Run day's build reads each parameter by its hint, so one written
`RUN_DATE = "2026-09-24"`, with no hint, is refused before anything is built, naming it. Give
it a hint, `RUN_DATE: datetime.date = ...`.

### A value that can't be read

A scheduler that passes RUN_DATE as `"23/09/2026"` is refused, naming RUN_DATE, its hint
and the value: a `datetime.date` is read from a day written as 2026-09-23 alone, year, month
and day. Nothing is built or sent.

### Expecting the Run day to move the tables the build adds

The Run day reaches only what is built on `today()`, `today_in()` or a Run value that reads
them. Each write the build adds is its Table notebook's write(), on the days its logic gives
it, so here mart.job_day_facts writes its own last 3 days on every Run day. To move a write's
days with the run, write it yourself in `statements()`, as `team_days.write_days(...)` is here;
or, where its days are a Run value, give that Run value a value by its function's name, such
as `run_values={"period_end": datetime.date(2026, 9, 24)}`, which reaches the write the build
adds too.

### A Run value that reads a table

A Run value whose function reads the warehouse, such as the latest Partition of a table, gives
the same day on every Run day, so a loop over many days builds the same Hive each time. Build
on `today()` for what should move with the Run day.

### A table another run writes

The build adds each table the Statements read, so two runs may write the same table. It is
shown, never refused: `project.export_project_lineage()` marks a table more than one run
writes. If another run writes it, leave it out here, `leave_out=["mart.job_day_facts"]`, and
the build adds none of what only it reads.

### Composing a quick Statement

A Statement composed in the run's own `# scheduled` cell, with `statement(...)`, is built even
where a Guard would refuse it elsewhere, when Hive runs it as written, such as a WHERE on a
LEFT_JOIN's table: it only warns, and the build lists each one it let through, with its line.
Why: a run's own cell is for quick Statements you mean as written, and a Table notebook's
logic is where a Statement others build on is checked in full. So a Statement from a Table
notebook's logic, through `project.load`, keeps every Guard, and a Load limit, which stops a
read of too much, still refuses anywhere.

### Editing the .hql file

team_day.hql is what the run built when you exported it: the run builds its Hive again each
time it runs, and never reads the file. Edit the notebook, save it, and export again.

## Next

- [Declare a change made in Python](#declare_a_change_made_in_python): a Python step's table,
  which a Scheduled run writes too, given `rows=`.
- [Follow lineage](#follow_lineage): a Statement's Lineage, column by column.
"""  # noqa: E501 - the lines describe_logic and export_run_hive print, shown whole
