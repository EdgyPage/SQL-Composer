"""ops.job_runs - one row per run of a job, on the day it ran.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer import equals
from sqlglot_composer.tables_9 import Table

job_runs = Table(
    "ops.job_runs",
    columns={
        "run_id": "bigint",
        "job_id": "bigint",
        "status": "string",
        "duration_mins": "int",
        "avg_retry_secs": "double",
        "dt": "string",
    },
    descriptions={
        "status": "SUCCESS / FAILED / TEST, NULL while running",
    },
    partitioned_by=["dt"],
    key=["run_id"],  # filled in by hand
    # filled in by hand: summing these gives a wrong total, since avg_retry_secs is an average
    does_not_add_up=["avg_retry_secs"],
)

# Aliases: this table's own names for a column or a condition
minutes = job_runs.duration_mins
failed = equals(job_runs.status, "FAILED")
