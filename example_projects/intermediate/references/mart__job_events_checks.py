"""mart.job_events_checks - TODO: say in one line what one row is.

project.reference_from_logic("mart.job_events_checks") writes this file again from the table's logic,
filling in what is left. They are:
    <COLUMNS>: the columns write() saves and their types, from its logic's preview().

Why: TODO: who reads this table, and why it is saved rather than worked out each time.

project.new_table wrote this file from admin/templates/saved_table_reference.py, to stand in
until the table's logic is written: then project.reference_from_logic writes it again, its
columns and types from preview(), its partition columns from PARTITIONED_BY, and the Key its
query makes. A Saved table doesn't exist until its notebook's create() makes it from this
file, so nothing can be asked of it: its logic says what it holds.
"""

from sqlglot_composer import Table

job_events_checks = Table(
    "mart.job_events_checks",
    columns={"<COLUMNS>": "string"},  # project.reference_from_logic writes them, from the logic
    location=None,  # TODO: its own folder, such as "/data/your_team/mart.db/job_events_checks"
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart__job_events_checks import job_events_checks, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = job_events_checks.<column>
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(job_events_checks.<column>, <value>)
