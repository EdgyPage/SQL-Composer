"""Convert an Excel workbook

For: Intermediate

## Goal

Turn an Excel workbook's calculations into your own code: its formulas, its Power Query and its
PivotTable. `onboarding.convert_workbook` reads what reads what in the workbook. Each
calculation that nothing else in it reads, here the PivotTable, is a final: it becomes a Saved
table, a table your own Statements write, in one Python file, `tables/<db>/<table>.py`. The
Workbook check then runs the table's Hive on this computer, over the workbook's own rows, and
compares what it gives with the values the workbook shows. The workbook can be one your team
already has, one you draw in SQL Builder, in a notebook, or one Copilot drafts: each
converts the same way.

## When you'd use it

- If a report lives in an Excel workbook, with its data pasted into Tables, formulas in them, a
  Power Query and a PivotTable, convert the workbook as the steps below do. You needn't rebuild
  it in another layout first.
- If the logic is in nobody's workbook or Hive yet, only in someone's head, draw it in
  SQL Builder, as "Draw it in SQL Builder", below, shows, looking at the rows after each step.
- If the PivotTable has a slicer, a Report filter or items it hides, decide what the table
  keeps, as step 6 does: the selection as the workbook was last saved, or every value.
- If Copilot helps you, have it draft a workbook and open that in SQL Builder to check it, as
  "Have Copilot draft the workbook", below, says.
- If you want more from the table later than the workbook showed, change the table's Python,
  never the workbook, which is a one-time way in.
- If you have Hive, not a workbook, do [Convert someone else's
  Hive](#convert_someone_elses_hive).

## Steps

### 1. Start from the Starter Example project

Goal: a Project to convert into. Work in your own Project, at its top. This page uses a copy of
the Starter Example project, which the download's Example projects page shows file by file, made
in the folder the page runs in by `example_project("starter")`, a line you leave out in your own
Project. Its admin/databases.py names its Dev Database, mart_dev, where the new table goes; fill
in yours, as [Set your Database settings](#set_your_database_settings) shows. `conn` is the
connection: here the Example database's, and in your own notebook your team's:

>>> from pathlib import Path
>>> example_project("starter")
>>> from sqlglot_composer import Project, onboarding
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Done when `connect(conn)` runs without an error. Then step 2.

### 2. Save the workbook

Goal: the workbook where you can name it. Save it beside admin/onboarding.ipynb, in `admin/`.
Here `example_workbook("job_hours.xlsx")` saves a copy of the Intermediate Example project's, a
line of this page alone, as `example_project` is:

>>> example_workbook("job_hours.xlsx")

It holds what a workbook of yours may hold, each on a sheet of its own:

- a Table, job_events, of ops.job_events' rows pasted in, with a formula column,
  `hours = [@minutes]/60`;
- a Table, job_owners, of ops.job_owners' rows: the team that owned each job each day;
- a Power Query, run_hours, typed on its Power Query sheet, which keeps each run's finish
  event, joins it to job_owners on job_id and dt for its team, and loads its rows into a
  Table, run_hours;
- a PivotTable over run_hours on the Teams sheet, keeping Excel's default name, PivotTable1:
  the Sum of hours of each job, with a slicer on team, the data team selected.

Each formula is in a Table, never in loose cells: a formula outside a Table is refused, as the
workbook's rows are only a sample of the warehouse's. A Table's name needn't match the
warehouse's: convert proposes the table each Table stands for from its name, job_events as
ops.job_events, and Table1 would be ops.table1, a Decision you answer in step 6 with the
table its rows came from, in any database. The Example projects page shows the workbook as
text, as copilot/workbook_text.py writes it.

Done when admin/job_hours.xlsx is there. Then step 3.

### 3. Convert it

Goal: your own code for the PivotTable. At work, run this from admin/onboarding.ipynb, whose
"Convert a Formula workbook" cell holds the call, with the file's name alone, since the notebook
is beside it. `database="ops"` says which Database the workbook's rows came from. `query=query`
lets it read the columns of a source table that has no file in `tables/` yet; without it, it
takes them from the workbook's cells, so you can convert with no connection:

>>> onboarding.convert_workbook("admin/job_hours.xlsx", database="ops", query=query)
Wrote tables/ops/job_events.py.
SHOW PARTITIONS listed 14 Partitions.
Wrote tables/ops/job_owners.py.
SHOW PARTITIONS listed 14 Partitions.
Wrote tables/mart_dev/teams_pivot.py.
Wrote tables/mart_dev/teams_pivot.original.hql.
Wrote tables/mart_dev/teams_pivot.hql.
mart_dev.teams_pivot: job_id looks like its Key, from the query, so convert wrote key=["job_id"]
    in tables/mart_dev/teams_pivot.py.
convert added 4 opt-outs to turn warnings off, so that each query builds. Check each at its
    # CONVERSION: line in tables/mart_dev/teams_pivot.py.
Lineage state: 11 columns changed (11 added): project.export_lineage_difference() shows them.
tables/mart_dev/teams_pivot.py: its Decision line NAME waits on you (NAME = None  # Decision:
    Replace None with "keep" to accept this proposal. mart_dev.teams_pivot is proposed because
    PivotTable1 is Excel's default name, so it is named for its sheet, Teams. To change it, run
    convert_workbook("job_hours.xlsx", database="ops", rename={"PivotTable1": "my_report"})).
    Edit that line. Use project.write_decision(...) only for fixed values.
tables/mart_dev/teams_pivot.py: its Decision line SOURCE_1 waits on you (SOURCE_1 = None  #
    Decision: Replace None with "keep" to accept this proposal. job_events of job_hours.xlsx
    stands for ops.job_events. To change it, run convert_workbook("job_hours.xlsx",
    database="ops", sources={"ops.job_events": "ops.my_table"})). Edit that line. Use
    project.write_decision(...) only for fixed values.
tables/mart_dev/teams_pivot.py: its Decision line SOURCE_2 waits on you (SOURCE_2 = None  #
    Decision: Replace None with "keep" to accept this proposal. job_owners of job_hours.xlsx
    stands for ops.job_owners. To change it, run convert_workbook("job_hours.xlsx",
    database="ops", sources={"ops.job_owners": "ops.my_table"})). Edit that line. Use
    project.write_decision(...) only for fixed values.
tables/mart_dev/teams_pivot.py: its Decision line PIVOT_FILTER_1 waits on you (PIVOT_FILTER_1 =
    None  # Decision: Replace None with "keep" to accept this proposal. With this Pivot filter,
    the slicer on team keeps data. Editing this line leaves the rows unchanged. In filters=,
    choose "keep", "fold", "batch" or "tables" and overwrite both .py and .hql. For example, run
    convert_workbook("job_hours.xlsx", database="ops", filters={"PivotTable1": {"team":
    "fold"}})). Edit that line. Use project.write_decision(...) only for fixed values.
Save your answers, then run print(project.check()), as admin/workbench.ipynb does.
To replace each .hql with the Hive from its edited .py, run the matching call below.
project.table("mart_dev.teams_pivot").export()
From the workbook, marked (rule PF3, in Copilot file 24): PivotTable1: Pivot filter: slicer team,
    data kept: a Decision of its table. Next: check the values in the table's .py file.
PivotTable1: With the "tables" choice, team: at least 2 tables (data and finance).
The Workbook check of job_hours.xlsx ran the Hive of each table the workbook gave, on this
    computer, over the workbook's own Tables, and compared its rows with the values the workbook
    shows, as last saved. A difference means the Hive doesn't give what the workbook's formula,
    query or PivotTable gave on the same rows: look at each one, though none stops anything. The
    workbook's rows are an old sample, so the warehouse's rows will differ from them: this
    compares the Hive with the workbook alone, never with the warehouse.
mart_dev.teams_pivot, from PivotTable "PivotTable1": every cell matches the workbook, 2 cells
    compared.

The line "convert added 4 opt-outs" is not an error: it counts the Opt-outs convert wrote in the
file so that the query builds, for you to check in step 5. `rule PF3, in Copilot file 24` says
where the rule for a slicer is written, for whoever converts with Copilot; you don't need it here.

Done when it says `Wrote tables/mart_dev/teams_pivot.py.` Then step 4.

### 4. Read the Workbook check

Goal: proof that the Hive gives what the workbook shows. The last line of the report is the
Workbook check: it ran the table's Hive on this computer, over the workbook's own rows, and
compared each cell. `every cell matches the workbook` is what you want. A difference names the
cells: look at the formula they come from, as the Hive doesn't give what it gave.

It never reads the warehouse, whose rows are newer than the workbook's sample.

Done when it says every cell matches. Then step 5.

### 5. Read the table's file

Goal: know which lines wait on you. Each calculation is a step of its own in the file: the
formula column and the Power Query are each a Derived table, a named query inside the Statement,
and rows() is the PivotTable. Its Decision lines, lines in capital letters, wait at `None`:

>>> code = Path("tables/mart_dev/teams_pivot.py").read_text(encoding="utf-8")
>>> for line in code.splitlines():
...     if "# Decision:" in line:
...         print(line.split("  # Decision:")[0])
NAME = None
SOURCE_1 = None
SOURCE_2 = None
PIVOT_FILTER_1 = None

- NAME: the table's name, proposed from the PivotTable's sheet, since PivotTable1 is Excel's
  own.
- SOURCE_1 and SOURCE_2: the warehouse table each of the workbook's Tables stands for.
- PIVOT_FILTER_1: what to do with the slicer, which keeps the data team alone.

A `# CONVERSION:` comment marks a line to check. This file has three kinds:

- `reads_all_partitions=True`: the workbook reads every row it has, so the Hive reads every
  Partition, a day's rows each, of the table. Filter the days there before you write it on a big
  table.
- `many_matches=True`, on the join to job_owners: a run that matches two rows there is counted
  twice. Check that job_owners has one row for each job and day.
- `adds_up=True`, on the sum of hours: the Toolbox refuses to add up a division, as most can't be.
  Check that this one can: hours are minutes / 60, and minutes add up, so hours do.

Done when you have read each Decision line's comment in the file. Then step 6.

### 6. Accept or change what it proposed

Goal: the table you want. To accept a proposal, type `"keep"` over its `None`. To change one,
convert again with the change in the call, which each line's comment writes out for you. Here
the table gets a name, and keeps every team, in a team column, in place of the slicer's one:

>>> onboarding.convert_workbook("admin/job_hours.xlsx", database="ops", query=query,
...                             rename={"PivotTable1": "job_hours"},
...                             filters={"PivotTable1": {"team": "fold"}})
Wrote tables/mart_dev/job_hours.py.
Wrote tables/mart_dev/job_hours.original.hql.
Wrote tables/mart_dev/job_hours.hql.
mart_dev.job_hours: job_id and team look like its Key, from the query, so convert wrote
    key=["job_id", "team"] in tables/mart_dev/job_hours.py.
convert added 4 opt-outs to turn warnings off, so that each query builds. Check each at its
    # CONVERSION: line in tables/mart_dev/job_hours.py.
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.
tables/mart_dev/job_hours.py: its Decision line SOURCE_1 waits on you (SOURCE_1 = None  #
    Decision: Replace None with "keep" to accept this proposal. job_events of job_hours.xlsx
    stands for ops.job_events. To change it, run convert_workbook("job_hours.xlsx",
    database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team":
    "fold"}}, sources={"ops.job_events": "ops.my_table"})). Edit that line. Use
    project.write_decision(...) only for fixed values.
tables/mart_dev/job_hours.py: its Decision line SOURCE_2 waits on you (SOURCE_2 = None  #
    Decision: Replace None with "keep" to accept this proposal. job_owners of job_hours.xlsx
    stands for ops.job_owners. To change it, run convert_workbook("job_hours.xlsx",
    database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team":
    "fold"}}, sources={"ops.job_owners": "ops.my_table"})). Edit that line. Use
    project.write_decision(...) only for fixed values.
Save your answers, then run print(project.check()), as admin/workbench.ipynb does.
To replace each .hql with the Hive from its edited .py, run the matching call below.
project.table("mart_dev.job_hours").export()
From the workbook, marked (rule PF3, in Copilot file 24): PivotTable1: Pivot filter: slicer team,
    data kept: a Decision of its table. Next: check the values in the table's .py file.
The Workbook check of job_hours.xlsx ran the Hive of each table the workbook gave, on this
    computer, over the workbook's own Tables, and compared its rows with the values the workbook
    shows, as last saved. A difference means the Hive doesn't give what the workbook's formula,
    query or PivotTable gave on the same rows: look at each one, though none stops anything. The
    workbook's rows are an old sample, so the warehouse's rows will differ from them: this
    compares the Hive with the workbook alone, never with the warehouse.
mart_dev.job_hours, from PivotTable "PivotTable1": every cell matches the workbook, 2 cells
    compared.
mart_dev.job_hours: checked as converted, before its Pivot filter's answer "fold"; the table now
    holds every team.

What `filters=` takes for a field:

- `"keep"`: only the items selected when the workbook was saved, as proposed;
- `"fold"`: every item, each row naming its own in a column;
- `"batch"`: one item's Partition per run, the item given on a Script tag's line in the file;
- `"tables"`: a table for each item the workbook holds. For more than a handful, take one of the
  other two.

The two sources are right, so accept them, and take away the first table, which nothing needs
now:

>>> project.write_decision("mart_dev.job_hours", "SOURCE_1", "keep")
>>> project.write_decision("mart_dev.job_hours", "SOURCE_2", "keep")
>>> project.table("mart_dev.teams_pivot").remove()
Moved tables/mart_dev/teams_pivot.py to admin/removed/20260925-090000-mart_dev.teams_pivot/.
Moved tables/mart_dev/teams_pivot.hql to admin/removed/20260925-090000-mart_dev.teams_pivot/.
Moved tables/mart_dev/teams_pivot.original.hql to
    admin/removed/20260925-090000-mart_dev.teams_pivot/.
mart_dev.teams_pivot in the warehouse stays as it is.
Lineage state: 2 columns changed (2 removed): project.export_lineage_difference() shows them.
>>> project.check()
Nothing to do: 12 tables checked.

Done when `project.check()` says `Nothing to do`. Then step 7.

### 7. Read its Hive and its rows

Goal: the table on the warehouse's rows, before anything is written. The numbers differ from the
workbook's, which holds only a sample:

>>> job_hours = project.table("mart_dev.job_hours")
>>> text = job_hours.hive()  # -> str
-- 1 of 2
CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.job_hours (
  job_id BIGINT,
  team STRING,
  sum_of_hours DOUBLE,
  PRIMARY KEY (job_id, team) DISABLE NOVALIDATE
)
STORED AS ORC
LOCATION '/data/your_team/dev/mart_dev.db/job_hours';
<BLANKLINE>
-- 2 of 2
WITH job_events AS (
  SELECT
    job_events.job_id,
    job_events.event_type,
    job_events.dt,
    job_events.minutes / 60 AS hours
  FROM ops.job_events AS job_events
), run_hours AS (
  SELECT
    e.job_id,
    o.team,
    e.hours
  FROM job_events AS e
  LEFT JOIN ops.job_owners AS o
    ON e.job_id = o.job_id AND e.dt = o.dt
  WHERE
    e.event_type = 'finish'
)
INSERT OVERWRITE TABLE mart_dev.job_hours
SELECT
  run_hours.job_id,
  run_hours.team,
  SUM(run_hours.hours) AS sum_of_hours
FROM run_hours
GROUP BY
  run_hours.job_id,
  run_hours.team;
>>> job_hours.preview(query)  # -> DataFrame
   job_id     team  sum_of_hours
0       1     data      2.950000
1       2  finance      2.816667
2       3     data      1.183333
3       3  finance      0.550000

Done when the preview gives a row for each job and team. Then step 8.

### 8. Write it, and compare it

Goal: the table in your Dev Database. Create it once, then write its rows:

>>> job_hours.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.job_hours (
Sent create() of tables/mart_dev/job_hours.py. If mart_dev.job_hours was there already, it is as
    it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: no change since the last recording.
>>> job_hours.write(execute)
execute: WITH job_events AS (

At work, `onboarding.compare(job_hours, query=query)` then compares the stored rows with the
query the workbook gave, tables/mart_dev/job_hours.original.hql, and writes what it found in
`job_hours.compare.md`: [Convert someone else's Hive](#convert_someone_elses_hive) shows one.

compare, `project.check()` and the table's own calls, such as hive(), each read the table's file
as you last saved it, so an edit needs no restart.

Done when both run with no error. Then check it worked, below.

### Draw it in SQL Builder

SQL Builder draws a query in a notebook, with the notebook's own controls. In a cell of its own,
such as the one admin/onboarding.ipynb has for it, run:

    from sqlglot_composer import SQLBuilder

    SQLBuilder()

If the cell shows one line about ipywidgets in place of the controls, ask your workspace's owner
for that package. To make a table with it:

1. At **Tables**, give a few rows of each table. SQL Builder never reads your warehouse, so the
   rows come from CSV files or from what you paste. Name each file as its table is, such as
   ops.job_runs.csv, its column names on the first line. Press **Upload a CSV**, which puts the
   file in the folder `inputs/` beside your notebook, then tick its box. The two sample tables,
   job_runs and jobs, go when you tick your first file. If a file's name gives no database, type
   it at **The database they are in**, or go on without it. A name Hive can't take, such as
   Sales 2026.csv or a column Order ID, becomes sales_2026 or order_id, and a note says so. To paste rows instead, press **Add a table** and put them
   at **Its rows**, the column names first. **Take this table off** removes one no step uses.
2. At **Steps**, choose what to start from, then press a button for each step: pick and
   rename columns, add a column with an Excel formula, filter, group and total, join another
   table, stack one, keep the first rows of each group, or compare a row with its group. Each
   step reads the rows of the one before it. Answer its questions below the buttons:

- **Filter** keeps the rows where all, or any, of its conditions are true. Type a text as it
  is, with no quotes. For a and (b or c), choose all, then press **Add a group of
  conditions**: b and c go in the group. For (a and b) or c, choose any: a and b go in it.
- **Group and total** gives a row for each value of the columns you tick, or one row of the
  whole table if you tick none. **Add a total** gives it one more, such as a count of rows.
- **Join** brings columns of another table beside your rows. Choose the table, then the columns
  that match, a pair on each line, such as job_id = job_id, then dt = day. **Move match 2 up**
  changes their order. Then choose which rows to keep, and tick the columns to bring.
- **Stack** puts the rows of another table, with the same columns, below yours: choose the table.
- **Keep the first rows of each group** gives the latest run of each job: tick job_id, order
  by dt, newest or largest first, and keep 1. If it says that rows tie, Hive may keep either:
  press **Add a column to order by** and choose one that tells them apart, such as run_id. Its
  Hive numbers each group's rows, as n, in a query in brackets, then keeps the first.
- **Compare with its group** keeps every row, and adds a column: a running total, a rank, a
  row number, or the group's total.

If you forgot a step, choose where it goes at **Where it goes** before you press its button. To
put a step earlier or later, choose it at **Step**, then press **Move up** or **Move down**. If
a step then says it needs a column, do as it says, or press **Undo**, which takes back your last
change.

3. Choose a step at **Step** to see the rows as they stand there. Go on until the last one
   gives the table you want.
4. At **SQL and rows**, tick **With LIMIT 100**, copy the text from the box and run it in your
   database, to see the result on your real rows. A line starting with -- on top says what to put
   right first.
5. At **Save**, name the table at **The table you save is called**, such as job_hours, and press
   **Save all**. It writes three files to the folder `outputs/` beside your notebook: the SQL as
   job_hours.hql, the same as job_hours.txt, and the drawing as job_hours.xlsx. If a file is there
   already, it asks before it writes over it. While a formula or a step can't be written as Hive,
   it says which and what to change, and **Save as Excel** alone still keeps your work.
6. In admin/onboarding.ipynb, make a table of the .hql file:

       onboarding.convert("job_hours", file="outputs/job_hours.hql", query=query)

   If you gave SQL Builder no database, add the one your tables are in, such as `database="ops"`.

To go on with the drawing later, press **Open a saved Excel file** and choose job_hours.xlsx. It
doesn't hold the database, so type that again. That file converts too, as "3. Convert it" above
does, with `"outputs/job_hours.xlsx"` and `database="ops"`.

Each file says what it is, what it reads and what to do next: the .hql and .txt on their first
lines, the .xlsx on its first sheet, **Read me**.

To change a query you have already, paste it at **Read SQL**, or open its .hql file there, and
press **Draw this SQL**: it is shown as steps. **Put it in my drawing** makes it yours to change.

To give a colleague SQL Builder and nothing else, copy its folder, `sqlglot_composer/sql_builder/`,
into a repo of its own, as the README.md in it says.

### Have Copilot draft the workbook

1. In a new chat, attach the download's copilot/formula_workbook.xlsx, an empty workbook whose
   Steps sheet says how to lay it out. Say what the table should hold, and ask Copilot to fill
   it in, each step a formula or a query. No numbered Copilot file is needed: those turn a
   finished workbook into Hive.
2. Run `SQLBuilder()` in a notebook cell, press **Open a saved Excel file**, and choose each
   step at **Step** in turn: its rows show whether the step does what you meant. Fix what
   doesn't there. Then type a name of its own at **The table you save is called**, and press
   **Save as Excel**, which writes it to `outputs/`. A workbook with a PivotTable doesn't open
   there. Open it at **Read SQL**, which shows the SQL of each of its results, with its steps
   where they can be drawn, and **Save SQL** beside it. Its Workbook check, in the next step,
   compares its rows with the workbook's.
3. Convert it, by `outputs/` and the name of the file you saved, as "3. Convert it" above does.

## Check it worked

The table's files are side by side, its workbook's own Hive among them:

>>> sorted(path.name for path in Path("tables/mart_dev").glob("job_hours.*"))
['job_hours.hql', 'job_hours.original.hql', 'job_hours.py']

Before you go on, check that:

- the Workbook check says every cell matches the workbook;
- `project.check()` names no Decision line of the table;
- the preview of mart_dev.job_hours gives a row for each job and team.

## Common mistakes

### A formula outside a Table

A formula in loose cells reads by position, which no query can, so the conversion refuses it.
Put the data and each formula into an Excel Table, Insert > Table, and convert again.

### Editing a Pivot filter's line to change the rows

`PIVOT_FILTER_1 = "fold"` changes no rows: the line records your answer to the proposal. To
change what the table keeps, convert again with `filters=`, as step 6 does, and answer the files
it would write over in OVERWRITE: `"overwrite"` for the `.py` and the `.hql`.

### Changing the workbook after it is converted

Once its table is in your Project, change the table's Python, never the workbook and a convert
again: an edit you made to the file would be moved away to `admin/removed/`.

## Next

- [Convert someone else's Hive](#convert_someone_elses_hive): the same from Hive, with Script
  tags and compare.
- [Save a table](#save_a_table): each line of a Saved table's file.
- [Schedule a run](#schedule_a_run): write the table each day.
"""  # noqa: E501 - the reports a Project action prints, shown whole
