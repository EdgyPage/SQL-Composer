"""mart_dev.period_runs - the rows period_runs saves."""
from sqlglot_composer import Table

period_runs = Table(
    "mart_dev.period_runs",
    columns={
        "run_id": "bigint",
        "job_id": "bigint",
        "status": "string",
    },
    key=["run_id"],
    location="/data/your_team/dev/mart_dev.db/period_runs",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its INSERT OVERWRITE names no Partition, so it replaces the whole table

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__period_runs import period_runs, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = period_runs.status
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(period_runs.status, <value>)
