"""mart_dev.budgets_per_job - the rows budgets_per_job saves."""
from sqlglot_composer import Table

budgets_per_job = Table(
    "mart_dev.budgets_per_job",
    columns={
        "job_id": "bigint",
        "budgets": "bigint",
        "region": "string",
    },
    partitioned_by=["region"],
    key=["job_id", "region"],
    location="/data/your_team/dev/mart_dev.db/budgets_per_job",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, nothing proposed: its INSERT OVERWRITE fills region from its rows' own values, PARTITION (region), so it may replace every Partition or only some

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__budgets_per_job import budgets_per_job, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = budgets_per_job.budgets
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(budgets_per_job.budgets, <value>)
