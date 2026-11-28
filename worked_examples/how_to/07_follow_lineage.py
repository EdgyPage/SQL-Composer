"""Follow lineage

For: Getting started

## Goal

See where each column of a Statement's result comes from: the table columns that feed it, the
conditions that decide which rows count towards it, and the Hive that ran. A Statement is one
query; its Lineage is the record of which table columns feed each of its output columns.
`export_lineage` writes this Lineage as two files, an HTML page to explore in your browser,
where a click on a box opens what it holds, and a Markdown file, its text alone, to read
anywhere. You export one Statement's, then a Saved table's from its
Table notebook, into its Table folder's lineage/, then a table that reads another Saved table,
drawn together with it, all the way back to the tables they start from; `project.run_tables`
writes them in that same order. A Saved table is a real table in the warehouse that your
Statements write; its Table folder holds everything about it, and its Table notebook is the
notebook in that folder whose cells create and write it. Last, you declare a change made in
pandas with `python_step`, so the Lineage goes on through it.

## When you'd use it

- If you hand someone a number, export its Lineage first, so you can answer "where does this
  come from?" by pointing at the files.
- If a number looks wrong, click its box on the HTML page, or find it in the Markdown file:
  each lists every condition that decides which rows count towards it, from every step, in
  one place.
- If a Saved table's logic changes, export its Lineage again: each export is kept, beside the
  ones before, to compare.
- If a step of a table is done in pandas, declare it with `python_step`, as steps 10 to 13 do.

## Steps

### 1. Set up the Project the last how-to left

Goal: a Project with the Table references and the Building block the steps read. A Table
reference is the file that describes one table; a Building block is a piece of your own code
reused across notebooks, here a Derived table, a named Statement another Statement reads from.

[Save a table](#save_a_table) left the Project with its Table references, its Building block
and one Saved table. This how-to reads two of the Table references and the Building block, so
the calls below make those again, shortened; mart.alerts_per_severity isn't read here, so it is
left out:

>>> import os
>>> from pathlib import Path
>>> from sqlglot_composer import *
>>> from sqlglot_composer import project
>>> project.start()
Started a Project in the folder you're working in: admin/, references/, building_blocks/,
tables/, scheduled_runs/ and warehouse.py.
Next: at the top of each notebook, fill in connect(...) with your connection.
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> project.add_references(["ops.jobs", "ops.job_runs"], query=query)
Wrote references/ops__jobs.py and references/ops__job_runs.py: fill in their TODO lines.
...
Wrote references/ops.py: from references import ops gives ops.job_runs and ops.jobs.
Restart the kernel of a notebook that imported references, to see a table added since.
>>> project.new_block("runs_per_job")
Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
fill in its <...> and TODO lines.

The file `references/ops__job_runs.py`, after you fill it in:

    \"\"\"ops.job_runs - one row per run of a job, on the day it ran.\"\"\"
    from sqlglot_composer import Table, equals

    job_runs = Table(
        "ops.job_runs",
        columns={
            "run_id": "bigint",
            "job_id": "bigint",
            "status": "string",
            "duration_mins": "int",
            "avg_retry_secs": "double",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["run_id"],
        does_not_add_up=["avg_retry_secs"],
    )

    minutes = job_runs.duration_mins
    failed = equals(job_runs.status, "FAILED")

The file `references/ops__jobs.py`, after you fill it in:

    \"\"\"ops.jobs - one row per job: its name, the team that owns it and its region.\"\"\"
    from sqlglot_composer import Table

    jobs = Table(
        "ops.jobs",
        columns={"job_id": "bigint", "job_name": "string", "team": "string", "region": "string"},
        key=["job_id"],
        does_not_add_up=[],
    )

The file `building_blocks/runs_per_job.py`, after you fill it in:

    \"\"\"runs_per_job - each job's runs, failed runs and minutes for each dt it reads.\"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, count_rows, derived, statement,
        sum_of,
    )
    from references.ops__job_runs import failed, job_runs, minutes  # failed, minutes: Aliases


    def runs_per_job(reads: Condition) -> Table:
        \"\"\"One row per job for each dt of the rows `reads` picks: its runs, failed runs and
        minutes.\"\"\"
        return derived(
            "runs_per_job",
            statement(
                SELECT(
                    job_runs.job_id,
                    job_runs.dt,
                    AS(count_rows(), "runs"),
                    AS(count_rows(where=failed), "failed_runs"),
                    AS(sum_of(minutes), "minutes"),
                ),
                FROM(job_runs),
                WHERE(reads),
                GROUP_BY(job_runs.job_id, job_runs.dt),
            ),
        )

The calls run in a notebook in the Project's folder, which Jupyter puts on Python's path:

>>> from references import ops

Done when `from references import ops` runs without an error. Then step 2.

### 2. Build a Statement to follow

Goal: a Statement whose result you want to trace. This one counts each team's runs, and their
failed runs, over two days:

>>> team_runs = statement(  # -> Statement
...     SELECT(
...         ops.jobs.team,
...         AS(count_rows(), "runs"),
...         AS(count_rows(where=equals(ops.job_runs.status, "FAILED")), "failed_runs"),
...     ),
...     FROM(ops.job_runs),
...     JOIN(ops.jobs, ON=equals(ops.jobs.job_id, ops.job_runs.job_id)),
...     WHERE(between(ops.job_runs.dt, "2026-09-23", "2026-09-24")),
...     GROUP_BY(ops.jobs.team),
... )
>>> run_query(team_runs, query)  # -> DataFrame
      team  runs  failed_runs
0     data     4            0
1  finance     5            2

Done when the result shows the teams data and finance. Then step 3.

### 3. Export its Lineage

Goal: the Statement's Lineage, as two files. `export_lineage` takes the Statement itself, its
Hive and its result aside. It writes the two files and gives back their paths, the HTML page
first. Nothing is sent to the warehouse: the Lineage is worked out from the Statement alone.

Where the files go, and their names, take one of two forms. Each name starts with `<time>`,
the time it ran, such as `20260925-090000` for 09:00:00 on 2026-09-25, so each export gets a
name of its own and the ones before stay as they were. The HTML page and the Markdown file
share the name, ending `.html` and `.md`:

- a Statement exported outside a Table notebook, as here, goes in a folder named lineage
  beside the notebook you run it from, at the Project's top for a notebook there, named
  `<time>_<commit>_lineage_<notebook>_<variable>.md`: `<commit>` is the git commit of your
  scripts, here pinned to `1a2b3c4` (`"nogit"` outside a git repository), `<notebook>` the
  notebook's name (`"notebook"` where the steps don't run in a saved one), and `<variable>` the
  name of the variable that holds the Statement, here `team_runs`. So put a Statement in a
  variable with a meaningful name before you export it;
- a write of a Saved table goes in its Table folder's lineage/, wherever you run it, named
  `<time>-<database>__<table>.md`, such as `20260925-090000-mart__daily_job_runs.md`, as
  step 6 shows.

`to=`, such as `to="lineage/team_runs.html"`, names the files instead, replacing the last.

>>> html_file, markdown_file = export_lineage(team_runs)  # -> tuple[Path, Path]
>>> markdown_file.name  # -> str
'20260925-090000_1a2b3c4_lineage_notebook_team_runs.md'
>>> markdown_file.parent.name  # -> str
'lineage'

Done when the Markdown file is in lineage/, named for `team_runs`. Then step 4.

### 4. Read the Lineage

Goal: where each column of the result comes from. Open the HTML page in your browser; it needs
no internet. It draws each table read as a group holding the columns the Statement uses: a
solid arrow carries a value, and a dotted one carries a column into a condition. Click a box,
or press Tab until it is outlined and press Enter, to light up every column it comes from,
every condition that decides its rows and everything it feeds, and to open a panel on the
right. Escape, or a click on empty space, closes it. The panel shows, for a calculated
column, the column first, then its Statement's section, `team_runs`:

- what it reads and writes, here `ops.job_runs` and `ops.jobs`, and no table: its rows come
  back to you; then any Run values it holds, and any Session settings sent before it;
- Hive as submitted: the Hive `run_query` or `run_execute` sends, whole, its long lines
  wrapped, with a Copy button;
- Calculated columns: each column worked out rather than copied, here `"runs"` and
  `"failed_runs"`, with a small tree down to the table columns it reads (`"failed_runs"` reads
  `ops.job_runs.status`), its Rows that count, every condition that decides which rows count
  (here the two days in WHERE, and the match in JOIN's `ON=`; when a number looks wrong, look
  here first), and what one row stands for, from GROUP_BY;
- Copied columns: `"team"`, from `ops.jobs.team`;
- Keys: which columns tell the rows apart, here `"team"`; a table's Key is the columns whose
  values name exactly one row.

The Markdown file is the same sections as text, with no drawing, to read anywhere, such as
in a review: every line of it is on the HTML page too.

Done when you can name the condition that decides which rows `"failed_runs"` counts. Then
step 5.

### 5. Make a Saved table's Table folder

Goal: a Saved table, mart.daily_job_runs, whose Lineage step 6 exports. It saves each job's
runs, failed runs and minutes per day, from the Building block. Make its Table folder, and fill
in its notebook and its Table reference, as [Save a table](#save_a_table) does; here they are
filled in, shortened from the Starter Example project's, a Project made for the Example
database, the small made-up tables this page runs on:

>>> project.new_table("mart.daily_job_runs")
Made tables/mart__daily_job_runs/: mart__daily_job_runs.ipynb and lineage/, from
admin/templates/saved_table.py.
Wrote references/mart__daily_job_runs.py: project.reference_from_logic writes it.

The file `references/mart__daily_job_runs.py`, after you fill it in:

    \"\"\"mart.daily_job_runs - one row per job and day: runs, failed runs and minutes.\"\"\"

    from sqlglot_composer import Table

    daily_job_runs = Table(
        "mart.daily_job_runs",
        columns={
            "job_id": "bigint",
            "runs": "bigint",
            "failed_runs": "bigint",
            "minutes": "bigint",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["job_id", "dt"],
        location="/data/your_team/mart.db/daily_job_runs",
    )

The file `tables/mart__daily_job_runs/mart__daily_job_runs.ipynb`, after you fill it in:

    # %% [markdown]
    # # mart.daily_job_runs
    #
    # Each job's runs, failed runs and minutes per day. Where the saved_table Template counts
    # the rows READS picks, its rows come from the Building block runs_per_job, given READS.

    # %%
    # 1. The Project and your query
    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

    from sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive
    from warehouse import connect, query

    # Your connection to the warehouse. Each notebook runs on its own, so each connects here, at
    # its top, before it calls query or execute: on the line connect(your_connection) under this
    # comment, delete the # and the space after it, and write your connection in its brackets, as
    # connect(your_library.connect(...)). Write each line of yours on a line of its own: a line
    # pasted at the end of a line that starts with # is part of that comment, and never runs.
    # A connection kept in a file outside the Project, such as team_connection.py, is imported
    # by these three lines, written in place of the line connect(your_connection) below,
    # each with its # deleted:
    #sys.path.append("C:/work/connections")  # the folder team_connection.py is in
    #from team_connection import conn
    #connect(conn)
    # connect(your_connection)

    # %%
    # logic
    # 2. The logic: imports, the rows it reads, and functions only
    from sqlglot_composer import (
        FROM, INSERT_OVERWRITE, SELECT, Clause, Statement, create_table, equals, statement,
    )
    from building_blocks.runs_per_job import runs_per_job
    from references.mart__daily_job_runs import daily_job_runs
    from references.ops__job_runs import job_runs

    # The rows write() reads: change it to write others.
    READS = equals(job_runs.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Step 1: create mart.daily_job_runs from its Table reference, if it isn't there.\"\"\"
        return create_table(daily_job_runs, may_exist=True)


    def rows() -> list[Clause]:
        \"\"\"The clauses preview and write share: each job's numbers, from the Building block.\"\"\"
        per_job = runs_per_job(READS)
        return [
            SELECT(per_job.job_id, per_job.runs, per_job.failed_runs, per_job.minutes,
                   per_job.dt),
            FROM(per_job),
        ]


    def preview() -> Statement:
        \"\"\"Step 2: the rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(*rows())


    def write() -> Statement:
        \"\"\"Step 3: save the rows, replacing the Partitions they fill.\"\"\"
        return statement(INSERT_OVERWRITE(daily_job_runs), *rows())

    # %%
    # 3. Try it: the Hive of each step, then the rows
    show_hive([create(), write()])
    run_query(preview(), query)

    # %%
    # 4. Lineage: a new pair in lineage/, named by the time and this table
    export_lineage(write())

    # %%
    # 5. Its Hive: mart__daily_job_runs.hql beside this notebook, from the logic as last saved, then the
    #    Project's Lineage state recorded: run it after each change to the logic
    export_hive()

    # %%
    # 6. The Reference sheet: this table's rows, from references/mart__daily_job_runs.py
    project.refresh_reference_sheet("mart.daily_job_runs")

Done when the notebook and the Table reference hold no `<...>`. Then step 6.

### 6. Export its Lineage from its Table notebook

Goal: the table's Lineage in its Table folder's lineage/. Cell 4 exports the table's Lineage
into lineage/. Cell 5, the Hive, beside the notebook, writes the Hive its logic sends into
mart__daily_job_runs.hql, in the Table folder, as [Save a table](#save_a_table) shows. The two
keep different things: each export of cell 4 adds a new pair to lineage/, so the table's
Lineage keeps its history, but each run of cell 5 writes mart__daily_job_runs.hql again, over
the one before, so it shows the Hive of the logic as last saved and keeps no history. To see
how the Hive changed, commit the file each time and compare its commits. Here, `project.load`
gives the notebook's logic, as its cell 2 does when it runs: an object with one attribute per
function of the logic cell, such as `daily.write`. The write goes in a variable with a
meaningful name first:

>>> daily = project.load("mart.daily_job_runs")  # -> the notebook's functions
>>> write_daily_job_runs = daily.write()  # -> Statement
>>> html_file, markdown_file = export_lineage(write_daily_job_runs)  # -> tuple[Path, Path]
>>> markdown_file.relative_to(Path.cwd()).as_posix()  # -> str
'tables/mart__daily_job_runs/lineage/20260925-090000-mart__daily_job_runs.md'

The write fills a table with a Table folder, so the pair goes in that folder's lineage/, named
by the time and the table alone, the second form above. Each export adds a pair, so lineage/
keeps every one before: the table's history, oldest first, to compare when its logic changes.
Its HTML page draws the Building block as a group of its own, named `"runs_per_job"` as the block
names it: `"failed_runs"` is counted there, from `ops.job_runs.status`, and copied into the
table.

Done when the pair is in tables/mart__daily_job_runs/lineage/. Then step 7.

### 7. Make a table that reads another Saved table

Goal: a second Saved table, mart.team_day, that adds up each team's day from what
mart.daily_job_runs saved. It reads the Saved table through its Table reference, like any
other table. Its notebook below is shortened from the Starter Example project's, whose cell 3
also runs a function of its logic, team_runs_from_job_runs, each team's day worked out from
ops.job_runs itself, so that it runs on the Example database:

>>> project.new_table("mart.team_day")
Made tables/mart__team_day/: mart__team_day.ipynb and lineage/, from
admin/templates/saved_table.py.
Wrote references/mart__team_day.py: project.reference_from_logic writes it.
Wrote references/mart.py: from references import mart gives mart.daily_job_runs.
Restart the kernel of a notebook that imported references, to see a table added since.

The file `references/mart__team_day.py`, after you fill it in:

    \"\"\"mart.team_day - one row per team and day: runs, failed runs and minutes.\"\"\"

    from sqlglot_composer import Table

    team_day = Table(
        "mart.team_day",
        columns={
            "team": "string",
            "runs": "bigint",
            "failed_runs": "bigint",
            "minutes": "bigint",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["team", "dt"],
        location="/data/your_team/mart.db/team_day",
    )

The file `tables/mart__team_day/mart__team_day.ipynb`, after you fill it in:

    # %% [markdown]
    # # mart.team_day
    #
    # Each team's runs, failed runs and minutes per day, added up from mart.daily_job_runs.

    # %%
    # 1. The Project and your query
    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

    from sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive
    from warehouse import connect, query

    # Your connection to the warehouse. Each notebook runs on its own, so each connects here, at
    # its top, before it calls query or execute: on the line connect(your_connection) under this
    # comment, delete the # and the space after it, and write your connection in its brackets, as
    # connect(your_library.connect(...)). Write each line of yours on a line of its own: a line
    # pasted at the end of a line that starts with # is part of that comment, and never runs.
    # A connection kept in a file outside the Project, such as team_connection.py, is imported
    # by these three lines, written in place of the line connect(your_connection) below,
    # each with its # deleted:
    #sys.path.append("C:/work/connections")  # the folder team_connection.py is in
    #from team_connection import conn
    #connect(conn)
    # connect(your_connection)

    # %%
    # logic
    # 2. The logic: imports, the rows it reads, and functions only
    from sqlglot_composer import (
        AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Clause, Statement,
        create_table, equals, statement, sum_of,
    )
    from references.mart__daily_job_runs import daily_job_runs
    from references.mart__team_day import team_day
    from references.ops__jobs import jobs

    # The rows write() reads: change it to write others.
    READS = equals(daily_job_runs.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Step 1: create mart.team_day from its Table reference, if it isn't there yet.\"\"\"
        return create_table(team_day, may_exist=True)


    def rows() -> list[Clause]:
        \"\"\"The clauses preview and write share: each team's numbers, from daily_job_runs.\"\"\"
        return [
            SELECT(
                jobs.team,
                AS(sum_of(daily_job_runs.runs), "runs"),
                AS(sum_of(daily_job_runs.failed_runs), "failed_runs"),
                AS(sum_of(daily_job_runs.minutes), "minutes"),
                daily_job_runs.dt,
            ),
            FROM(daily_job_runs),
            JOIN(jobs, ON=equals(jobs.job_id, daily_job_runs.job_id)),
            WHERE(READS),
            GROUP_BY(jobs.team, daily_job_runs.dt),
        ]


    def preview() -> Statement:
        \"\"\"Step 2: the rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(*rows())


    def write() -> Statement:
        \"\"\"Step 3: save the rows, once mart.daily_job_runs has written them.\"\"\"
        return statement(INSERT_OVERWRITE(team_day), *rows())

    # %%
    # 3. Try it: the Hive of each step. Its preview reads mart.daily_job_runs, which only
    # your warehouse holds, so it runs at work: run_query(preview(), query)
    show_hive([create(), write()])

    # %%
    # 4. Lineage: both tables together. project.load gives the other notebook's logic, so its
    # write() can be drawn here too, each in a variable named for it.
    daily = project.load("mart.daily_job_runs")
    write_daily_job_runs = daily.write()
    write_team_day = write()
    export_lineage(write_daily_job_runs, write_team_day)

    # %%
    # 5. Its Hive: mart__team_day.hql beside this notebook, from the logic as last saved, then the
    #    Project's Lineage state recorded: run it after each change to the logic
    export_hive()

    # %%
    # 6. The Reference sheet: this table's rows, from references/mart__team_day.py
    project.refresh_reference_sheet("mart.team_day")

Done when the notebook and the Table reference hold no `<...>`. Then step 8.

### 8. Draw both tables together

Goal: one Lineage that reaches from mart.team_day back to ops.job_runs. Its Lineage alone
would stop at mart.daily_job_runs, with nothing behind it. So cell 4 loads the logic of the
table it reads, and passes both writes. One write goes in its own Table folder's lineage/
wherever you run it, but with several writes the folder you run from decides where they go:
the lineage/ of the Table folder you run them from, when one of them fills its table, or else
beside your notebook. Jupyter runs a notebook in its own folder, so the calls below move there
first, as opening the notebook would, then do what cell 4 does:

>>> os.chdir("tables/mart__team_day")
>>> team = project.load("mart.team_day")  # -> the notebook's functions
>>> write_team_day = team.write()  # -> Statement
>>> html_file, markdown_file = export_lineage(  # -> tuple[Path, Path]
...     write_daily_job_runs, write_team_day)
>>> markdown_file.name  # -> str
'20260925-090000-mart__team_day.md'

The files go in this Table folder's lineage/, named for its own table. Pass the writes in any
order: `export_lineage` puts each write before the ones that read the Saved table it fills.
The Markdown file has a section for each write. The second's first line says it reads
mart.daily_job_runs, written by write_daily_job_runs above, so the tree of the team's
`"failed_runs"` goes on through the Saved table, and the Building block, back to
`ops.job_runs.status`: the file answers "what counts as a failed run here?" in one place.

Done when the Markdown file is named `20260925-090000-mart__team_day.md`. Then step 9.

### 9. Write them in that order

Goal: each table written after the tables it reads. `project.run_tables` writes every table in
the order the Lineage draws them: a table before any table that reads it, found from each
write's Hive. With your query and execute, from warehouse.py, which here hold the Example
database's, it sends each in turn, and the Example database's execute prints the first line of
each. It takes query= as well as execute=, since a write() may give an Admin statement, one
that changes a Saved table's definition or deletes its data, or an Unchecked statement, Hive
written by hand, and one that reads rows goes to your query:

>>> os.chdir("../..")
>>> project.run_tables(execute=execute)
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: WITH runs_per_job AS (
1 of 2: mart.daily_job_runs  worked
execute: INSERT OVERWRITE TABLE mart.team_day PARTITION(dt)
2 of 2: mart.team_day        worked
Wrote 2 tables, in order.

mart.team_day goes after mart.daily_job_runs, so it reads the rows that were just written.
mart.daily_job_runs's write starts `WITH runs_per_job AS (`, ahead of its INSERT: its rows come
from the Building block, a Derived table, which the Hive writes at its top, ahead of the INSERT
OVERWRITE that reads it.

Done when it says `Wrote 2 tables, in order.` Then step 10.

### 10. Make a Table folder for a change made in pandas

Goal: a Saved table, mart.run_speed, whose rows a pandas function works out. Some steps are
easier in pandas than in a Statement, such as how many minutes longer each run took than its
job's usual run, the median. The Toolbox leaves the rows where they are: you pull them with a
Statement, change them with your own function, and save them with your work's own call.
`python_step` declares the change, a Python step, so the Lineage shows where it lives rather
than stopping at the gap. In a Table notebook, write() gives the Python step, and the
notebook's cell 3 pulls, changes and saves. Make the Table folder as usual, then write over the
logic of the Template, the saved_table notebook new_table copies:

>>> project.new_table("mart.run_speed")
Made tables/mart__run_speed/: mart__run_speed.ipynb and lineage/, from
admin/templates/saved_table.py.
Wrote references/mart__run_speed.py: project.reference_from_logic writes it.
Wrote references/mart.py: from references import mart gives mart.daily_job_runs and
    mart.team_day.
Restart the kernel of a notebook that imported references, to see a table added since.

The file `references/mart__run_speed.py`, after you fill it in:

    \"\"\"mart.run_speed - one row per run: its minutes, and how many over its job's usual run.\"\"\"

    from sqlglot_composer import Table

    run_speed = Table(
        "mart.run_speed",
        columns={
            "run_id": "bigint",
            "job_id": "bigint",
            "duration_mins": "int",
            "minutes_over_median": "double",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["run_id", "dt"],
        location="/data/your_team/mart.db/run_speed",
    )

The file `tables/mart__run_speed/mart__run_speed.ipynb`, after you fill it in:

    # %% [markdown]
    # # mart.run_speed
    #
    # Each run of a day, with how many minutes longer it took than its job's usual run. pandas
    # works that out, so cell 3 pulls the runs, changes them and saves them with your own call;
    # write() gives the Python step that declares the change.

    # %%
    # 1. The Project and your query
    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

    from sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive
    from warehouse import connect, query

    # Your connection to the warehouse. Each notebook runs on its own, so each connects here, at
    # its top, before it calls query or execute: on the line connect(your_connection) under this
    # comment, delete the # and the space after it, and write your connection in its brackets, as
    # connect(your_library.connect(...)). Write each line of yours on a line of its own: a line
    # pasted at the end of a line that starts with # is part of that comment, and never runs.
    # A connection kept in a file outside the Project, such as team_connection.py, is imported
    # by these three lines, written in place of the line connect(your_connection) below,
    # each with its # deleted:
    #sys.path.append("C:/work/connections")  # the folder team_connection.py is in
    #from team_connection import conn
    #connect(conn)
    # connect(your_connection)

    # %%
    # logic
    # 2. The logic: imports, the rows it reads, and functions only
    import pandas as pd

    from sqlglot_composer import (
        FROM, SELECT, WHERE, PythonStep, Statement, create_table, equals, python_step,
        statement,
    )
    from references.mart__run_speed import run_speed
    from references.ops__job_runs import job_runs

    # The rows the change reads: change it to write others.
    READS = equals(job_runs.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Step 1: create mart.run_speed from its Table reference, if it isn't there yet.\"\"\"
        return create_table(run_speed, may_exist=True)


    def preview() -> Statement:
        \"\"\"Step 2: the rows the change reads, pulled with a Statement.\"\"\"
        return statement(
            SELECT(job_runs.run_id, job_runs.job_id, job_runs.duration_mins, job_runs.dt),
            FROM(job_runs),
            WHERE(READS),
        )


    def add_minutes_over_median(runs: pd.DataFrame) -> pd.DataFrame:
        \"\"\"The minutes each run took over its job's median run, its usual one.\"\"\"
        median = runs.groupby("job_id")["duration_mins"].transform("median")
        return runs.assign(minutes_over_median=runs["duration_mins"] - median)


    def write() -> PythonStep:
        \"\"\"Step 3: what writes mart.run_speed: the change above, which your own call saves.\"\"\"
        return python_step(
            add_minutes_over_median,
            reads=[job_runs.run_id, job_runs.job_id, job_runs.duration_mins, job_runs.dt],
            writes=run_speed,
        )

    # %%
    # 3. Pull the rows, change them in pandas, and save them with your own call
    show_hive([create(), write()])
    runs = run_query(preview(), query)
    changed = add_minutes_over_median(runs)
    # at work, your own call saves them, once create() has made the table:
    # my_api.write_table(changed, "mart.run_speed", partition_by=["dt"])
    changed

    # %%
    # 4. Lineage: the Python step, drawn as one box
    export_lineage(write())

    # %%
    # 5. Its Hive: mart__run_speed.hql beside this notebook, from the logic as last saved, then the
    #    Project's Lineage state recorded: run it after each change to the logic
    export_hive()

    # %%
    # 6. The Reference sheet: this table's rows, from references/mart__run_speed.py
    project.refresh_reference_sheet("mart.run_speed")

Done when the notebook's logic holds add_minutes_over_median and a write() that gives a
PythonStep. Then step 11.

### 11. Pull the rows and change them

Goal: the changed rows, as a DataFrame. Its function lives in the logic cell, so any notebook
that loads the logic can call it. Cell 3 pulls the rows and changes them:

>>> speed = project.load("mart.run_speed")  # -> the notebook's functions
>>> runs = run_query(speed.preview(), query)  # -> DataFrame
>>> changed = speed.add_minutes_over_median(runs)  # -> DataFrame
>>> changed
   run_id  job_id  duration_mins          dt  minutes_over_median
0     101       1             10  2026-09-24                -15.0
1     102       2             20  2026-09-24                  0.0
2     103       3             30  2026-09-24                  0.0
3     104       1             40  2026-09-24                 15.0

The Toolbox has no call that saves a DataFrame: you save it the way your work does, such as
your API's own write call, which cell 3 shows in a comment, since it reaches your warehouse.

Done when `changed` has the column minutes_over_median. Then step 12.

### 12. Declare the change

Goal: a Python step the Lineage can draw. `speed.write()` gives the Python step: your function
itself, rather than what it gave back, the columns it read, and the table it wrote. It sends
nothing, and `show_hive` prints what it is:

>>> speed_step = speed.write()  # -> PythonStep
>>> text = show_hive(speed_step)  # -> str
-- Python step: changed in Python by
-- tables/mart__run_speed/mart__run_speed.ipynb:add_minutes_over_median, line 30 of its cell.
-- It reads ops.job_runs.run_id, ops.job_runs.job_id, ops.job_runs.duration_mins and
-- ops.job_runs.dt, and writes mart.run_speed. Nothing is sent for it: your own call saves
-- its rows.

Where the function lives is read from the function: a function in a Table notebook's logic
cell is named by its notebook, and its line is a line of that cell. Its Lineage draws the step
as one box, from the columns it read to each column of mart.run_speed: the Toolbox can't see
inside it, and its section says where to open the function.

Done when `show_hive` names add_minutes_over_median and mart.run_speed. Then step 13.

### 13. Put the Python step in order with the other tables

Goal: the Python step's place among the writes. `project.run_tables` puts the step in order
with the other tables, by the tables it reads and writes, and passes over it, since your own
call saves its rows:

>>> project.run_tables(execute=execute)
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: WITH runs_per_job AS (
1 of 3: mart.daily_job_runs  worked
execute: INSERT OVERWRITE TABLE mart.team_day PARTITION(dt)
2 of 3: mart.team_day        worked
3 of 3: mart.run_speed       passed over: a Python step, whose rows your own call saves
Wrote 2 tables, in order.
Passed over 1 Python step, of mart.run_speed: run each one's notebook, whose own call saves its
    rows.

A table whose write() reads mart.run_speed is written after it, and reads what mart.run_speed
holds then: the rows your own call saved the last time its notebook ran. So run that notebook,
cell 3 and its save, before `project.run_tables`, on each day its rows should change.

Done when it says it passed over 1 Python step, of mart.run_speed. Then check it worked,
below.

## Check it worked

Each Table folder's lineage/ holds its pair, and mart.team_day's has a section for each write,
reaching back through the Saved table to `ops.job_runs`:

>>> sorted(path.name for path in Path("tables/mart__team_day/lineage").iterdir())
['20260925-090000-mart__team_day.html', '20260925-090000-mart__team_day.md']
>>> text = markdown_file.read_text(encoding="utf-8")  # -> str
>>> [line for line in text.splitlines() if line.startswith("## ")]
['## write_daily_job_runs', '## write_team_day']
>>> "written by write_daily_job_runs above" in text, "ops.job_runs.status" in text
(True, True)

Before you go on, check that:

- tables/mart__team_day/lineage/ holds an .html and an .md file of the same name;
- the Markdown file has a section for each write, `## write_daily_job_runs` and
  `## write_team_day`;
- it names `ops.job_runs.status`, so the team's `"failed_runs"` reaches back to it;
- `project.run_tables` writes mart.daily_job_runs before mart.team_day.

## Common mistakes

### Exporting the reading table's write on its own

mart.team_day's write alone draws mart.daily_job_runs as a table like any other, with nothing
behind it:

>>> alone_html, alone_markdown = export_lineage(  # -> tuple[Path, Path]
...     write_team_day, to="lineage/team_alone.html")
>>> "ops.job_runs" in alone_markdown.read_text(encoding="utf-8")
False

Its trees stop at mart.daily_job_runs: nothing says how the job counts were made. Pass every
write the table reads from, as cell 4 does: `export_lineage` follows a Saved table only between
the Statements it is given.

### Passing the list of writes as one argument

`show_hive` takes a list, but `export_lineage` takes each Statement as its own argument, and
refuses a list:

>>> export_lineage([write_daily_job_runs, write_team_day])
Traceback (most recent call last):
...
TypeError:
  What happened:  export_lineage was given [...], which isn't a Statement that reads a table.
...

Pass each write as its own argument, each in a variable named for it, as cell 4 does:
`export_lineage(write_daily_job_runs, write_team_day)`.

### Loading a table that has no Table folder

`project.load` runs the notebook in a table's Table folder. A table the Project only reads,
such as `ops.job_runs`, has none, and is refused:

>>> project.load("ops.job_runs")
Traceback (most recent call last):
...
FileNotFoundError:
  What happened:  project.load("ops.job_runs"): there is no
                  tables/ops__job_runs/ops__job_runs.ipynb.
...

Give `project.load` only a table with a Table folder, such as `"mart.team_day"`. A table the
Project only reads has no write to draw: its columns are where each tree starts.

## Next

- Find a column in the Reference sheet, check each Table reference against its table, and keep
  the Project tidy: [Keep the Project in order](#keep_the_project_in_order).
- Compare a table's Lineage before and after a change: [Review and test a
  change](#review_and_test_a_change).
- More on a change made in Python: [Declare a change made in
  Python](#declare_a_change_made_in_python).
- The gallery's [`export_lineage`](examples.html#export_lineage) and
  [`python_step`](examples.html#python_step) entries.
"""  # noqa: E501 - the files it writes, shown byte for byte as the Project writes them
