"""Run and read the in-use 8.10 Project, `tests/in_use/8.10/`.

The frozen Example projects in tests/upgrade_from/ are clean, generated Projects; a user's is
not. `tests/in_use/8.10/` is a Project shaped like one used at work (Toolbox 8.13, ticket 05),
which the 8.10 Toolbox itself made and used on the Example database's tables, and
`tests/in_use/8.10.expected.json` beside it records what 8.10 gave. Both are frozen, as
tests/upgrade_from/ is, and nothing writes them again: git holds the code that did, in this
file's history before toolbox-9-build ticket 48.

`tests/test_in_use_project.py` and `tests/test_to_9_accepted.py` upgrade a copy of the Project
and compare it with that record. Here is what they call: the names of its Databases and tables,
and each Scheduled run run as a scheduler runs it, its rows as text.
"""

from __future__ import annotations

import contextlib
import io
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

import notebook_runner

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


# --- Running each Scheduled run, as a scheduler runs it --------------------------------------


def forget_the_projects_modules(kept: tuple[str, ...] = ()) -> None:
    """Put away the modules a Project's notebooks import, as a Python of its own starts with
    none of them: 8.x's references, and 9's tables. tests/conftest.py holds one for the rest of
    the suite: this runs outside pytest, so it can't import that one. `kept` names any that
    stay, such as warehouse, which holds the connection."""
    forgotten = {"references", "tables", "building_blocks", "warehouse"}.difference(kept)
    for name in [name for name in sys.modules if name.split(".")[0] in forgotten]:
        del sys.modules[name]


@contextlib.contextmanager
def the_projects_modules_forgotten() -> Iterator[None]:
    """A Project's own modules forgotten before and after, and Python's path put back after,
    as a Python of its own would start and leave them."""
    path = list(sys.path)
    forget_the_projects_modules()
    try:
        yield
    finally:
        forget_the_projects_modules()
        sys.path[:] = path


def run_as_a_scheduler(notebook: Path, given: dict[str, str]
                       ) -> tuple[str, BaseException | None,
                                  dict[str, dict[str, list[str] | list[list[str]]]]]:
    """Run one Scheduled run as a scheduler runs it: each code cell top to bottom from its
    folder, the parameters given as text in a cell after the one tagged parameters, as
    papermill's -p puts one there. It gives what the run printed, the error it stopped at, or
    None, and each result's columns and rows, as as_text gives them, which is how 8.10's were
    recorded."""
    cells = notebook_runner.code_cells(notebook)
    if given:
        cells.insert(notebook_runner.parameters_cell(notebook),
                     notebook_runner.parameters_text(given))
    namespace: dict[str, object] = {"__name__": "__main__"}
    printed = io.StringIO()
    error: BaseException | None = None
    with (the_projects_modules_forgotten(), contextlib.chdir(notebook.parent),
          contextlib.redirect_stdout(printed)):
        sys.path.insert(0, str(notebook.parent.resolve()))
        try:
            for source in cells:
                notebook_runner.run_cell(source, namespace)
        except Exception as raised:  # the scheduler sees the notebook fail
            error = raised
    results = namespace.get("results") or {}
    rows = {name: as_text(frame) for name, frame in results.items()}
    return printed.getvalue(), error, rows


def as_text(frame: pd.DataFrame) -> dict[str, list[str] | list[list[str]]]:
    """A result's columns and rows, each value as text, str(value): a NaN is "nan", as NaN
    never equals itself."""
    rows = []
    for row in frame.itertuples(index=False):
        rows.append([str(value) for value in row])
    return {"columns": [str(column) for column in frame.columns], "rows": rows}
