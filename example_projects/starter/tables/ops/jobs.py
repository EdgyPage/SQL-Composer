"""ops.jobs - one row per job: its name, the team that owns it and its region.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer.tables_9 import Table

jobs = Table(
    "ops.jobs",
    columns={
        "job_id": "bigint",
        "job_name": "string",
        "team": "string",
        "region": "string",
    },
    key=["job_id"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)
