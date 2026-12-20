"""ops.scheduler_runs - one row per run the scheduler started."""
from sqlglot_composer import Table

scheduler_runs = Table(
    "ops.scheduler_runs",
    columns={
        "run_id": "bigint",
        "job_id": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["run_id"],
    does_not_add_up=[],  # proposed: no name says average, ratio, percent or rate
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.ops__scheduler_runs import scheduler_runs, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = scheduler_runs.run_id
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(scheduler_runs.run_id, <value>)
