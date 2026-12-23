# %% [markdown]
# # <DB>.<TABLE>
#
# Fill in every `<...>` in the code cells below, brackets and all: the notebook won't run with
# one left. They are:
#   - `<CHECKED_NAME>` and `<CHECKED>`: the table checked, by its file in references/ and
#     its name there, such as `ops__job_events` and `job_events`;
#   - `<READS>`: which of its rows are checked, as a condition on it, such as
#     `equals(job_runs.dt, "2026-09-24")` or `equals(region_costs.region, "eu")`. On a
#     partitioned table, it must filter one of its partition columns. A table that isn't
#     partitioned can be read whole: delete the line `READS = <READS>` and each line
#     `WHERE(READS),` instead;
#   - `<KEY_COLUMN>`: the column that picks out one row, such as `event_id`;
#   - `<PARTITION_COLUMN>`: the column of the table checked that fills this table's partition
#     column, such as `dt` or `region`. If this table isn't partitioned, delete the two lines
#     of rows() naming `<PARTITION_COLUMN>`, and write `PARTITIONED_BY = []`, instead.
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
#    writes `references/<NAME>.py` from the logic, for you to answer.
#    It lists one column, "row_count", a count, "bigint", then the partition column counted,
#    typed as the table checked types it, as PARTITIONED_BY names it. Its Key, proposed from
#    the logic, is that partition column: one row per Partition counted.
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
#
# Quality checks on a table you read. The row count of each of its Partitions READS picks is
# saved, so you can read them side by side and see one that looks too small; and checks run on
# the same rows: repeated_keys looks for a key with more than one row, and null_counts counts
# NULLs.
#
# Made by `project.new_table("<DB>.<TABLE>", template="quality_checks")` from
# `admin/templates/quality_checks.py`, which filled in the database, the table and its file's name,
# <NAME>.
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
# - Each code cell runs top to bottom with no error.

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
# 2. The logic: imports, the rows it checks, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, HAVING, INSERT_OVERWRITE, SELECT, WHERE, Clause, Column,
    Statement, all_columns, count_rows, create_table, equals, is_null, more_than, statement,
)
from references.<NAME> import <TABLE>  # this table's own Table reference, of row counts
# the table checked, such as: from references.ops__job_events import job_events
from references.<CHECKED_NAME> import <CHECKED>

# The rows checked: change it to check others. A condition that calls something other
# than equals, such as between or is_in, needs it added to the import above.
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
            <CHECKED>.<PARTITION_COLUMN>,  # the Partition counted: this table's partition column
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
    counts = [AS(count_rows(where=is_null(column)), f"null_{column_name(column)}")
              for column in all_columns(<CHECKED>)]
    return statement(
        SELECT(*counts),
        FROM(<CHECKED>),
        WHERE(READS),
    )

# %%
# 3. Try it: the Hive of each step, then the rows
show_hive([create(), write()])
run_query(preview(), query)
run_query(repeated_keys(), query)  # should have no rows
run_query(null_counts(), query)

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
