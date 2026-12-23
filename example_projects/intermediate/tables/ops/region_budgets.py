"""ops.region_budgets - one row per job and region: its budget for a day's cost.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer.tables_9 import Table

region_budgets = Table(
    "ops.region_budgets",
    columns={
        "job_id": "bigint",
        "budget_cents": "bigint",
        "region": "string",
    },
    descriptions={
        "budget_cents": "the most a day of the job should cost there",
    },
    partitioned_by=["region"],
    key=["job_id", "region"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)
