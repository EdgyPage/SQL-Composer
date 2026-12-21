"""A table's file in 9 (toolbox-9-build ticket 04, B1 and B8): `tables/<db>/<table>.py`.

A source table's file holds its `Table(...)`; a Saved table's holds a `SavedTable(...)`, its
Decision lines and its logic, and `SavedTable` takes `write`, `preview` and `create` from its
module by name. Each is imported plainly, `from tables.ops.job_events import job_events`, with
no `exec`. The tests write a Project's `tables/` on disk, import it as Python does and read back
what the user sees: the table, its logic and the Hive it gives.
"""

from __future__ import annotations

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from sqlglot_composer import Table, to_hive
from sqlglot_composer.tables_9 import SavedTable

ROOT = Path(__file__).resolve().parents[1]

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

JOB_DAYS_FILE = '''"""mart_dev.job_days - one row per job and day: its events and minutes."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Statement, count_rows, create_table,
    equals, statement, sum_of,
)
from sqlglot_composer.tables_9 import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "events": "bigint", "minutes": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/mart_dev.db/job_days",
)

KIND = "rebuilt"
WRITE = None

DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return statement(
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(job_days),
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder on Python's path, as a notebook in it has it, and its `tables`
    package forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    imported = [each for each in sys.modules if each.split(".")[0] == "tables"]
    for name in imported:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def test_a_source_tables_file_is_imported_from_its_database_folder(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    from tables.ops.job_events import job_events  # type: ignore[import-not-found]

    assert type(job_events) is Table
    assert str(job_events) == "ops.job_events AS job_events"


def test_a_saved_tables_file_gives_a_saved_table(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]

    assert isinstance(job_days, SavedTable)
    assert isinstance(job_days, Table)
    assert str(job_days) == "mart_dev.job_days AS job_days"


def test_a_saved_table_takes_write_preview_and_create_from_its_module(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    module = sys.modules["tables.mart_dev.job_days"]

    assert Path(module.__file__).resolve() == path.resolve()
    assert job_days.logic.write is module.write
    assert job_days.logic.preview is module.preview
    assert job_days.logic.create is module.create


def test_a_saved_table_reads_its_function_as_the_module_holds_it_now(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    module = sys.modules["tables.mart_dev.job_days"]
    module.write = module.preview  # by name, so what the module holds when it is asked

    assert job_days.logic.write is module.preview


def test_a_saved_tables_logic_gives_the_hive_of_the_source_it_imports(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]

    hive = to_hive(job_days.logic.write())
    assert hive.startswith("INSERT OVERWRITE TABLE mart_dev.job_days PARTITION(dt)")
    assert "FROM ops.job_events AS job_events" in hive


WORKED_EXAMPLE = ROOT / "worked_examples" / "statements" / "saved_table.py"
WORKED_REFERENCE = ROOT / "worked_examples" / "references" / "mart__runs_to_review.py"
# The worked example's logic starts at its first line naming the Example database's tables.
LOGIC_STARTS = "job_runs = example_database.job_runs\n"


def _saved_table_file_of_the_worked_example() -> str:
    """mart.runs_to_review's file in 9: its docstring and imports, its SavedTable(...) with the
    arguments its Table reference gives Table(...), a Decision line, then the Worked example's
    logic copied in byte for byte, and its write named."""
    example = WORKED_EXAMPLE.read_text(encoding="utf-8")
    logic = example[example.index(LOGIC_STARTS):]
    reference = WORKED_REFERENCE.read_text(encoding="utf-8")
    arguments = reference[reference.index('runs_to_review = Table(\n'):]
    saved_table = arguments.replace("= Table(", "= SavedTable(", 1)
    return (
        '"""mart.runs_to_review - the runs someone should look at each day."""\n\n'
        "import example_database\n"
        "from sqlglot_composer import (\n"
        "    FROM, INSERT_INTO, INSERT_OVERWRITE, JOIN, SELECT, SELECT_DISTINCT, WHERE, "
        "Statement, admin,\n"
        "    create_table, equals, statement,\n"
        ")\n"
        "from sqlglot_composer.tables_9 import SavedTable\n\n"
        f"{saved_table}\n"
        'KIND = "history"\n\n'
        f"{logic}\n\n"
        "write = failed_runs\n"
    )


def test_a_worked_examples_logic_copied_in_gives_the_same_hive(project: Path) -> None:
    _write(project, "tables/mart/runs_to_review.py", _saved_table_file_of_the_worked_example())
    from statements import saved_table as worked  # type: ignore[import-not-found]

    from tables.mart.runs_to_review import runs_to_review  # type: ignore[import-not-found]

    assert to_hive(runs_to_review.logic.create()) == to_hive(worked.create())
    assert to_hive(runs_to_review.logic.write()) == to_hive(worked.failed_runs())


def test_a_table_file_is_imported_not_run_from_its_text(project: Path) -> None:
    _write(project, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(project, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    from tables.ops.job_events import job_events  # type: ignore[import-not-found]

    # One import of each file: the table its own file defines is the one another file reads.
    assert job_days.logic.write.__globals__["job_events"] is job_events
    assert job_days.logic.write.__module__ == "tables.mart_dev.job_days"


ADR_FOLDER = ROOT / "docs" / "adr"


def test_adr_0018_says_a_table_is_one_file_imported_and_supersedes_adr_0010() -> None:
    found = sorted(ADR_FOLDER.glob("0018-*.md"))

    assert len(found) == 1, "ADR 0018 (one file per table, imported) is missing"
    text = found[0].read_text(encoding="utf-8")
    status = next(line for line in text.splitlines() if line.startswith("Status:"))
    assert "supersedes ADR 0010" in status
