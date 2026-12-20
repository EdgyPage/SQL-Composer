"""mart_dev.runs_per_status - the rows runs_per_status saves."""
from sqlglot_composer import Table

runs_per_status = Table(
    "mart_dev.runs_per_status",
    columns={
        "status": "string",
        "runs": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["status", "dt"],
    location="/data/your_team/dev/mart_dev.db/runs_per_status",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, nothing proposed: its INSERT OVERWRITE fills dt from its rows' own values, PARTITION (dt), so it may replace every Partition or only some

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__runs_per_status import runs_per_status, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = runs_per_status.status
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(runs_per_status.status, <value>)
