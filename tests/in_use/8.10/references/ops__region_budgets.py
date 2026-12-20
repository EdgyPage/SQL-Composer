"""ops.region_budgets - one row per job and region: its budget for a day."""
from sqlglot_composer import Table

region_budgets = Table(
    "ops.region_budgets",
    columns={
        "job_id": "bigint",
        "budget_cents": "bigint",
        "region": "string",
    },
    partitioned_by=["region"],
    key=["job_id"],
    does_not_add_up=[],  # proposed: no name says average, ratio, percent or rate
    descriptions={
        "budget_cents": "the most a day of the job should cost there",
    },
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.ops__region_budgets import region_budgets, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = region_budgets.budget_cents
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(region_budgets.budget_cents, <value>)
