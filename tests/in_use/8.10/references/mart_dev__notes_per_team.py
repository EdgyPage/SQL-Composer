"""mart_dev.notes_per_team - the rows notes_per_team saves."""
from sqlglot_composer import Table

notes_per_team = Table(
    "mart_dev.notes_per_team",
    columns={
        "team": "string",
        "notes": "bigint",
    },
    key=["team"],
    location="/data/your_team/dev/mart_dev.db/notes_per_team",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "rebuilt"  # answered, accepting the proposed rebuilt: its INSERT OVERWRITE names no Partition, so it replaces the whole table

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__notes_per_team import notes_per_team, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = notes_per_team.team
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(notes_per_team.team, <value>)
