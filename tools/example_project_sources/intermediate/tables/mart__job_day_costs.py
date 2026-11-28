# %% [markdown]
# # mart.job_day_costs
#
# Each job's cost per day, the last 3 days saved again on every run.
#
# Why: a day's bill can come in after the day was saved, so each run saves the last few days
# again, and a day saved twice must hold the same rows, not twice as many.
#
# Made by `project.new_table("mart.job_day_costs")` from `admin/templates/saved_table.py`, then
# filled in, its rows() taking the days it writes, since it writes several: an incremental
# load, each run writing its last 3 days again. Its rows come from the Building block `building_blocks/costs_per_job.py`, and the days
# each run writes from `building_blocks/days_rewritten.py`, which each counting table of the
# project shares. A bill lands in the partition of the day it is for, but can come in later:
# invoice_sync's (job 2's) for 2026-09-24 is still NULL in ops.region_costs, and the next run
# that writes the day again saves it.
#
# ops.region_costs writes its days like 20260924; this table writes them like 2026-09-24, as
# the project's other tables do, so mart.team_days can join it to them on the day: the Building
# block writes each day the project's way.
#
# The code cells: 1 the Project and your query, connected by `connect(...)`; 2 the logic,
# which starts `# logic`; 3 try it; 4 its lineage; 5 its Hive, in mart__job_day_costs.hql;
# 6 its rows in the Reference sheet.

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
# 2. The logic: imports, the days it writes, and functions only
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, Clause, Statement, create_table, statement,
)
from building_blocks.costs_per_job import costs_per_job
from building_blocks.days_rewritten import first_day_written
from references.mart__job_day_costs import job_day_costs

DAY = "2026-09-24"  # the last day write() writes, the Example database's last day


def create() -> Statement:
    """Step 1: create mart.job_day_costs from its Table reference, if it isn't there yet."""
    return create_table(job_day_costs, may_exist=True)


def rows(first_day: str, last_day: str) -> list[Clause]:
    """The clauses every step below shares: each job's cost per day. The day comes last in
    SELECT: INSERT_OVERWRITE writes each day's rows into that day's Partition, and replaces
    only the days the rows hold."""
    costs = costs_per_job(first_day, last_day)
    return [SELECT(costs.job_id, costs.cost_cents, costs.dt), FROM(costs)]


def preview() -> Statement:
    """Step 2: the rows write() would save, as a SELECT to run and check first."""
    return statement(*rows(first_day_written(DAY), DAY))


def write_days(first_day: str, last_day: str) -> Statement:
    """Every day from first_day to last_day, in one write: also a backfill, given an earlier
    first_day."""
    return statement(INSERT_OVERWRITE(job_day_costs), *rows(first_day, last_day))


def write() -> Statement:
    """Step 3, every run: the last 3 days, ending on DAY, in one write."""
    return write_days(first_day_written(DAY), DAY)

# %%
# 3. Try it: the Hive of each step, then the rows write() saves
show_hive([create(), write()])
run_query(preview(), query)

# %%
# 4. Lineage: a new pair in lineage/, named by the time and this table, beside the ones before
export_lineage(write())

# %%
# 5. Its Hive: mart__job_day_costs.hql beside this notebook, from the logic as last saved, then the
#    Project's Lineage state recorded: run it after each change to the logic
export_hive()

# %%
# 6. The Reference sheet: this table's rows, from references/mart__job_day_costs.py
project.refresh_reference_sheet("mart.job_day_costs")
