"""ops.job_owners - one row per job per day: the team and owner it had that day.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer.tables_9 import Table

job_owners = Table(
    "ops.job_owners",
    columns={
        "job_id": "bigint",
        "team": "string",
        "owner": "string",
        "dt": "string",
    },
    descriptions={
        "owner": "NULL when nobody owns the job",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)
