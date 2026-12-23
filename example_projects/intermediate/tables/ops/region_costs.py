"""ops.region_costs - one row per job, region and day: its cost there, in cents.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer.tables_9 import Table

region_costs = Table(
    "ops.region_costs",
    columns={
        "job_id": "bigint",
        "cost_cents": "bigint",
        "region": "string",
        "dt": "string",
    },
    descriptions={
        "cost_cents": "NULL until the bill comes in",
    },
    partitioned_by=["region", "dt"],
    key=["job_id", "region", "dt"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)
