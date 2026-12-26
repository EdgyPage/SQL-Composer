<!-- sqlglot Composer 9.0, exported 2026-12-26 14:15 - generated from dev, do not edit -->
# sqlglot Composer

This is version 9.0, exported 2026-12-26 14:15.

Write Hive SQL as Python. You put clause functions (`SELECT`, `FROM`, `WHERE`, ...) together in
SQL order, and the Toolbox writes the Hive string. **It refuses a Statement that would silently
give a wrong number, or read or return too much, and says what to change.**

### How to read this page

- Steps 1 to 9 are a tutorial in nine steps, one story through one Project: you start it, add
  your source tables, build Statements on them, share Building blocks, save tables of your own,
  follow their Lineage, keep the Project in order, and convert someone else's Hive into your own
  code. Do them in order: each closes with what to check before the next.
- Each step is a short summary of the Getting started how-to of the same name, which walks
  through it in full on `docs/how_to.html`, a page in the download to open in your browser.
  The download's `docs` folder holds every page: the how-tos, the Example gallery, the
  Workflows overview and the Example projects.
- The steps are to read, not to run here: each shows its code and what it gave, run by the
  Toolbox's makers on the Example database. The examples' tables, such as `ops.job_runs`, which
  a docstring's example calls `job_runs`, are that Example warehouse's, which the download
  doesn't hold, not tables of your warehouse at work: each how-to shows
  the tables it reads, their columns, types and first rows. Run the same steps in your own
  Project, on your own warehouse and tables.
- The Starter Example project, on `docs/example_projects.html`, shows a Project filled in, with
  each table in one Python file.
- The sections after step 9 are reference: the Workflows, Scheduled runs, the how-tos, the
  Example gallery, the Example projects, the Templates, Copilot, updating, the license and the
  cheat sheet.
- What changed in each version, and how to update from it, is in `CHANGES.md`.

### Terms

Each word below is the Toolbox's own; the steps define the rest where they first use them.

- **Toolbox**: the one folder, `sqlglot_composer`, whose Python functions write Hive. You copy
  it into each Project.
- **Warehouse**: where your tables are and your Hive runs at work. The Toolbox reaches it only
  through two functions of yours, `query` and `execute`, in `warehouse.py`.
- **Example database**: nine made-up tables that stand in for your warehouse in every example.
  They don't ship with the Toolbox: each example shows what it gave when run on them, and each
  how-to shows the tables it reads.
- **Statement**: one query, built from clause functions, that the Toolbox checks and writes as
  one Hive string.
- **Project**: your folder at work holding the Toolbox and your own files in one fixed layout.
- **Source table**: a table you read and don't write. Its file holds one `Table(...)`, which
  describes it.
- **Saved table**: a table of your own, which your Statements write. Its file holds one
  `SavedTable(...)` and the logic that writes it.
- **Table reference**: what a message of the Toolbox may call a table's file, or the `Table(...)`
  in it.
- **Decision line**: a line in capital letters in a table's file, such as `KIND = "history"`,
  that only you decide. `project.check()` names each one that waits.
- **Project action**: a call that makes or changes a Project's files, such as `Project.start()`
  or `job_teams.promote()`. Each is logged in `admin/log.csv`.
- **Dev Database** and **Prod Database**: the Database where you build and check your own tables,
  and the one others read your finished tables from. `admin/databases.py` names both.

## 1. Start a Project

Goal: a Project folder laid out by the Toolbox, its warehouse.py connected.

The Toolbox needs Python 3.11 or newer, pandas, numpy and sqlglot, and is tested on Python 3.13,
which `requirements.txt`'s pins are for, as they are for 3.12. It is one folder,
`sqlglot_composer`. The Toolbox works with any sqlglot from 30.19.0 up to (not including) 31.

1. **Get the download.** Goal: the Toolbox on your computer. Action: download this branch as a
   zip and extract it. Done when the extracted folder holds `sqlglot_composer` and
   `requirements.txt`; then step 2.
2. **Install what the Toolbox needs.** Goal: its libraries, at the versions it is tested on.
   Action: change `requirements.txt` by the rules below, then run
   `pip install -r requirements.txt` in the download's top folder, or, from a notebook,
   `%pip install -r` followed by the path to that file. Done when pip finishes with no error;
   then step 3.
   - If you are on Python 3.11, change numpy's line in `requirements.txt` to `numpy==2.4.6`,
     which pandas 3.0.6 runs on there, before you run pip: numpy 2.5.4 can't install on 3.11.
   - If your notebook already has a package, such as pandas, delete its line, so pip keeps
     the one you have.
   - If your notebook's sqlglot is in the range above, delete sqlglot's line too. If it is
     not, keep the line, so pip installs the one the Toolbox is tested on.
     `import sqlglot; print(sqlglot.__version__)` in a notebook shows which you have.
3. **Make the Project's folder.** Goal: a folder holding the Toolbox. Action: make an empty
   folder for your Project, wherever you keep your work, such as `team_project` in your
   documents, and copy the whole `sqlglot_composer` folder into it. Any folder name will do,
   and the download's folder can stay where it is. Keep your own files beside the
   Toolbox, never inside it. Done when your folder holds `sqlglot_composer` alone; then step 4.
4. **Lay the folder out.** Goal: every folder and file a Project starts with. Action: open a
   notebook in the Project's folder, such as start.ipynb, and run the lines below. The first
   imports the three objects you work with: a `Project`, a `SavedTable` and a `Table`. Your notebook
   calls the `Project`; each file in `tables/` makes one of the other two.
   `Project(".")` then opens the Project in the folder your notebook is in. Done when it prints
   "Started a Project in the folder you're working in"; then step 5.

```python
>>> from sqlglot_composer import Project, SavedTable, Table
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
Open admin/onboarding.ipynb to add a source table. In the add_table cell,
fill in connect(...) and the table name, then run that cell.
To draw a query from CSV files or pasted rows, run its SQLBuilder() cell.
To preview rows, fill in connect(...) in admin/workbench.ipynb.
>>> project = Project(".")
```

5. **Connect your warehouse.** Goal: the Toolbox's Hive reaching your tables. Action: each
   notebook runs on its own, so each gives `warehouse.py` your connection at its top, with
   `connect(...)`: in each notebook in `admin/` that reaches the warehouse, the line
   `# connect(your_connection)` waits for you to fill it in, as below. This page's steps write
   `connect(conn)`, where `conn` is your team's connection: when the Toolbox's makers ran them,
   it was the Example database's. Done when each notebook you run connects; then go on to
   section 2, "Add your source tables".

```python
import my_api  # your team's library
from warehouse import connect

# Your connection, conn: its query(sql) gives back a DataFrame, its execute(sql) runs a change.
conn = my_api.connect()
connect(conn)
```

If your team keeps its connection in a file outside the Project, such as a file
team_connection.py, then write these lines in place of the line `# connect(your_connection)`:
they put that file's folder on Python's path, then import it. Keep each on a line of its own,
with no `#` before it: a line pasted at the end of a line that starts with `#` is part of that
comment, and never runs.

```python
sys.path.append("C:/work/connections")  # the folder team_connection.py is in
from team_connection import conn
connect(conn)
```

Until a notebook connects, `query` and `execute` refuse: "No connection: call connect(...)
first". Fill in this notebook's `connect(...)` line and run its cell. If it is filled in already,
run the cell again: a restarted kernel forgets the connection, and one given in another notebook
isn't this one's.

Two rules hold for every call on this page:

- Import every name from `sqlglot_composer`, at its top level, never from a file inside it.
- A Project action, such as `project.check()`, returns its report, which a notebook shows under
  the cell. From a plain Python script, run `print(project.check())` to see it.

### Your query and execute

- The Toolbox never connects to anything itself: it writes Hive as text, and hands that text
  to one of two functions in `warehouse.py`, which pass it to the connection the notebook
  gave `connect(...)`.
- `query` runs Hive that gives back rows, such as a SELECT, and gives them back as a pandas
  DataFrame.
- `execute` runs Hive that changes something, such as a write, and gives back nothing.
- You pick which one sends a Statement, by calling `run_query(s, query)` or
  `run_execute(s, execute)`.

### Every file of a Project

You make three things by hand: the Project's folder, the copied `sqlglot_composer` folder and
the notebook you run `Project.start()` from. `Project.start()` makes these:

- `warehouse.py`: your `query` and `execute`, over the connection each notebook gives. You fill in
  nothing. Only if your connection names its two calls other than `query(sql)` and `execute(sql)`
  do you edit it.
- `tables/__init__.py`: an empty file, so Python can import your tables. You fill in nothing.
- `admin/onboarding.ipynb`: a cell each to add a table, convert Hive, draw a query in SQL Builder,
  convert an Excel workbook and compare a converted table with its original. You fill in the cell you need, and run that one.
- `admin/workbench.ipynb`: name any table, and see its Hive, its rows and its lineage, write it and
  export it. You fill in your connection and the table's name.
- `admin/databases.py`: `DEV` and `PROD`, your two Databases. You fill in each one's name and the
  folder its tables' files go under. New tables are stored as ORC, or as Parquet once you add
  `"stored_as": "PARQUET"`.
- `admin/run_logs.ipynb`: puts every Scheduled run's log together. You fill in nothing.
- `admin/log.csv`: a line for each Project action and each Statement sent. You fill in nothing.
- `admin/project_version.txt`: the Toolbox version that last wrote the Project. You fill in nothing.
- `admin/templates/saved_table.py`, `admin/templates/building_block.py` and
  `admin/templates/scheduled_run.py`: the shapes new files start from. Nothing to fill in, unless
  you want your team's own.

And these come as you work:

- `tables/<db>/<table>.py`: one file for each table, in its Database's folder: made by
  `onboarding.add_table(...)`, `onboarding.convert(...)` or `onboarding.convert_workbook(...)`.
- `tables/<db>/<table>.hql`, beside a Saved table's Python file: the Hive it sends, written
  by its `export()`. Read it and commit it; edit the Python file, never it.
- `tables/<db>/<table>.original.hql` and `<table>.compare.md`, beside a converted table: the
  Hive you gave, and what the compare found.
- `tables/<db>/lineage/`: where each column of a Saved table comes from, by its `lineage()`.
- `tables/<db>/<table>.hivevars`, beside a `.hql` that needs values: the values it was given.
- `tables/reference_sheet.csv`: every column of every table, by `project.refresh_reference_sheet()`.
- `building_blocks/<name>.py`: code your tables share, by `project.new_block("<name>")`, and its prod
  copy, `building_blocks/prod/<name>.py`, by `promote()`.
- `scheduled_runs/<name>/<name>.ipynb`: a notebook a scheduler runs, by
  `project.new_scheduled_run("<name>")`, and its `run_log.csv` beside it.
- `admin/lineage/`: `lineage_state.csv`, what each column holds, recorded by each action that changes
  a table, and the Project's pages.
- `admin/run_log.csv`: every Scheduled run's log in one, by `admin/run_logs.ipynb`.
- `admin/removed/`: what you archive, and each file an action replaced.
- `admin/upgrade_<version>.md`: what an Upgrade did, and what it left to you.

How-to: [Start a Project](../docs/how_to.html#start_a_project), with what to do when
your API gives rows without their column names, and the lines a notebook in `admin/` starts with.

Before you go on, check:

- `Project.start()` printed "Started a Project", and the folder holds admin/, tables/,
  building_blocks/, scheduled_runs/ and warehouse.py beside `sqlglot_composer`.
- each notebook you run gives `connect(...)` the connection you mean to use.

## 2. Add your source tables

Goal: a file for each table your Statements read.

A Statement reads a table through its file, `tables/<db>/<table>.py`: a `Table(...)` holding the
table's columns and their types, its **Partitions** (the columns it is stored by, such as a day or a
region) and its **Key** (the columns that name one row), where it has them. A **Database** is the
first part of a table's name, `ops` in `ops.jobs`, and has a folder of its own.

1. **Add each table.** Goal: its file, written from the warehouse. Action: run
   `onboarding.add_table` on each, as below, or in `admin/onboarding.ipynb`'s "Add a table" cell. It
   asks the table for its columns through your query. Done when it says it wrote each file; then
   step 2.

```python
>>> from sqlglot_composer import onboarding
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> onboarding.add_table("ops.jobs", query)
Wrote tables/ops/jobs.py.
ops.jobs: job_id looks like its Key, by its name. If each row has its own job_id, add key=["job_id"] in tables/ops/jobs.py.
Lineage state: the first recording, 4 columns of 1 table, in admin/lineage/lineage_state.csv.
>>> onboarding.add_table("ops.job_runs", query)
Wrote tables/ops/job_runs.py.
SHOW PARTITIONS listed 2 Partitions.
ops.job_runs: run_id looks like its Key, by its name. If each row has its own run_id, add key=["run_id"] in tables/ops/job_runs.py.
Lineage state: 6 columns changed (6 added): project.export_lineage_difference() shows them.
```

2. **Add what only you know.** Goal: a file that says what one row is. Action: in each file, write
   its first line in your own words, and its Key, as `key=["run_id"],` inside its `Table(...)`. If a
   column is an average or a ratio, list it in `does_not_add_up=["avg_retry_secs"]`, and the Toolbox
   refuses to add it up. You may add **Aliases** below, your own names for a column or a condition.
   Type each in the file; this page does it in code, and adds the Keys alone, so you see each one. Done
   when each file has its Key, or you know it has none; then step 3.

```python
>>> from pathlib import Path
>>> for table, key in {"jobs": "job_id", "job_runs": "run_id"}.items():
...     file = Path(f"tables/ops/{table}.py")
...     code = file.read_text(encoding="utf-8")
...     code = code.replace(f'"ops.{table}",', f'"ops.{table}", key=["{key}"],')
...     character_count = file.write_text(code, encoding="utf-8")
```

3. **Import a table.** Goal: its columns by name. Action: import it from its file; each column is at
   a dot after it, as below. Done when `job_runs.status` shows `job_runs.status`; then step 4.

```python
>>> from tables.ops.job_runs import job_runs
>>> job_runs.status  # -> Column
job_runs.status
```

4. **Check each file.** Goal: each file true to its table. Action: run `project.check(query)`, which
   compares each source table's columns with the warehouse's, and `check_key(job_runs, query=query,
   where=equals(job_runs.dt, "2026-09-24"))`, which looks for a Key that repeats, on the Partition
   you name. `check_key` and `equals` come with `from sqlglot_composer import *`, so run that line
   before it. Done when `project.check(query)`, shown below, says `Nothing to do`, and `check_key` says
   the Key holds; then go on to section 3, "Build and run a first statement".

```python
>>> project.check(query)
ops.job_runs matches its Table reference.
ops.jobs matches its Table reference.
Nothing to do: 2 tables checked.
```

How-to: [Add your source tables](../docs/how_to.html#add_your_tables_references).

Before you go on, check:

- `tables/` holds a file for each table you read, in its Database's folder, its Key filled in.
- `from tables.ops.job_runs import job_runs` gives the table, and each column at a dot after it.

## 3. Build and run a first statement

Goal: one Statement built, its Hive read, and its rows back in pandas.

A Statement is built along a chain of types, each made by a call on the one before:

- `jobs`, imported from its file, is a `Table`: a table, its columns, its Partitions and its Key.
- `jobs.job_id` gives a `Column`: one of its columns.
- a test, such as `equals(...)`, gives a `Condition`: a test of each row, for WHERE or ON.
- `SELECT(...)`, `FROM(...)`, `WHERE(...)` and the others give a `Clause`: one part of a query.
- `statement(...)` gives a `Statement`: its Clauses, checked together as one query.
- `to_hive(...)` gives a `str`: the Hive, the query's text, ready to paste.
- `run_query(..., query)` gives a `DataFrame`: the rows your query gives back, in pandas.

The example finds the runs that failed on 2026-09-23 and 2026-09-24. ops.job_runs is
partitioned by dt, so a Statement on it must filter dt.

1. **Build the Statement.** Goal: the failed runs as one query. Action: give `statement(...)`
   its Clause functions in SQL order, `SELECT`, `FROM`, then `WHERE` with a test of status and
   of dt. Done when `statement(...)` gives back a Statement; then step 2.
2. **Read its Hive.** Goal: the query's text. Action: run `print(to_hive(failed))`. Done when
   it prints the SELECT below; then step 3.
3. **Run it.** Goal: its rows. Action: run `run_query(failed, query)`. Done when it gives back
   the two runs below; then step 4.

```python
>>> from sqlglot_composer import *
>>> from tables.ops.job_runs import job_runs
>>> failed = statement(  # -> Statement
...     SELECT(job_runs.run_id, job_runs.job_id, job_runs.dt),
...     FROM(job_runs),
...     WHERE(equals(job_runs.status, "FAILED"),
...           between(job_runs.dt, "2026-09-23", "2026-09-24")),
... )
>>> print(to_hive(failed))
SELECT
  job_runs.run_id,
  job_runs.job_id,
  job_runs.dt
FROM ops.job_runs AS job_runs
WHERE
  job_runs.status = 'FAILED' AND job_runs.dt BETWEEN '2026-09-23' AND '2026-09-24'
>>> run_query(failed, query)  # -> DataFrame
   run_id  job_id          dt
0      97       3  2026-09-23
1     102       2  2026-09-24
```

`show_hive(failed)` prints the same Hive with a `;` at the end, ready to paste into Hue,
Beeline or DBeaver.

4. **Read a Worked example.** Goal: any function's example. Action: find it, `help(to_hive)`
   shows the one for `to_hive`, and read the call and what it gives. To try it in your own
   notebook, name your own tables in the place of the Example database's. Done when you can
   say what the example gives; then go on to section 4, "Count, join and stay safe".

What the Worked examples hold:

- Every function and class in the cheat sheet has a Worked example in its docstring.
- The examples use every Toolbox name and the Example database's tables by name, such as
  `jobs` and `job_runs`, the same tables as the story's Project's. The `query` and `execute` in them
  are the Example database's too, and stand in for yours.
- The examples take today as 2026-09-25, the day after the Example database's last day.
- If a pasted example uses `last_n_days(...)`, which counts back from your own today, write
  `between(...)` with the days the example's Hive shows in its place, such as
  `between(job_runs.dt, "2026-09-23", "2026-09-24")`, to get the rows it shows.

How-to: [Build and run a first statement](../docs/how_to.html#build_and_run_a_first_statement),
with every Condition `WHERE` takes, `AS`, `all_columns` and `first_look`.

Before you go on, check:

- `print(to_hive(failed))` prints a WHERE that filters dt.
- `run_query(failed, query)` gives back runs 97 and 102.

## 4. Count, join and stay safe

Goal: numbers per group, other tables joined in, and each refusal read.

1. **Count per group.** Goal: each job's runs and failed runs. Action: give `GROUP_BY` the
   column to group by, which makes one row per group, and let `count_rows` and `sum_of` work
   out its numbers, as below. Done when it gives back one row per job; then step 2.

```python
>>> per_job = statement(  # -> Statement
...     SELECT(job_runs.job_id,
...            AS(count_rows(), "runs"),
...            AS(count_rows(where=equals(job_runs.status, "FAILED")), "failed_runs")),
...     FROM(job_runs),
...     WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
...     GROUP_BY(job_runs.job_id),
... )
>>> run_query(per_job, query)  # -> DataFrame
   job_id  runs  failed_runs
0       1     4            0
1       2     3            1
2       3     2            1
```

2. **Join another table.** Goal: its columns beside yours. Action: add `JOIN` or `LEFT_JOIN`,
   which brings in another table, matched on its Key. Done when the Statement builds; then
   step 3.
3. **Read each refusal.** Goal: a Statement that gives the right number. Action: as you build a
   Statement, the Toolbox checks it three ways, below; follow the message of any check that
   stops it. Done when the Statement builds, each Warning read; then go on to section 5,
   "Share Building blocks".

The three checks:

- A **Guard** refuses a Statement that would silently give a wrong number, such as a join that
  counts a row twice.
- A **Warning** lets one through but says why a number may come out wrong.
- A **Load limit** refuses one that would cost the cluster or your notebook too much, such as a
  read that filters none of a table's partition columns.

Each message says what happened, why it matters, the usual fix and the opt-out, a keyword for
when you truly mean it:

- If the usual fix gives what you want, make it.
- If you truly mean what it refused, pass its opt-out.

How-to: [Count, join and stay safe](../docs/how_to.html#count_join_and_stay_safe),
with `HAVING`, the top N, Derived tables, the rows with no match, and when each opt-out is
right.

Before you go on, check:

- `run_query(per_job, query)` gives one row per job, with runs and failed_runs.
- For each refusal you met, you can name its check, Guard or Load limit, and its usual fix.

## 5. Share Building blocks

Goal: a piece several Statements need, written once.

A **Derived table** is a Statement given a name with `derived`, which another Statement reads
like a table. Wrapped in a function, kept in a file of its own in `building_blocks/`, it is a
**Building block**, which each table's file that needs it imports.

1. **Make its file.** Goal: the Building block's file. Action: run `project.new_block`, which
   makes its file from the Project's `building_block` Template, as below. Done when it names the
   file it wrote; then step 2.

```python
>>> project.new_block("runs_per_job")
Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
fill in its <...> and TODO lines.
```

2. **Fill it in.** Goal: the piece's logic. Action: fill in its `<...>` and TODO lines. The
   Starter Example project's `building_blocks/runs_per_job.py`, on the Example projects page, is
   this file filled in: each job's runs, failed runs and minutes, for the rows a Condition it is
   given picks. This page leaves its own copy blank, as no step below reads it. Look for the
   `<...>` yourself: `project.check()` looks in tables' files, and in a Building block only by
   importing a table that uses it. Done when no `<...>` or TODO line is left; then go on to
   section 6, "Save a table".

A block you no longer need goes to `admin/removed/`, once nothing imports it:
`project.remove_block("runs_per_job")`.

How-to: [Share Building blocks](../docs/how_to.html#share_building_blocks).

Before you go on, check:

- `building_blocks/` holds the file, named as its function is.
- No `<...>` or TODO line is left in it.

## 6. Save a table

Goal: a Statement's rows kept in a table of your own.

A **Saved table**'s file holds everything about it: its columns, its Decision lines, and three
functions, `create()`, `preview()` and `write()`, that give its Statements. The example saves which
team owns each job, from `ops.jobs`.

1. **Name your Databases.** Goal: where your tables go. Action: in `admin/databases.py`, fill in `DEV`
   and `PROD`, each with its Database's name and the folder its tables' files go under. Type the
   answers in the file; this page does it in code, so you see each one. Done when no `<...>` is left
   in it; then step 2.

```python
>>> databases = Path("admin/databases.py")
>>> settings = databases.read_text(encoding="utf-8")
>>> for blank, answer in {"<DEV_DATABASE>": "mart_dev", "<DEV_LOCATION_ROOT>": "/data/your_team/dev",
...                       "<PROD_DATABASE>": "mart_prod", "<PROD_LOCATION_ROOT>": "/data/your_team/prod",
...                       }.items():
...     settings = settings.replace(blank, answer)
>>> character_count = databases.write_text(settings, encoding="utf-8")
```

2. **Make its file.** Goal: a file to fill in. Action: run `onboarding.add_table` with the table's name
   and no query, as below. Done when it says it wrote the file; then step 3.

```python
>>> onboarding.add_table("mart_dev.job_teams")
Wrote tables/mart_dev/job_teams.py.
Open tables/mart_dev/job_teams.py. Answer the printed Decision lines and fill in every <...>.
Check the source imports, columns and types, location, preview() and write().
Until you fill in the blanks, Python may report invalid syntax.
Save the file. In admin/workbench.ipynb, run the first code cell to set up project, then run print(project.check()).
After fixing any issues, run project.table("mart_dev.job_teams").export() to write the .hql file and record the table's columns in the Lineage state.
tables/mart_dev/job_teams.py: its Decision line KIND waits on you (KIND = "<rebuilt or history>"). Answer it in that line.
Lineage state: no column changed.
Building blocks changed: runs_per_job, which no column's logic uses yet, or whose change left each column's logic as it was.
Not recorded, its rows from before kept: mart_dev.job_teams: invalid syntax (job_teams.py, line 14)
```

The last line is no fault of yours: Python can't read the file until its blanks are filled in, so
its columns aren't in the Lineage state, `admin/lineage/lineage_state.csv`, yet.

3. **Fill it in.** Goal: what the table holds, and how. Action: type over each `<...>` in
   the file step 2 made, `job_teams` in `tables/mart_dev/`: the source table, each column with its
   type, its Key, and `KIND`, what each write does to the rows before, by the rules below. Done when
   `project.check()` says `Nothing to do`; then step 4.
   - If each write replaces the whole table, write `KIND = "rebuilt"` and leave `WRITE = None`.
   - If each write adds to the rows before, such as a day at a time, write `KIND = "history"`, and in
     `WRITE` say how: `"replace_partition"`, `"append"`, `"new_rows"` or `"newest_version"`. Then make
     its `write()` do it.
   - Leave `stored_as="ORC"`, the file format Hive reads fastest, or write `"PARQUET"`, which more tools
     outside Hive read. Choose before step 5 makes the table.

   Type in the file itself; this page does it in code, each blank beside its answer.

```python
>>> file = Path("tables/mart_dev/job_teams.py")
>>> code = file.read_text(encoding="utf-8")
>>> for blank, answer in {"SELECT(<SOURCE_TABLE>.<COLUMN>)": "SELECT(jobs.job_id, jobs.team)",
...                       "<SOURCE_DB>": "ops", "<SOURCE_TABLE>": "jobs",
...                       '{"<COLUMN>": "<TYPE>"},': '{"job_id": "bigint", "team": "string"}, key=["job_id"],',
...                       "<rebuilt or history>": "rebuilt"}.items():
...     code = code.replace(blank, answer)
>>> character_count = file.write_text(code, encoding="utf-8")
>>> project.check()
Nothing to do: 3 tables checked.
```

The file as it is now, its comments and its docstrings, the text in triple quotes, left out:

```python
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, create_table, statement,
)
from tables.ops.jobs import jobs

job_teams = SavedTable(
    "mart_dev.job_teams",
    columns={"job_id": "bigint", "team": "string"}, key=["job_id"],
    stored_as="ORC",
    location="/data/your_team/dev/mart_dev.db/job_teams",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_teams, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(jobs.job_id, jobs.team), FROM(jobs))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_teams), SELECT(jobs.job_id, jobs.team),
                     FROM(jobs))
```

4. **Read its Hive and its rows.** Goal: proof that it is right, before anything is sent. Action: name
   the table, and run its `hive()` and `preview(query)`, as below or in `admin/workbench.ipynb`. Done
   when the rows are what you expect; then step 5.

```python
>>> job_teams = project.table("mart_dev.job_teams")
>>> text = job_teams.hive()  # -> str
-- 1 of 2
CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.job_teams (
  job_id BIGINT,
  team STRING,
  PRIMARY KEY (job_id) DISABLE NOVALIDATE
)
STORED AS ORC
LOCATION '/data/your_team/dev/mart_dev.db/job_teams';
<BLANKLINE>
-- 2 of 2
INSERT OVERWRITE TABLE mart_dev.job_teams
SELECT
  jobs.job_id,
  jobs.team
FROM ops.jobs AS jobs;
>>> job_teams.preview(query)  # -> DataFrame
   job_id     team
0       1     data
1       2  finance
2       3  finance
3       4      web
```

`hive()` prints the Hive and gives its text back too, here kept in `text`. `<BLANKLINE>` stands for an
empty line. `PRIMARY KEY ... DISABLE NOVALIDATE` writes the Key for whoever reads the table's
description: Hive keeps it and never checks it.

5. **Make the table.** Goal: the table in your warehouse, empty. Action: run its `create(execute)`,
   once. The Example database can't be written to, so here `execute` prints the first line it was
   sent. Done when it says `Sent create()`; then step 6.

```python
>>> job_teams.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.job_teams (
Sent create() of tables/mart_dev/job_teams.py. If mart_dev.job_teams was there already, it is as it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: 2 columns changed (2 added): project.export_lineage_difference() shows them.
```

6. **Write its rows.** Goal: the rows you previewed, in the table. Action: run its `write(execute)`,
   now and each time its rows should be written again. Done when it returns with no error; then step 7.

```python
>>> job_teams.write(execute)
execute: INSERT OVERWRITE TABLE mart_dev.job_teams
```

7. **Keep its Hive.** Goal: the table's Hive in a file others can read. Action: run its `export()`, now
   and after each change of its file. Done when job_teams.hql is beside job_teams.py; then go on to
   section 7, "Follow lineage".

```python
>>> job_teams.export()
Wrote job_teams.hql beside job_teams.py, the Hive of 2 steps, in the order they are sent: create() and write().
Lineage state: no change since the last recording.
```

**After an edit, save the file and go on, with no restart.** Whatever the Toolbox does with a
table's file, it reads the file, and the files it imports, as you last saved them: the table's
own calls, such as `hive()` and `write(execute)`, `project.check()` and
`onboarding.compare(...)` alike. Restart the kernel only:

- to use, in a cell, a name you imported before the edit, such as a Building block;
- to use, in a cell, a new column you typed into the file yourself;
- after an Upgrade, or any other change to the Toolbox's own files.

How-to: [Save a table](../docs/how_to.html#save_a_table), with a table that keeps its days.

Before you go on, check:

- `tables/mart_dev/` holds job_teams.py and job_teams.hql.
- `job_teams.preview(query)` gives the rows you expect.

## 7. Follow lineage

Goal: where each column of a table comes from.

A table's **Lineage** is the record of which table columns feed each of its columns, and which
conditions pick its rows.

1. **Draw a table's.** Goal: its columns, followed back. Action: run its `lineage()`, which writes a
   page into the table's `lineage/` folder, and a Markdown file with the same text. Open the page in
   your browser, and click a box to see what feeds it. Done when you have found where one column comes
   from; then step 2.

```python
>>> page, twin = job_teams.lineage()  # -> tuple[Path, Path]
>>> page.suffix, twin.suffix
('.html', '.md')
```

2. **Draw the Project.** Goal: every table, and what reads it. Action: run
   `project.export_project_lineage()` before you change a table others may read. Done when the
   page is in `admin/lineage/`; then go on to section 8, "Keep the Project in order".

```python
>>> report = project.export_project_lineage()  # -> ProjectReport
```

`report` says what it wrote: type `report` in a cell to read it.

`export_lineage(s)` draws any one Statement `s`, held in a variable, and
`project.export_lineage_difference()` shows which columns changed since the last recording,
and through which table.

How-to: [Follow lineage](../docs/how_to.html#follow_lineage).

Before you go on, check:

- the table's page names the column each of its columns comes from.
- the Project's page draws an arrow from `ops.jobs` to `mart_dev.job_teams`.

## 8. Keep the Project in order

Goal: files that are true, and a finished table where others read it.

1. **Ask what waits.** Goal: the next thing to do. Action: run `project.check()`, at any time.
   It names each open Decision line, each table's file that doesn't import, each `.hql`
   that isn't what its table's `export()` writes now, and more, a line each. `project.check(query)` compares each
   table's columns with the warehouse's too. Done when it says `Nothing to do`; then step 2.
2. **Write the Reference sheet.** Goal: every column of every table in one CSV file. Action: run
   `project.refresh_reference_sheet()`, then open `tables/reference_sheet.csv`. Done when it says how
   many rows it wrote; then step 3.

```python
>>> project.check()
Nothing to do: 3 tables checked.
>>> project.refresh_reference_sheet()
Wrote tables/reference_sheet.csv: 12 rows, 3 tables.
```

3. **Promote a finished table.** Goal: its file, for your Prod Database. Action: run its `promote()`,
   which copies its file to `tables/mart_prod/`, the Prod Database's name in it, with each Building
   block it uses. To change the table later, edit the dev file, never the copy, and promote again;
   then, if the copy has a `.hql`, run `project.table("mart_prod.job_teams").export()`, as that file
   holds the Hive from before until you do.
   Done when it says it wrote the prod copy; then step 4.

```python
>>> job_teams.promote()
Wrote tables/mart_prod/job_teams.py.
No Scheduled run imports tables/mart_dev/job_teams.py.
Lineage state: 2 columns changed (2 added): project.export_lineage_difference() shows them.
```

The second line is about Scheduled runs, the notebooks your scheduler runs, told of below: none writes
the dev table, so there is none to change to the prod copy.

4. **Make the prod table.** Goal: the table in your Prod Database, empty. Action: name the prod copy,
   and run its `create(execute)`, once. Done when it says `Sent create()`; then step 5.

```python
>>> prod = project.table("mart_prod.job_teams")
>>> prod.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.job_teams (
Sent create() of tables/mart_prod/job_teams.py. If mart_prod.job_teams was there already, it is as it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: no change since the last recording.
```

5. **Write the prod table's rows.** Goal: the rows others read. Action: run its `write(execute)`.
   Done when it returns with no error; then step 6.

```python
>>> prod.write(execute)
execute: INSERT OVERWRITE TABLE mart_prod.job_teams
```

6. **Change or archive a table.** Goal: no table changed by hand in one place alone. Action: by the
   rules below. Done when `project.check()` says `Nothing to do`; then go on to section 9, "Convert
   someone else's Hive".
   - To add, rename or retype a column, run `job_teams.change(execute, add_columns={"region":
     "string"})`, or give `rename=` or `retype=`: it changes the warehouse and the file. Then add the
     column to the file's `preview()` and `write()`.
   - To carry a new source column through several tables, use `project.change_column(...)`.
   - To take a table away, drop it with `job_teams.change(execute, drop_table=True)`, then archive its
     file with `job_teams.remove()`. It goes to `admin/removed/`; nothing is deleted.

How-to: [Keep the Project in order](../docs/how_to.html#keep_the_project_in_order), and [Change and
clean up a Saved table](../docs/how_to.html#change_and_clean_up_a_saved_table).

Before you go on, check:

- `project.check()` says `Nothing to do`.
- `tables/mart_prod/` holds each table you promoted.

## 9. Convert someone else's Hive

Goal: Hive someone else wrote, as a table of your own.

`onboarding.convert` reads the Hive and writes a Saved table's file for each table it makes, its query
built from the Toolbox's functions. It sends nothing. What no function writes stays Hive in the file,
for you to read and approve.

1. **Convert it.** Goal: the table's file. Action: give a name, and the Hive as text or a script with
   `file="daily.hql"`, as below or in `admin/onboarding.ipynb`'s "Convert Hive" cell. For scripts that
   read each other's tables, give them together, `files=["daily.hql", "weekly.hql"]`. Done when it
   says what it wrote; then step 2.

```python
>>> onboarding.convert("minutes_by_job", """
... SELECT r.job_id, SUM(r.duration_mins)
... FROM ops.job_runs r
... WHERE r.dt = <PARM="RUN_DAY"/>
... GROUP BY r.job_id""", query=query)
Wrote tables/mart_dev/minutes_by_job.py.
Wrote tables/mart_dev/minutes_by_job.original.hql.
Wrote tables/mart_dev/minutes_by_job.hql.
mart_dev.minutes_by_job: job_id looks like its Key, from the query, so convert wrote key=["job_id"] in tables/mart_dev/minutes_by_job.py.
Lineage state: 2 columns changed (2 added): project.export_lineage_difference() shows them.
tables/mart_dev/minutes_by_job.py: its Decision line COLUMN_1_NAME waits on you (COLUMN_1_NAME = None  # Decision: Name the column for "SUM(r.duration_mins)". Replace None with "sum_duration_mins" or your own name.). Edit that line. Use project.write_decision(...) only for fixed values.
tables/mart_dev/minutes_by_job.py: its Decision line RUN_DAY waits on you (RUN_DAY = None  # Decision: Script tag <PARM="RUN_DAY"/>. Use "5" for a number. For a date, keep the single quotes in "'2026-09-24'". For a Run value, write run_value(your_function) here in the .py.). Edit that line. Use project.write_decision(...) only for fixed values.
Save your answers, then run print(project.check()), as admin/workbench.ipynb does.
To replace each .hql with the Hive from its edited .py, run the matching call below.
project.table("mart_dev.minutes_by_job").export()
```

2. **Answer each Decision line.** Goal: no line at `None`. Action: open the file, and type each answer
   over its `None`, by the rules below. `project.write_decision` types a fixed one, such as a name or a
   date, in for you, as here. Done when `project.check()` names none; then step 3.
   - A column with no name, `COLUMN_1_NAME`: take the name proposed, or give your own.
   - A Script tag, `<PARM="RUN_DAY"/>`, which someone's scheduler filled in: give the Hive that goes in
     its place, a date with its own quotes. For a day that moves, write `RUN_DAY = run_value(period_end)`
     in the file, naming a function of yours; the comment above the line has one ready.
   - A type it had to guess, `COLUMN_3_TYPE`: give the column's Hive type.
   - `REVIEWED`: read the Hive it kept as it was, then write `True`.

```python
>>> project.write_decision("mart_dev.minutes_by_job", "COLUMN_1_NAME", "minutes")
>>> project.write_decision("mart_dev.minutes_by_job", "RUN_DAY", "'2026-09-24'")
>>> project.check()
Nothing to do: 5 tables checked.
```

3. **Look at its rows.** Goal: the rows the Hive gave. Action: name the table, and run
   its `hive()` and `preview(query)`. Done when they are right; then step 4.

```python
>>> minutes_by_job = project.table("mart_dev.minutes_by_job")
>>> minutes_by_job.preview(query)  # -> DataFrame
   job_id  minutes
0       1       50
1       2       20
2       3       30
```

4. **Make the table.** Goal: the table in your Dev Database, empty. Action: run its
   `create(execute)`, once. Done when it says `Sent create()`; then step 5.
5. **Write its rows.** Goal: the rows you looked at, in the table. Action: run its `write(execute)`.
   Done when it returns with no error; then step 6.
6. **Compare it.** Goal: proof that your table holds what the original does. Action: run
   `onboarding.compare(minutes_by_job, query=query)`, which writes what it found in
   minutes_by_job.compare.md beside the file. You may skip this step. Done when it says
   `passed`; then step 7.
7. **Make it yours.** Goal: code you change as your own. Action: from now on edit the Python
   file, then `export()` it. Done when its `.hql` is newer than the Python file.

If you run convert again, it stops before it writes over any file. It writes nothing, lists every file,
and prints an `OVERWRITE` for you to answer: `"overwrite"` moves the old file to `admin/removed/` and
writes the new one, and `"keep"` leaves it as it is. Give it back as `overwrite=OVERWRITE`.

**From an Excel workbook, or a drawing.** `onboarding.convert_workbook("costs.xlsx", database="ops")`
does the same for a workbook whose data and formulas are in Excel Tables, with any Power Query and
PivotTable reading them, and checks the Hive against the workbook's own values. `database=` names the
Database the workbook's rows came from. To draw the logic
instead, use **SQL Builder**: run `SQLBuilder()` in a notebook cell, and give a few rows
of each table: put CSV files in the folder `inputs/` beside the notebook, each named as its table,
such as `ops.job_runs.csv`, and tick them, or paste the rows. **Upload a CSV** puts a file there for
you, and makes the folder if there is none. Add a step for each thing to do, such as a filter or a join, then press
**Save all**. It writes to the folder `outputs/`: the SQL as a `.hql` file, the same as text, and the
drawing as an Excel file. Each says what it is and what to do next, the Excel file on its first sheet,
**Read me**. To make a table of it in your Project, give `onboarding.convert` the `.hql`
file, with `file="outputs/job_teams.hql"`, and with `database="ops"` if you gave SQL Builder none. SQL Builder never reads your warehouse. To change a query you have already, paste it at
**Read SQL**, or open its `.hql` file or a Formula workbook there, and press **Draw this SQL**: it is
shown as steps, in as many lines as it takes, checked against your SQL, and **Put it in my drawing** makes it yours to change. To give someone SQL Builder without the rest of the
Toolbox, copy the folder `sqlglot_composer/sql_builder/` into a repo of its own, as its `README.md` says. For the latest run of each job, add **Keep the first rows
of each group**; for a running total, a rank, a row number or the group's total beside every row, add
**Compare with its group**. To work out two results and join them, press **Add a line**: a line of
steps starts from a table or from another line, and a Join takes either. It needs the package `ipywidgets`, which the Toolbox itself doesn't:
without it, the cell says what to ask your workspace's owner for: [Convert an Excel workbook](../docs/how_to.html#convert_an_excel_workbook).

How-to: [Convert someone else's Hive](../docs/how_to.html#convert_someone_elses_hive).

Before you go on, check:

- `tables/mart_dev/` holds the table's Python file, its `.hql` and its `.original.hql`.
- `project.check()` names no Decision line of it.

## The Workflows

A **Workflow** is the steps from what you have to one end goal. Each is one call, which writes or
changes your Project's files and prints what is left to you; `project.check()` lists what still waits.
The [Workflows overview](../docs/workflows.html), `docs/workflows.html`, draws them.

| What you want | The call | How-to |
|---|---|---|
| Read a table of the warehouse | `onboarding.add_table("ops.jobs", query)` | [Add your source tables](../docs/how_to.html#add_your_tables_references) |
| Make a table of your own | `onboarding.add_table("mart_dev.job_teams")` | [Save a table](../docs/how_to.html#save_a_table) |
| Convert someone else's Hive | `onboarding.convert("slow", file="slow.hql", query=query)` | [Convert someone else's Hive](../docs/how_to.html#convert_someone_elses_hive) |
| Convert a workbook, or a drawing | `onboarding.convert_workbook("costs.xlsx", database="ops")` | [Convert an Excel workbook](../docs/how_to.html#convert_an_excel_workbook) |
| Compare a converted table | `onboarding.compare(table, query=query)` | [Convert someone else's Hive](../docs/how_to.html#convert_someone_elses_hive) |
| Put a table in prod | `table.promote()` | [Keep the Project in order](../docs/how_to.html#keep_the_project_in_order) |
| Change or drop a table | `table.change(execute, ...)` | [Change and clean up a Saved table](../docs/how_to.html#change_and_clean_up_a_saved_table) |
| Carry a new column down | `project.change_column(...)` | [Change and clean up a Saved table](../docs/how_to.html#change_and_clean_up_a_saved_table) |
| Run tables on a schedule | `project.new_scheduled_run("daily")` | [Schedule a run](../docs/how_to.html#schedule_a_run) |
| Move to a newer Toolbox | `project.upgrade()` | [Upgrade your Project](../docs/how_to.html#upgrade_your_project_to_a_new_toolbox_version) |

`table` is one of your tables: `table = project.table("mart_dev.job_teams")`. [Follow a
Workflow](../docs/how_to.html#follow_a_workflow) takes one from start to end.

## Scheduled runs

A **Scheduled run** is a notebook in `scheduled_runs/<name>/` that an outside scheduler, such as
papermill or your team's, runs top to bottom: it writes the tables it needs, in order, and reads back
what you asked for. Its Days cell lists its **Run days**, and its Loop cell builds and sends its
Statements once for each, as of that day: `today()` and `today_in(...)` give the Run day. So does each
**Run value** built on them; a Run value is a function of yours, called as a Statement is built. Each Run
day is a line of its **Run log**, `run_log.csv` beside the notebook.

Its cells, top to bottom:

- `# parameters`: each value the scheduler passes in, a name, its type hint and its default, such as
  `RUN_DATE: datetime.date | None = None`.
- `# Setup`: the Project on Python's path, the Toolbox, and your connection in its `connect(...)` line.
- `# scheduled`: `def statements():`, which gives the Statements the run is for, each by its name.
- Days: `first_day` and `last_day`, and `days = days_between(first_day, last_day)`, each Run day from
  one to the other, both included.
- Loop: `log = run_log()`, then for each day of `days`, `with log.day(day):`, in which
  `project.build_run(statements, ...)` builds and `built.run(query, execute)` sends, and last
  `log.done()`.

To make one:

1. **Make the notebook.** Action: run `project.new_scheduled_run("daily")`. Done when
   `scheduled_runs/daily/daily.ipynb` is there; then step 2.
2. **Fill it in.** Action: write your connection, import the tables it is for from their files, and name
   each Statement in `statements()`. A SELECT's rows come back by its name, as
   `results[day]["team_day"]`. Done when its `# scheduled` cell runs; then step 3.
   - The build adds the write of each Saved table the Statements read, each after the tables it reads.
     If another run writes one, leave it out: `leave_out=["mart_dev.job_teams"]`.
   - If a value should move with each Run day, pass `run_value(today)`, the function without brackets.
3. **Catch up.** Action: in the Days cell, write
   `first_day = earliest_partition(job_runs.dt, query)`, the oldest day the source holds, and run the
   notebook. Done when `log.done()` says no Run day failed; then step 4.
4. **Schedule it.** Action: write `first_day = last_day`, so each run takes today alone, as the Days
   cell sets `last_day` to today, and have your scheduler run the notebook from its own folder. Done
   when it has run once.

A day that fails is printed and logged, and the next one runs, so your scheduler sees the run as a
success. Read the Run log to see which days failed. To run them again, paste the `days = [...]` line
`log.done()` printed into the Days cell. Before you do, check a table whose `WRITE` is `"append"`: a second run adds the same
rows again. `admin/run_logs.ipynb` puts every run's log together in `admin/run_log.csv`.

A run made before 8.13 has no Loop cell; an Upgrade leaves it as it is, and how-to 31 shows how to add
one by hand.

How-to: [Schedule a run](../docs/how_to.html#schedule_a_run), and [Load a table's past
days](../docs/how_to.html#load_a_history_tables_past_days).

Before you go on, check:

- its Days cell lists the Run days to run, and `log.done()` prints that none failed.
- `run_log.csv` beside it holds a line for each Run day.

## The how-tos

Every how-to, on [`docs/how_to.html`](../docs/how_to.html), walks through one job from start
to finish, in steps to read in order, then repeat in one notebook on your own tables. Each
holds:

- under its title, each of the Example database's tables it reads: its columns, their types
  and its first rows;
- its goal;
- its steps, each run on the Example database with what it shows;
- how to check it worked;
- the mistakes people make first.

The how-tos come in two groups:

- Getting started: one story through one Project, a how-to for each of the README's steps: a
  Project, its source tables, Statements, Building blocks, Saved tables, their Lineage, the
  Project's upkeep and a Conversion of someone else's Hive.
- Intermediate: a menu, each starting from the Intermediate Example project: one job each,
  such as rewriting some partitions, rollups, Keys, quality checks, testing and converting an
  Excel workbook. Each says which Getting started how-tos it needs.

Getting started, how-tos 1 to 9:

1. [Start a Project](../docs/how_to.html#start_a_project)
2. [Add your source tables](../docs/how_to.html#add_your_tables_references)
3. [Build and run a first statement](../docs/how_to.html#build_and_run_a_first_statement)
4. [Count, join and stay safe](../docs/how_to.html#count_join_and_stay_safe)
5. [Share Building blocks](../docs/how_to.html#share_building_blocks)
6. [Save a table](../docs/how_to.html#save_a_table)
7. [Follow lineage](../docs/how_to.html#follow_lineage)
8. [Keep the Project in order](../docs/how_to.html#keep_the_project_in_order)
9. [Convert someone else's Hive](../docs/how_to.html#convert_someone_elses_hive)

Intermediate, how-tos 10 to 35:

10. [Describe a table by hand](../docs/how_to.html#describe_a_table_by_hand)
11. [The latest row of each group, and the top N](../docs/how_to.html#latest_row_of_each_group)
12. [Generate Statements and tables in a loop](../docs/how_to.html#generate_statements_and_references)
13. [Rewrite some partitions](../docs/how_to.html#rewrite_some_partitions)
14. [Look things up as of a day](../docs/how_to.html#look_things_up_as_of_a_day)
15. [Rollups and subtotals](../docs/how_to.html#rollups_and_subtotals)
16. [Check data quality with Statements](../docs/how_to.html#check_data_quality)
17. [Call other Hive functions](../docs/how_to.html#call_other_hive_functions)
18. [Look across rows, then finish in pandas](../docs/how_to.html#look_across_rows)
19. [Review and test a change](../docs/how_to.html#review_and_test_a_change)
20. [Choose how a Saved table is stored](../docs/how_to.html#choose_how_a_saved_table_is_stored)
21. [Keys, checked before each write](../docs/how_to.html#keys)
22. [Semi-, anti- and full joins](../docs/how_to.html#semi_anti_and_full_joins)
23. [Move a Saved table to its own folder](../docs/how_to.html#move_a_saved_table_to_its_own_folder)
24. [Reconcile two tables](../docs/how_to.html#reconcile_two_tables)
25. [Keep reads and joins fast](../docs/how_to.html#keep_reads_and_joins_fast)
26. [Declare a change made in Python](../docs/how_to.html#declare_a_change_made_in_python)
27. [Hand-written Hive with your tables' columns](../docs/how_to.html#hand_written_hive_with_your_table_references)
28. [Upgrade your Project to a new Toolbox version](../docs/how_to.html#upgrade_your_project_to_a_new_toolbox_version)
29. [Follow a Workflow](../docs/how_to.html#follow_a_workflow)
30. [Set your Database settings](../docs/how_to.html#set_your_database_settings)
31. [Schedule a run](../docs/how_to.html#schedule_a_run)
32. [Find what changed a column](../docs/how_to.html#find_what_changed_a_column)
33. [Convert an Excel workbook](../docs/how_to.html#convert_an_excel_workbook)
34. [Load a table's past days](../docs/how_to.html#load_a_history_tables_past_days)
35. [Change and clean up a Saved table](../docs/how_to.html#change_and_clean_up_a_saved_table)

## The Example gallery

The [Example gallery](../docs/examples.html), `docs/examples.html`,
holds every Worked example on one page: its Python and, for each Statement it builds, the Hive
and any result. Open it in your browser.

- It needs nothing else: a box at the top keeps only the examples holding every word you type,
  and Ctrl+F searches it too.
- Besides each docstring's example, it holds the Worked examples that stand on their own: common
  jobs built in steps that each say why, such as building a Saved table or finding rows with no
  match, and Statements that give a wrong number shown beside their fix.
- Each result comes from the Example database or, where that can't run it, is computed in
  pandas.

## Example projects

An Example project is a Project made for the Example database's tables, laid out as yours is:
made by the calls a user makes, then filled in by hand. The
[Example projects](../docs/example_projects.html) page, `docs/example_projects.html`, shows
two, each with its own note, which says how each file was made; its folders; each file; each
notebook's cells with what each gave when run top to bottom; and a link to each table's
Lineage page:

- the starter Example project, on `ops.jobs`, `ops.job_runs` and `ops.run_alerts`: four Saved
  tables, each one Python file in `tables/mart_dev/`, made from the `saved_table` Template.
  `mart_dev.alerts_per_severity` is the Template filled in and nothing else;
  `mart_dev.daily_job_runs` takes its rows from the Building block `runs_per_job`;
  `mart_dev.alerts_per_job` joins each alert to its run; and `mart_dev.team_day` adds up each
  team's day from `mart_dev.daily_job_runs` alone among the Saved tables, with each job's team
  from `ops.jobs`, so it is written after it. Two are promoted to `mart_prod`.
- the intermediate Example project, on `ops.job_events`, `ops.job_owners`, `ops.region_costs`,
  `ops.region_budgets` and `ops.team_notes`: eight Saved tables, among them
  an incremental load, an as-of lookup, a weekly rollup, quality checks, a
  table partitioned by region and written a region at a time, one with no partitions and no Key, a finished Conversion, with the Hive it replaced, and a
  finished Conversion of an Excel workbook, `job_hours.xlsx`, its PivotTable's slicer folded
  into the table; and two Scheduled runs: `weekly_team`, which adds up a week of
  `mart_prod.team_days`, and `daily_team`, which counts each team's day.

The Example database can be read but not written, so on the page `admin/workbench.ipynb` shows
a table's Hive, its rows, its lineage and its export, and a Scheduled run prints each write's
Hive, then stops at a SELECT that reads a table such a write would fill.

The Example projects are for reading: the download holds them as this page, not as folders.
Start a Project of your own with `Project.start()`, as step 1 does.

## Templates

A Template is the shape a new file of yours starts from. They ship inside the Toolbox, and
`Project.start()` copies them into your Project's `admin/templates/`, where they are yours to edit:
each new file is made from your copy.

- `saved_table`: a Saved table's file, its `create`, `preview` and `write` to fill in, which
  `onboarding.add_table("mart_dev.job_teams")` makes in `tables/`.
- `building_block`: a Derived table several tables read, which `project.new_block` makes in
  `building_blocks/`.
- `scheduled_run`: a Scheduled run's notebook, which `project.new_scheduled_run` makes in
  `scheduled_runs/`.

Every word in angle brackets, such as `<SOURCE_TABLE>`, is yours to replace, brackets and all.
`project.check()` names each table's file that still holds one. It doesn't look inside a
Building block: Python stops at one left there, when you or a table's file import the block. If
you delete a Template by mistake, run `Project.start()` again: it adds back what is missing and
writes over nothing.

## Have Copilot write it

`copilot/`, in the download's top folder beside `sqlglot_composer`, holds the Copilot files:
plain text that teaches Microsoft Copilot the Toolbox, so you can ask it in plain words for a
Statement, a table's logic, a Scheduled run or an Excel workbook's Hive.

1. **Pick the file.** Action: read `copilot/00_start_here.txt`, which says which file fits what
   you want to do. Done when you have its name; then step 2.
2. **Give it to Copilot.** Action: open a new chat, and paste the file as your first message. An
   Excel workbook takes several files: attach those its row names. Done when it is sent; then
   step 3.
3. **Ask.** Action: ask in plain words, giving the import line and columns of each table to
   read. Done when Copilot answers; then step 4.
4. **Run its answer.** Action: run what Copilot gives you as you would your own code: the
   Toolbox still refuses what would give a wrong number. Done when it runs.

About the files:

- Each file is at most 9,000 characters, spaces and line breaks included, one message to Copilot;
  `copilot/count_characters.py` counts a copy you edit.
- `copilot/all_in_one/all_copilot_files.txt` holds every file in one document, for reading or
  searching them together, not for Copilot: it is many times the 9,000 characters, so in
  Copilot paste or attach the separate files.
- `copilot/19_metric_request.txt` writes no code: it asks you about a new metric a question at a
  time and ends with a Metric request, plain text for a chatbot that knows your databases to
  define the columns from.

For logic nobody has written down yet, draw it in SQL Builder first, by running `SQLBuilder()`. Or have Copilot
draft a **Formula workbook**, an Excel workbook whose Tables, formulas and queries say how to
work the table out:

1. **Ask for the workbook.** Action: attach `copilot/formula_workbook.xlsx`, an empty one whose
   Steps sheet says how to lay it out, say what the table should hold, and ask Copilot to fill
   it in. No Copilot file is needed for this: the numbered ones turn a finished workbook into
   Hive. Done when you have saved the workbook in your Project's `admin/` folder; then step 2.
2. **Check it by eye.** Action: run `SQLBuilder()` in a notebook cell, and press **Open a saved
   Excel file**. It draws the workbook's steps: choose one at **Step** to see its rows, and fix it
   there. If you changed anything, type a name of its own at **The table you save is called** and
   press **Save as Excel**: step 3 converts the file it names, in `outputs/`. Done when each step does
   what you meant; then step 3.
3. **Convert it.** Action: run `onboarding.convert_workbook("drawing.xlsx", database="ops")`, with the
   workbook's name, as section 9 says, or `outputs/` and its name if you saved it from SQL Builder. Done when its Workbook check says every cell matches.

## Update

Goal: the new Toolbox copied in, and your Project carried to its version.

**Before you replace the Toolbox**, read `admin/project_version.txt` in your Project.

- If the file is missing, blank or holds an invalid version, restore it from a backup of
  this Project and read it again. The last `project.upgrade()` entry in `admin/admin_log.md` names
  the version too. Guessing a version can leave out a step the Project needs.
- If it records a version before 8.10, use the Toolbox 8.10 download and its Update
  instructions first. To get it, open this branch's commit history, open the commit named
  `sqlglot Composer 8.10, exported 2026-11-29 17:37`, and download the files at that commit as a
  zip. Once the file records 8.10, follow the steps below with the newest download.
- If it records 8.10 or later, use the newest download right away. One Upgrade runs every
  step between your Project's version and the new one.

1. **Save your Project.** Action: commit it, or copy its folder. If a scheduler runs your
   Scheduled runs or a table's `.hql`, pause it before you delete the old folder. Done when you have
   the copy and nothing starts a run; then step 2.
2. **Delete the old folder.** Action: delete the `sqlglot_composer` folder. Done when it is gone; then
   step 3.
3. **Copy in the new one.** Action: from the new download, copy in the whole `sqlglot_composer`
   folder. Done when it is there; then step 4.
4. **Restart the kernel.** Action: restart it, since it still holds the old code. Done when it
   has restarted; then step 5.
5. **Bring your Project to the new version.** Action: in a new notebook in the Project's folder, run
   the lines below, then read each `admin/upgrade_<version>.md` it names, in order, and make each
   change under For you to do. Done when every box in each checklist is ticked and
   `project.check()` lists no UPGRADE mark. Then run each Scheduled run once by hand, commit, and
   start the scheduler again.

```python
from sqlglot_composer import Project

project = Project(".")
project.upgrade()
```

   What each step does:

   - If your Project was at 8.10, 8.11 or 8.12, the steps up to 8.13 run first. They rewrite the
     notebooks 9 then archives, and name a line of yours only where it needs you: a patch of
     `json.dumps`, or convert's `overwrite=` given the value True.
   - If your Project was at 8.12, or before, the 8.13 step leaves each Scheduled run you made before as
     it is, and it runs as before: how-to 31 shows how to add the Loop cell to one by hand.
   - If your Project was at 8.13, or before, the 9 step moves it to one file a table:
     - each Table reference and its Table notebook's logic become one file, `tables/<db>/<table>.py`,
       your functions as you wrote them, its `.hql` beside it;
     - `admin/workbench.ipynb` takes the place of the Table notebooks: name any table there, and see its
       Hive, its rows and its lineage;
     - `admin/onboarding.ipynb` takes the place of the Workflow notebooks that brought tables in, and the
       other Workflows are calls on a table or the Project, as The Workflows above lists;
     - `admin/sent.csv` and `admin/admin_log.md` become `admin/log.csv`;
     - each Scheduled run stays at its path and runs as it is. Only its imports of a Table reference
       change, as those files moved, and a name of yours that 9's star import gives too, such as
       `days_between`, is imported again below the star. Commit `admin/log.csv`, where each run adds a
       line for each Statement it sends;
     - each file 9 no longer uses goes to `admin/removed/`, in a folder named for the Upgrade.
       Nothing is deleted.

What an Upgrade does:

- It makes each change that needs no judgement, keeping the file as it was in the folder
  admin/removed/, and marks each one it leaves for you with an `# UPGRADE <version>:` comment at
  the line. `project.check()` lists the marks left. In a Scheduled run it marks nothing: the
  checklist's box names the file and line.
- The 9 step reads each script your tables were converted from again, and lists under For you to do each
  table that doesn't do what its script does, such as adding rows where the script replaces them, and
  each it couldn't check. Each line says what goes wrong and gives the `onboarding.convert(...)` call that
  makes the table again, which carries over your `key=` and Decisions. That mends its code alone: the
  rows it saved stay as they are until they are written again, by the code that call prints. If a
  table is right as it is, add the line `RIGHT_AS_IT_IS = True` to its file.
  `project.check()` lists the rest. Where a script doesn't say the order or a type of a table's columns, one
  line names all such tables, and `project.check(query)`, in admin/workbench.ipynb, asks your warehouse and settles them.
- The 9 step builds each table's Hive from its old files and from its new one. If a line differs, it
  stops, names the table and shows the line. It names each table it couldn't compare.
- If a step fails, it puts the Project's files back as they were.
- It never touches the warehouse, and never moves, renames or deletes a file under `scheduled_runs/`.

How-to:
[Upgrade your Project to a new Toolbox version](../docs/how_to.html#upgrade_your_project_to_a_new_toolbox_version).

When it is imported, the folder checks itself against its `version.txt`, which
names its version and lists each of its files:

- If a file is missing or extra, if `version.txt` is missing or unreadable, or if this Python or
  the library it needs won't work with it, the import stops and says what happened, why it
  matters and the usual fix.
- If a file differs from the download, edited by hand or pasted from another download, the
  import only warns, naming it.

## License

- The Toolbox, its Example projects and its Templates are under the MIT No Attribution
  license, in `LICENSE`.
- Use them, change them, share them or sell them, at work or anywhere else, with no need to say
  where they came from, so you needn't copy `LICENSE` along with the folder.
- They come as they are, with no warranty.

## Cheat sheet

Everything the Toolbox offers, one line each, grouped by the file of `sqlglot_composer` it
lives in.

- Import every name from `sqlglot_composer` itself, never from a file inside it.
- Arithmetic isn't in it: a calculation uses Python's own `+ - * /` on columns, as in
  `job_runs.duration_mins / 60`.
- The star import brings the 127 names listed here before the admin module.
- Three parts of the Toolbox are imported by their own names, since the star import leaves them
  out: `from sqlglot_composer import admin, lineage, onboarding`. `onboarding` brings tables in,
  such as `onboarding.add_table(...)`; `lineage` draws the Project; and `admin` holds the changes
  to your own Saved tables that `change(...)` hasn't got, such as `admin.set_properties(t)`.
- A Project's and a Saved table's own calls, such as `project.check()` and `job_teams.write(execute)`,
  are in `help(Project)` and `help(SavedTable)`.

### `__init__.py`

Write Hive SQL as Python, one clause function per SQL clause.

- `TOOLBOX_VERSION` = `'9.0'` - the feature number, raised only when a big feature lands.
- `VERSION` = `'sqlglot Composer 9.0, exported 2026-12-26 14:15'` - the full text, which also says when this copy was exported.

### `project.py`

Project: a Project on disk, its tables found by their folders and its Decision lines.

- `Project` - A Project on disk: its tables, and the actions that change its files.

### `saved_tables.py`

Table and SavedTable: a table's own file, `tables/<db>/<table>.py`, and what it does.

- `Table` - A Table reference: a table's columns, its partition columns and its key.
- `SavedTable` - A Saved table: a Table whose own file holds the logic that writes it.
- `check_columns` - Stop a converted table's create() and write() until you fill in its columns.
- `script_tag_answers` - Give each Script tag its answer, or the tag itself while it has none.
- `script_tag_function` - Keep a function as a Script tag's answer, to be called on each Run day.

### `tables.py`

Table references: Table, and the functions that read, write and check one.

- `Column` - One column of a table, or a calculation made from columns.
- `first_look` - A first look at a table: all its columns, and 20 of its rows.
- `check_key` - Check that no two rows share a table's key, on the rows where= picks.
- `check_table_reference` - Compare a Table reference with its table as it is now, and list what differs.
- `Verdict` - What check_key(...), check_table_reference(...) or a comparison found, to print.
- `create_table` - The CREATE EXTERNAL TABLE Statement for a Saved table, in a folder of its own.
- `all_columns` - Every column of a Table reference, in its order, for SELECT instead of `*`.

### `clauses.py`

Clause functions: SELECT, FROM, JOIN, WHERE and the rest, assembled by statement(...).

- `SELECT` - The columns and named calculations a Statement returns; takes a list too.
- `SELECT_DISTINCT` - Like SELECT, but each different row comes back once.
- `AS` - Name a calculation, as AS(count_rows(), "runs"), or give a table a second name.
- `FROM` - The table a Statement reads; WHERE must filter a partitioned one's Partitions.
- `JOIN` - Add a second table's columns to the rows its ON= condition matches.
- `LEFT_JOIN` - Like JOIN, but rows with no match are kept, with NULL in the joined columns.
- `CROSS_JOIN` - Pair every row with every row of another table, with no ON=.
- `SEMI_JOIN` - Keep each row another table matches, once, adding none of that table's columns.
- `ANTI_JOIN` - Keep each row with no match in another table, such as the jobs that never ran.
- `FULL_JOIN` - Pair two tables' matching rows, and keep each table's rows with no match.
- `RIGHT_JOIN` - Refused: write LEFT_JOIN with the two tables swapped, which keeps the same rows.
- `WHERE` - Keep only the rows where every condition holds (they are joined with AND).
- `GROUP_BY` - Group rows that share these values, one output row per group.
- `HAVING` - Keep only the groups where every condition holds, tested after GROUP_BY.
- `ORDER_BY` - Sort the result; it needs a LIMIT, as sorting every row is slow, or use pandas.
- `LIMIT` - Return at most n rows.
- `INSERT_OVERWRITE` - Write rows into a Saved table, replacing the Partitions they fill, or all of it.
- `INSERT_INTO` - Add rows to a Saved table or its Partitions, or only the new ones.
- `statement` - Assemble clause functions, in SQL order, into a Statement.
- `Statement` - A query, made by statement(...): to_hive(s) gives its Hive string.
- `Clause` - One clause of a Statement, made by a clause function such as SELECT(...).
- `Named` - A column or calculation with the name it gets in the result, made by AS(...).
- `derived` - Name a Statement so another Statement can read it like a table.

### `stacking.py`

Stacks and subtotals: UNION_ALL and the rest, rollup, cube, grouping_sets and is_total.

- `UNION_ALL` - Stack the rows of Statements one after another, keeping every row.
- `UNION` - Stack the rows of Statements, each different row once.
- `INTERSECT` - Keep the rows every Statement returns, each different row once.
- `EXCEPT` - Keep the first Statement's rows that no other Statement returns, each once.
- `rollup` - Subtotals for GROUP_BY: dropping its columns from the right, to a grand total.
- `cube` - Subtotals for GROUP_BY over every mix of the columns, and a grand total.
- `grouping_sets` - Subtotals for GROUP_BY: the groups of each listed set of columns, in one result.
- `is_total` - A condition true on a subtotal row that totals over every value of the column.
- `Subtotals` - Subtotals for GROUP_BY, made by rollup(...), cube(...) or grouping_sets(...).

### `conditions.py`

Conditions: the tests that go in WHERE, HAVING and JOIN's ON=.

- `equals` - Rows where the column equals the value.
- `not_equals` - Rows where the column differs from the value; rows where it is NULL drop out.
- `is_null` - Rows where the column has no value (NULL).
- `is_not_null` - Rows where the column has a value (is not NULL).
- `at_least` - Rows where the column is greater than or equal to the value (>=).
- `at_most` - Rows where the column is less than or equal to the value (<=).
- `more_than` - Rows where the column is strictly greater than the value (>).
- `less_than` - Rows where the column is strictly less than the value (<).
- `between` - Rows where the column is from low to high, both ends included.
- `last_n_days` - Rows from the n days before today; today itself isn't included.
- `today` - Today's date in UTC, or utc_offset_hours from it.
- `today_in` - Today's date on a named zone's clock, such as "America/Chicago".
- `days_between` - Each day from first_day to last_day, both included, as datetime.dates.
- `as_of` - Used as `with as_of(day):`, today() and today_in() give day inside the block.
- `is_in` - Rows where the column is one of the values in a list.
- `is_not_in` - Rows where the column is none of the values; rows where it is NULL drop out.
- `contains` - Rows where the column contains your text, a % or _ in it matched as % or _.
- `starts_with` - Rows where the column starts with your text, a % or _ in it matched as % or _.
- `any_of` - Rows where at least one of the conditions holds (OR); takes a list too.
- `all_of` - Rows where every one of the conditions holds (AND), for use inside any_of.
- `Condition` - A test on rows, for WHERE, HAVING or ON=: the condition functions give one back.

### `calculations.py`

Calculations: counts and sums, row-level functions, and dates grouped into weeks and months.

- `count_rows` - The number of rows, or of the rows where a condition holds.
- `count_distinct` - The number of different values in a column, leaving out NULL.
- `sum_of` - The total of a column, or of its rows where a condition holds.
- `average_of` - The average of a column that isn't a division, an average or a distinct count.
- `min_of` - The smallest value in a column.
- `max_of` - The largest value in a column.
- `if_else` - One value where a condition holds and another where it doesn't (CASE WHEN).
- `first_match` - The value of the first (condition, value) pair that holds for a row (CASE WHEN).
- `mapped` - A lookup: each row gets the dict's value for its column's value (CASE x WHEN).
- `fill_null` - The column, with a value put in where it is NULL (COALESCE).
- `week_start` - The Monday that starts each date's week, to group days into weeks.
- `month_start` - The first day of each date's month, to group days into months.
- `descending` - Sort by a column from largest to smallest, in ORDER_BY or a Window's ORDER_BY.
- `Ordering` - A column to sort by from largest to smallest, made by descending(...).
- `hive_function` - Call a Hive function the Toolbox doesn't wrap, with your text quoted for you.

### `windows.py`

Windows: a calculation over the rows around each row, such as a running total or a rank.

- `window` - The rows a calculation looks across for each row, passed to it as over=.
- `Window` - The rows a calculation looks across for each row, made by window(...) for over=.
- `row_number` - Number the rows of each group from 1, in ORDER_BY's order.
- `rank` - Rank each row in its group from 1; rows that tie share a rank.
- `dense_rank` - Rank each row in its group from 1; ties share a rank, and the next follows on.
- `ntile` - Which of N nearly equal parts of its group each row falls in, 1 to N, in order.
- `lag` - The column's value on the row before each row in its group, in ORDER_BY's order.
- `lead` - The column's value on the row after each row in its group, in ORDER_BY's order.
- `first_value` - The column's value on the first row of each row's group, in ORDER_BY's order.
- `last_value` - The column's value on the last row of each row's group, in ORDER_BY's order.

### `running.py`

Running: turn a Statement into Hive, send it, and set the load limit on rows.

- `to_hive` - The Hive string for a Statement, ready to send.
- `show_hive` - Print the Hive that runs, ready to paste into another program, and return it.
- `run_query` - Send a Statement's Hive through your query, and give back the rows it reads.
- `run_execute` - Send a Statement's Hive through your execute, which gives back nothing.
- `set_load_limits` - Switch on an automatic LIMIT for every Statement that reads; it starts off.

### `refusals.py`

Guards and Load limits stop a Statement; a Warning shows at the join it's about.

- `GuardRefused` - A Guard stopped a Statement that would silently give a wrong answer.
- `LoadRefused` - A Load limit stopped a Statement that would read or return too much.

### `graph.py`

Lineage: draw where each column comes from, as an HTML page and as Markdown.

- `export_lineage` - Write where each column comes from, as an HTML page and a Markdown twin.

### `python_steps.py`

Python steps: a change you make to rows in Python, declared so Lineage can show it.

- `python_step` - Declare a change you make in Python and save yourself, for Lineage to show.
- `PythonStep` - A change made in Python, saved by you or, given rows=, by a Scheduled run.

### `unchecked.py`

Session settings, Hive written by hand, and the Admin log: Hive sent as you chose it.

- `hive_settings` - The SET lines of Session settings, by name, to send before your Statements.
- `unchecked_hive` - Hive you write by hand, to send when no Toolbox function writes it yet.
- `unchecked_column` - Hive you write by hand for one column that no Toolbox function writes yet.
- `unchecked_condition` - Hive you write by hand for one condition that no Toolbox function writes yet.
- `unchecked_derived` - A Derived table whose SELECT is Hive you write by hand, its columns declared.
- `set_admin_log` - Set where the Admin log goes outside a Project, such as "logs/admin_log.md".
- `SessionSettings` - The SET lines of one or more named sets, made by hive_settings(...).
- `UncheckedStatement` - Hive written by hand, made by unchecked_hive(...).

### `script_tags.py`

Script tags: a <PARM="NAME"/> in Hive someone else wrote, which the program that ran it

- `script_tag` - The value a Script tag stands for, written where the tag stood, as a Column.

### `run_values.py`

Run values: what a Python function gives each time a Statement is built, traced for its

- `hive_date` - A date as Hive writes one, in quotes, for Hive text you write by hand.
- `hivevar` - An answer to a Script tag that the warehouse fills in each time the Hive runs.
- `latest_partition` - The newest value of a partition column, from the warehouse's SHOW PARTITIONS.
- `earliest_partition` - The oldest value of a partition column, from the warehouse's SHOW PARTITIONS.
- `as_day` - The day a value gives, as a datetime.date.
- `run_value` - What a function gives, worked out each time the Statement is built, and traced.
- `tag_text` - The text a Script tag stands for, as its place in a string.

### `project_databases.py`

The Database settings: what admin/databases.py gives your Dev and Prod Databases.

- `database_settings` - The Database settings of your Dev or Prod Database, by its name or a table's.

### `comparisons.py`

Checking a Statement against the original Hive it replaces, such as someone else's .hql.

- `compare_hive` - Compare a Statement's Hive with the original Hive it replaces.
- `compare_with_original` - Compare the rows a Statement gives with those of the original Hive it replaces.

### `logs.py`

Each Run day in a Scheduled run's Run log, and every Run log collated in admin/.

- `run_log` - Record whether each Run day succeeded or failed in run_log.csv.

### `controls.py`

SQL Builder as a cell shows it: a notebook's own controls, ipywidgets', drawn from a

- `SQLBuilder` - Draw a query as steps in a notebook, and save its SQL.

### `upkeep.py`

Keeping reads and joins fast: repair_partitions, compute_statistics and explain.

- `repair_partitions` - The MSCK REPAIR TABLE Statement, which finds a Saved table's Partitions.
- `compute_statistics` - The ANALYZE TABLE Statement, which counts a Saved table's rows again.
- `explain` - The EXPLAIN Statement: Hive's plan for running a Statement, without running it.

### `admin.py`

The admin module: changes to your own Saved tables, written and checked for you.

- `admin.drop_table` - Drop one of your Saved tables: the DROP TABLE IF EXISTS Statement.
- `admin.drop_partitions` - Drop some of a Saved table's Partitions: an ALTER TABLE Statement.
- `admin.add_columns` - Add the new columns of a Saved table's Table reference to the table itself.
- `admin.set_properties` - Set a Saved table's properties as its Table reference gives them.
- `admin.move_to_own_folder` - Move a Saved table to a folder of its own: the move's first two Statements.
- `admin.check_the_copy` - Compare a moving table's rows with its copy's, then give the move's last steps.
- `admin.change_column` - Rename a column of a Saved table, or change its type, or both.
- `admin.set_location` - Point a Saved table with no Partitions at the folder its Table reference names.
- `admin.add_partitions` - Add Partitions to a Saved table's list, each at its own folder, writing no file.
