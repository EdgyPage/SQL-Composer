"""What a user's files import from Toolbox 9: everything from `sqlglot_composer` itself.

`from sqlglot_composer import Project, SavedTable, Table` is the one import a user learns
(toolbox-9-build ticket 42). No file 9 writes into a Project, for any action, may import from a
file inside the Toolbox's folder or hold a module's working name, `project_9` or `tables_9`.
What the Upgrade writes is read in `test_to_9_accepted.py`, on whole Projects.
"""

from __future__ import annotations

import datetime
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
import test_upgrades
from conftest import ROOT, project_on_the_path, toolbox_module
from test_convert import HIVE

import sqlglot_composer
from formula_workbook_examples import EXAMPLES_FOLDER
from sqlglot_composer import notebooks, onboarding
from sqlglot_composer.core.describe import StandIn

PROJECT_MODULES = ("tables", "building_blocks", "warehouse")
WORKING_NAME = re.compile(r"\b(?:project|tables)_9\b")
INSIDE_THE_TOOLBOX = re.compile(r"^[ \t]*(?:from|import) sqlglot_composer\..*", re.MULTILINE)
DATABASES_FILE = ('DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
                  'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n')
JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer import Project, SavedTable, Table

job_events = Table("ops.job_events", columns={"job_id": "bigint", "dt": "string"},
                   partitioned_by=["dt"])
'''
JOBS_SEEN_FILE = '''"""mart_dev.jobs_seen - each job of one day."""
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT_DISTINCT, WHERE, SavedTable, Statement, create_table,
    equals, statement,
)
from tables.ops.job_events import job_events

jobs_seen = SavedTable("mart_dev.jobs_seen", columns={"job_id": "bigint"},
                       location="/data/team/dev/mart_dev.db/jobs_seen")


def create() -> Statement:
    return create_table(jobs_seen, may_exist=True)


def write() -> Statement:
    return statement(INSERT_OVERWRITE(jobs_seen), SELECT_DISTINCT(job_events.job_id),
                     FROM(job_events), WHERE(equals(job_events.dt, "2026-09-24")))
'''


def _code_in(path: Path) -> str:
    """A script's text, or a notebook's code cells as one text. A Template's text has blanks to
    fill in, so it is never parsed."""
    if path.suffix == ".ipynb":
        return "\n".join(text for kind, text in notebooks.read_cells(path) if kind == "code")
    return path.read_text(encoding="utf-8")


def wrong_imports(folder: Path) -> list[str]:
    """Each line under a Project's folder that names a module by its working name, in any
    file, or whose code imports from a file inside the Toolbox. What admin/removed/ keeps is
    left out."""
    found = []
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder).as_posix()
        if (not path.is_file() or "__pycache__" in path.parts
                or relative.startswith("admin/removed/")):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = [line for line in text.splitlines() if WORKING_NAME.search(line)]
        if path.suffix in (".py", ".ipynb"):
            lines += INSIDE_THE_TOOLBOX.findall(_code_in(path))
        found += [f"{relative}: {line.strip()[:120]}" for line in lines]
    return found


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project just started, worked in from its admin/ folder, its two Databases filled in."""
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    with project_on_the_path(root, PROJECT_MODULES):
        toolbox_module("project").start()
        (root / "admin/databases.py").write_text(DATABASES_FILE, encoding="utf-8")
        monkeypatch.chdir(root / "admin")
        yield root


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _warehouse() -> StandIn:
    table = sqlglot_composer.Table("ops.job_events", columns={
        "job_id": "bigint", "minutes": "int", "dt": "string"}, partitioned_by=["dt"])
    return StandIn(table, partitions={"ops.job_events": ["dt=2026-09-23", "dt=2026-09-24"]})


# --- The one import ---------------------------------------------------------------------------


def test_table_files_written_with_the_one_import_open_in_a_project(started: Path) -> None:
    _write(started, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(started, "tables/mart_dev/jobs_seen.py", JOBS_SEEN_FILE)

    project = sqlglot_composer.Project("..")

    assert project.table("ops.job_events").latest_partition(_warehouse()) == datetime.date(
        2026, 9, 24)
    jobs_seen = project.table("mart_dev.jobs_seen")
    assert isinstance(jobs_seen, sqlglot_composer.SavedTable)
    assert "INSERT OVERWRITE TABLE mart_dev.jobs_seen" in jobs_seen.hive()


def test_project_start_makes_a_project_in_the_folder_you_work_in(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    report = repr(sqlglot_composer.Project.start())

    assert report.startswith("Started a Project")
    assert (tmp_path / "admin/workbench.ipynb").is_file()
    assert sqlglot_composer.Project(tmp_path).tables == []


# --- What 9 writes into a Project -------------------------------------------------------------


def test_start_writes_only_the_one_import(started: Path) -> None:
    assert wrong_imports(started) == []


def test_a_new_scheduled_run_holds_only_the_one_import(started: Path) -> None:
    toolbox_module("project").Project(started).new_scheduled_run("daily")

    assert wrong_imports(started / "scheduled_runs/daily") == []


def test_add_table_writes_only_the_one_import(started: Path) -> None:
    onboarding.add_table("ops.job_events", _warehouse())

    assert (started / "tables/ops/job_events.py").is_file()
    assert wrong_imports(started / "tables") == []


@pytest.mark.parametrize("hive", [
    HIVE,
    'SELECT job_id FROM ops.job_events WHERE minutes > <PARM="N"/>',
    "SELECT job_id, minutes FROM ops.job_events WHERE (",
    "CREATE TABLE reports.days (job_id BIGINT);",
], ids=["a query", "a Script tag", "columns not known", "a CREATE alone"])
def test_convert_writes_only_the_one_import(started: Path, hive: str) -> None:
    onboarding.convert("slow", hive, query=_warehouse())

    assert list((started / "tables/mart_dev").glob("*.py"))
    assert wrong_imports(started / "tables") == []


def test_a_workbook_the_builder_writes_converts_to_only_the_one_import(started: Path) -> None:
    file = "03_power_query.xlsx"
    shutil.copyfile(EXAMPLES_FOLDER / file, file)

    onboarding.convert_workbook(file, database="ops")

    assert list((started / "tables/mart_dev").glob("*.py"))
    assert wrong_imports(started / "tables") == []


def test_a_promoted_table_holds_only_the_one_import(started: Path) -> None:
    onboarding.convert("slow", HIVE, query=_warehouse())

    toolbox_module("project").Project(started).table("mart_dev.slow").promote()

    assert (started / "tables/mart_prod/slow.py").is_file()
    assert wrong_imports(started / "tables/mart_prod") == []


@pytest.mark.parametrize("name", ["starter", "intermediate"])
def test_an_example_project_holds_only_the_one_import(name: str) -> None:
    assert wrong_imports(ROOT / "example_projects" / name) == []


# --- What the Upgrade tells you to write ------------------------------------------------------


def test_the_upgrade_marks_an_old_call_with_the_one_import(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = shutil.copytree(test_upgrades.UPGRADE_FROM / "8.12" / "starter",
                           tmp_path / "starter")
    calls = ["project.start()", 'project.new_block("days")', "project.scan_hive()"]
    script = copy / "analysis.py"
    script.write_text("from sqlglot_composer import project\n\n" + "\n".join(calls) + "\n",
                      encoding="utf-8")

    test_upgrades._upgrade_with_9(copy, monkeypatch)

    lines = script.read_text(encoding="utf-8").splitlines()
    marks = [lines[lines.index(call) - 1] for call in calls]
    for mark in marks:
        assert mark.startswith("# UPGRADE 9.0: ")
        assert "`from sqlglot_composer import Project`" in mark
    assert "Project.start()" in marks[0]


def test_a_scheduled_runs_start_call_needs_no_mark(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """9 keeps project.start(), and from a run's folder, inside a Project, refuses it as 8.x
    did. A call 9 lacks gets a box, and no line of a run is marked."""
    copy = shutil.copytree(test_upgrades.UPGRADE_FROM / "8.12" / "starter",
                           tmp_path / "starter")
    run = copy / "scheduled_runs/my_run/my_run.ipynb"
    run.parent.mkdir(parents=True)
    notebooks.write_notebook(run, [("code", "from sqlglot_composer import project\n"
                                            "project.start()\nproject.scan_hive()")])

    before = run.read_bytes()

    test_upgrades._upgrade_with_9(copy, monkeypatch)

    assert run.read_bytes() == before
    checklist = (copy / "admin/upgrade_9.0.md").read_text(encoding="utf-8")
    # The other box says where each table's .hql is now (ticket 86).
    [box, moved] = [line for line in checklist.splitlines() if line.startswith("- [ ] ")]
    assert "tables/mart__team_day/mart__team_day.hql is now tables/mart/team_day.hql" in moved
    assert box.startswith("- [ ] scheduled_runs/my_run/my_run.ipynb, cell 1, line 3: Toolbox "
                          "9's Project has no scan_hive")
