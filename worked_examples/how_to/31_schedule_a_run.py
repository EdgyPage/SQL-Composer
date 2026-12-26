"""Schedule a run

For: Intermediate

## Goal

Make a Scheduled run: a notebook in your Project that an outside scheduler, such as papermill or
your team's, runs top to bottom, writing the tables it needs in order and reading back what you
asked for. You name the Statements it is for. Its Days cell lists its Run days, each a day the
run takes as today, and its Loop cell builds and sends the Statements once for each, adding the
write of each Saved table they read, all the way up. Each Run day is a line of its Run log,
`run_log.csv` beside the notebook: ok, or failed and why. Catch it up on a wide range of days
first, then set it to run daily.

## When you'd use it

- If a table should be written each day without you, make a Scheduled run for it, as the steps
  below do.
- If one job of your scheduler should write a few tables and read back one result, name that
  result: the run writes every Saved table it reads first.
- If the run should first catch up on every day a table holds, then run daily, set its Days
  cell as step 4 does.
- If a Run day failed, run that day again with the `days = [...]` line the run printed, as
  step 6 says.
- If your Scheduled run was made before 8.13, with a Build cell and a Run cell, add the loop to
  it by hand, as "A run made before 8.13", after the steps, shows.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project with Saved tables for a run to write. A Saved table is one your own Statements
write. Work in your own Project, at its top. This page works in a copy of the Intermediate
Example project, which the download's Example projects page shows file by file:
`example_project("intermediate")` makes that copy in the folder the page runs in. It is a line
of this page alone, not a Toolbox name, as `conn` is this page's connection: in your own Project
leave it out.

>>> example_project("intermediate")
>>> from sqlglot_composer import *
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Done when the folder you work in holds the Project's scheduled_runs/ folder. Then step 2.

### 2. Make the run

Goal: the run's notebook. `project.new_scheduled_run` makes it from the scheduled_run Template
in admin/templates/, in a folder of its own under scheduled_runs/:

>>> project.new_scheduled_run("team_day")
Made scheduled_runs/team_day/team_day.ipynb.
Fill in your connection, Statements and Run days.

Done when scheduled_runs/team_day/team_day.ipynb is there. Then step 3.

### 3. Fill in its cells

Goal: a run that builds. Open team_day.ipynb in Jupyter. Its cells run top to bottom:

- `# parameters`: each value the scheduler passes in, a name, its type hint and its default,
  such as `RUN_DATE: datetime.date | None = None`. A scheduler passes text, and each Run day's
  build reads it by the hint. Leave the cell as it is if yours passes nothing.
- `# Setup`: the Project on Python's path, the Toolbox, and your connection in its
  `connect(...)` line.
- `# scheduled`: `statements()`, which gives the Statements the run is for, each by its name.
- the Days cell: `days = days_between(first_day, last_day)`, each Run day from one to the other,
  both included.
- the Loop cell: `log = run_log()`, this notebook's Run log, then for each day of `days`,
  `with log.day(day):`, which builds the Statements and sends them as of that day, and last
  `log.done()`, which prints the days that failed.

This run writes mart_dev.team_days for each Run day, and reads the day's numbers back from the
source tables. Both come from functions in that table's file, `write_days(first_day, last_day)`
and `team_day_from_job_events(day)`, so its `# scheduled` cell imports them. Fill in the
connection and that cell, as here:

The file `scheduled_runs/team_day/team_day.ipynb`, after you fill it in:

    # %% [markdown]
    # # Scheduled run team_day
    #
    # Each Run day: mart_dev.team_days written for that day, with the tables it reads, then each
    # team's numbers for that day read back, as results[day]["team_day"].

    # %%
    # parameters
    import datetime

    # %%
    # Setup
    import pathlib
    import sys

    root = pathlib.Path.cwd().parents[1]  # two folders up from this notebook
    sys.path.insert(0, str(root))

    from sqlglot_composer import (
        Project, Statement, days_between, earliest_partition, run_log, run_value, today,
        today_in,
    )
    from warehouse import connect, execute, query

    from team_connection import conn  # your team's connection
    connect(conn)

    project = Project(root)

    # %%
    # scheduled
    from tables.mart_dev.team_days import team_day_from_job_events, write_days
    from tables.ops.job_events import job_events


    def statements() -> dict[str, Statement]:
        \"\"\"What each Run day sends, by name.\"\"\"
        day = run_value(today)  # the function today, with no brackets: called for each Run day
        return {
            "team_days": write_days(day, day),
            "team_day": team_day_from_job_events(day),
        }

    # %%
    # Days: every day from the oldest Partition of ops.job_events to today, both included.
    last_day = today_in("America/Chicago")  # your time zone's today
    first_day = earliest_partition(job_events.dt, query)  # once caught up: last_day
    days = days_between(first_day, last_day)
    print(days)

    # %%
    # Loop: results[day]["team_day"] holds that day's rows.
    results = {}
    log = run_log()
    for day in days:
        with log.day(day):  # as of day; a failure printed and logged, the next day run
            built = project.build_run(statements, run_values={}, leave_out=[])
            results[day] = built.run(query, execute)
    log.done()  # the failed days, as days = [...], to paste into the Days cell

`run_value(today)` is a Run value: `today` is called each time the Statements are built, and
inside `log.day(day)` it gives the Run day, so each pass of the loop writes its own day.

To write a table by its own file's write(), with no function of its own to call, name a SELECT
that reads it, or give {"team_days": team_days.logic.write()}, team_days imported from its file.

Done when the `connect(...)` line holds your connection, and the `# scheduled` cell your
Statements. Then step 4.

### 4. Set the days

Goal: the Run days the loop runs. Jupyter runs a notebook in its own folder, so the lines below
move there first, as opening the notebook would, then run its cells. `earliest_partition` gives
the oldest Partition of a table, and `today_in` today on a named zone's clock:

>>> import datetime
>>> import os
>>> os.chdir("scheduled_runs/team_day")
>>> project = Project("../..")
>>> from tables.mart_dev.team_days import team_day_from_job_events, write_days
>>> from tables.ops.job_events import job_events
>>> last_day = today_in("America/Chicago")
>>> first_day = earliest_partition(job_events.dt, query)
>>> first_day, last_day
(datetime.date(2026, 9, 11), datetime.date(2026, 9, 25))
>>> len(days_between(first_day, last_day))
15

The first run catches up: it runs every day ops.job_events holds, up to today. This is how a new
table gets its past days too. Once it has, change the Days cell's `first_day` line to
`first_day = last_day`, and each run after runs today alone.

So the printout below stays short, this page runs two of those days alone, as a `days = [...]`
line pasted into the Days cell would:

>>> days = days_between("2026-09-23", "2026-09-24")

Done when `days` lists the days to run. Then step 5.

### 5. Run the loop

Goal: each Run day built and sent, and its rows back. For each Run day, the build prints each
Statement's Hive under a heading, in the order the run sends them; then each is sent, each write
through your `execute` and each SELECT through your `query`, with a line as each works. The
Example database prints the first line of each change it is given, `execute: ...`, and writes
nothing:

>>> def statements() -> dict[str, Statement]:
...     day = run_value(today)
...     return {
...         "team_days": write_days(day, day),
...         "team_day": team_day_from_job_events(day),
...     }
>>> results = {}
>>> log = run_log()
>>> for day in days:
...     with log.day(day):
...         built = project.build_run(statements, run_values={}, leave_out=[])
...         results[day] = built.run(query, execute)
Run day 2026-09-23:
Parameters: none, as the parameters cell names none.
-- 1 of 4: team_day
...
-- 2 of 4: mart_dev.job_day_costs (read by mart_dev.team_days)
...
-- 3 of 4: mart_dev.job_day_facts (read by mart_dev.team_days)
...
-- 4 of 4: mart_dev.team_days
...
Built 4 Statements in order, and sent nothing: results[day] = built.run(query, execute) sends them.
1 of 4: team_day                worked: 2 rows, in results[day]["team_day"]
...
4 of 4: mart_dev.team_days      worked
...
Run day 2026-09-23 ran.
...
Run day 2026-09-24 ran.
>>> log.done()
No Run day failed: 2 Run days ran.
>>> results[datetime.date(2026, 9, 24)]["team_day"]
      team  events  runs  minutes
0     data       2     1       10
1  finance       1     1        0

You named two Statements; the build added the writes of mart_dev.job_day_costs and
mart_dev.job_day_facts, the two Saved tables team_days's write reads, each before the write that
reads it. Each table's file is read again for each Run day, so a `today()` or a Run value in it
gives the Run day too, and each writes the days its own file says. Each SELECT's rows are kept
by day and name, as `results[day]["team_day"]`.

If another run writes one of those tables, leave it out here,
`leave_out=["mart_dev.job_day_facts"]`: the build reads the rows already there, and adds none of
what only that table needs.

Done when `log.done()` prints that no Run day failed. Then step 6.

### 6. Read the Run log

Goal: what each Run day did. Each `with log.day(day):` adds a line to run_log.csv beside the
notebook: when the run started, the Run day, ok or failed, and a failed day's error. Here it is
without the time the run started, which differs each run:

>>> import pandas as pd
>>> pd.read_csv("run_log.csv", keep_default_na=False).drop(columns="run_started")
      run_day result error_type error
0  2026-09-23     ok                 
1  2026-09-24     ok                 

A failed day doesn't fail the notebook: the next day runs, and your scheduler sees the run end
as a success. So the Run log, or what `log.done()` printed, is where you find the days that
failed. To run them again:

- first check what the failed day had written: a table whose WRITE is `"append"` adds the same
  rows again on a second run;
- then paste the `days = [...]` line `log.done()` prints over the `days =` line of the Days
  cell, and run the Days and Loop cells.

To see every run's days in one file, open admin/run_logs.ipynb, which makes this call: it writes
admin/run_log.csv, sorted by day, and prints each failure.

>>> os.chdir("../..")
>>> project = Project(".")
>>> project.collate_run_logs()
Wrote admin/run_log.csv: 2 lines, from 1 Scheduled run; 0 failed.

Done when run_log.csv holds a line for each Run day. Then step 7.

### 7. Schedule it

Goal: the run on your scheduler. Set the Days cell to run daily, `first_day = last_day`, save
the notebook, and commit the Project. Give your scheduler the notebook's path,
scheduled_runs/team_day/team_day.ipynb, to run from its own folder, top to bottom. With
papermill, from that folder: `papermill team_day.ipynb out.ipynb`.

Its account needs to write in that folder, for the Run log, and in `admin/`, for the Project's
log. If it can't write that log, the run sends all the same and warns once. The path never
changes: no Upgrade moves a Scheduled run.

Keep the days in step with the day your scheduler's data arrives: a run at 01:00 that needs
yesterday's rows sets `last_day` to yesterday,
`today_in("America/Chicago") - datetime.timedelta(days=1)`.

Done when your scheduler has run it once. Then check it worked, below.

### A run made before 8.13

Goal: the loop in a Scheduled run made before 8.13. Such a run has no Days or Loop cell. Its
Build cell, `built = project.build_run(statements, ...)`, builds once, as of today, and its Run
cell, `results = built.run(query, execute)`, sends, stopping at the first Statement that fails.
An Upgrade leaves it as it is, and it runs as before.

First look for these four, which the loop would get wrong without a word:

- If a function of yours is called `first_day`, `last_day` or `days`, rename it, there and
  wherever it is used: the Days cell gives each of those names a day.
- If the `# scheduled` cell loads a table with `project.load` above `statements()`, move that line
  inside `statements()`. Then each Run day loads the table as of its day.
- If a table, a Building block or the run calls `datetime.date.today()` or `datetime.now()`,
  change it to `today()` from sqlglot_composer. The loop moves only the Toolbox's `today()`, so
  the others would write the same day on every Run day. The checklist an Upgrade to 9 writes,
  admin/upgrade_9.0.md, names each table's file and Building block that calls one.
- If your `project.build_run(...)` line gives a Run value a day itself, as
  `run_values={"period_end": RUN_DATE}` does, every Run day writes that one day. In the loop,
  write `run_values={"period_end": day}`. If the function period_end gives text, such as
  "2026-09-24", write `run_values={"period_end": str(day)}`.

Then add the loop, by hand. Open the notebook in Jupyter:

1. In its setup cell, import `days_between`, `earliest_partition`, `run_log` and `today_in`
   from sqlglot_composer, beside what it imports. To catch up, import in its `# scheduled`
   cell the table the days start from, such as
   `from tables.ops.job_events import job_events`. Then 2.
2. Copy the `project.build_run(...)` line of its Build cell, for step 3. Then write a Days cell
   in that cell's place. Then 3.

       # Days: where the loop starts and ends
       last_day = today_in("America/Chicago")  # your zone's today; or a parameter, or a date
       first_day = last_day  # daily; to catch up: earliest_partition(job_events.dt, query)
       days = days_between(first_day, last_day)

   If your tables use `today()`, write `last_day = today()`, and import `today` too: it keeps
   the days you had, where a zone of your own can be a day apart for part of the night. If your
   scheduler passes the day in, such as RUN_DATE, write
   `last_day = RUN_DATE or today_in("America/Chicago")`, or `RUN_DATE or today()`: without
   RUN_DATE there, the loop would take no notice of the day passed in, and with RUN_DATE alone
   the run stops on a night that none is passed.

3. In place of its Run cell, write a Loop cell, with the line you copied as its
   `project.build_run(...)` line: your own `leave_out=`, and your own `run_values=`, a day in it
   changed as above. The empty ones below are the Template's: with `leave_out=[]` the run
   writes a table yours leaves alone. Then 4.

       # Loop: each Run day built and sent
       results = {}
       log = run_log()
       for day in days:
           with log.day(day):  # as of day; a failure printed and logged, the next day run
               built = project.build_run(statements, run_values={}, leave_out=[])
               results[day] = built.run(query, execute)
       log.done()  # the failed days, as days = [...], to paste into the Days cell

4. Wherever the notebook reads `results["team_day"]`, read `results[day]["team_day"]`, inside
   the loop, below the line that fills it: a failed day has no `results[day]`.

What changes with the loop:

- A Run value of its own that reads `today()` now gives each Run day.
- One that reads a table, such as the latest Partition of ops.job_events, gives the same on
  every Run day.
- A failed day no longer stops the notebook, so the scheduler no longer sees it fail: read its
  Run log, as step 6 shows.

Done when the notebook runs top to bottom, `log.done()` prints that no Run day failed, and
run_log.csv beside it holds a line for each Run day.

## Check it worked

The Project knows the run, and finds nothing to do in it:

>>> project.check()
Nothing to do: 16 tables checked.

Before you go on, check that:

- the notebook's Days cell lists the Run days to run, and its Loop cell prints that no Run day
  failed;
- run_log.csv beside it holds a line for each Run day, and admin/run_log.csv collates them.

## Common mistakes

### A parameter with no type hint

Each Run day's build reads each parameter by its hint, so one written `RUN_DATE = "2026-09-24"`,
with no hint, is refused before anything is built, naming it. Give it a hint,
`RUN_DATE: datetime.date = ...`.

### Calling the function in run_value

`run_value(today)` takes the function itself. `run_value(today())` gives it one day, worked out
once.

### A Run value that reads a table

A Run value whose function reads the warehouse, such as the latest Partition of a table, gives
the same day on every Run day, so a loop over many days builds the same Hive each time. Build
on `today()` for what should move with the Run day.

### A table two runs write

Two runs may write the same table, and nothing stops them: keeping them apart is yours to do.
[Follow lineage](#follow_lineage) draws the Project, each table with the runs that write it.

### Expecting the dev run to write prod

A run writes the table it imports. Once you promote a table, change the run's import from
tables.mart_dev to tables.mart_prod: promote() names the line in each run that needs it, and
changes none.

## Next

- [Load a table's past days](#load_a_history_tables_past_days): more on the first, wide run.
- [Declare a change made in Python](#declare_a_change_made_in_python): a table whose rows pandas
  works out.
- [Follow lineage](#follow_lineage): where each column comes from.
"""  # noqa: E501 - what a step prints or writes, shown as it is
