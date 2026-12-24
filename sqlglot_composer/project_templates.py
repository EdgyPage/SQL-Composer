"""The Templates Project.start() copies into a Project's admin/templates/, each as its text.

A Template is a file with placeholders written <LIKE_THIS>. project.new_block fills in <BLOCK>,
the Building block's name, such as runs_per_job, and project.new_scheduled_run fills in <NAME>;
every other placeholder is yours to fill in, and Python stops at the first one left in, so a
half-filled file can't run. The copies in admin/templates/ are yours: edit one, and the next
file made uses it. Editing a Template changes only the files made after.

upgrade_templates.py holds the Templates of 8.x.
"""

from __future__ import annotations

from .schedule.template import SCHEDULED_RUN_NOTEBOOK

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

# What the building_block Template imports and defines, here and in 8.x's, which
# upgrade_templates.py holds.
BLOCK_IMPORTS = '''
from sqlglot_composer import (
    AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, count_rows, derived, statement,
    sum_of,
)
'''

BLOCK_FUNCTION = '''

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

# A Saved table's file (B1): a module, not a notebook. Its docstring says what one row
# is; then its imports, the SavedTable, the Decision lines a Project action rewrites, and the
# logic, whose create(), preview() and write() the SavedTable finds by their names.
SAVED_TABLE_FILE = '''"""<DB>.<TABLE> - TODO: say in one line what one row is.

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

_BLOCK_FILE_ABOUT = '''"""<BLOCK> - TODO: say in one line what one row is.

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

BUILDING_BLOCK_FILE = (
    _BLOCK_FILE_ABOUT + BLOCK_IMPORTS
    + "from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>\n"
    + BLOCK_FUNCTION
)

# Each Template by its name, as Project.start() writes it into admin/templates/.
TEMPLATES = {
    "saved_table": SAVED_TABLE_FILE,
    "building_block": BUILDING_BLOCK_FILE,
    "scheduled_run": SCHEDULED_RUN_NOTEBOOK.replace("<CONNECT_LINES>", CONNECT_LINES),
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
# project.export_project_lineage()'''),
    ("code", '''# Write the Lineage difference into admin/lineage/.
# project.export_lineage_difference()'''),
    ("code", '''# Upgrade the Project to the Toolbox you copied in, once.
# project.upgrade()'''),
]

# Each action in admin/onboarding.ipynb runs alone, even in a fresh kernel.
_ONBOARDING_SETUP = '''import pathlib
import sys

sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project folder above admin/
from sqlglot_composer import onboarding'''
_SQL_BUILDER_SETUP = _ONBOARDING_SETUP.replace("import onboarding", "import SQLBuilder")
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

Run the cell below to draw your calculations in SQL Builder. It needs no connection.

1. At **Tables**, press **Upload a CSV** for each table, then tick its box. The file
   goes in `inputs/`, beside this notebook. Name each file as its table is, such as
   `ops.job_runs.csv`. You can paste the rows instead.
2. At **Steps**, add a shape for each step of the calculation and answer its questions.
3. At **Save**, press **Save all**. It writes the files to `outputs/`, beside this
   notebook.
4. To make a table, use the `.hql` file in the Convert Hive cell above, as in
   `onboarding.convert("job_teams", file="outputs/job_teams.hql", query=query)`.

Open the `.xlsx` file in SQL Builder again to go on with the drawing."""),
    ("code", f'''{_SQL_BUILDER_SETUP}

SQLBuilder()'''),
    ("markdown", """To convert a workbook, such as one from Copilot, save the Excel file
beside this notebook in `admin/`. Give its file name, or `outputs/` and its name for one SQL
Builder saved, and the Database its sample rows came from. This cell works without a
connection. Check the column types it gets from the samples and each result's `.py`
and `.hql` in `tables/mart_dev/`."""),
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
   for `slow.py` by filling in the lines in capital letters there. Save
   the file and run the cell again until it lists none for `slow.py`.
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

Once the rows are there, return to this notebook. The comparison reads the
table's Python file as you last saved it. Keep `slow.original.hql` unchanged so the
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
  Decision lines, the lines in capital letters that the output asks you to fill in.
- To review a Saved table's Hive and preview its rows, open [the workbench](workbench.ipynb)
  and name your table there."""),
]
