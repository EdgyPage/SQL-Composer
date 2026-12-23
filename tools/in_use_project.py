"""Read the in-use 8.10 Project, `tests/in_use/8.10/`.

The frozen Example projects in tests/upgrade_from/ are clean, generated Projects; a user's is
not. `tests/in_use/8.10/` is a Project shaped like one used at work (Toolbox 8.13, ticket 05),
which the 8.10 Toolbox itself made and used on the Example database's tables, and
`tests/in_use/8.10.expected.json` beside it records what 8.10 gave. Both are frozen, as
tests/upgrade_from/ is, and nothing writes them again: git holds the code that did, in this
file's history before toolbox-9-build ticket 48.

`tests/test_in_use_project.py` and `tests/test_to_9_accepted.py` upgrade a copy of the Project
and compare it with that record. Here is what they call: the names of its Databases and tables,
and a Scheduled run's rows as text.
"""

from __future__ import annotations

import pandas as pd

# The Project's two Databases, as admin/databases.py names them.
DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}
PROD = {"database": "mart", "location_root": "/data/your_team/prod"}


def stem(name: str) -> str:
    """A table's file name, db__table: "mart_dev.busy_jobs" gives "mart_dev__busy_jobs"."""
    return name.replace(".", "__", 1)


def table_name(file_stem: str) -> str:
    """The table a file name names, as stem() wrote it: "mart_dev__busy_jobs" gives
    "mart_dev.busy_jobs"."""
    return file_stem.replace("__", ".", 1)


# --- Reading what a Scheduled run gives -------------------------------------------------------


def as_text(frame: pd.DataFrame) -> dict[str, list[str] | list[list[str]]]:
    """A result's columns and rows, each value as text, str(value): a NaN is "nan", as NaN
    never equals itself."""
    rows = []
    for row in frame.itertuples(index=False):
        rows.append([str(value) for value in row])
    return {"columns": [str(column) for column in frame.columns], "rows": rows}
