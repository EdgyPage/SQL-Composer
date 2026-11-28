# %% [markdown]
# # mart.daily_job_runs
#
# Each job's runs, failed runs and minutes per day, saved every day.
#
# Why: counting every run again each time someone asks is slow, so the counts are worked out
# once a day and saved in a Saved table that anyone can read, mart.team_day among them.
#
# Made by `project.new_table("mart.daily_job_runs")` from `admin/templates/saved_table.py`, then
# filled in. Where the Template counts the rows READS picks, its rows come from the Building
# block `building_blocks/runs_per_job.py`, given READS, which mart.team_day's notebook reads
# too, so the two can never count runs two ways. Every run counts, TEST runs among them. It is
# partitioned by dt, as ops.job_runs is.
#
# The code cells: 1 the Project and your query, connected by `connect(...)`; 2 the logic,
# which starts `# logic`; 3 try it; 4 its lineage; 5 its Hive, in mart__daily_job_runs.hql;
# 6 its rows in the Reference sheet.
# The Example database can be read but not written, so cell 3 prints each write's Hive and
# runs only the preview.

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

# This table's partition columns, in the order its SELECT gives them, last: [] for none.
PARTITIONED_BY = ["dt"]


def create() -> Statement:
    """Step 1: create mart.daily_job_runs from its Table reference, if it isn't there yet.
    may_exist=True writes CREATE EXTERNAL TABLE IF NOT EXISTS, so it never changes a table
    that is there."""
    return create_table(daily_job_runs, may_exist=True)


def rows() -> list[Clause]:
    """The clauses preview and write share: each job's numbers for each dt of the rows READS
    picks, from the Building block. dt comes last in SELECT: INSERT_OVERWRITE(daily_job_runs)
    writes the rows into the Partitions their dt names, PARTITION(dt), and replaces only
    those. Cell 3 prints the Hive it makes."""
    per_job = runs_per_job(READS)
    return [
        SELECT(per_job.job_id, per_job.runs, per_job.failed_runs, per_job.minutes, per_job.dt),
        FROM(per_job),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save, as a SELECT to run and check first."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing whatever the Partitions they fill held, so sending it
    twice leaves the same rows, not twice as many."""
    return statement(INSERT_OVERWRITE(daily_job_runs), *rows())

# %%
# 3. Try it: the Hive of each step, then the rows
show_hive([create(), write()])
run_query(preview(), query)

# %%
# 4. Lineage: a new pair in lineage/, named by the time and this table, beside the ones before
export_lineage(write())

# %%
# 5. Its Hive: mart__daily_job_runs.hql beside this notebook, from the logic as last saved, then the
#    Project's Lineage state recorded: run it after each change to the logic
export_hive()

# %%
# 6. The Reference sheet: this table's rows, from references/mart__daily_job_runs.py
project.refresh_reference_sheet("mart.daily_job_runs")
