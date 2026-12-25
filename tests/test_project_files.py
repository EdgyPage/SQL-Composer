"""Each kind of thing in a Project, as data, and 8.x's registry, read: Toolbox 7.1's ticket 12.

project_files.py holds, for a Table folder, a Table reference, a Building block and a Scheduled
run, its path, its label and how it is archived; and it is the one reader of 8.x's registry,
admin/registry.csv, which the Upgrade to 9 reads. These tests read the kinds as data, in a
folder of their own, and never change the folder the test runs in.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from sqlglot_composer import project_files
from sqlglot_composer.project_files import (
    BUILDING_BLOCK,
    REGISTRY,
    REFERENCE,
    SCHEDULED_RUN,
    TABLE_FOLDER,
    FileKind,
    Registry,
    files_under,
)

NOW = datetime.datetime(2026, 10, 21, 9, 30, 0)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A folder with a Project's folders, and nothing else."""
    for folder in ("admin", "references", "building_blocks", "tables"):
        (tmp_path / folder).mkdir()
    return tmp_path


# --- The kinds, as data -----------------------------------------------------------------------


@pytest.mark.parametrize(("kind", "stem", "shown"), [
    (TABLE_FOLDER, "mart__daily_job_runs",
     "tables/mart__daily_job_runs/"),
    (REFERENCE, "ops__jobs", "references/ops__jobs.py"),
    (BUILDING_BLOCK, "runs_per_job", "building_blocks/runs_per_job.py"),
    (SCHEDULED_RUN, "weekly", "scheduled_runs/weekly/"),
])
def test_a_stem_gives_its_path_in_the_project(
        tmp_path: Path, kind: FileKind, stem: str, shown: str) -> None:
    assert kind.shown(stem) == shown
    assert kind.path(tmp_path, stem) == tmp_path / shown.rstrip("/")


def test_a_table_notebook_is_named_as_its_table_folder() -> None:
    assert project_files.table_notebook("mart__daily_job_runs") == (
        "tables/mart__daily_job_runs/mart__daily_job_runs.ipynb")
    assert project_files.table_stem("mart.daily_job_runs") == "mart__daily_job_runs"


def test_the_table_references_leave_out_a_database_module(root: Path) -> None:
    (root / "references" / "ops__jobs.py").write_text("# by hand", encoding="utf-8")
    (root / "references" / "__init__.py").write_text("", encoding="utf-8")
    (root / "references" / "ops.py").write_text(
        f'"""ops{project_files.DATABASE_TITLE}\n"""\n', encoding="utf-8")
    (root / "references" / "notes.txt").write_text("", encoding="utf-8")
    assert project_files.table_references(root) == [root / "references" / "ops__jobs.py"]


@pytest.mark.parametrize(("kind", "stem", "moved"), [
    (TABLE_FOLDER, "mart__daily_job_runs",
     "admin/removed/20261021-093000-mart__daily_job_runs/"),
    (REFERENCE, "ops__jobs", "admin/removed/20261021-093000-ops__jobs.py"),
    (BUILDING_BLOCK, "runs_per_job", "admin/removed/20261021-093000-runs_per_job.py"),
])
def test_each_kind_is_archived_named_by_the_time(
        root: Path, kind: FileKind, stem: str, moved: str) -> None:
    path = kind.path(root, stem)
    if kind.is_folder:
        (path / "lineage").mkdir(parents=True)
    else:
        path.write_text("# mine", encoding="utf-8")
    assert kind.archive(root, stem, NOW) == moved
    assert not path.exists()
    assert (root / moved.rstrip("/")).exists()


def test_the_files_under_a_folder_leave_out_the_copies_jupyter_and_python_keep(
        tmp_path: Path) -> None:
    # The Project's own folder can be inside one of those: only the folders in it count.
    blocks = tmp_path / ".ipynb_checkpoints" / "building_blocks"
    yours = ["costs.py", "notes.md", "prod/costs.py"]
    copies = [".ipynb_checkpoints/costs-checkpoint.py", "__pycache__/costs.cpython-313.pyc",
              "prod/.ipynb_checkpoints/costs-checkpoint.py"]
    for name in [*yours, *copies]:
        (blocks / name).parent.mkdir(parents=True, exist_ok=True)
        (blocks / name).write_text("", encoding="utf-8")
    assert files_under(blocks) == [blocks / name for name in yours]
    assert files_under(blocks, "*.py") == [blocks / "costs.py", blocks / "prod/costs.py"]
    assert files_under(blocks / "gone") == []


# --- The registry -----------------------------------------------------------------------------


def test_the_registry_gives_the_names_in_force(root: Path) -> None:
    (root / REGISTRY).write_text(
        "kind,table,created_at,removed_at\n"
        "table_folder,mart.daily_job_runs,2026-10-21 09:30:00,2026-10-22 08:00:05\n"
        "reference,mart.daily_job_runs,2026-10-21 09:30:00,\n"
        "building_block,runs_per_job,2026-10-21 09:30:00,\n"
        # A name listed again after its removal is in force once.
        "reference,ops.jobs,2026-10-21 09:30:00,2026-10-21 09:40:00\n"
        "reference,ops.jobs,2026-10-22 08:00:05,\n", encoding="utf-8")
    registry = Registry(root)
    assert registry.in_force(TABLE_FOLDER) == []
    assert registry.in_force(REFERENCE) == ["mart.daily_job_runs", "ops.jobs"]
    assert registry.listed(BUILDING_BLOCK, "runs_per_job")
    assert not registry.listed(BUILDING_BLOCK, "mart.daily_job_runs")
