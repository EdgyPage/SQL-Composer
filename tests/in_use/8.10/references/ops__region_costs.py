"""ops.region_costs - one row per job, region and day: its cost in cents."""
from sqlglot_composer import Table

region_costs = Table(
    "ops.region_costs",
    columns={
        "job_id": "bigint",
        "cost_cents": "bigint",
        "region": "string",
        "dt": "string",
    },
    partitioned_by=["region", "dt"],
    key=["job_id", "region", "dt"],
    does_not_add_up=[],  # proposed: no name says average, ratio, percent or rate
    descriptions={
        "cost_cents": "NULL until the bill comes in",
    },
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.ops__region_costs import region_costs, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = region_costs.cost_cents
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(region_costs.cost_cents, <value>)
