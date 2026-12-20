"""mart_dev.jobs_per_region - the rows jobs_per_region saves."""
from sqlglot_composer import Table

jobs_per_region = Table(
    "mart_dev.jobs_per_region",
    columns={
        "region": "string",
        "jobs": "bigint",
    },
    key=["region"],
    location="/data/your_team/dev/mart_dev.db/jobs_per_region",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its INSERT OVERWRITE names no Partition, so it replaces the whole table

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__jobs_per_region import jobs_per_region, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = jobs_per_region.region
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(jobs_per_region.region, <value>)
