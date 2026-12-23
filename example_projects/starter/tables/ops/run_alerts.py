"""ops.run_alerts - one row per alert a run raised.

Why: every other file reads the table through this one, so each column they name, and the key
each join and count relies on, where it has one, is checked as the Statement is built.

onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
was then filled in by hand: this docstring, the key and does_not_add_up.
"""

from sqlglot_composer import equals
from sqlglot_composer.tables_9 import Table

run_alerts = Table(
    "ops.run_alerts",
    columns={
        "alert_id": "bigint",
        "run_id": "bigint",
        "severity": "string",
        "dt": "string",
    },
    descriptions={
        "severity": "low / high",
    },
    partitioned_by=["dt"],
    key=["alert_id"],  # filled in by hand
    # filled in by hand: none of the columns is an average, a ratio or a distinct count
    does_not_add_up=[],
)

# Aliases: this table's own names for a column or a condition
high = equals(run_alerts.severity, "high")
