"""The Project in 9 (toolbox-9-build ticket 06, B1 and B8): its tables and its Decision lines.

`Project.tables` walks `tables/<db>/`, each Database's folder, with no `registry.csv`;
`project.table("mart_dev.job_days")` gives the table its file holds; a Project action rewrites
only an `UPPER_CASE = ...` Decision line, found by `ast`, every other byte of the file kept;
and `admin/databases.py` gives the Dev and Prod Database settings as it does today. The tests
write a Project on disk, as a user's is, and read back what the user sees.
"""

from __future__ import annotations

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from sqlglot_composer.project_9 import Project

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

JOB_DAYS_FILE = '''"""mart_dev.job_days - one row per job and day."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.tables_9 import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "dt": "string"},
    partitioned_by=["dt"],
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.dt), FROM(job_events))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_days), SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events))
'''

# A user's file as it is after they've worked in it: prose and a comment that read like the
# KIND line, a line of their own, odd spacing, a comment after the value, and a KIND inside a
# function of theirs. Only the module's own KIND line is the Decision line.
ODD_JOB_DAYS_FILE = '''"""mart_dev.job_days - Zoë's numbers. KIND = "history" is prose."""
# KIND = "history"  <- a note of mine, not the line
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.tables_9 import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "dt": "string"},
    partitioned_by=["dt"],
)

MY_OWN   =  {"keep": "me"}   # a line of my own
KIND    =   "rebuilt"     # what it is, café-style
WRITE=None


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def _mine() -> str:
    KIND = "not this one"
    return KIND


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.dt), FROM(job_events))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_days), SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events))
'''

DATABASES_FILE = '''"""databases - the settings of the two Databases you own."""

DEV = {"database": "mart_dev", "location_root": "/data/team/dev", "run_as": "svc_team_dev"}
PROD = {"database": "mart_prod", "location_root": "/data/team/prod", "run_as": "svc_team_prod"}
'''


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder, worked in and on Python's path, as a notebook in it has it; its
    `tables` package forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str, newline: str = "\n") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))
    importlib.invalidate_caches()
    return path


def _prod(text: str) -> str:
    return text.replace("mart_dev", "mart_prod")


def _forget_tables() -> None:
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]
    importlib.invalidate_caches()


# Project.tables and project.table


def test_tables_lists_every_table_by_its_database_folder(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))
    _write(root, "tables/mart_dev/job_days.hql", "INSERT OVERWRITE TABLE mart_dev.job_days\n")

    tables = Project(root).tables

    assert sorted(str(each) for each in tables) == [
        "mart_dev.job_days AS job_days",
        "mart_prod.job_days AS job_days",
        "ops.job_events AS job_events",
    ]


def test_tables_reads_the_folders_not_a_registry(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "admin/registry.csv", "kind,name\nsaved_table,mart_dev.gone\n")

    tables = Project(root).tables

    assert sorted(str(each) for each in tables) == [
        "mart_dev.job_days AS job_days", "ops.job_events AS job_events"]


def test_tables_writes_no_registry(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    Project(root).tables

    assert not list(root.rglob("registry.csv"))


def test_table_gives_the_table_its_file_holds(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))

    found = Project(root).table("mart_dev.job_days")

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    assert found is job_days


def test_table_gives_a_source_table(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    found = Project(root).table("ops.job_events")

    from tables.ops.job_events import job_events  # type: ignore[import-not-found]
    assert found is job_events


def test_table_refuses_a_table_with_no_file_naming_where_it_looked(root: Path) -> None:
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    with pytest.raises(ValueError, match="tables/mart_dev/team_days.py"):
        Project(root).table("mart_dev.team_days")


# The one edit an action makes: a Decision line rewritten


def test_a_decision_line_is_rewritten_and_every_other_byte_kept(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE)
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    assert path.read_bytes() == before.replace(
        'KIND    =   "rebuilt"     #'.encode(), 'KIND    =   "history"     #'.encode())


def test_a_decision_line_with_no_spaces_keeps_its_spacing(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE)
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "WRITE", "replace_partition")

    assert path.read_bytes() == before.replace(b"WRITE=None", b'WRITE="replace_partition"')


def test_a_decision_line_is_rewritten_in_a_file_with_windows_line_ends(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE, newline="\r\n")
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    after = path.read_bytes()
    assert after == before.replace(
        'KIND    =   "rebuilt"'.encode(), 'KIND    =   "history"'.encode())
    assert after.count(b"\r\n") == before.count(b"\r\n")


def test_a_rewritten_decision_is_what_the_file_gives_when_imported_again(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    Project(root).write_decision("mart_dev.job_days", "WRITE", "append")
    _forget_tables()

    module = importlib.import_module("tables.mart_dev.job_days")
    assert module.WRITE == "append"
    assert module.KIND == "rebuilt"


def test_a_decision_the_file_has_no_line_for_is_refused_and_the_file_kept(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    before = path.read_bytes()

    with pytest.raises(ValueError, match="PERIOD_END"):
        Project(root).write_decision("mart_dev.job_days", "PERIOD_END", "2026-09-30")

    assert path.read_bytes() == before


def test_a_name_not_upper_case_is_no_decision_line_and_is_refused(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    before = path.read_bytes()

    with pytest.raises(ValueError, match="job_days"):
        Project(root).write_decision("mart_dev.job_days", "job_days", None)

    assert path.read_bytes() == before


def test_only_the_named_tables_file_is_rewritten(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    prod = _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))
    before = prod.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    assert prod.read_bytes() == before


# admin/databases.py: Dev and Prod, read as today


def test_the_dev_and_prod_settings_are_read_from_databases_py(root: Path) -> None:
    _write(root, "admin/databases.py", DATABASES_FILE)

    project = Project(root)

    assert project.dev == {"database": "mart_dev", "location_root": "/data/team/dev",
                           "run_as": "svc_team_dev"}
    assert project.prod == {"database": "mart_prod", "location_root": "/data/team/prod",
                            "run_as": "svc_team_prod"}


def test_a_database_given_as_its_name_alone_is_read_as_today(root: Path) -> None:
    _write(root, "admin/databases.py", 'DEV = "mart_dev"\nPROD = "mart_prod"\n')

    project = Project(root)

    assert project.dev == {"database": "mart_dev"}
    assert project.prod == {"database": "mart_prod"}


def test_a_setting_given_in_one_database_and_not_the_other_is_refused(root: Path) -> None:
    _write(root, "admin/databases.py",
           'DEV = {"database": "mart_dev", "run_as": "svc_team_dev"}\n'
           'PROD = {"database": "mart_prod"}\n')

    with pytest.raises(ValueError, match="run_as"):
        Project(root).dev
