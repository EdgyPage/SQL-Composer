"""ops.job_events - one row per event of a run: start, retry, finish or fail.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer import is_in
from sqlglot_composer.tables_9 import Table

job_events = Table(
    "ops.job_events",
    columns={
        "event_id": "bigint",
        "job_id": "bigint",
        "event_type": "string",
        "minutes": "int",
        "dt": "string",
    },
    descriptions={
        "event_type": "start / finish / retry / fail",
        "minutes": "minutes since the run started",
    },
    partitioned_by=["dt"],
    key=["event_id"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)

# Aliases: this table's own names for a column or a condition
ends_a_run = is_in(job_events.event_type, ["finish", "fail"])
