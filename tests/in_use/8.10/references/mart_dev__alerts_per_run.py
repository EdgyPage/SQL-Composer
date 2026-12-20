"""mart_dev.alerts_per_run - the rows alerts_per_run saves."""
from sqlglot_composer import Table

alerts_per_run = Table(
    "mart_dev.alerts_per_run",
    columns={
        "run_id": "bigint",
        "alerts": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["run_id", "dt"],
    location="/data/your_team/dev/mart_dev.db/alerts_per_run",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, nothing proposed: its INSERT OVERWRITE fills dt from its rows' own values, PARTITION (dt), so it may replace every Partition or only some

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__alerts_per_run import alerts_per_run, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = alerts_per_run.alerts
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(alerts_per_run.alerts, <value>)
