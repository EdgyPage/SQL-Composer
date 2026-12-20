# A prod copy project.promote made of references/mart_dev__jobs_per_team.py: change that one and promote it again. Its
# location= and SEED are the lines yours to change here.
"""mart.jobs_per_team - the rows jobs_per_team saves."""
from sqlglot_composer import Table

jobs_per_team = Table(
    "mart.jobs_per_team",
    columns={
        "team": "string",
        "jobs": "bigint",
    },
    key=["team"],
    location="/data/your_team/prod/mart.db/jobs_per_team",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its INSERT OVERWRITE names no Partition, so it replaces the whole table

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart__jobs_per_team import jobs_per_team, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = jobs_per_team.team
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(jobs_per_team.team, <value>)
