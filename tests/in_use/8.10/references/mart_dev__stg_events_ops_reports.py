"""mart_dev.stg_events_ops_reports - TODO: say in one line what one row is."""
from sqlglot_composer import Table

stg_events_ops_reports = Table(
    "mart_dev.stg_events_ops_reports",
    columns={
        "job_id": "bigint",
        "events": "bigint",
    },
    key=["job_id"],
    location="/data/your_team/dev/mart_dev.db/stg_events_ops_reports",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its CREATE ... AS writes it whole

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__stg_events_ops_reports import stg_events_ops_reports, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = stg_events_ops_reports.events
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(stg_events_ops_reports.events, <value>)
