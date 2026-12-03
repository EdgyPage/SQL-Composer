"""Nothing left behind (Toolbox 8.11, ticket 07): a Project action that refuses partway writes
nothing, the Project's files as before, byte for byte; a table convert fails leaves no Table
reference behind; and check() names each stray it couldn't see before, with the call that
removes it, and none in the Example projects."""

from __future__ import annotations

import datetime
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import ROOT, forget_the_projects_modules, toolbox_module, tree_state

import example_database
from sqlglot_composer import project

decisions = toolbox_module("decisions")

NOW = datetime.datetime(2026, 12, 3, 9, 30, 0)
DEV = "mart_dev"
RUNS_QUERY = "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'"
JOBS_QUERY = "SELECT j.job_id FROM ops.jobs j"

# A script as another team wrote it, from test_final_queries: a staging table, a table it
# writes, then the Final query, which convert makes a Saved table of its own.
FAILS = """\
SET hive.exec.parallel=true;
DROP TABLE IF EXISTS ops_reports.failed_runs;
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id, r.dt
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
CREATE TABLE IF NOT EXISTS ops_reports.job_fails (job_id BIGINT, fails BIGINT);
INSERT OVERWRITE TABLE ops_reports.job_fails
SELECT f.job_id, COUNT(*) AS fails
FROM ops_reports.failed_runs f
GROUP BY f.job_id;
SELECT j.job_id, j.fails
FROM ops_reports.job_fails j
WHERE j.fails > 0;
"""
FINAL = f"{DEV}.fails"

# A table that reads its own rows, and a table no DESCRIBE can find, so convert writes its
# Table reference first, then can't make it.
READS_ITSELF_AND_A_MISSING_TABLE = """\
INSERT OVERWRITE TABLE ops_reports.job_totals
SELECT t.job_id, t.runs + COUNT(*) AS runs
FROM ops_reports.job_totals t
JOIN ops.no_such_table n ON n.job_id = t.job_id
GROUP BY t.job_id, t.runs;
"""


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, left off Python's path afterwards with its
    modules, which a convert puts there, so another test reads its own."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def convert(root: Path, name: str, scripts: dict[str, str]) -> str:
    """Convert the scripts, each by its file's name, as one batch named `name`: the report."""
    for file, text in scripts.items():
        (root / file).write_text(text, encoding="utf-8")
    return repr(project.convert(name, files=list(scripts), query=missing_tables_query,
                                database="ops"))


def missing_tables_query(hive: str) -> pd.DataFrame:
    """The Example database, where a table named no_such_table, or ops_reports.job_totals,
    isn't found, as a warehouse says."""
    if "no_such_table" in hive or "ops_reports.job_totals" in hive:
        raise RuntimeError("Table not found")
    return example_database.query(hive)


def a_finished_batch_named(root: Path, name: str) -> None:
    """A finished batch's folder named `name`, which a new batch of that name is refused for,
    once new_table has added the Table references its query reads."""
    finished = root / "admin" / "workflows" / "convert" / "finished" / name
    finished.mkdir(parents=True)
    (finished / "batch.md").write_text("# A batch finished before\n", encoding="utf-8")


# --- A Project action refused partway writes nothing -----------------------------------------


def test_new_table_from_a_query_refused_after_adding_references_writes_nothing(
        started: Path) -> None:
    # The Table reference of ops.job_runs, which the query reads, was added and registered
    # before the batch's name was refused, and stayed (8.10).
    a_finished_batch_named(started, "failed_jobs")
    before = tree_state(started)
    with pytest.raises(FileExistsError, match="finished"):
        project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": RUNS_QUERY},
                          query=example_database.query)
    assert tree_state(started) == before


def test_new_table_for_a_list_keeps_the_names_done_and_writes_nothing_of_the_refused_one(
        started: Path) -> None:
    a_finished_batch_named(started, "job_ids")
    with pytest.raises(FileExistsError) as refused:
        project.new_table([f"{DEV}.runs_on_day", f"{DEV}.job_ids"],
                          queries={"runs_on_day": RUNS_QUERY, "job_ids": JOBS_QUERY},
                          query=example_database.query)
    assert f"Done before it, and kept: {DEV}.runs_on_day." in refused.value.__notes__[0]
    assert (started / "tables" / f"{DEV}__runs_on_day").is_dir()
    assert (started / "references" / "ops__job_runs.py").is_file()
    # ops.jobs is read by the refused name's query alone: its Table reference isn't written.
    assert not (started / "references" / "ops__jobs.py").exists()
    assert "ops.jobs" not in (started / "admin" / "registry.csv").read_text(encoding="utf-8")


def test_write_decisions_refused_after_leaving_a_table_out_writes_nothing(
        started: Path) -> None:
    # "keep": False moved the Final query's files to admin/removed/ before a "sources" answer
    # whose DESCRIBE fails was refused, and they stayed moved (8.10).
    convert(started, "fails", {"fails.hql": FAILS})
    # SOURCES, as convert writes it for a table made from a workbook, so a "sources" answer
    # names a table to add a Table reference for.
    reference = started / "references" / f"{DEV}__job_fails_ops_reports.py"
    sources = decisions.sources_block({"ops.table1": "Table1 of runs.xlsx"})
    reference.write_text(reference.read_text(encoding="utf-8") + "\n" + "\n".join(sources)
                         + "\n", encoding="utf-8")
    before = tree_state(started)
    with pytest.raises(ValueError, match="no_such_table"):
        project.write_decisions(
            {FINAL: {"keep": False},
             f"{DEV}.job_fails_ops_reports": {"sources": {"ops.table1": "ops.no_such_table"}}},
            tables=project.batch_tables("fails"), query=missing_tables_query)
    assert tree_state(started) == before
    assert FINAL in project.batch_tables("fails")


def test_a_refusal_naming_a_table_whose_describe_fails_says_nothing_was_written(
        started: Path) -> None:
    with pytest.raises(ValueError) as refused:
        project.new_table(f"{DEV}.missing_rows", queries={
            "missing_rows": "SELECT n.job_id FROM ops.no_such_table n"},
            query=missing_tables_query)
    said = " ".join(str(refused.value).split())
    assert "is kept" not in said
    assert "it wrote nothing for this table: your files are as they were before it" in said


def test_new_run_value_refused_after_adding_a_reference_writes_nothing(started: Path) -> None:
    before = tree_state(started)
    with pytest.raises(ValueError, match="partition"):
        project.new_run_value("latest_job", latest_partition="ops.jobs.job_id",
                              query=example_database.query)
    assert tree_state(started) == before


# --- A table convert can't make leaves no Table reference -------------------------------------


def test_a_table_reading_itself_that_fails_leaves_no_table_reference(started: Path) -> None:
    references = started / "references"
    before = tree_state(references)
    report = convert(started, "totals", {"totals.hql": READS_ITSELF_AND_A_MISSING_TABLE})
    assert f"{DEV}.job_totals_ops_reports" in report and "no_such_table" in report
    # The only tables it reads, ops.no_such_table and its own, have no DESCRIBE: nothing in
    # references/ changes, byte for byte, nor is anything kept in admin/removed/.
    assert tree_state(references) == before
    assert not (started / "admin" / "removed").exists() or not any(
        (started / "admin" / "removed").iterdir())
    record = (started / "admin" / "workflows" / "convert" / "totals" / "written.json")
    assert f"{DEV}__job_totals_ops_reports" not in record.read_text(encoding="utf-8")
    assert "references/" not in repr(project.check())


# --- check() names each stray, with the call that removes it ----------------------------------


def test_check_names_a_table_reference_no_row_names_with_its_remove_call(
        started: Path) -> None:
    (started / "references" / "ops__jobs.py").write_text("# written by hand\n",
                                                         encoding="utf-8")
    said = repr(project.check())
    assert ('references/ops__jobs.py: project.register("ops.jobs"), or '
            'project.remove_reference("ops.jobs")') in said


def test_check_names_a_conversion_folder_no_row_names_with_its_remove_call(
        started: Path) -> None:
    batch = started / "admin" / "workflows" / "convert" / "left"
    batch.mkdir(parents=True)
    (batch / "batch.md").write_text("# left behind\n", encoding="utf-8")
    a_finished_batch_named(started, "done_by_hand")
    # A folder of your own scripts there is no batch: it holds no batch.md nor written.json.
    (started / "admin" / "workflows" / "convert" / "my_scripts").mkdir()
    said = repr(project.check())
    assert 'admin/workflows/convert/left/: project.remove_conversion("left")' in said
    assert ('admin/workflows/convert/finished/done_by_hand/: '
            'project.remove_conversion("done_by_hand")') in said
    assert "my_scripts" not in said
    project.remove_conversion(["left", "done_by_hand"])
    assert "remove_conversion" not in repr(project.check())


FRESH_NOTEBOOK = ("admin/workflows/convert/fails/fresh/tables/mart_dev__fails/"
                  "mart_dev__fails.ipynb")


def changed_notebook(root: Path) -> Path:
    """The Final query's notebook, as convert wrote it, changed by you."""
    notebook = root / "tables" / f"{DEV}__fails" / f"{DEV}__fails.ipynb"
    notebook.write_text(notebook.read_text(encoding="utf-8").replace("# Try it", "# Mine"),
                        encoding="utf-8")
    return notebook


def test_check_names_a_fresh_copy_with_the_convert_call_that_clears_it(started: Path) -> None:
    # The user's decision (2026-12-03): "(a) Convert archives it".
    convert(started, "fails", {"fails.hql": FAILS})
    changed_notebook(started)
    convert(started, "fails", {"fails.hql": FAILS})
    assert (started / FRESH_NOTEBOOK).is_file()
    said = repr(project.check())
    assert f'  {FRESH_NOTEBOOK}: project.convert("fails", ...)' in said
    assert "overwrite=True" in said


def test_convert_archives_the_fresh_copies_of_the_run_before(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    notebook = changed_notebook(started)
    convert(started, "fails", {"fails.hql": FAILS})
    # Your file made as the fresh copy is: the next run needs none, and the old one goes.
    notebook.write_bytes((started / FRESH_NOTEBOOK).read_bytes())
    report = convert(started, "fails", {"fails.hql": FAILS})
    assert not (started / "admin" / "workflows" / "convert" / "fails" / "fresh").exists()
    archived = (started / "admin" / "removed" / "20261203-093000-fails" / "fresh" / "tables"
                / f"{DEV}__fails" / f"{DEV}__fails.ipynb")
    assert archived.is_file()
    assert "admin/removed/20261203-093000-fails/fresh/" in report
    assert "fresh/" not in repr(project.check())


def test_convert_writes_a_fresh_copy_again_while_yours_still_differs(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    changed_notebook(started)
    convert(started, "fails", {"fails.hql": FAILS})
    convert(started, "fails", {"fails.hql": FAILS})
    assert (started / FRESH_NOTEBOOK).is_file()
    assert (started / "admin" / "removed" / "20261203-093000-fails" / "fresh").is_dir()
    # A run in the same second never writes over the copies one before it moved.
    convert(started, "fails", {"fails.hql": FAILS})
    assert (started / "admin" / "removed" / "20261203-093000-fails-2" / "fresh").is_dir()


def test_a_batch_finished_moves_its_fresh_copies_to_admin_removed(started: Path) -> None:
    # No convert of a finished batch runs to move them, so finishing moves them.
    convert(started, "fails", {"fails.hql": FAILS})
    changed_notebook(started)
    convert(started, "fails", {"fails.hql": FAILS})
    batches = started / "admin" / "workflows" / "convert"
    (batches / "finished").mkdir()  # as compare_batch makes it
    moved =toolbox_module("project")._finish_batch(started, batches / "fails",
                                                    batches / "finished" / "fails")
    assert "its fresh copies to admin/removed/20261203-093000-fails/fresh/" in moved
    assert not (batches / "finished" / "fails" / "fresh").exists()
    assert "fresh/" not in repr(project.check())


def test_check_names_no_registered_conversion_folder(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    assert "admin/workflows/convert/fails/" not in repr(project.check())


@pytest.mark.parametrize("name", ["starter", "intermediate"])
def test_check_names_no_stray_in_the_example_projects(
        name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shutil.copytree(ROOT / "example_projects" / name, tmp_path, dirs_exist_ok=True)
    forget_the_projects_modules()
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.chdir(tmp_path / "admin")
    try:
        said = repr(project.check())
    finally:
        forget_the_projects_modules()
    assert "Not registered" not in said and "remove_conversion" not in said
