"""ops.job_events - one row per event of a run."""
from sqlglot_composer import Table

job_events = Table(
    "ops.job_events",
    columns={
        "event_id": "bigint",
        "job_id": "bigint",
        "event_type": "string",
        "minutes": "int",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["event_id"],
    does_not_add_up=[],  # proposed: no name says average, ratio, percent or rate
    descriptions={
        "event_type": "start / finish / retry / fail",
        "minutes": "minutes since the run started",
    },
)

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.ops__job_events import job_events, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = job_events.event_type
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(job_events.event_type, <value>)
