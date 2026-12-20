"""days - the day the Project's tables write, and the condition naming it.

Why: every table of the Project writes the Example database's last day, named once here.
"""

from sqlglot_composer import Column, Condition, equals

LAST_DAY = "2026-09-24"


def on_day(column: Column, day: str) -> Condition:
    """The rows of `day`, by its day column."""
    return equals(column, day)
