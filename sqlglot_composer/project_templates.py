"""The Templates project.start() copies into a Project's admin/templates/, each as its text.

A Template is a file with placeholders written <LIKE_THIS>. project.new_table fills in <DB>,
<TABLE> and <NAME> (the database, the table, and the two joined by two underscores, such as
mart__daily_job_runs), and project.new_block fills in <BLOCK>, the Building block's name, such
as runs_per_job; every other placeholder is yours to fill in, and Python stops at the
first one left in, so a half-filled file can't run. Each Template's first lines list its
placeholders, with an example of each.

A Table notebook's Template is a .py file whose cells start with a "# %%" line, or
"# %% [markdown]" for a text cell, whose lines each start with "# ". Every one has the same
six code cells: 1 the Project and your query, connected by connect(...), 2 the logic, 3 try it,
4 its lineage, 5 its Hive, in <NAME>.hql beside the notebook, 6 its rows in the Reference
sheet; they differ in the logic, which defines write(), the function that writes the table.
The copies in admin/templates/ are yours: edit one, or add your own beside them, and the next
project.new_table(...) uses it.
Editing a Template changes only the notebooks made after.
"""

from __future__ import annotations

from .schedule.template import DAYS, LOOP, SCHEDULED_RUN_9

# The line of a notebook's setup cell the user fills in with their connection: each notebook
# runs on its own, so each gives warehouse.py its connection at its top (Toolbox 8.6). The
# Example projects, on dev, fill it in with dev's Example database.
CONNECT_PLACEHOLDER = "# connect(your_connection)"
# What a notebook's setup cell holds under its import from warehouse, in every notebook the
# Toolbox writes that reaches the warehouse: the comment, then the line to fill in. Each line
# of code it offers starts at its #, so one whose # is deleted runs as it is, with no indent
# for Python to refuse (the beginner reader of W11's fixes, 2026-11-28).
CONNECT_LINES = f'''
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
{CONNECT_PLACEHOLDER}'''

# The code cells every Table notebook Template ends with, after its try-it cell: its lineage,
# its Hive in a file beside it, and its rows in the Reference sheet.
_LAST_CELLS = '''
# %%
# 4. Lineage: a new pair in lineage/, named by the time and this table, beside the ones before
export_lineage(write())

# %%
# 5. Its Hive: <NAME>.hql beside this notebook, from the logic as last saved, then the
#    Project's Lineage state recorded: run it after each change to the logic
export_hive()

# %%
# 6. The Reference sheet: this table's rows, from references/<NAME>.py
project.refresh_reference_sheet("<DB>.<TABLE>")
'''

# The text cell of every Table notebook Template, after its list of placeholders: its Terms
# and its steps up to the one that writes its Table reference, which `saves` goes on.
_TERMS_AND_FIRST_STEPS = '''\
#
# ## Terms
#
# - **Logic**: the code cell that starts `# logic`, cell 2. It only imports and defines, so
#   `project.load("<DB>.<TABLE>")` can run it from anywhere else, for lineage across your
#   tables and for `admin/run_tables.ipynb`, which sends its `write()`.
# - **Table reference**: `references/<NAME>.py`, the script describing this table: its
#   columns and their types, its Partitions and its Key.
# - **Partition**: the rows of a table that share one value of each column it is partitioned
#   by.
# - **Key**: the columns whose values name exactly one row of the table.
# - **Decision**: one thing about this table that only you decide, such as its location; its
#   Table reference says whether it is made.
#
# ## Steps
#
# 1. **Fill in each `<...>`.** Goal: logic that runs. Action: type over each one listed above,
#    in the code cells. Done when no code cell holds a `<...>`; then step 2.
# 2. **Save the notebook.** Goal: the logic its Table reference is written from. Action: save
#    it. Done when it is saved; then step 3.
# 3. **Write its Table reference.** Goal: a Table reference written from the logic. Action:
#    run `project.reference_from_logic("<DB>.<TABLE>")`, a new_table Workflow step, which
#    writes `references/<NAME>.py` from the logic, for you to answer.'''
# Its steps after `saves`, and the start of what it says of this table, which `about` goes on.
_LAST_STEPS = '''\
#    Done when `references/<NAME>.py` lists those columns; then step 4.
# 4. **Answer its Decisions.** Goal: each Decision made. Action: answer each open Decision its
#    Table reference leaves, such as its location, in the new_table Workflow's decisions
#    cell. Done when its Table reference leaves no Decision open; then step 5.
# 5. **Say what one row is.** Goal: a reader knows what the table holds. Action: write one
#    line saying what one row of <DB>.<TABLE> is, in place of the TODO line below. Done when
#    no TODO line is left in this cell; then step 6.
# 6. **Run the cells.** Goal: the logic tried, its lineage and Hive written, and its rows in
#    the Reference sheet. Action: run the code cells top to bottom, once its Table reference
#    is written from the logic. Done when each runs with no error, and cell 3 shows the rows
#    `preview()` gives.
#
# ## This table
#
# TODO: say in one line what one row of <DB>.<TABLE> is.
#'''
# Its last lines: what each code cell is for, and its Self-check.
_CODE_CELLS_AND_SELF_CHECK = '''\
#
# ## The code cells
#
# - 1: the Project, your connection, connected with `connect(...)`, and your query.
# - 2: the logic, which starts `# logic`.
# - 3: try it.
# - 4: its lineage.
# - 5: its Hive, in <NAME>.hql.
# - 6: its rows in the Reference sheet.
#
# ## Self-check
#
# - No code cell holds a `<...>`.
# - `references/<NAME>.py` lists the columns `write()` saves, and leaves no Decision open.
# - One line above says what one row is, and no TODO line is left.
# - Each code cell runs top to bottom with no error.'''


def _notebook(name: str, about: str, saves: str, fill_in: str, logic: str, try_it: str
              ) -> str:
    """A Table notebook's Template: its text cell, then its six code cells, the logic and the
    try-it cell its own, the others the same in every Template. `fill_in` lists each
    placeholder of the notebook with an example, first; `saves` says what the table's Table
    reference lists, indented as a line of its text cell's step 3."""
    # The call that made the notebook: new_table's own Template needs no template=.
    call = ('"<DB>.<TABLE>"' if name == "saved_table"
            else f'"<DB>.<TABLE>", template="{name}"')
    return f'''# %% [markdown]
# # <DB>.<TABLE>
#
# Fill in every `<...>` in the code cells below, brackets and all: the notebook won't run with
# one left. They are:
{fill_in}
{_TERMS_AND_FIRST_STEPS}
{saves}
{_LAST_STEPS}
{about}
#
# Made by `project.new_table({call})` from
# `admin/templates/{name}.py`, which filled in the database, the table and its file's name,
# <NAME>.
{_CODE_CELLS_AND_SELF_CHECK}

# %%
# 1. The Project and your query
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

from sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive
from warehouse import connect, query
{CONNECT_LINES}

# %%
{logic}
# %%
# 3. Try it: the Hive of each step, then the rows
{try_it}
{_LAST_CELLS}'''


# What every Table notebook Template says of READS, the rows its write() reads.
_READS_FILL_IN = '''\
#   - `<READS>`: which of its rows write() reads, as a condition on it, such as
#     `equals(job_runs.dt, "2026-09-24")` or `equals(region_costs.region, "eu")`. On a
#     partitioned table, it must filter one of its partition columns. A table that isn't
#     partitioned can be read whole: delete the line `READS = <READS>` and each line
#     `WHERE(READS),` instead;'''
# What every Table notebook Template says of a partition column it writes, or doesn't.
_PARTITION_FILL_IN = '''\
#   - `<PARTITION_COLUMN>`: the column of the table it reads that fills this table's partition
#     column, such as `dt` or `region`. If this table isn't partitioned, delete the two lines
#     of rows() naming `<PARTITION_COLUMN>`, and write `PARTITIONED_BY = []`, instead.'''
# The comment above READS in every logic cell.
_READS_COMMENT = '''\
# The rows write() reads: change it to write others. A condition that calls something other
# than equals, such as between or is_in, needs it added to the import above.'''
# What quality_checks says of READS and of the partition column, and above READS: the same,
# for the rows it checks. Written out in full, so a rewording of one can't miss the other.
_CHECKED_READS_FILL_IN = '''\
#   - `<READS>`: which of its rows are checked, as a condition on it, such as
#     `equals(job_runs.dt, "2026-09-24")` or `equals(region_costs.region, "eu")`. On a
#     partitioned table, it must filter one of its partition columns. A table that isn't
#     partitioned can be read whole: delete the line `READS = <READS>` and each line
#     `WHERE(READS),` instead;'''
_CHECKED_PARTITION_FILL_IN = '''\
#   - `<PARTITION_COLUMN>`: the column of the table checked that fills this table's partition
#     column, such as `dt` or `region`. If this table isn't partitioned, delete the two lines
#     of rows() naming `<PARTITION_COLUMN>`, and write `PARTITIONED_BY = []`, instead.'''
_CHECKED_READS_COMMENT = '''\
# The rows checked: change it to check others. A condition that calls something other
# than equals, such as between or is_in, needs it added to the import above.'''

SAVED_TABLE = _notebook(
    "saved_table",
    about='''\
# A Saved table worked out from a table it reads: a count per group of the rows READS picks.
# It is partitioned as PARTITIONED_BY says, or not at all.''',
    saves='''\
#    It lists the columns write() saves, in the order its SELECT gives them: here
#    <GROUP_COLUMN>, typed as the table read types it, then <COUNT_NAME>, a count, "bigint",
#    and last its partition column, if it has one, as PARTITIONED_BY names it. Its Key,
#    proposed from the logic, is the column each row is for, and the partition column if it
#    has one, such as key=["job_id", "region"].''',
    fill_in='''\
#   - `<SOURCE_NAME>` and `<SOURCE_TABLE>`: the table it reads, by its file in references/ and
#     its name there, such as `ops__job_runs` and `job_runs`;
''' + _READS_FILL_IN + '''
#   - `<GROUP_COLUMN>`: the column each row is for, such as `job_id`;
#   - `<COUNT_NAME>`: the name of the count it saves, in quotes, such as `"runs"`;
''' + _PARTITION_FILL_IN,
    logic=f'''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, count_rows,
    create_table, equals, statement,
)
from references.<NAME> import <TABLE>  # this table's own Table reference
# each table it reads, such as: from references.ops__job_runs import job_runs
from references.<SOURCE_NAME> import <SOURCE_TABLE>

{_READS_COMMENT}
READS = <READS>

# This table's partition columns, in the order its SELECT gives them, last: [] for none.
PARTITIONED_BY = ["<PARTITION_COLUMN>"]


def create() -> Statement:
    """Step 1: create <DB>.<TABLE> from its Table reference, if it isn't there yet."""
    return create_table(<TABLE>, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share, so the two can never disagree: a count per group
    of the rows READS picks.

    A partitioned table's partition columns come last in SELECT, in its Table reference's
    order, named as it names them: INSERT_OVERWRITE fills each Partition from the rows' own
    values, and replaces only the Partitions they fill. They stay in GROUP_BY too, so each
    Partition's rows stay apart.
    """
    return [
        SELECT(
            <SOURCE_TABLE>.<GROUP_COLUMN>,  # what each row is for
            AS(count_rows(), <COUNT_NAME>),
            <SOURCE_TABLE>.<PARTITION_COLUMN>,  # this table's partition column, last
        ),
        FROM(<SOURCE_TABLE>),
        WHERE(READS),
        GROUP_BY(
            <SOURCE_TABLE>.<GROUP_COLUMN>,
            <SOURCE_TABLE>.<PARTITION_COLUMN>,  # kept, so each Partition's rows stay apart
        ),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the Partitions they fill, or the whole table if it
    isn't partitioned: sent twice, it leaves the same rows, not twice as many."""
    return statement(INSERT_OVERWRITE(<TABLE>), *rows())
''',
    try_it='''show_hive([create(), write()])
run_query(preview(), query)''',
)

QUALITY_CHECKS = _notebook(
    "quality_checks",
    about='''\
# Quality checks on a table you read. The row count of each of its Partitions READS picks is
# saved, so you can read them side by side and see one that looks too small; and checks run on
# the same rows: repeated_keys looks for a key with more than one row, and null_counts counts
# NULLs.''',
    saves='''\
#    It lists one column, "row_count", a count, "bigint", then the partition column counted,
#    typed as the table checked types it, as PARTITIONED_BY names it. Its Key, proposed from
#    the logic, is that partition column: one row per Partition counted.''',
    fill_in='''\
#   - `<CHECKED_NAME>` and `<CHECKED>`: the table checked, by its file in references/ and
#     its name there, such as `ops__job_events` and `job_events`;
''' + _CHECKED_READS_FILL_IN + '''
#   - `<KEY_COLUMN>`: the column that picks out one row, such as `event_id`;
''' + _CHECKED_PARTITION_FILL_IN,
    logic=f'''# logic
# 2. The logic: imports, the rows it checks, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, HAVING, INSERT_OVERWRITE, SELECT, WHERE, Clause, Column,
    Statement, all_columns, count_rows, create_table, equals, is_null, more_than, statement,
)
from references.<NAME> import <TABLE>  # this table's own Table reference, of row counts
# the table checked, such as: from references.ops__job_events import job_events
from references.<CHECKED_NAME> import <CHECKED>

{_CHECKED_READS_COMMENT}
READS = <READS>

# This table's partition columns, in the order its SELECT gives them, last: [] for none.
PARTITIONED_BY = ["<PARTITION_COLUMN>"]


def create() -> Statement:
    """Step 1: create <DB>.<TABLE> from its Table reference, if it isn't there yet."""
    return create_table(<TABLE>, may_exist=True)


def rows() -> list[Clause]:
    """The row count of each Partition READS picks: the clauses preview and write share. The
    partition column comes last in SELECT, so INSERT_OVERWRITE writes each count into the
    Partition of the same value, replacing only those."""
    return [
        SELECT(
            AS(count_rows(), "row_count"),
            <CHECKED>.<PARTITION_COLUMN>,  # the Partition counted: this table's partition \
column
        ),
        FROM(<CHECKED>),
        WHERE(READS),
        GROUP_BY(<CHECKED>.<PARTITION_COLUMN>),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the row counts, replacing the Partitions they fill."""
    return statement(INSERT_OVERWRITE(<TABLE>), *rows())


def repeated_keys() -> Statement:
    """Each key that picks out more than one of the rows READS picks: it should find no
    rows."""
    return statement(
        SELECT(<CHECKED>.<KEY_COLUMN>, AS(count_rows(), "times_seen")),
        FROM(<CHECKED>),
        WHERE(READS),
        GROUP_BY(<CHECKED>.<KEY_COLUMN>),
        HAVING(more_than(count_rows(), 1)),  # tested once the rows of each key are counted
    )


def column_name(column: Column) -> str:
    """A column's own name: a column prints as its table and its name, such as
    job_events.minutes, and this keeps the part after the dot."""
    return str(column).split(".")[-1]


def null_counts() -> Statement:
    """How many of the rows READS picks hold NULL in each column, as one row: null_minutes
    counts the rows whose minutes is NULL, and so on."""
    counts = [AS(count_rows(where=is_null(column)), f"null_{{column_name(column)}}")
              for column in all_columns(<CHECKED>)]
    return statement(
        SELECT(*counts),
        FROM(<CHECKED>),
        WHERE(READS),
    )
''',
    try_it='''show_hive([create(), write()])
run_query(preview(), query)
run_query(repeated_keys(), query)  # should have no rows
run_query(null_counts(), query)''',
)

SAVED_TABLE_REFERENCE = '''"""<DB>.<TABLE> - TODO: say in one line what one row is.

project.reference_from_logic("<DB>.<TABLE>") writes this file again from the table's logic,
filling in what is left. They are:
    <COLUMNS>: the columns write() saves and their types, from its logic's preview().

Why: TODO: who reads this table, and why it is saved rather than worked out each time.

project.new_table wrote this file from admin/templates/saved_table_reference.py, to stand in
until the table's logic is written: then project.reference_from_logic writes it again, its
columns and types from preview(), its partition columns from PARTITIONED_BY, and the Key its
query makes. A Saved table doesn't exist until its notebook's create() makes it from this
file, so nothing can be asked of it: its logic says what it holds.
"""

from sqlglot_composer import Table

<TABLE> = Table(
    "<DB>.<TABLE>",
    columns={"<COLUMNS>": "string"},  # project.reference_from_logic writes them, from the logic
    location=None,  # TODO: its own folder, such as "/data/your_team/<DB>.db/<TABLE>"
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.<NAME> import <TABLE>, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = <TABLE>.<column>
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(<TABLE>.<column>, <value>)
'''

_BLOCK_ABOUT = '''"""<BLOCK> - TODO: say in one line what one row of it is.

Fill in every <...> in the code below this text, brackets and all: Python stops at one left
in. They are:
    <SOURCE_NAME> and <SOURCE_TABLE>: the table it reads, by its file in references/ and its
        name there, such as ops__job_runs and job_runs.
    <GROUP_COLUMN>: the column each row is for, such as job_id.
    <NUMBER_COLUMN>: a column of numbers to add up, such as duration_mins.
    <TOTAL_NAME>: the name of what it adds up to, in quotes, such as "minutes".

Why: TODO: which tables' notebooks read it, so they can never work it out two ways.

project.new_block("<BLOCK>") wrote this file from admin/templates/building_block.py. A
Building block is a piece several notebooks share; this one is a Derived table, a Statement
given a name, which each Statement reading it writes at its top, as WITH <BLOCK> AS (...). In a
notebook's logic cell, import it, and read it like a table, given the rows it reads, such
as READS, the condition at the top of a saved_table notebook's logic cell:

    from building_blocks.<BLOCK> import <BLOCK>


    def preview() -> Statement:
        per_group = <BLOCK>(READS)
        return statement(SELECT(per_group.<GROUP_COLUMN>, per_group.row_count),
                         FROM(per_group))
"""
'''

_BLOCK_IMPORTS = '''
from sqlglot_composer import (
    AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, count_rows, derived, statement,
    sum_of,
)
'''

_BLOCK_FUNCTION = '''

def <BLOCK>(reads: Condition) -> Table:  # named as its file is
    """One row per group of the rows `reads` picks: its rows, and its total.

    `reads` is a condition on the table it reads, such as equals(job_runs.dt, "2026-09-24").
    On a partitioned table, it must filter one of its partition columns.
    """
    return derived(
        "<BLOCK>",  # the name the Hive gives it, the same as its file's
        statement(
            SELECT(
                <SOURCE_TABLE>.<GROUP_COLUMN>,  # what each row is for
                # to keep each Partition's rows apart, add its partition column here and in
                # GROUP_BY, such as job_runs.dt
                AS(count_rows(), "row_count"),
                # add a line like the next for each number to add up
                AS(sum_of(<SOURCE_TABLE>.<NUMBER_COLUMN>), <TOTAL_NAME>),
            ),
            FROM(<SOURCE_TABLE>),
            WHERE(reads),
            GROUP_BY(<SOURCE_TABLE>.<GROUP_COLUMN>),
        ),
    )
'''

BUILDING_BLOCK = (
    _BLOCK_ABOUT + _BLOCK_IMPORTS
    + "from references.<SOURCE_NAME> import <SOURCE_TABLE>  # the Table reference it reads\n"
    + _BLOCK_FUNCTION
)

# A Scheduled run's notebook, which project.new_scheduled_run makes in scheduled_runs/<NAME>/
# (Toolbox 8.6): its cells top to bottom, the parameters cell first, which write_notebook tags
# parameters, as papermill finds it.
SCHEDULED_RUN = '''# %% [markdown]
# # Scheduled run: <NAME>
#
# Fill in every `<...>` in the code cells below, brackets and all: the notebook won't run with
# one left. They are:
#   - `<RESULT_NAME>`: the name a Statement goes by in the build, in quotes, such as
#     `"week_totals"`;
#   - `<SAVED_TABLE>`: a Saved table whose Table notebook's logic it uses, such as
#     `mart.team_days`;
#   - `<LOGIC_FUNCTION>`: the function of that logic it calls, with what it takes, such as
#     `week_totals(FIRST_DAY, LAST_DAY)`, two parameters, or `write()`.
#
# Follow the steps in order, as written.
#
# ## Terms
#
# - **Scheduled run**: this notebook, which an outside scheduler runs top to bottom: the Days
#   cell says which days it runs, and the Loop cell builds and sends its Statements once for
#   each of them.
# - **Run day**: one day the loop runs, as of that day: `today()`, `today_in(...)` and each
#   Run value built on them give it, so a Statement built on them writes that day's
#   Partitions. A Run value that reads a table, such as its latest Partition, gives the same
#   on every Run day.
# - **Run log**: `run_log.csv`, beside this notebook: a line for each Run day each run ran,
#   ok or failed, and the error of a day that failed. `admin/run_logs.ipynb` collates every
#   Scheduled run's Run log into one.
# - **Parameter**: a value the scheduler passes in, one of the names in the `# parameters`
#   cell, read by its type hint: `"2026-11-01"` given for a `datetime.date` is that date.
# - **Run value**: what a Python function gives each time a Statement is built, such as the
#   latest Partition of a table; `run_values=` gives one a value of yours for this run.
#
# ## Steps
#
# 1. **Name the parameters.** Goal: each value the scheduler passes in. Action: write each in
#    the `# parameters` cell as a name, its type hint and its default, such as
#    `RUN_DATE: datetime.date | None = None`; keep `START_FROM`. Done when each has a hint;
#    then step 2.
# 2. **Connect.** Goal: this run's account. Action: in the setup cell, write your connection
#    in the `connect(...)` line and delete its `#`. Done when the setup cell runs; then step 3.
# 3. **Name the Statements.** Goal: what this run sends. Action: write each in the dict
#    `statements()` gives, in the `# scheduled` cell, by name. If it is a Table notebook's
#    logic, load it: `project.load("mart.team_days").week_totals(FIRST_DAY, LAST_DAY)`. If
#    it is your own, compose it there, with `statement(...)`. Done when each is named; then
#    step 4.
# 4. **Set the days.** Goal: the Run days the loop runs. Action: in the Days cell, write
#    where they start and end. If this is the first run, catch up: give a wide range, write
#    `first_day = earliest_partition(job_events.dt, query)`, the oldest Partition of the
#    table the days start from, with its Table reference imported in the `# scheduled` cell,
#    such as `from references.ops__job_events import job_events`; `last_day` stays today. Once
#    caught up, run daily: keep `first_day = last_day`, as written, so each run runs today
#    alone. Done when `days` lists the days to run; then step 5.
# 5. **Run.** Goal: each Run day built and sent. Action: run the Loop cell, or have the
#    scheduler run the notebook. If a table it would write is written elsewhere, name it in
#    `leave_out=`. Done when `log.done()` prints that no Run day failed. If one failed, it
#    prints `days = [...]`, such as `days = ["2026-09-24"]`: paste that line into the Days
#    cell in place of its `days = ` line, and run the Loop cell again. Once it has run, put
#    back `days = days_between(first_day, last_day)`, so the next run runs its own days. A
#    failed day doesn't fail the notebook, so the scheduler shows the run as a success: read
#    `log.done()`'s printout, or `admin/run_logs.ipynb`, for the days that failed.
#
# ## What the loop prints
#
# For each Run day, first its day, then each parameter as used, then each Statement in the
# order it is sent, headed like `-- 3 of 7: mart.team_days (read by week_totals)`, and its
# Hive, then a line as each is sent. The writes of each table of this Project the Statements
# read are added, all the way up, before what reads them. A day that fails prints its error,
# and the next day runs. Each SELECT's rows are kept in `results[day]`, by its name. Last,
# `log.done()` prints the days that failed. To read the Hive before anything is sent, run
# `project.export_run_hive("<NAME>")` in `admin/scheduled_runs.ipynb`.
#
# Made by `project.new_scheduled_run("<NAME>")` from `admin/templates/scheduled_run.py`.
#
# ## Self-check
#
# - No code cell holds a `<...>`.
# - Each parameter in the `# parameters` cell has a type hint.
# - The Days cell's `days` lists each Run day to run, and `log.done()` prints that none
#   failed.

# %%
# parameters
# The values a scheduler passes in, each a name, its type hint and its default. A scheduler
# passes text, which each Run day's build reads by the hint, and refuses a value it can't
# read. The hints it reads: datetime.date, int, float, bool, str, each alone, in list[...] or
# with | None, such as list[datetime.date] for "2026-11-01,2026-11-08".
import datetime  # for a datetime.date hint

START_FROM: str = ""  # a table or SELECT to start from; "" sends all
# RUN_DATE: datetime.date | None = None  # such as "2026-11-01", passed in as text

# %%
# Setup: the Project on Python's path, the Toolbox and your connection
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project folder: two up from here

from sqlglot_composer import (Statement, days_between, earliest_partition, project, run_log,
                              statement, today_in)
from warehouse import connect, execute, query
''' + CONNECT_LINES + '''

# %%
# scheduled
# The Statements this run sends, each by its name, which the build prints it by. A Table
# notebook's logic gives them through project.load, such as
#     "week_totals": project.load("mart.team_days").week_totals(FIRST_DAY, LAST_DAY),
# and a Statement of your own is composed here with statement(...). A value worked out each
# time the run is built goes in as run_value(function), a function of this cell, such as
# week_totals(run_value(week_start), ...): import run_value from sqlglot_composer here.


def statements() -> dict[str, Statement]:
    """What this run sends, by name: the build adds the writes of each table they read."""
    return {
        "<RESULT_NAME>": project.load("<SAVED_TABLE>").<LOGIC_FUNCTION>,
    }

''' + DAYS + LOOP

# Each Template by its name, as start() writes it into admin/templates/<name>.py. The Table
# notebook Templates are the ones new_table's template= takes; new_block makes a Building
# block from building_block, and new_scheduled_run a Scheduled run from scheduled_run.
NOTEBOOK_TEMPLATES = {
    "saved_table": SAVED_TABLE,
    "quality_checks": QUALITY_CHECKS,
}
TEMPLATES = {
    **NOTEBOOK_TEMPLATES,
    "saved_table_reference": SAVED_TABLE_REFERENCE,
    "building_block": BUILDING_BLOCK,
    "scheduled_run": SCHEDULED_RUN,
}

# --- Toolbox 9 --------------------------------------------------------------------------------

# A Saved table's file in 9 (B1): a module, not a notebook. Its docstring says what one row
# is; then its imports, the SavedTable, the Decision lines a Project action rewrites, and the
# logic, whose create(), preview() and write() the SavedTable finds by their names.
SAVED_TABLE_9 = '''"""<DB>.<TABLE> - TODO: say in one line what one row is.

Why: TODO: who reads this table, and why it is saved rather than worked out each time.

Fill in every <...> below, brackets and all: Python stops at the first one left in its code. The
lines in UPPER_CASE at the top level, KIND and WRITE, are its Decision lines, which a Project
action rewrites; every other line is yours.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, create_table, statement,
)
# each table it reads, such as: from tables.ops.job_events import job_events
from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>

<TABLE> = SavedTable(
    "<DB>.<TABLE>",
    columns={"<COLUMN>": "<TYPE>"},  # each column write() saves, in its SELECT's order
    stored_as="<STORED_AS>",  # "ORC" or "PARQUET": choose before create()
    location="<LOCATION>",  # its own folder, such as "/data/your_team/dev/<TABLE>"
)

# "rebuilt": each write replaces the whole table; "history": each adds to the rows before.
KIND = "<rebuilt or history>"
# How a History table's write keeps the rows before: None for a Rebuilt table.
WRITE = None


def create() -> Statement:
    """Create <DB>.<TABLE>, if it isn't there yet."""
    return create_table(<TABLE>, may_exist=True)


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(SELECT(<SOURCE_TABLE>.<COLUMN>), FROM(<SOURCE_TABLE>))


def write() -> Statement:
    """Save the rows preview() gives, replacing the table's."""
    return statement(INSERT_OVERWRITE(<TABLE>), SELECT(<SOURCE_TABLE>.<COLUMN>),
                     FROM(<SOURCE_TABLE>))
'''

_BLOCK_ABOUT_9 = '''"""<BLOCK> - TODO: say in one line what one row is.

project.new_block("<BLOCK>") made this file from admin/templates/building_block.py.
This Building block counts rows and adds up a number for each group. Replace every <...>
in the code below, including the brackets.

    <SOURCE_DB> and <SOURCE_TABLE> name a table, such as ops and job_runs.
    <GROUP_COLUMN> names the column to group by, such as job_id.
    <NUMBER_COLUMN> names the column to add up, such as duration_mins.
    <TOTAL_NAME> names the total, in quotes, such as "minutes".

With the example names above, ops.job_runs in tables/ops/job_runs.py holds the runs to
count. Leave that file as it is. Suppose the Saved table mart.job_totals needs the
counts. In tables/mart/job_totals.py, use these imports and this preview() function.

    from sqlglot_composer import FROM, SELECT, Statement, equals, statement
    from tables.ops.job_runs import job_runs
    from building_blocks.<BLOCK> import <BLOCK>

    def preview() -> Statement:
        per_job = <BLOCK>(equals(job_runs.dt, "2026-09-24"))
        return statement(
            SELECT(per_job.job_id, per_job.row_count, per_job.minutes),
            FROM(per_job),
        )

per_job is a Derived table. It exists only inside the Statement that preview() returns.
This example picks one day, so grouping by job_id gives one row per job for that day.
If you pick several days and want a row per job per day, add job_runs.dt to both
SELECT and GROUP_BY in the Building block below.
"""
'''

BUILDING_BLOCK_9 = (
    _BLOCK_ABOUT_9 + _BLOCK_IMPORTS
    + "from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>\n"
    + _BLOCK_FUNCTION
)

# Each of 9's Templates by its name, as Project.start() writes it into admin/templates/.
TEMPLATES_9 = {
    "saved_table": SAVED_TABLE_9,
    "building_block": BUILDING_BLOCK_9,
    "scheduled_run": SCHEDULED_RUN_9.replace("<CONNECT_LINES>", CONNECT_LINES),
}

# admin/workbench.ipynb's cells (B9), each as (kind, text): the one daily notebook, where you
# name any table of the Project and see its Hive, its rows and its lineage, and export it.
WORKBENCH_CELLS = [
    ("markdown", "# Workbench\n\n"
     "Fill in connect(...) in the first cell and run it. Run the next cell whenever you want "
     "to see what waits on you in the Project. Then name any table of the Project "
     "and run the cells below it: its Hive, the rows its preview() reads, its lineage, and "
     "its export, which writes its `.hql` beside its file "
     "and records the Project's Lineage state. Name another table and run them again.\n\n"
     "For a new table, also run the cell that holds `table.create(execute)` once. It creates "
     "the table in the warehouse. The cell below it saves the table's rows."),
    ("code", f'''import pathlib
import sys
sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project: one up from admin/

from sqlglot_composer import Project
from warehouse import connect, query
{CONNECT_LINES}

project = Project("..")'''),
    ("code", '''# What waits on you in the Project, such as a Decision to answer.
project.check()'''),
    ("code", '''# The table you work on: any table of the Project, by its Database and its name.
table = project.table("mart_dev.team_days")'''),
    ("code", '''# Its Hive: create(), then each write, numbered. hive() prints it and gives it
# back too; the ; at the end keeps the notebook from showing it a second time.
table.hive();'''),
    ("code", '''# The rows its file's preview() Statement reads, run through your query.
table.preview(query)'''),
    ("code", '''# Its lineage: where each column write() saves comes from, a page in lineage/.
table.lineage()'''),
    ("code", '''# Its Hive into <table>.hql beside its file, and the Lineage state recorded.
table.export()'''),
    ("code", '''# For a new table: make it in the warehouse, once, before its first write.
# It must be in your Dev or Prod Database. To run this, take the # off the last two lines.
# from warehouse import execute
# table.create(execute)'''),
    ("code", '''# Save the table's rows: this sends each write that table.hive() shows.
# To run this, take the # off the last two lines. Put it back after.
# from warehouse import execute
# table.write(execute)'''),
    ("markdown", "## Optional Project actions\n\n"
     "Run the first cell to open the Project. For the action you want, remove the `#` "
     "before its call, run that cell, then put the `#` back.\n\n"
     "- To reuse code in several tables, make a Building block. Choose a name, then "
     "fill in the new file in `building_blocks/`.\n"
     "- To list the columns of all your tables, refresh the Reference sheet. Check "
     "the report in the cell's output for files left out, then open "
     "`tables/reference_sheet.csv`.\n"
     "- To see every table, what it reads and which Scheduled runs write it, export the "
     "Project lineage. To see which columns' logic changed between the last two recordings "
     "of the Project's Lineage state, such as `table.export()` makes when something changed, "
     "export the Lineage difference. Each is an HTML page and a Markdown twin in "
     "`admin/lineage/`.\n"
     "- To move the Project to a newer Toolbox, copy its `sqlglot_composer` folder in, "
     "restart the kernel, run the first code cell, then upgrade."),
    ("code", '''# Choose a name for your Building block.
# project.new_block("runs_per_job")'''),
    ("code", '''# Rebuild the Reference sheet from the files in tables/.
# project.refresh_reference_sheet()'''),
    ("code", '''# Draw the Project lineage into admin/lineage/.
# To run this, take the # off the last two lines.
# from sqlglot_composer import lineage
# print(*lineage.export_project_lineage(project.root), sep="\\n")'''),
    ("code", '''# Write the Lineage difference into admin/lineage/.
# To run this, take the # off the last two lines.
# from sqlglot_composer import lineage
# print(*lineage.export_lineage_difference(project.root), sep="\\n")'''),
    ("code", '''# Upgrade the Project to the Toolbox you copied in, once.
# project.upgrade()'''),
]

# Each action in admin/onboarding.ipynb runs alone, even in a fresh kernel.
_ONBOARDING_SETUP = '''import pathlib
import sys

sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project folder above admin/
from sqlglot_composer import onboarding'''
_ONBOARDING_CONNECTION = f'''from warehouse import connect, query

{CONNECT_PLACEHOLDER}'''

ONBOARDING_CELLS = [
    ("markdown", """# Add or compare a table

**Choose one action and run just its cell.** Replace the example names with yours.
These cells write files in your Project and leave the warehouse unchanged.

- To add a source table, convert Hive or compare a table, set up the connection
  **in that cell**. Replace `# connect(your_connection)` with your connection code.
  For example, write `from team_connection import conn` and then `connect(conn)`
  on the next line.
- You can make a Saved table's Python file or convert a workbook offline.
- Before converting Hive or a workbook, fill in `DEV` in `admin/databases.py`.
  Set `database` to the Dev Database where you build tables (here `mart_dev`).
  Set `location_root` to the folder where the warehouse stores their data
  (for example, `/data/your_team/dev`). Leave these two settings
  of `PROD` unchanged.
- New Saved tables are stored as ORC, which Hive reads fastest. More tools outside Hive
  read Parquet. To store them as Parquet, add `"stored_as": "PARQUET"` to `DEV` in
  `admin/databases.py` before you add or convert a table. A promoted table keeps its
  format. For one table, change `stored_as="ORC"` to `stored_as="PARQUET"` in its `.py`
  file before you create it in the warehouse.
- When adding a table or converting Hive or a workbook, start with `OVERWRITE = {}`.
  If an output file exists, the cell stops. Replace that line with the printed choices.
  **Each `"overwrite"` moves the old file to `admin/removed/` and writes a new one.**
  Change it to `"keep"` for each file to leave alone, then run the cell again.
  Reset `OVERWRITE` to `{}` afterwards.
- When comparing a table, the cell updates its report without asking for `OVERWRITE`."""),
    ("markdown", """## Add a table

If you read from an existing source table, connect in this cell and give its
Database and name. Run the cell and check the columns it read from the warehouse
in `tables/ops/job_events.py`.

If you want to define the rows of a Saved table yourself, leave the `#` before
`connect`. Replace the last line with
`onboarding.add_table("mart_dev.totals", overwrite=OVERWRITE)`.
Run the cell to make the Python file from a Template. Fill in every `<...>` in
`tables/mart_dev/totals.py`. To make the table in the warehouse before its first write,
open [the workbench](workbench.ipynb), set `table = project.table("mart_dev.totals")`
and run the cell that holds `table.create(execute)`, as its comment says."""),
    ("code", f'''{_ONBOARDING_SETUP}
{_ONBOARDING_CONNECTION}

OVERWRITE = {{}}
onboarding.add_table("ops.job_events", query, overwrite=OVERWRITE)'''),
    ("markdown", """## Convert Hive

Replace `slow` with your Saved table's name and the text between the triple
quotes in `hive` with your SQL. Keep `query=query`. It passes the Python function
that reads source columns from the warehouse when their files are missing.

Run the cell. Open `tables/mart_dev/slow.py` for the Python code and `slow.hql`
beside it for the Hive it generates."""),
    ("code", f'''{_ONBOARDING_SETUP}
{_ONBOARDING_CONNECTION}

OVERWRITE = {{}}
hive = """SELECT job_id, minutes FROM ops.job_events WHERE minutes > 30"""
onboarding.convert("slow", hive, query=query, overwrite=OVERWRITE)'''),
    ("markdown", """## Convert a Formula workbook

A Formula workbook holds sample rows in Excel Tables. Table formulas, Power Query
steps or PivotTables describe how to calculate the results.

[Open the builder](builder.html) to draw your calculations, or use a workbook from
Copilot. Save the Excel file beside this notebook in `admin/`. Give its file name
and the Database its sample rows came from. This cell works without a connection.
Check the column types it gets from the samples and each result's `.py` and `.hql`
in `tables/mart_dev/`."""),
    ("code", f'''{_ONBOARDING_SETUP}

OVERWRITE = {{}}
onboarding.convert_workbook("drawing.xlsx", database="ops", overwrite=OVERWRITE)'''),
    ("markdown", """## Compare a converted table

**Comparison reads the rows stored in your Dev Database.** Conversion only writes files.
If the Dev table already holds the rows you want to check, skip to **Run the comparison**.

### Review the table before writing rows

1. Open [the workbench](workbench.ipynb). Fill in `connect(...)` in the first code
   cell and run it.
2. Run the cell that holds `project.check()`. Answer the open Decisions it lists
   for `slow.py` by filling in the settings in capital letters there. After edits,
   restart the kernel and run the first cell again.
3. Set `table = project.table("mart_dev.slow")` in the table cell and run it.
4. Run `table.hive()` to review the Hive that would create the table and write
   its rows. This only displays the Hive.
5. Run `table.preview(query)` to check the rows without saving them.

- If your Dev table doesn't exist yet, create it once the preview looks right. Run
  the workbench cell that holds `table.create(execute)`, as its comment says. The new
  table is empty until you write its rows.
- If the Dev table exists, write only if you intend to add or replace rows as
  shown in the Hive you reviewed. **The example write replaces every row in
  `mart_dev.slow`.** To write, run the workbench cell that holds
  `table.write(execute)`, as its comment says.

### Run the comparison

Once the rows are there, return to this notebook. If you edited the table's Python
file, restart this notebook's kernel. Keep `slow.original.hql` unchanged so the
comparison can read the original Hive.

Connect in the cell below, name your table and run it.
Check the row counts and any differences in `tables/mart_dev/slow.compare.md`."""),
    ("code", f'''{_ONBOARDING_SETUP}
from sqlglot_composer import Project
{_ONBOARDING_CONNECTION}

project = Project("..")
table = project.table("mart_dev.slow")
onboarding.compare(table, query=query)'''),
    ("markdown", """## Check your new files

- Check the paths printed by the cell. Open each new `.py` file and answer the
  Decision lines, the settings in capital letters that the output asks you to fill in.
- To review a Saved table's Hive and preview its rows, open [the workbench](workbench.ipynb)
  and name your table there."""),
]
