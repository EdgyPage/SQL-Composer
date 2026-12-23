"""Follow a Workflow

For: Intermediate

## Goal

Find the call that does your job, and take one job from start to end. A Workflow is the steps
from what you have to one end goal, such as Hive someone gave you to a table others read. Each
is one action, called in a notebook: it writes or changes the files of your Project, your folder
at work, and prints what is left to you. What is left is a Decision line, a setting in capital
letters in the table's own file, that only you can answer. `project.check()` lists every one
that waits, at any time.

## When you'd use it

- If you know the job and not the call, find it in "Each job, and its call", below.
- If you stopped partway and don't know what comes next, run `project.check()`, as step 2 does.
- If you have no Project yet, do [Start a Project](#start_a_project) first.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project to work in. Work in your own Project, at its top. This page works in a copy of
the Intermediate Example project, which the download's Example projects page shows file by file:
`example_project("intermediate")` makes that copy in the folder the page runs in. It is a line
of this page alone, not a Toolbox name, as `conn` is this page's connection: in your own Project
leave it out.

>>> example_project("intermediate")
>>> from sqlglot_composer import *
>>> from sqlglot_composer import onboarding
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Done when `connect(conn)` runs without an error. Then step 2.

### 2. Ask what waits on you

Goal: what an earlier job left. A finished Project has nothing:

>>> project.check()
Nothing to do: 16 tables checked.

Done when you know what is open. Then step 3.

### 3. Run the job's action

Goal: the files it makes. Here the job is to make a table of your own from a query a colleague
gave you, each team's runs that failed per day. The action is `onboarding.convert`:

>>> onboarding.convert("team_fails", \"\"\"SELECT o.team, e.dt, COUNT(*) AS fails
... FROM ops.job_events e
... JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
... WHERE e.dt >= '2026-09-11' AND o.dt >= '2026-09-11' AND e.event_type = 'fail'
... GROUP BY o.team, e.dt\"\"\", query=query)
Wrote tables/mart_dev/team_fails.py.
Wrote tables/mart_dev/team_fails.original.hql.
Wrote tables/mart_dev/team_fails.hql.
Wrote tables/mart_dev/team_fails.drawing.json.
mart_dev.team_fails: team and dt look like its Key, from the query, so convert wrote key=["team",
    "dt"] in tables/mart_dev/team_fails.py.
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.

Done when it names the file it wrote. Then step 4.

### 4. Do what it left to you

Goal: no line waiting. Each line it printed that says `waits on you` names a file and a Decision
line: answer it there. This query left none, so check, and read its rows:

>>> project.check()
Nothing to do: 17 tables checked.
>>> team_fails = project.table("mart_dev.team_fails")
>>> team_fails.preview(query)
      team          dt  fails
0  finance  2026-09-18      1

Done when the rows are what you expect. Then step 5.

### 5. Take it to the end

Goal: the table where others read it. Each step is one call on the table: make it and write it
in your Dev Database, where you build and check tables, then promote it to your Prod Database,
where others read it, and make and write it there:

>>> team_fails.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.team_fails (
Sent create() of tables/mart_dev/team_fails.py. If mart_dev.team_fails was there already, it is
    as it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: no change since the last recording.
>>> team_fails.write(execute)
execute: INSERT OVERWRITE TABLE mart_dev.team_fails
>>> team_fails.promote()
Wrote tables/mart_prod/team_fails.py.
No compare has checked mart_dev.team_fails against its original yet: in admin/onboarding.ipynb,
    run onboarding.compare(project.table("mart_dev.team_fails"), query=query).
No Scheduled run imports tables/mart_dev/team_fails.py.
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.
>>> prod = project.table("mart_prod.team_fails")
>>> prod.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.team_fails (
Sent create() of tables/mart_prod/team_fails.py. If mart_prod.team_fails was there already, it
    is as it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: no change since the last recording.
>>> prod.write(execute)
execute: INSERT OVERWRITE TABLE mart_prod.team_fails

Done when the prod table is written. Then check it worked, below.

### Each job, and its call

Bringing tables in, from admin/onboarding.ipynb:

- Add a source table, one you read: `onboarding.add_table("ops.jobs", query)`.
  [Add your source tables](#add_your_tables_references)
- Add a table of your own: `onboarding.add_table("mart_dev.job_days")`. [Save a
  table](#save_a_table)
- Convert someone else's Hive: `onboarding.convert("slow", file="slow.hql", query=query)`.
  [Convert someone else's Hive](#convert_someone_elses_hive)
- Draw a table, or convert a workbook: admin/builder.html, then
  `onboarding.convert_workbook("drawing.xlsx", database="ops")`.
  [Convert an Excel workbook](#convert_an_excel_workbook)
- Compare a converted table with its original: onboarding.compare(table, query=query). Restart
  the kernel first, if you edited the table's file since the notebook imported it.

Working on a table, from admin/workbench.ipynb, with
`table = project.table("mart_dev.job_days")`:

- See its Hive, its rows and its lineage: table.hive(), table.preview(query), table.lineage().
- Make it and write it: table.create(execute), table.write(execute).
- Keep its Hive in a file: table.export().
- Change its columns, or drop it: table.change(execute, add_columns={"fails": "bigint"}).
  [Change and clean up a Saved table](#change_and_clean_up_a_saved_table)
- Promote it: table.promote(). [Keep the Project in order](#keep_the_project_in_order)
- Archive it: table.remove().

Working on the Project:

- See what waits: `project.check()`, or `project.check(query)` to compare each source table too.
- Carry a new source column down to your tables:
  `project.change_column("priority", "string", from_table="ops.job_events", to="mart_dev.team_days")`.
- Run tables from a scheduler: `project.new_scheduled_run("daily")`.
  [Schedule a run](#schedule_a_run)
- Share code between tables: `project.new_block("runs_per_job")`.
  [Share Building blocks](#share_building_blocks)
- List every column of every table: `project.refresh_reference_sheet()`.
- Move to a newer Toolbox: `project.upgrade()`. [Upgrade your Project to a new Toolbox
  version](#upgrade_your_project_to_a_new_toolbox_version)

## Check it worked

The table is one file in each Database's folder:

>>> from pathlib import Path
>>> sorted(path.as_posix() for path in Path("tables").glob("*/team_fails.py"))
['tables/mart_dev/team_fails.py', 'tables/mart_prod/team_fails.py']

Before you go on, check that:

- `project.check()` says `Nothing to do`;
- admin/log.csv holds a line for each action and each Statement sent.

## Common mistakes

### Running an action again to change a file

An action that would write over a file of yours stops, and asks you to answer in an OVERWRITE.
To change a table, edit its `.py`: once an action has made it, the file is yours.

### Looking for a notebook for each job

There are two you work from: admin/onboarding.ipynb to bring a table in, and
admin/workbench.ipynb for the rest. Any notebook in the Project's folder can make the same
calls.

## Next

- [Convert someone else's Hive](#convert_someone_elses_hive): the job above, with Script tags
  and several scripts.
- [Schedule a run](#schedule_a_run): write the table each day.
- [Keep the Project in order](#keep_the_project_in_order): what `project.check()` names.
"""  # noqa: E501 - what a step prints or writes, shown as it is
