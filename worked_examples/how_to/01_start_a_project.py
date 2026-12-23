"""Start a Project

For: Getting started

## Goal

Get a Project ready. A Project is your folder at work that holds the Toolbox and your own files
in one fixed layout: warehouse.py, where your own two functions, `query` and `execute`, run Hive
SQL on your warehouse; `tables/`, one Python file for each table you read or write; the Building
blocks your tables share (pieces of code reused across tables); and `admin/`, with a notebook to
add tables from and one to work on them. You install what the Toolbox needs, copy it into the
folder, let `Project.start()` lay the folder out, learn which call makes each file and what you
fill in, and set your connection.

## When you'd use it

- If you are about to write Hive with the Toolbox for your team's tables, start a Project once,
  as the steps below do: every table you add after it lives in the Project, which finds the
  Toolbox and your query and execute.
- If you have done this how-to, go on with the Getting started how-tos after it: each works in
  the Project this one makes, one step at a time.
- If you want to see a Project filled in, read the Starter Example project, much like the one
  those how-tos leave.

## Steps

### 1. Install what the Toolbox needs

Goal: the packages the Toolbox runs on. The Toolbox needs Python 3.11 or newer, pandas, numpy
and sqlglot. Download the Toolbox and extract it; in its top folder, requirements.txt pins each
package to the version it is tested on. Install them from a terminal in that folder, with
`pip install -r requirements.txt`, or from a notebook, with `%pip install -r` followed by the
path to that file.

A package your notebooks already have, such as pandas, needn't be installed again: delete its
line from requirements.txt first, so pip keeps the version you have.

Done when pip says each package is installed. Then step 2.

### 2. Make the Project's folder and copy the Toolbox in

Goal: a folder holding the Toolbox. Make an empty folder for the Project, such as my_project.
The Toolbox is one folder, `sqlglot_composer`: copy it whole from the download into the
Project's folder. Keep your own files beside it, never inside it: to update the Toolbox, you
delete the folder and copy the new one in.

Done when the Project's folder holds `sqlglot_composer`. Then step 3.

### 3. Open a notebook in the Project's folder

Goal: a notebook that finds the Toolbox. Open a notebook in the Project's folder, such as
start.ipynb, for the steps here. Jupyter runs a notebook in the folder it is in, so the
notebook finds `sqlglot_composer` beside it. The folder, the copied Toolbox and this notebook
are the only things of a Project you make by hand: the Toolbox makes the rest.

Done when start.ipynb is open beside `sqlglot_composer`. Then step 4.

### 4. Import the Toolbox's three objects

Goal: the names you work with. One line imports the three objects a Project is made of:

>>> from sqlglot_composer import Project, SavedTable, Table

- `Table` describes a source table, one you read and don't write;
- `SavedTable` describes a table of your own, and holds the logic that writes it;
- `Project` is the folder itself: its tables, and the actions that change its files.

If the import stops instead, its message says what happened, why it matters and the usual fix.
Most often a file is missing, or files from different downloads were mixed in one folder.

Done when the import runs without a message. Then step 5.

### 5. Start the Project

Goal: the Project's layout. `Project.start()` lays out the folder your notebook runs in:

>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
Open admin/onboarding.ipynb to add a source table. In the add_table cell,
fill in connect(...) and the table name, then run that cell.
Open admin/builder.html in your browser without a warehouse connection.
To preview rows, fill in connect(...) in admin/workbench.ipynb.

Then open it, by the path to its folder: `Project(".")` from a notebook in the folder itself, as
here, or `Project("..")` from one in admin/. A new Project has no tables yet:

>>> project = Project(".")
>>> project.tables
[]

Done when it says `Started a Project`, and `project.tables` shows `[]`. Then step 6.

### 6. Know every file of a Project

Goal: know which call makes each file, and what you fill in. Besides the three things you made
by hand, each file of a Project is made by a Project action: a call that changes the Project's
files, and is logged. Here is every file, the call that makes it, and what you fill in:

- `my_project/`, the Project's folder: made by you, in your file explorer.
- `sqlglot_composer/`: copied in by you. You fill in nothing: never edit a file inside it.
- start.ipynb, or any name you like, the notebook you run `Project.start()` from: made by you,
  in Jupyter. Keep it for trying things out, or delete it.
- `warehouse.py`: `Project.start()`. You fill in nothing: each notebook gives it your connection
  with `connect(...)`, in its first code cell, as step 8 shows.
- `tables/<db>/<table>.py`, one file for each table, in a folder named for its Database, the
  group of tables a name such as `ops` in `ops.jobs` names. For a source table,
  onboarding.add_table("ops.jobs", query) writes it from the warehouse, and you add its Key and
  your own names for its columns, as [Add your source tables](#add_your_tables_references)
  shows. For a Saved table, a table your own Statements write,
  onboarding.add_table("mart_dev.job_days") makes it, and you fill in its `<...>` lines, as
  [Save a table](#save_a_table) shows.
- `tables/<db>/<table>.hql`, beside a Saved table's `.py`: the Hive its logic sends, written by
  the table's export(). You fill in nothing: edit the `.py`, then export again.
- `tables/<db>/lineage/`, where each column of a Saved table comes from: the table's
  lineage(). You fill in nothing.
- `tables/<db>/<table>.original.hql`, `<table>.drawing.json` and `<table>.compare.md`, beside a
  converted table: the Hive you gave onboarding.convert(...), its steps for the builder to
  draw, and what onboarding.compare(...) found, as
  [Convert someone else's Hive](#convert_someone_elses_hive) shows. You fill in nothing.
- tables/reference_sheet.csv, every column of every table of the Project:
  `project.refresh_reference_sheet()`. You fill in nothing.
- `building_blocks/<name>.py`, a Building block: `project.new_block("<name>")`. You fill in its
  `<...>` and TODO lines, as [Share Building blocks](#share_building_blocks) shows.
- `building_blocks/prod/<name>.py`, the prod copy of a Building block a promoted table imports:
  the table's promote(). You fill in nothing: change the dev block and promote again.
- `scheduled_runs/<name>/<name>.ipynb`, a Scheduled run, a notebook an outside scheduler runs
  top to bottom: `project.new_scheduled_run("<name>")`. You fill in its connection, what it runs
  and its days, as [Schedule a run](#schedule_a_run) shows. Each run adds to run_log.csv beside
  it.
- admin/onboarding.ipynb, where a table comes into the Project: a cell each to add a table, to
  convert Hive or an Excel workbook, and to compare a converted table with its original:
  `Project.start()`. You fill in the cell you need, and run that one alone.
- admin/workbench.ipynb, where you work on a table day to day: name any table, then run the
  cells that show its Hive, its rows and its lineage, and export it: `Project.start()`. You fill
  in your connection and the table's name.
- admin/builder.html, a page to open in your browser, where you draw a table's logic as shapes
  and see its rows at each step: `Project.start()`. You fill in nothing;
  [Convert an Excel workbook](#convert_an_excel_workbook) draws one.
- admin/databases.py, the settings of your Dev Database, where you build and check tables, and
  your Prod Database, where others read your finished ones: `Project.start()`. You fill in DEV
  and PROD, as [Set your Database settings](#set_your_database_settings) shows.
- admin/run_logs.ipynb, which puts every Scheduled run's log together in admin/run_log.csv:
  `Project.start()`. You fill in nothing.
- admin/log.csv, a line for each Project action and each Statement sent to the warehouse:
  `Project.start()`, then each of them. You fill in nothing.
- admin/project_version.txt, the Toolbox version that last wrote the Project:
  `Project.start()`, then `project.upgrade()`. You fill in nothing.
- `admin/upgrade_<version>.md`, what an Upgrade changed and what it leaves to you:
  `project.upgrade()`, once you copy in a newer Toolbox. You make each change it lists.
- `admin/templates/`, the Templates each new Saved table, Building block and Scheduled run
  starts from: `Project.start()`. Nothing, unless you want your team's own shape.
- `admin/lineage/`, the Project's lineage: lineage_state.csv, what each column of each table
  holds, which each action that changes a table adds to, and the pages
  [Follow lineage](#follow_lineage) draws from it. You fill in nothing.
- `admin/removed/`, what you archive: a table's remove() and `project.remove_block(...)` move
  files here rather than delete them, and an action that would replace a file moves the old one
  here first. To bring a file back, move it back.

`tables/`, `building_blocks/` and `scheduled_runs/` hold nothing of yours yet. A Project action
writes over nothing of yours unless you say so: one that finds a file there already stops, and
says how to answer. The log's first line is `Project.start()`'s own:

>>> import pandas as pd
>>> log = pd.read_csv("admin/log.csv")  # -> DataFrame
>>> print(log["kind"][0], "-", log["what"][0])
action - start: made admin/, tables/, building_blocks/, scheduled_runs/, admin/removed/, admin/lineage/, admin/templates/, tables/__init__.py, admin/databases.py, warehouse.py, admin/project_version.txt, admin/templates/saved_table.py, admin/templates/building_block.py, admin/templates/scheduled_run.py, admin/builder.html, admin/workbench.ipynb, admin/onboarding.ipynb, admin/run_logs.ipynb and admin/log.csv

Done when the log's first line starts action - start. Then step 7.

### 7. Read the warehouse.py start wrote

Goal: know how the Toolbox reaches your warehouse. The Toolbox never connects to anything
itself. It writes Hive as text, and hands that text to a function in warehouse.py, which hands
it to your connection to the warehouse. Your team's library most likely gives you a connection
with two calls: one that gives back rows, as a SELECT does, and one that gives back nothing, as
a statement that changes a table does, such as a write or a CREATE TABLE. So warehouse.py holds
`connect`, which takes your connection, and two functions over it:

- `query` runs Hive through your connection's `query`, and gives back its rows as a pandas
  DataFrame;
- `execute` runs Hive through your connection's `execute`, and gives back nothing.

You pick which one sends each Statement, a query the Toolbox builds, by the Toolbox function
you call, as [Build and run a first statement](#build_and_run_a_first_statement) shows.

>>> from pathlib import Path
>>> print(Path("warehouse.py").read_text(encoding="utf-8"))
\"\"\"warehouse - connect, which takes your connection, and its two calls.
...
def connect(connection: object) -> None:
    \"\"\"Set the connection query and execute pass each Hive string to, such as connect(conn),
    where conn is your team's connection: an object with a query(sql) and an execute(sql).\"\"\"
...
def query(hive: str) -> pd.DataFrame:
    \"\"\"Run a Hive string that gives back rows, and give them back as a pandas
        DataFrame.\"\"\"
    _check_connected("query")
    return _connection.query(hive)
<BLANKLINE>
<BLANKLINE>
def execute(hive: str) -> None:
    \"\"\"Run a Hive string that changes something, such as a write, and give back
        nothing.\"\"\"
    _check_connected("execute")
    _connection.execute(hive)
...

Among the lines the `...` above leaves out, `_check_connected` refuses a call made before the
notebook connected, and `connect` refuses an object with no `query` or no `execute`. Neither
names a connection: each notebook gives warehouse.py its own, as step 8 shows.

Done when warehouse.py shows `connect` and the two functions. Then step 8.

### 8. Connect each notebook

Goal: `query` and `execute` that reach your warehouse. Each notebook runs on its own, in a
Python of its own, so each gives warehouse.py its connection at its top: a connection one
notebook gave isn't another's. The workbench, and each cell of the onboarding notebook that
reaches the warehouse, holds the line for it under its `from warehouse import` line:

    # connect(your_connection)

At work, write your team's connection in that line, and delete its `#`. Your connection can be
anything with the two calls: a module, or the object your team's library connects you with. Here
`my_api` and its connect call are made-up names for yours:

    import my_api  # your team's library

    connect(my_api.connect())  # its query gives back a DataFrame; its execute runs a change

If your team keeps its connection in a file outside the Project, such as team_connection.py in
a folder C:/work/connections, write these lines in place of the line
`# connect(your_connection)`: they put that folder on Python's path, then import it, the cell
having imported sys already.

    sys.path.append("C:/work/connections")  # the folder team_connection.py is in
    from team_connection import conn
    connect(conn)

Until a notebook connects, `query` and `execute` refuse, naming the line to fill in. Here, in
start.ipynb, nothing has connected yet:

>>> from warehouse import connect, query, execute
>>> query("SELECT 1 AS one")
Traceback (most recent call last):
...
RuntimeError:
  What happened:  No connection: call connect(...) first. query(...) was called before this
                  notebook gave warehouse.py its connection.
...

This page connects to the Example database, nine made-up tables the how-tos run on, so every
how-to shows what it gives before you touch a real table. It doesn't ship with the Toolbox:
here `conn` is its connection, given to the page before its steps run, and in your own
notebook `conn` is your team's, as above. Its query runs Hive on its nine tables, each shown
under a how-to's title with its columns and first rows, and its execute prints the first line
of the Hive and changes nothing, since the Example database can't be written to:

>>> connect(conn)

That is all, when your connection's `query` gives back a pandas DataFrame whose columns are
named as the SELECT names them, and its `execute` runs Hive that changes something. Whatever
your connection's `execute` gives back, `execute` drops it. In this page, `query` and `execute`
are always the two functions in warehouse.py, which pass each Hive string to the connection
`connect` was given.

If your connection gives rows some other way, as each row a dict or a tuple, change `query` in
warehouse.py to turn them into a DataFrame. `_connection` there is the connection `connect` was
given. A dict, such as `{"run_id": 97, "job_id": 3}`, gives its column names from its keys:

    def query(hive: str) -> pd.DataFrame:
        _check_connected("query")
        return pd.DataFrame(_connection.query(hive))

A database cursor gives each row as a tuple, and the column names apart, in
`cursor.description`. Pass those names on, rather than typing them yourself, since each
Statement has its own columns:

    def query(hive: str) -> pd.DataFrame:
        _check_connected("query")
        cursor = _connection.cursor()  # your connection's cursor, from its database library
        cursor.execute(hive)
        names = [column[0] for column in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=names)


    def execute(hive: str) -> None:
        _check_connected("execute")
        _connection.cursor().execute(hive)  # the same connection: nothing comes back to read

`connect` refuses a connection with a `cursor` and no `query`, since it checks for the two
calls: change the names it checks for, `("query", "execute")`, to `("cursor",)`.

`hive: str`, `-> pd.DataFrame` and `-> None` are type hints: they say a Hive string goes in,
and that a DataFrame comes out of `query` and nothing out of `execute`. Python doesn't check
them.

Both functions use the one connection. Most connections keep one session, so a Session setting,
a Hive SET line that holds for the rest of the session, sent through `execute` holds for what is
sent after it, through either function; if yours opens a new session for each call, keep one
open yourself. And let each raise when the warehouse reports a failure. If your connection
gives back an error rather than raising one, raise it yourself, such as
`raise RuntimeError(answer.error)`: the Toolbox knows a step failed only when your connection
raises.

Done when `connect(conn)` runs without an error, and at work each notebook's
`connect(...)` line holds your connection. Then step 9.

### 9. Try your query

Goal: proof that `query` gives back rows. Every notebook of the Project imports the two from
warehouse.py, once it has connected, as step 8 did.

Try it on Hive that reads no table. A working query gives back a pandas DataFrame, one column
for each name after SELECT:

>>> one = query("SELECT 1 AS one")  # -> DataFrame
>>> one
   one
0    1

From [Build and run a first statement](#build_and_run_a_first_statement) on, the Toolbox writes
the Hive for you, and run_query hands it to your query.

Done when `one` shows a column named one holding 1. Then step 10.

### 10. See how a notebook in admin/ finds the Project

Goal: know why each notebook the Toolbox writes starts as it does. Python looks for what a
notebook imports in the folder the notebook runs in, so a notebook in the Project's folder finds
`sqlglot_composer`, warehouse.py and `tables/` there. The workbench is one folder down, in
`admin/`, so its first code cell starts with three lines, two imports and one that puts the
Project's folder on Python's list of places to look. Its comment about your connection is left
out here:

    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project: one up from admin/

    from sqlglot_composer import Project
    from warehouse import connect, query

    # connect(your_connection)

    project = Project("..")

`pathlib.Path.cwd()` is the folder the notebook runs in, and `.parent` the folder above it: the
Project's. A Scheduled run is two folders down, in `scheduled_runs/<name>/`, so it has
`.parents[1]` in its place. The line `# connect(your_connection)` is the one step 8 has you fill
in, in each notebook, and `Project("..")` opens the Project one folder up.

Done when you can say which line puts the Project's folder on Python's list. Then check it
worked, below.

## Check it worked

The Project's folders are there, and `project.check()`, which names whatever waits on you in the
Project, finds nothing to do:

>>> sorted(path.name for path in Path(".").iterdir() if path.is_dir())
['admin', 'building_blocks', 'scheduled_runs', 'tables']

In your own Project the list holds `sqlglot_composer` too, the Toolbox you copied in, and
`__pycache__/`, where Python keeps warehouse.py ready to import once a notebook has imported it;
this page's folder has neither.

>>> project.check()
Nothing to do: 0 tables checked.

Your query gives back a pandas DataFrame, with the column named as the Hive names it:

>>> isinstance(one, pd.DataFrame)
True
>>> list(one.columns)
['one']

Before you go on, check that:

- the Project's folder holds admin, building_blocks, scheduled_runs and tables;
- `project.check()` says `Nothing to do`;
- `query("SELECT 1 AS one")` gives back a DataFrame whose one column is named one.

## Common mistakes

### A query that gives back the wrong thing

Many APIs give each row as a tuple, without the column names. A query that hands those rows to
`pd.DataFrame` without the names gives back a DataFrame whose columns are numbered 0, 1 and 2.
This page has no API, so a stand-in plays yours here, giving each row as a tuple:

>>> def query_api(hive: str) -> list[tuple[object, ...]]:
...     answer = query(hive)
...     return [tuple(row) for row in answer.itertuples(index=False)]
>>> def query_without_column_names(hive: str) -> pd.DataFrame:
...     return pd.DataFrame(query_api(hive))
>>> query_without_column_names("SELECT 1 AS one, 2 AS two, 3 AS three")
   0  1  2
0  1  2  3

Nothing stops it, but no column has its name: reading one by name, such as `"one"`, stops
with a `KeyError`. Pass `pd.DataFrame` the column names your connection gives, as step 8, Set
your connection, shows. A query that gives back the rows as a plain list, without
`pd.DataFrame`, is refused the first time run_query gets them back.

### Starting the Project again

`Project.start()` run again in the Project's folder writes over nothing. It adds only what
start() makes and the Project lacks, such as an admin notebook deleted by mistake, and says so:

>>> Project.start()
This folder is a Project already, and lacks nothing start() makes.

Run it in a folder inside the Project, such as `tables/`, and it refuses, so no Project is ever
started inside another. To work on the Project, open a notebook in it: there is nothing to
start again.

### Opening a folder that isn't the Project's

`Project(...)` takes the path to the Project's folder, from the folder your notebook is in.
Given another folder, `project.check()` says so:

>>> Project("tables").check()
tables/ isn't a Project's folder, as it has no tables/ in it, so nothing was checked. Give
    Project(...) the folder that holds admin/ and tables/: from a notebook in admin/, that is
    Project("..").

From a notebook in the Project's own folder write `Project(".")`, and from one in admin/
`Project("..")`.

## Next

- Add the tables you read, one file each: [Add your source tables](#add_your_tables_references).
- Build a Statement on one of them, read its Hive and run it:
  [Build and run a first statement](#build_and_run_a_first_statement).
- See a Project filled in: the Starter Example project, on the download's Example projects
  page, is much like the Project the Getting started how-tos build; the page says how the two
  differ.
"""  # noqa: E501 - what a step prints or writes, shown as it is
