"""failures - what a failed run is, as the ops team counts one.

Why: the tables that count failures count them alike.
"""

from sqlglot_composer import Condition, Table, equals


def failed(runs: Table) -> Condition:
    """The runs of ops.job_runs that failed."""
    return equals(runs.status, "FAILED")
