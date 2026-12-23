"""ops.team_notes - one row per note a team wrote about its jobs.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer.tables_9 import Table

team_notes = Table(
    "ops.team_notes",
    columns={
        "team": "string",
        "note": "string",
        "written_on": "string",
    },
    descriptions={
        "written_on": "the day the note was written, as yyyy-MM-dd",
    },
    key=None,  # filled in by hand: nothing names one row
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)
