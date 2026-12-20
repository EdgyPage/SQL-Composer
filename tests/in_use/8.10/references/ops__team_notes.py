"""ops.team_notes - one row per note a team wrote."""
from sqlglot_composer import Table

team_notes = Table(
    "ops.team_notes",
    columns={
        "team": "string",
        "note": "string",
        "written_on": "string",
    },
    key=None,
    does_not_add_up=[],  # proposed: no name says average, ratio, percent or rate
    descriptions={
        "written_on": "the day the note was written, as yyyy-MM-dd",
    },
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.ops__team_notes import team_notes, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = team_notes.team
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(team_notes.team, <value>)
