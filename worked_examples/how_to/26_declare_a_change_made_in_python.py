"""Declare a change made in Python

For: Intermediate

## Goal

Change some rows in pandas, in a function of your own, save them to a table with your own
call, and declare the change to the Toolbox with `python_step`. A Python step is such a change,
made outside any Statement, the query the Toolbox builds, and declared with the columns it read
and the table it wrote. Declared, it lets the Lineage of your tables, the record of which
columns feed each result, show where the change lives, rather than stopping at the gap, and
keep the tables that read it after it.

## When you'd use it

- If a step is easier in pandas than in a Statement, make it a Python step. Here it is how many
  minutes longer each run took than its job's usual run, the median, which pandas works out in
  one line.
- If you need the Toolbox to move the rows, use a Statement instead: for a Python step you pull
  the rows with a Statement, change them with your function, and save them with your work's own
  call. `python_step` only tells the Toolbox which columns the change read, which table it
  wrote, and which function made it, so whoever reads the Lineage can open that function and
  see what it does.
- If you have not saved a table, made a Building block or exported Lineage yet, do
  [Save a table](#save_a_table), [Share Building blocks](#share_building_blocks) and
  [Follow lineage](#follow_lineage) first.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project, your folder at work, to make the change in. Work in your own
Project, at its top. This page works in a copy of the Intermediate Example project, which the
download's Example projects page shows file by file: `example_project("intermediate")` makes
that copy in the folder the page runs in. It is a line of this page alone, not a Toolbox name,
as `conn` is this page's connection: in your own Project leave it out.

>>> example_project("intermediate")

Done when the folder you work in holds the Project's admin/ and tables/ folders.
Then step 2.

### 2. Import the names the steps use

Goal: the Toolbox, your query and execute, and ops.job_events with its Alias `ends_a_run`, a
name its file gives a condition on it:

>>> from sqlglot_composer import *
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> project = Project(".")
>>> from tables.ops.job_events import job_events
>>> from tables.ops.job_events import ends_a_run  # -> Condition

Done when `job_events` and `ends_a_run` are set. Then step 3.

### 3. Make a Building block for the change

Goal: a file for your function. Keep the function in a Building block, a file of the Project's
building_blocks/ folder, where its line stays put and any file or notebook can
import it. `project.new_block` makes the file, from the Project's building_block Template:

>>> project.new_block("run_speed")
Wrote building_blocks/run_speed.py, from admin/templates/building_block.py:
fill in its <...> and TODO lines.

Done when building_blocks/run_speed.py is written. Then step 4.

### 4. Write the change in it

Goal: your function, importable. Write your function over the Template's code:

The file `building_blocks/run_speed.py`, after you write your function in it:

    \"\"\"run_speed - how each run's minutes compare with its job's usual run.

    Why: mart_dev.run_speed saves these numbers, worked out in pandas, which does a median per
    group in one line.
    \"\"\"

    import pandas as pd


    def add_minutes_over_median(runs: pd.DataFrame) -> pd.DataFrame:
        \"\"\"runs, with minutes_over_median: the minutes each run took over its job's median
        run, the job's usual one.\"\"\"
        median = runs.groupby("job_id")["minutes"].transform("median")
        return runs.assign(minutes_over_median=runs["minutes"] - median)

>>> from building_blocks.run_speed import add_minutes_over_median

Done when `add_minutes_over_median` imports. Then step 5.

### 5. Pull the rows with a Statement

Goal: the rows the change reads, as a DataFrame. A run's minutes are on the event that ends
it, which ops.job_events' Alias `ends_a_run` picks. The runs that ended on the Example
database's last two days, with the columns the change reads. `run_query` gives back a
DataFrame:

>>> ended = statement(  # -> Statement
...     SELECT(job_events.event_id, job_events.job_id, job_events.minutes, job_events.dt),
...     FROM(job_events),
...     WHERE(between(job_events.dt, "2026-09-23", "2026-09-24"), ends_a_run),
... )
>>> runs = run_query(ended, query)  # -> DataFrame
>>> runs
   event_id  job_id  minutes          dt
0        52       1       12  2026-09-23
1        54       2       18  2026-09-23
2        56       1       10  2026-09-24

Done when `runs` holds events 52, 54 and 56. Then step 6.

### 6. Change them in pandas

Goal: the changed rows. Your function takes the DataFrame and gives back another, as any pandas
code does:

>>> changed = add_minutes_over_median(runs)  # -> DataFrame
>>> changed
   event_id  job_id  minutes          dt  minutes_over_median
0        52       1       12  2026-09-23                  1.0
1        54       2       18  2026-09-23                  0.0
2        56       1       10  2026-09-24                 -1.0

Job 1's run on 2026-09-23 took a minute longer than its usual run.

Done when `changed` has the column minutes_over_median. Then step 7.

### 7. Make the table it saves to

Goal: a Saved table, a real table your own code writes, for the changed rows. Its file is a
Saved table's like any other, here mart_dev.run_speed's, but its write() gives the Python step
in place of a Statement: `python_step` takes your function itself, the columns it read and the
table it wrote, and `rows=`, the SELECT that pulls the rows it changes:

>>> from sqlglot_composer import onboarding
>>> onboarding.add_table("mart_dev.run_speed")
Wrote tables/mart_dev/run_speed.py.
...

The file `tables/mart_dev/run_speed.py`, after you fill it in:

    \"\"\"mart_dev.run_speed - one row per run that ended: its minutes over its job's usual run.\"\"\"

    from sqlglot_composer import (
        FROM, SELECT, WHERE, PythonStep, SavedTable, Statement, all_of, between, create_table,
        python_step, statement,
    )
    from building_blocks.run_speed import add_minutes_over_median
    from tables.ops.job_events import ends_a_run, job_events

    run_speed = SavedTable(
        "mart_dev.run_speed",
        columns={
            "event_id": "bigint",
            "job_id": "bigint",
            "minutes": "int",
            "minutes_over_median": "double",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["event_id"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/run_speed",
    )

    KIND = "history"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the days it holds are replaced

    # The days step 5 read: each job's median is of its runs on these days.
    READS = all_of(between(job_events.dt, "2026-09-23", "2026-09-24"), ends_a_run)


    def create() -> Statement:
        \"\"\"Create mart_dev.run_speed, if it isn't there yet.\"\"\"
        return create_table(run_speed, may_exist=True)


    def preview() -> Statement:
        \"\"\"The rows the change reads.\"\"\"
        return statement(
            SELECT(job_events.event_id, job_events.job_id, job_events.minutes, job_events.dt),
            FROM(job_events),
            WHERE(READS),
        )


    def write() -> PythonStep:
        \"\"\"What writes mart_dev.run_speed: the change, made in pandas.\"\"\"
        return python_step(
            add_minutes_over_median,
            reads=[job_events.event_id, job_events.job_id, job_events.minutes, job_events.dt],
            writes=run_speed,
            rows=preview(),
        )

Done when `project.check()` finds nothing to do:

>>> project.check()
Nothing to do: 17 tables checked.

Then step 8.

### 8. Read the declared step

Goal: the change, declared as a `PythonStep`. It sends nothing by itself. logic.write() gives
what the file's write() gives, and hive() prints what it is, as comment lines, since it has no
Hive:

>>> run_speed = project.table("mart_dev.run_speed")
>>> speed_step = run_speed.logic.write()  # -> PythonStep
>>> speed_step
<Python step: building_blocks/run_speed.py:add_minutes_over_median, line 10; writes
    mart_dev.run_speed>
>>> text = show_hive(speed_step)
-- Python step: changed in Python by building_blocks/run_speed.py:add_minutes_over_median,
-- line 10. It reads ops.job_events.event_id, ops.job_events.job_id, ops.job_events.minutes
-- and ops.job_events.dt, and writes mart_dev.run_speed. In a Scheduled run, built.run pulls
-- its rows with its rows= SELECT through your query, and saves what the function gives back
-- through your execute.

It read where the function lives from the function itself: its file, from the Project's folder,
its name, and the line its `def` is on.

Done when `show_hive` names add_minutes_over_median. Then step 9.

### 9. Save the rows

Goal: the changed rows in the table. A Scheduled run, a notebook a scheduler runs, does it for
you: it pulls the SELECT in `rows=` through your query, gives the rows to the function, and
saves what it gives back through your execute, before it writes any table that reads it.
[Schedule a run](#schedule_a_run) makes one.

To save them yourself, from a notebook, pull and change them as steps 5 and 6 do, and save them
with your work's own call, such as this one, a made-up name for yours:

    my_api.write_table(changed, "mart_dev.run_speed", partition_by=["dt"])

The table's own write(execute) passes over a Python step, and says so:

>>> run_speed.write(execute)
mart_dev.run_speed: write(execute) passed over the Python step
    building_blocks/run_speed.py:add_minutes_over_median, line 10, and saved no rows for it. Run
    that function yourself, then save the rows it gives back. A Scheduled run saves them for you
    when python_step is given rows=.

Done when you know which of the two saves your table. Then step 10.

### 10. Make a table that reads it

Goal: a second Saved table, written from what the Python step saved. mart_dev.slow_runs keeps
the runs that took more than 5 minutes over their job's usual run, read from mart_dev.run_speed.
It imports that table as any other:

>>> onboarding.add_table("mart_dev.slow_runs")
Wrote tables/mart_dev/slow_runs.py.
...

The file `tables/mart_dev/slow_runs.py`, after you fill it in:

    \"\"\"mart_dev.slow_runs - one row per run over 5 minutes longer than its job's usual run.\"\"\"

    from sqlglot_composer import (
        FROM, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement, create_table, equals,
        more_than, statement,
    )
    from tables.mart_dev.run_speed import run_speed

    slow_runs = SavedTable(
        "mart_dev.slow_runs",
        columns={
            "event_id": "bigint",
            "job_id": "bigint",
            "minutes_over_median": "double",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["event_id"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/slow_runs",
    )

    KIND = "history"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the days it holds are replaced


    def create() -> Statement:
        \"\"\"Create mart_dev.slow_runs, if it isn't there yet.\"\"\"
        return create_table(slow_runs, may_exist=True)


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(
            SELECT(run_speed.event_id, run_speed.job_id, run_speed.minutes_over_median, run_speed.dt),
            FROM(run_speed),
            WHERE(equals(run_speed.dt, "2026-09-24"), more_than(run_speed.minutes_over_median, 5)),
        )


    def write() -> Statement:
        \"\"\"Save the rows, replacing the day's.\"\"\"
        return statement(
            INSERT_OVERWRITE(slow_runs),
            SELECT(run_speed.event_id, run_speed.job_id, run_speed.minutes_over_median, run_speed.dt),
            FROM(run_speed),
            WHERE(equals(run_speed.dt, "2026-09-24"), more_than(run_speed.minutes_over_median, 5)),
        )

Write it after mart_dev.run_speed's rows are saved, as it reads what that table holds then. A
Scheduled run keeps that order for you.

Done when mart_dev.slow_runs' file is filled in. Then step 11.

### 11. Export the Lineage, the step drawn as one box

Goal: Lineage that shows where the change lives. Pass the step to `export_lineage` with the
Statements around it: the one that pulls its rows, and the write that reads what it saved:

>>> pulls_runs = run_speed.logic.preview()  # -> Statement
>>> write_slow_runs = project.table("mart_dev.slow_runs").logic.write()  # -> Statement
>>> html_file, markdown_file = export_lineage(  # -> tuple[Path, Path]
...     pulls_runs, speed_step, write_slow_runs, to="lineage/run_speed.html")

The page draws the step as one box, "Python step", naming the function and its line, with
an arrow in from each column it read and out to each column of mart_dev.run_speed. The Toolbox
can't see inside it, so it can't tell which column made which: the columns of mart_dev.slow_runs
go back as far as the step, and the step's own section says what it read and where its
function lives.

Done when export_lineage has written lineage/run_speed.html and its .md beside it. Then check
it worked, below.

## Check it worked

The step's section names the function and where it lives, and the write of mart_dev.slow_runs
reads the table the step wrote:

>>> text = markdown_file.read_text(encoding="utf-8")
>>> "Changed in Python by `building_blocks/run_speed.py:add_minutes_over_median`, line 10." in text
True
>>> "It reads the Saved table mart_dev.run_speed, written by" in text
True

Before you go on, check that:

- the Lineage's step section names building_blocks/run_speed.py, add_minutes_over_median and
  line 10;
- the Lineage says mart_dev.slow_runs reads the Saved table mart_dev.run_speed;
- `project.check()` finds nothing to do in either file.

## Common mistakes

### Running the step

A Python step only declares a change; the rows are yours to save. `run_execute` refuses it:

>>> run_execute(speed_step, execute)
Traceback (most recent call last):
...
TypeError:
  What happened:  run_execute was given a Python step, which sends nothing.
...

Save the rows with your own call, and pass the step to `export_lineage`.

### Passing what the function gave back

`add_minutes_over_median(runs)` is the changed DataFrame, not the function that changed it:

>>> python_step(add_minutes_over_median(runs), reads=[job_events.minutes],
...             writes=job_events)
Traceback (most recent call last):
...
TypeError:
  What happened:  python_step was given a DataFrame, where the function that made the change
                  goes.
...

Pass the function's name alone, with no brackets after it.

### A lambda

A lambda has no name, so the Lineage couldn't say where to find it:

>>> python_step(lambda rows: rows, reads=[job_events.minutes], writes=job_events)
Traceback (most recent call last):
...
ValueError:
  What happened:  python_step was given a lambda.
...

Write the change with `def` and a name, in a Building block that `project.new_block` made.

### A Scheduled run without its rows

A Scheduled run saves a Python step's table only when the step is given `rows=`, as step 7's is.
A step with none is refused before the run sends anything. Give it `rows=`, or leave its table
out of the run, `leave_out=["mart_dev.run_speed"]`, and save it from your own notebook:
[Schedule a run](#schedule_a_run).

## Next

- Compare the Lineage before and after you change the function:
  [Review and test a change](#review_and_test_a_change).
- More of what pandas does with the rows `run_query` gives back:
  [Look across rows](#look_across_rows).
- The gallery's [`python_step`](examples.html#python_step) and
  [`export_lineage`](examples.html#export_lineage) entries.
"""  # noqa: E501 - the files it writes, byte for byte, and a step with no brackets to break in
