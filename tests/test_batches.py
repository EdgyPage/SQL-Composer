"""A Conversion of a batch: several scripts of Hive, each of several statements, made Saved
tables in the user's Dev Database. Toolbox 8.0, ticket 13.

project.convert(name, files=[...]) splits each script into its statements and orders them by
what reads what; each table the batch creates becomes a Saved table in the Dev Database,
named <table>_<its database>, with a Table folder and a Table reference, and every statement
that reads it reads that name. Tables it only reads keep their names. It runs here on the
Example database.
"""

from __future__ import annotations

import datetime
import re
import sys
import traceback
import warnings
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import forget_the_projects_modules, toolbox_module, tree_state, unconnected_query

import example_database
from sqlglot_composer import (
    project,
    run_execute,
    set_admin_log,
    to_hive,
)

NOW = datetime.datetime(2026, 10, 31, 9, 30, 0)

# Two scripts as another team wrote them, the second reading the table the first creates. The
# second is given first: the batch orders them by what reads what.
WEEKLY = """\
SET hive.exec.parallel=true;
DROP TABLE IF EXISTS ops_reports.failed_runs;
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id, r.dt
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
"""
DAILY = """\
CREATE TABLE IF NOT EXISTS ops_reports.fails_per_job (job_id BIGINT, fails BIGINT)
PARTITIONED BY (dt STRING) STORED AS ORC;
INSERT OVERWRITE TABLE ops_reports.fails_per_job PARTITION (dt='2026-09-24')
SELECT f.job_id, COUNT(*) AS fails
FROM ops_reports.failed_runs f
GROUP BY f.job_id;
ANALYZE TABLE ops_reports.fails_per_job COMPUTE STATISTICS;
"""
DEV = "mart_dev"
PROPOSED = toolbox_module("decisions").PROPOSED


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, left off Python's path afterwards with its
    modules, which a convert puts there, so another test reads its own."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    (tmp_path / "daily.hql").write_text(DAILY, encoding="utf-8")
    (tmp_path / "weekly.hql").write_text(WEEKLY, encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


@pytest.fixture
def batch(started: Path) -> str:
    return repr(project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                                query=example_database.query, database="ops"))


def checklist(root: Path, table: str) -> str:
    stem = table.replace(".", "__")
    return (root / "tables" / stem / "conversion" / "checklist.md").read_text(encoding="utf-8")


def batch_folder(root: Path) -> Path:
    return root / "admin" / "workflows" / "convert" / "ops_reports"


def reference(root: Path, table: str) -> str:
    stem = table.replace(".", "__")
    return (root / "references" / f"{stem}.py").read_text(encoding="utf-8")


def logic(root: Path, table: str) -> str:
    stem = table.replace(".", "__")
    cells = toolbox_module("notebooks").read_cells(root / "tables" / stem / f"{stem}.ipynb")
    return next(text for kind, text in cells if kind == "code" and text.startswith("# logic"))


# --- Its Dev Database ----------------------------------------------------------------------


def test_a_batch_needs_the_dev_database_filled_in(started: Path) -> None:
    databases = started / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8").replace(f'"{DEV}"',
                                                                         '"<DEV_DATABASE>"'),
                         encoding="utf-8")
    with pytest.raises(ValueError, match="DEV in admin/databases.py"):
        project.convert("ops_reports", files=["weekly.hql"], query=example_database.query)
    assert not (started / "tables" / "mart_dev__failed_runs_ops_reports").exists()


def test_check_names_databases_py_once_a_conversion_is_started(started: Path) -> None:
    databases = started / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8").replace(f'"{DEV}"',
                                                                         '"<DEV_DATABASE>"'),
                         encoding="utf-8")
    assert "databases.py" not in repr(project.check())
    notebooks = toolbox_module("notebooks")
    path = started / "admin" / "workflows" / "convert" / "convert.ipynb"
    number = next(number for number, (kind, text) in enumerate(notebooks.read_cells(path), 1)
                  if kind == "code" and text.startswith("NAME ="))
    notebooks.write_cell_text(path, number, 'NAME = "ops_reports"')
    assert "admin/databases.py: fill in DEV" in repr(project.check())


# --- Names in dev --------------------------------------------------------------------------


def test_each_table_the_batch_creates_is_a_saved_table_in_dev(started: Path,
                                                               batch: str) -> None:
    for table in ("mart_dev.failed_runs_ops_reports", "mart_dev.fails_per_job_ops_reports"):
        stem = table.replace(".", "__")
        assert (started / "tables" / stem / f"{stem}.ipynb").is_file(), table
        assert f'"{table}"' in reference(started, table)
    # A table it only reads keeps its name, and its Table reference comes from DESCRIBE.
    assert (started / "references" / "ops__job_runs.py").is_file()
    assert not (started / "references" / "mart_dev__job_runs_ops.py").exists()


def test_a_table_reference_convert_adds_has_its_key_proposed(started: Path, batch: str) -> None:
    # Toolbox 8.10, ticket 02: every reference added for you has its Key proposed, to accept,
    # as the references Workflow proposes one; convert's own too.
    added = (started / "references" / "ops__job_runs.py").read_text(encoding="utf-8")
    (key_line,) = [line for line in added.split("\n") if line.strip().startswith("key=")]
    assert key_line.startswith('    key=None,  # TODO: proposed ["run_id"], checked')
    assert '"""ops.job_runs - One row per run_id."""' in added


def test_a_statement_that_reads_a_created_table_reads_its_dev_copy(started: Path,
                                                                    batch: str) -> None:
    fails = logic(started, "mart_dev.fails_per_job_ops_reports")
    assert "from references import mart_dev" in fails
    assert "mart_dev.failed_runs_ops_reports" in fails
    assert "ops_reports" not in fails.replace("_ops_reports", "")


def test_the_statements_are_in_the_order_of_what_reads_what(started: Path, batch: str) -> None:
    index = (batch_folder(started) / "batch.md").read_text(encoding="utf-8")
    assert index.index("failed_runs_ops_reports") < index.index("fails_per_job_ops_reports")
    # Each script is read where it is, never copied (Toolbox 8.5, ticket 03).
    assert "2 scripts, each read where it is: daily.hql and weekly.hql." in index
    assert not (batch_folder(started) / "scripts").exists()


def test_each_statement_that_becomes_nothing_or_hive_is_listed(started: Path,
                                                               batch: str) -> None:
    index = (batch_folder(started) / "batch.md").read_text(encoding="utf-8")
    assert "DROP TABLE IF EXISTS ops_reports.failed_runs" in index
    assert "SET hive.exec.parallel" in index
    # The statement no step makes stays Hive, an Unchecked statement, its names swapped.
    assert 'unchecked_hive("ANALYZE TABLE mart_dev.fails_per_job_ops_reports' in index


# --- Table references ----------------------------------------------------------------------


def test_a_create_gives_its_tables_columns_types_and_partitions(started: Path,
                                                               batch: str) -> None:
    text = reference(started, "mart_dev.fails_per_job_ops_reports")
    assert '"job_id": "bigint"' in text and '"fails": "bigint"' in text
    assert '"dt": "string"' in text and 'partitioned_by=["dt"]' in text
    assert "<COLUMN_TYPE>" not in text and 'key=["job_id", "dt"],  # proposed' in text


def test_a_create_as_select_takes_its_columns_from_its_query(started: Path,
                                                             batch: str) -> None:
    text = reference(started, "mart_dev.failed_runs_ops_reports")
    assert '"run_id": "bigint"' in text and '"job_id": "bigint"' in text
    assert '"dt": "string"' in text and "<COLUMN_TYPE>" not in text


def test_a_source_whose_describe_fails_is_named_and_the_rest_written(started: Path) -> None:
    (started / "more.hql").write_text(
        "CREATE TABLE ops_reports.notes AS SELECT n.team FROM ops.no_such_table n;\n" + WEEKLY,
        encoding="utf-8")
    report = repr(project.convert("ops_reports", files=["more.hql"],
                                  query=example_database.query, database="ops"))
    assert "ops.no_such_table" in report
    assert (started / "tables" / "mart_dev__failed_runs_ops_reports").is_dir()


# --- Refusals ------------------------------------------------------------------------------


def test_a_convert_with_no_connection_refuses_at_once_and_writes_nothing(started: Path) -> None:
    # Usability run W11 (2026-11-28): convert's query, the Project's own, before the notebook's
    # setup cell connected, skipped each table "DESCRIBE failed" and logged "worked", making 0
    # Saved tables. It stops before writing anything, saying to fill in connect(...).
    before = tree_state(started)
    with pytest.raises(RuntimeError) as refused:
        project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                        query=unconnected_query(started), database="ops")
    said = " ".join(str(refused.value).split())
    assert ('project.convert("ops_reports", ...) wrote nothing: this notebook '
            "hasn't connected to the warehouse yet, so your query couldn't send DESCRIBE "
            "ops.job_runs.") in said
    # The step first, then short reasons (the beginner reader of 8.10's fixes, 2026-11-28).
    fix = said[said.index("Usual fix:"):]
    assert fix.startswith("Usual fix: Delete the # and the space after it at the start of the "
                          "line # connect(your_connection), in this notebook's first code "
                          "cell, its setup cell")
    # Why a line must be on its own, and the other cause: a kernel restarted, or a connection
    # given in another notebook.
    assert "A line pasted at the end of a # line never runs." in said
    assert ("A restarted kernel, or another notebook, doesn't connect this one: run its setup "
            "cell again.") in said
    assert ("Until this notebook connects, your query sends nothing, so none of those Table "
            "references could be written.") in said
    # One message, the Toolbox's: not warehouse.py's refusal above it, "During handling of
    # the above exception" between them (the beginner reader of W11's fixes, 2026-11-28).
    shown = "".join(traceback.format_exception(refused.value))
    assert "During handling of the above exception" not in shown
    assert "No connection: call connect(...) first." not in shown
    assert tree_state(started) == before


def test_two_tables_that_read_each_other_are_refused(started: Path) -> None:
    # In one script, a read before its table's write reads the table as it was; across two
    # scripts, each must come first.
    (started / "x.hql").write_text("INSERT OVERWRITE TABLE a.x SELECT y.id FROM a.y y;\n",
                                   encoding="utf-8")
    (started / "y.hql").write_text("INSERT OVERWRITE TABLE a.y SELECT x.id FROM a.x x;\n",
                                   encoding="utf-8")
    with pytest.raises(ValueError, match=r"a\.x.*a\.y|a\.y.*a\.x"):
        project.convert("loop", files=["x.hql", "y.hql"], query=example_database.query)


def test_two_tables_with_one_dev_name_are_refused_until_one_is_renamed(started: Path) -> None:
    # x in a_b and x_a in b are both x_a_b in dev.
    (started / "clash.hql").write_text(
        "CREATE TABLE a_b.x AS SELECT j.job_id FROM ops.jobs j;\n"
        "CREATE TABLE b.x_a AS SELECT j.job_id FROM ops.jobs j;\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"a_b\.x.*b\.x_a"):
        project.convert("clash", files=["clash.hql"], query=example_database.query)
    assert not (started / "tables" / "mart_dev__x_a_b").exists()
    project.convert("clash", files=["clash.hql"], query=example_database.query,
                    rename={"b.x_a": "x_a_other"})
    assert (started / "tables" / "mart_dev__x_a_b").is_dir()
    assert (started / "tables" / "mart_dev__x_a_other").is_dir()


def test_one_query_alone_is_a_saved_table_named_for_the_batch(started: Path) -> None:
    project.convert("failed", "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'",
                    query=example_database.query)
    assert (started / "tables" / "mart_dev__failed" / "mart_dev__failed.ipynb").is_file()
    assert '"run_id": "bigint"' in reference(started, "mart_dev.failed")


def test_two_scripts_with_one_file_name_are_refused(started: Path) -> None:
    # Each script is kept in the batch's folder by its file's name, and a query alone named
    # for it: two of one name would be one.
    for folder in ("a", "b"):
        (started / folder).mkdir()
        (started / folder / "sales.hql").write_text(
            "SELECT j.job_id FROM ops.jobs j;\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"sales\.hql"):
        project.convert("twice", files=["a/sales.hql", "b/sales.hql"],
                        query=example_database.query)
    assert not (started / "admin" / "workflows" / "convert" / "twice").exists()


def test_a_query_alone_named_like_a_table_the_batch_reads_is_refused(started: Path) -> None:
    # job_runs.hql's query would be ops.job_runs, which the other script reads.
    (started / "job_runs.hql").write_text("SELECT j.job_id FROM ops.jobs j;\n",
                                          encoding="utf-8")
    (started / "failed.hql").write_text(
        "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"(?s)ops\.job_runs.*Rename job_runs\.hql"):
        project.convert("clash", files=["job_runs.hql", "failed.hql"],
                        query=example_database.query, database="ops")


def test_a_query_alone_named_like_the_table_it_reads_is_refused(started: Path) -> None:
    with pytest.raises(ValueError, match=r"(?s)ops\.job_runs.*Name the batch otherwise"):
        project.convert("job_runs", "SELECT r.run_id FROM ops.job_runs r "
                        "WHERE r.dt = '2026-09-24'", query=example_database.query,
                        database="ops")


# --- What the spec review found -------------------------------------------------------------


def convert_script(root: Path, text: str) -> str:
    (root / "script.hql").write_text(text, encoding="utf-8")
    return repr(project.convert("script", files=["script.hql"], query=example_database.query,
                                database="ops"))


def test_a_comment_above_a_truncate_still_makes_its_insert_into_an_overwrite(
        started: Path) -> None:
    convert_script(started, "CREATE TABLE ops_reports.tot (job_id BIGINT);\n"
                            "-- empty it first\nTRUNCATE TABLE ops_reports.tot;\n"
                            "INSERT INTO ops_reports.tot SELECT j.job_id FROM ops.jobs j;\n")
    assert "INSERT_OVERWRITE(tot_ops_reports" in logic(started, "mart_dev.tot_ops_reports")
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert "`TRUNCATE TABLE ops_reports.tot`: nothing: the write after it" in index


def test_msck_repair_becomes_nothing(started: Path) -> None:
    convert_script(started, "CREATE TABLE ops_reports.tot AS SELECT j.job_id FROM ops.jobs j;\n"
                            "MSCK REPAIR TABLE ops_reports.tot;\n")
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert "`MSCK REPAIR TABLE ops_reports.tot`: nothing: write() adds" in index


def test_a_statement_sqlglot_reads_as_a_command_still_gets_its_names_swapped(
        started: Path) -> None:
    convert_script(started, "CREATE TABLE ops_reports.tot AS SELECT j.job_id FROM ops.jobs j;\n"
                            "LOAD DATA INPATH '/landing/tot' INTO TABLE ops_reports.tot;\n")
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert "INTO TABLE mart_dev.tot_ops_reports" in index


def test_a_create_with_no_write_still_gets_its_table_reference(started: Path) -> None:
    convert_script(started,
                   "CREATE TABLE ops_reports.lonely (a INT) PARTITIONED BY (dt STRING);\n"
                   "CREATE TABLE ops_reports.tot AS SELECT j.job_id FROM ops.jobs j;\n")
    text = reference(started, "mart_dev.lonely_ops_reports")
    assert '"a": "int"' in text and 'partitioned_by=["dt"]' in text
    # It has no logic, so no Table folder, and the report says so.
    assert not (started / "tables" / "mart_dev__lonely_ops_reports").exists()


def test_the_report_names_a_table_only_created_apart(started: Path) -> None:
    report = convert_script(
        started, "CREATE TABLE ops_reports.lonely (a INT);\n"
                 "CREATE TABLE ops_reports.tot AS SELECT j.job_id FROM ops.jobs j;\n")
    assert "into 1 Saved table in mart_dev: mart_dev.tot_ops_reports." in report
    assert ("A Table reference alone, since the scripts create it and never write it: "
            "mart_dev.lonely_ops_reports.") in report
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert ("- ops_reports.lonely: mart_dev.lonely_ops_reports, its Table reference alone, "
            "references/mart_dev__lonely_ops_reports.py") in index


def test_a_table_read_before_the_batch_writes_it_is_read_as_it_was(started: Path) -> None:
    # The first statement reads ops.jobs before the second writes it: it reads the original.
    convert_script(started,
                   "CREATE TABLE ops_reports.before AS SELECT j.job_id FROM ops.jobs j;\n"
                   "INSERT OVERWRITE TABLE ops.jobs SELECT j.job_id, j.job_name, j.team, "
                   "j.region FROM ops.jobs j;\n")
    before = logic(started, "mart_dev.before_ops_reports")
    assert "ops.jobs" in before and "jobs_ops" not in before


# --- What the beginner reader found ----------------------------------------------------------


def test_a_rename_of_a_table_the_scripts_dont_write_is_refused(started: Path) -> None:
    with pytest.raises(ValueError, match="rename= names team_failures"):
        project.convert("ops_reports", files=["weekly.hql"], query=example_database.query,
                        database="ops", rename={"team_failures": "teams"})
    assert not batch_folder(started).exists()


def test_a_batch_run_again_writes_afresh_only_what_you_left_as_it_wrote_it(
        started: Path, batch: str) -> None:
    stem = "mart_dev__failed_runs_ops_reports"
    notebook = started / "tables" / stem / f"{stem}.ipynb"
    kept = notebook.read_text(encoding="utf-8").replace("# Try it", "# Mine, tried")
    notebook.write_text(kept, encoding="utf-8")
    report = repr(project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                                  query=example_database.query, database="ops"))
    assert notebook.read_text(encoding="utf-8") == kept
    fresh = f"admin/workflows/convert/ops_reports/fresh/tables/{stem}/{stem}.ipynb"
    assert (started / fresh).is_file() and fresh in report
    # A file left as the batch wrote it is written afresh, no fresh copy beside.
    assert not (batch_folder(started) / "fresh" / "references").exists()
    # check() names the fresh copy, with the call that clears it (Toolbox 8.11, ticket 07).
    assert f'  {fresh}: project.convert("ops_reports", ...)' in repr(project.check())


def test_a_batch_run_again_with_overwrite_keeps_each_file_it_writes_over(
        started: Path, batch: str) -> None:
    stem = "mart_dev__failed_runs_ops_reports"
    notebook = started / "tables" / stem / f"{stem}.ipynb"
    notebook.write_text(notebook.read_text(encoding="utf-8").replace("# Try it", "# Mine"),
                        encoding="utf-8")
    project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                    query=example_database.query, database="ops", overwrite=True)
    assert "# Mine" not in notebook.read_text(encoding="utf-8")
    removed = started / "admin" / "removed"
    archived = list(removed.glob(f"*-ops_reports/tables/{stem}/*.ipynb"))
    assert len(archived) == 1 and "# Mine" in archived[0].read_text(encoding="utf-8")


def test_a_type_neither_its_query_nor_describe_tells_is_named_to_check(started: Path) -> None:
    convert_script(
        started, "CREATE TABLE ops_reports.labels AS SELECT j.job_id, "
                 "REVERSE(j.team) AS label FROM ops.jobs j;\n")
    assert ('- types: label\'s type, written "string" as a guess, in '
            "references/mart_dev__labels_ops_reports.py") in (
        checklist(started, "mart_dev.labels_ops_reports"))


# --- Table folders, written directly (ticket 14) ----------------------------------------------


def test_each_table_keeps_its_statement_its_scan_and_its_checklist(started: Path,
                                                                  batch: str) -> None:
    conversion = started / "tables" / "mart_dev__failed_runs_ops_reports" / "conversion"
    statement = (conversion / "statement.hql").read_text(encoding="utf-8")
    assert statement.startswith("CREATE TABLE ops_reports.failed_runs AS")
    assert "mart_dev.failed_runs_ops_reports" in (conversion / "in_dev.hql").read_text(
        encoding="utf-8")
    assert (conversion / "scan.md").is_file()
    items = checklist(started, "mart_dev.failed_runs_ops_reports")
    assert ("- location: the folder its files go in, in "
            "references/mart_dev__failed_runs_ops_reports.py") in items
    assert "SET lines" not in items


def test_run_tables_sends_a_tables_set_lines_before_its_write(started: Path,
                                                              batch: str) -> None:
    # 8.1's ticket 06: the original's SET lines are the write step's, not a box's.
    path = started / "references" / "mart_dev__failed_runs_ops_reports.py"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "location=None,", 'location="/data/team/mart_dev.db/failed_runs",'), encoding="utf-8")
    sent: list[str] = []
    project.run_tables(tables=["mart_dev.failed_runs_ops_reports"], execute=sent.append)
    setting = next(number for number, hive in enumerate(sent) if "hive.exec.parallel" in hive)
    write = next(number for number, hive in enumerate(sent) if hive.startswith("INSERT"))
    assert setting < write


def test_run_tables_sends_no_set_lines_for_a_table_whose_original_had_none(
        started: Path, batch: str) -> None:
    path = started / "references" / "mart_dev__fails_per_job_ops_reports.py"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "location=None,", 'location="/data/team/mart_dev.db/fails_per_job",'),
        encoding="utf-8")
    sent: list[str] = []
    project.run_tables(tables=["mart_dev.fails_per_job_ops_reports"], execute=sent.append)
    assert not any("hive.exec.parallel" in hive for hive in sent)


def test_a_dry_run_prints_a_tables_set_lines_before_its_write(
        started: Path, batch: str, capsys: pytest.CaptureFixture[str]) -> None:
    path = started / "references" / "mart_dev__failed_runs_ops_reports.py"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "location=None,", 'location="/data/team/mart_dev.db/failed_runs",'), encoding="utf-8")
    project.run_tables(tables=["mart_dev.failed_runs_ops_reports"])
    printed = capsys.readouterr().out
    assert printed.index("hive.exec.parallel") < printed.index("INSERT OVERWRITE")


def test_no_conversion_the_user_never_made_shows(started: Path, batch: str) -> None:
    assert not (started / "admin" / "removed").exists()
    log = (started / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert "finish_conversion" not in log and "new_table" not in log
    assert "finish_conversion" not in logic(started, "mart_dev.failed_runs_ops_reports")


def test_a_creates_stored_as_reaches_its_table_reference(started: Path, batch: str) -> None:
    assert 'stored_as="ORC"' in reference(started, "mart_dev.fails_per_job_ops_reports")


def test_check_names_the_batchs_next_step_and_answering_the_decisions_moves_it_on(
        started: Path, batch: str) -> None:
    said = repr(project.check())
    assert ("admin/workflows/convert/convert.ipynb, ops_reports: 2. Answer each table's open "
            "Decisions in the decisions cell") in said
    assert "mart_dev.failed_runs_ops_reports: location: the folder its files go in" in said
    # Toolbox 8.10: each table's kind too, proposed from its write and accepted, and, under
    # all_tables, the seed limits of each History one, which nothing proposes where the Example
    # database can't list the original's Partitions.
    project.write_decisions({"all_tables": {"seed": {}},
                             **{table: {"location": f"/data/{table}", "key": None,
                                        "kind": "proposed"}
                                for table in project.batch_tables("ops_reports")}},
                            tables=project.batch_tables("ops_reports"))
    assert "ops_reports: 4. Create each table in dev" in repr(project.check())


# --- What ticket 14's review found -----------------------------------------------------------


def test_a_write_that_cant_convert_is_still_made_and_the_batch_goes_on(started: Path) -> None:
    report = convert_script(
        started, "INSERT OVERWRITE TABLE ops_reports.bad SELECT r.run_id, y "
                 "FROM ops.job_runs r LATERAL VIEW explode(array(1, 2)) t AS y "
                 "WHERE r.dt = '2026-09-24';\n"
                 "CREATE TABLE ops_reports.tot AS SELECT j.job_id FROM ops.jobs j;\n")
    assert "mart_dev.tot_ops_reports" in report
    # Its Hive, kept whole, types run_id from its Table reference. y, which explode gives, is
    # typed by a sqlglot that reads explode's element type (30.34.0 does), else still a guess.
    written = reference(started, "mart_dev.bad_ops_reports")
    assert '"run_id": "bigint",\n' in written
    if '"y": "int",\n' not in written:
        assert '"y": "string",  # TODO: guessed' in written
        assert "- types: y's type" in checklist(started, "mart_dev.bad_ops_reports")


def test_a_fresh_reference_for_one_you_changed_leaves_your_references_alone(
        started: Path, batch: str) -> None:
    path = started / "references" / "mart_dev__failed_runs_ops_reports.py"
    path.write_text(path.read_text(encoding="utf-8").replace("TODO: say", "Mine: say"),
                    encoding="utf-8")
    project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                    query=example_database.query, database="ops")
    assert (batch_folder(started) / "fresh" / "references"
            / "mart_dev__failed_runs_ops_reports.py").is_file()
    assert sorted(path.name for path in (started / "references").glob("mart_dev__*")) == [
        "mart_dev__failed_runs_ops_reports.py", "mart_dev__fails_per_job_ops_reports.py"]
    assert "Not registered" not in repr(project.check())


def test_a_batch_run_again_keeps_each_box_you_ticked(started: Path, batch: str) -> None:
    path = (started / "tables" / "mart_dev__failed_runs_ops_reports" / "conversion"
            / "checklist.md")
    ticked = path.read_text(encoding="utf-8").replace("- [ ] ", "- [x] ")
    path.write_text(ticked, encoding="utf-8")
    project.convert("ops_reports", files=["daily.hql", "weekly.hql"],
                    query=example_database.query, database="ops")
    assert path.read_text(encoding="utf-8") == ticked
    assert not (batch_folder(started) / "fresh").exists()


def test_a_table_the_batch_only_creates_asks_its_decisions_too(started: Path) -> None:
    convert_script(started, "CREATE TABLE ops_reports.lonely (a INT);\n")
    said = repr(project.check())
    assert "script: 2. Answer each table's open Decisions" in said
    assert "mart_dev.lonely_ops_reports: location: the folder its files go in" in said


def test_a_checklist_deleted_changes_no_decision(started: Path, batch: str) -> None:
    # A checklist is a view of the Decisions, which the Table reference holds.
    for stem in ("mart_dev__failed_runs_ops_reports", "mart_dev__fails_per_job_ops_reports"):
        (started / "tables" / stem / "conversion" / "checklist.md").unlink()
    assert "ops_reports: 2. Answer each table's open Decisions" in repr(project.check())


def test_batch_md_lists_each_tables_marks(started: Path) -> None:
    convert_script(started, "CREATE TABLE ops_reports.both AS SELECT r.run_id, j.team "
                            "FROM ops.job_runs r JOIN ops.jobs j ON r.job_id = j.job_id "
                            "WHERE r.dt = '2026-09-24';\n")
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert "  - # CONVERSION: JOIN(j, many_matches=True), a note on its checklist" in index


# --- Step 3 takes out the needless many_matches=True (Toolbox 8.4, ticket 10) ----------------

# A join on a table the batch makes, whose Key is open until step 3 writes it: step 1 adds
# many_matches=True, marked, as the original took that chance.
TEAMS = """\
CREATE TABLE ops_reports.teams AS SELECT o.job_id, o.team FROM ops.jobs o;
CREATE TABLE ops_reports.both AS SELECT r.run_id, t.team
FROM ops.job_runs r JOIN ops_reports.teams t ON r.job_id = t.job_id
WHERE r.dt = '2026-09-24';
"""
BOTH = "mart_dev.both_ops_reports"
MANY_MATCHES_MARK = "# CONVERSION: many_matches=True, as the original did; check it"


def script_batch_md(root: Path) -> str:
    return (root / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")


def test_a_key_written_takes_out_the_many_matches_it_makes_needless(started: Path) -> None:
    convert_script(started, TEAMS)
    assert MANY_MATCHES_MARK in logic(started, BOTH)
    said = repr(project.write_decisions({"mart_dev.teams_ops_reports": {"key": ["job_id"]}}))
    assert (f"{BOTH}: took JOIN(t, many_matches=True) out of "
            "tables/mart_dev__both_ops_reports/mart_dev__both_ops_reports.ipynb, with its "
            "# CONVERSION: mark and its checklist note: with the Keys written, the join no "
            "longer repeats rows.") in said
    written = logic(started, BOTH)
    assert "many_matches=True" not in written and "# CONVERSION:" not in written
    assert "        JOIN(t, ON=equals(r.job_id, t.job_id)),\n" in written
    assert "JOIN(t, many_matches=True)" not in checklist(started, BOTH)
    assert "# CONVERSION: JOIN(t" not in script_batch_md(started)
    # Built again, it warns of nothing.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        project.load(BOTH).preview()


def test_a_many_matches_whose_warning_still_fires_stays(started: Path) -> None:
    convert_script(started, TEAMS)
    # A Key of two columns, of which the join matches one: a row can still match several.
    said = repr(project.write_decisions({"mart_dev.teams_ops_reports":
                                         {"key": ["job_id", "team"]}}))
    assert "took JOIN" not in said
    assert MANY_MATCHES_MARK in logic(started, BOTH)
    assert "JOIN(t, many_matches=True), in the logic cell" in checklist(started, BOTH)
    assert "# CONVERSION: JOIN(t, many_matches=True)" in script_batch_md(started)


def test_a_join_on_a_table_with_no_key_keeps_its_many_matches(started: Path) -> None:
    convert_script(started, TEAMS)
    said = repr(project.write_decisions({"mart_dev.teams_ops_reports": {"key": None}}))
    assert "took JOIN" not in said
    assert MANY_MATCHES_MARK in logic(started, BOTH)


def test_a_many_matches_with_no_mark_is_yours_and_stays(started: Path) -> None:
    convert_script(started, TEAMS)
    stem = "mart_dev__both_ops_reports"
    notebook = started / "tables" / stem / f"{stem}.ipynb"
    notebook.write_text(notebook.read_text(encoding="utf-8").replace(
        f"        {MANY_MATCHES_MARK}\\n", ""), encoding="utf-8")
    said = repr(project.write_decisions({"mart_dev.teams_ops_reports": {"key": ["job_id"]}}))
    assert "took JOIN" not in said
    assert "JOIN(t, ON=equals(r.job_id, t.job_id), many_matches=True)" in logic(started, BOTH)


def test_every_other_opt_out_and_mark_stays(started: Path) -> None:
    # No WHERE on ops.job_runs's dt: reads_all_partitions=True is added too, and marked.
    convert_script(started, TEAMS.replace("\nWHERE r.dt = '2026-09-24'", ""))
    project.write_decisions({"mart_dev.teams_ops_reports": {"key": ["job_id"]}})
    written = logic(started, BOTH)
    assert "many_matches=True" not in written
    assert "# CONVERSION: reads_all_partitions=True, as the original did" in written
    assert "FROM(r, reads_all_partitions=True)" in written
    assert ("FROM(r, reads_all_partitions=True), in the logic cell"
            in checklist(started, BOTH))
    assert "# CONVERSION: FROM(r, reads_all_partitions=True)" in script_batch_md(started)


# --- Many in, many out (ticket 15) -----------------------------------------------------------


def test_a_multi_insert_gives_a_saved_table_per_target(started: Path) -> None:
    convert_script(started, "FROM ops.job_runs r\n"
                            "INSERT OVERWRITE TABLE ops_reports.failed SELECT r.run_id\n"
                            "  WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'\n"
                            "INSERT OVERWRITE TABLE ops_reports.passed SELECT r.run_id\n"
                            "  WHERE r.dt = '2026-09-24' AND r.status = 'SUCCESS';\n")
    for table in ("mart_dev.failed_ops_reports", "mart_dev.passed_ops_reports"):
        hive = to_hive(project.load(table).preview())
        assert "FROM ops.job_runs" in hive, table
    assert "'FAILED'" in to_hive(project.load("mart_dev.failed_ops_reports").preview())
    assert "'SUCCESS'" in to_hive(project.load("mart_dev.passed_ops_reports").preview())


def test_several_writes_to_one_table_stack_in_script_order(started: Path) -> None:
    convert_script(started,
                   "CREATE TABLE ops_reports.events (job_id BIGINT, kind STRING);\n"
                   "INSERT OVERWRITE TABLE ops_reports.events SELECT r.job_id, 'run' AS kind\n"
                   "  FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n"
                   "INSERT INTO TABLE ops_reports.events SELECT a.run_id, 'alert' AS kind\n"
                   "  FROM ops.run_alerts a WHERE a.dt = '2026-09-24';\n")
    hive = to_hive(project.load("mart_dev.events_ops_reports").preview())
    assert "UNION ALL" in hive
    assert hive.index("'run'") < hive.index("'alert'")
    rows = example_database.query(hive)
    assert set(rows["kind"]) == {"run", "alert"}
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert ("stacked into mart_dev.events_ops_reports's write after the one before it"
            in index)


def test_a_later_overwrite_replaces_the_writes_before_it(started: Path) -> None:
    convert_script(started,
                   "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
                   "  FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n"
                   "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
                   "  FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n")
    hive = to_hive(project.load("mart_dev.last_ops_reports").preview())
    assert "UNION ALL" not in hive and "2026-09-24" in hive and "2026-09-23" not in hive


def test_a_table_that_reads_itself_is_seeded_from_its_original_first(started: Path) -> None:
    dev = "mart_dev.grows_ops_reports"
    report = convert_script(
        started, "CREATE TABLE ops_reports.grows AS SELECT j.job_id FROM ops.jobs j;\n"
                 "INSERT INTO TABLE ops_reports.grows SELECT r.job_id FROM ops.job_runs r\n"
                 "  WHERE r.dt = '2026-09-24'\n"
                 "  AND r.job_id NOT IN (SELECT g.job_id FROM ops_reports.grows g);\n")
    assert "Skipped" not in report
    # Toolbox 8.10, ticket 05: a History table, its Seed in its Table reference, no seed() in
    # its logic: with no Partitions, it copies every row of its original.
    assert ("SEED = {}  # proposed: no Partitions: its Seed copies every row of "
            "ops_reports.grows") in reference(started, dev)
    project.write_decisions({dev: {"kind": "proposed"}})
    said = project.seed_tables([dev], query=example_database.query).lines
    assert said[-1] == ("would send: INSERT OVERWRITE TABLE mart_dev.grows_ops_reports "
                        "SELECT * FROM ops_reports.grows")
    assert project.batch_tables("script", seeded=True) == []
    # Its write reads its own copy in dev, which the Seed fills first.
    assert "FROM mart_dev.grows_ops_reports" in to_hive(project.load(dev).preview())
    assert "- If it is a History table, which each write adds to, its copy in dev starts" in (
        checklist(started, dev))


# --- What ticket 15's review found -----------------------------------------------------------


def fill_in_its_location(root: Path, table: str) -> None:
    """Fill in a converted table's location=, as its checklist asks, so it can be written."""
    path = root / "references" / f"{table.replace('.', '__')}.py"
    # The whole line, its TODO with it: a location= line that keeps its TODO is still open.
    filled = re.sub(r"location=None,.*", f'location="/data/{table.replace(".", "/")}",',
                    path.read_text(encoding="utf-8"))
    path.write_text(filled, encoding="utf-8")
    forget_the_projects_modules()


def test_pieces_with_ctes_of_one_name_stack_each_reading_its_own(started: Path) -> None:
    convert_script(started,
                   "CREATE TABLE IF NOT EXISTS ops_reports.ev (run_id BIGINT, n BIGINT)\n"
                   "PARTITIONED BY (dt STRING);\n"
                   "INSERT OVERWRITE TABLE ops_reports.ev PARTITION (dt='2026-09-24')\n"
                   "WITH x AS (SELECT r.run_id, r.job_id FROM ops.job_runs r\n"
                   "  WHERE r.dt = '2026-09-24')\n"
                   "SELECT x.run_id, x.job_id AS n FROM x;\n"
                   "INSERT INTO TABLE ops_reports.ev PARTITION (dt='2026-09-24')\n"
                   "WITH x AS (SELECT a.run_id, a.alert_id FROM ops.run_alerts a\n"
                   "  WHERE a.dt = '2026-09-24')\n"
                   "SELECT x.run_id, x.alert_id AS n FROM x;\n")
    fill_in_its_location(started, "mart_dev.ev_ops_reports")
    table = project.load("mart_dev.ev_ops_reports")
    hive = to_hive(table.preview())
    assert "x_2 AS (" in hive and "FROM x_2 AS x" in hive
    rows = example_database.query(hive)
    assert list(rows.columns) == ["run_id", "n", "dt"] and len(rows) > 0
    assert "INSERT OVERWRITE TABLE mart_dev.ev_ops_reports PARTITION(dt)" in (
        to_hive(table.write()))


def test_an_incremental_insert_kept_as_hive_is_seeded_then_written(started: Path) -> None:
    dev = "mart_dev.inc_ops_reports"
    convert_script(started,
                   "CREATE TABLE IF NOT EXISTS ops_reports.inc (run_id BIGINT, job_id BIGINT)\n"
                   "PARTITIONED BY (dt STRING);\n"
                   "INSERT INTO TABLE ops_reports.inc PARTITION (dt='2026-09-24')\n"
                   "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
                   "  AND r.run_id > (SELECT MAX(i.run_id) FROM ops_reports.inc i);\n")
    fill_in_its_location(started, dev)
    # Its query stays an Unchecked statement, so its write does too, reading its dev copy.
    write = to_hive(project.load(dev).write())
    assert write.startswith("INSERT INTO mart_dev.inc_ops_reports PARTITION(dt = '2026-09-24')")
    assert "FROM mart_dev.inc_ops_reports AS i" in write
    # Toolbox 8.10: a write reading itself is proposed History, accepted, and its seed limits
    # answered, which nothing proposes where the Example database can't list the original's.
    project.write_decisions({dev: {"key": None, "kind": "proposed", "seed": {}}})
    run_execute(project.load(dev).create(), example_database.execute)
    # Ticket 05: its Seed goes first in the write step's cell, the step no longer its own.
    said = repr(project.check())
    assert "script: 5. Write each table in dev" in said
    assert 'print(project.seed_tables(project.batch_tables("script"), query=query,' in said
    assert project.seed_tables([dev], query=example_database.query).lines[-1] == (
        "would send: INSERT OVERWRITE TABLE mart_dev.inc_ops_reports PARTITION (dt) "
        "SELECT * FROM ops_reports.inc")
    project.run_tables(tables=project.batch_tables("script"), execute=example_database.execute)
    assert "script: 6. Compare each table" in repr(project.check())


def test_a_later_overwrite_replaces_only_its_own_partitions_writes(started: Path) -> None:
    convert_script(started,
                   "CREATE TABLE ops_reports.days (job_id BIGINT) PARTITIONED BY (dt STRING);\n"
                   "INSERT INTO TABLE ops_reports.days PARTITION (dt='2026-09-23')\n"
                   "  SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-22';\n"
                   "INSERT OVERWRITE TABLE ops_reports.days PARTITION (dt='2026-09-23')\n"
                   "  SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n"
                   "INSERT INTO TABLE ops_reports.days PARTITION (dt='2026-09-24')\n"
                   "  SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n")
    index = (started / "admin" / "workflows" / "convert" / "script" / "batch.md").read_text(
        encoding="utf-8")
    assert "nothing: a later INSERT OVERWRITE of mart_dev.days_ops_reports replaces it" in index
    assert index.count("stacked into mart_dev.days_ops_reports's write") == 1


# --- What ticket 19's beginner reader found --------------------------------------------------


def test_several_scripts_each_one_query_alone_make_a_saved_table_each(started: Path) -> None:
    (started / "sales.hql").write_text(
        "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
        "GROUP BY r.job_id;\n", encoding="utf-8")
    (started / "regions.hql").write_text(
        "SET hive.exec.parallel=true;\n"
        "SELECT j.region, COUNT(*) AS jobs FROM ops.jobs j GROUP BY j.region;\n",
        encoding="utf-8")
    report = repr(project.convert("workbook", files=["sales.hql", "regions.hql"],
                                  query=example_database.query, database="ops"))
    assert "into 2 Saved tables in mart_dev: mart_dev.sales and mart_dev.regions" in report
    hive = to_hive(project.load("mart_dev.regions").preview())
    assert "FROM ops.jobs" in hive and "GROUP BY" in hive


# --- The Key, proposed (Toolbox 8.1, ticket 04) ---------------------------------------------


def test_a_grouped_tables_key_is_proposed_from_its_query(started: Path, batch: str) -> None:
    # GROUP BY f.job_id, into the Partition dt the INSERT names: job_id, with dt, which the
    # table keeps every Partition of.
    text = reference(started, "mart_dev.fails_per_job_ops_reports")
    assert f'    key=["job_id", "dt"],{PROPOSED}' in text
    assert "mart_dev.fails_per_job_ops_reports: key" not in repr(project.check())


# Each case the map lists, as one query of a CREATE TABLE ... AS, and the key= line its Table
# reference gets: job_runs' own Key is run_id.
PROPOSED_CASES = {
    "several GROUP BY columns": (
        "SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
        "GROUP BY r.job_id, r.status", '["job_id", "status"]'),
    "a GROUP BY column it doesn't return": (
        "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id, r.status",
        None),
    "a column WHERE holds to one value": (
        "SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
        "WHERE r.status = 'FAILED' GROUP BY r.job_id, r.status", '["job_id"]'),
    "a column another decides": (
        "SELECT r.run_id, r.job_id, COUNT(*) AS n FROM ops.job_runs r "
        "GROUP BY r.run_id, r.job_id", '["run_id"]'),
    "rollup": (
        "SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
        "GROUP BY r.job_id, r.status WITH ROLLUP", None),
    "a UNION ALL": (
        "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id "
        "UNION ALL SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id",
        None),
    "a nested grouping": (
        "SELECT g.job_id, SUM(g.runs) AS runs FROM (SELECT r.job_id, r.dt, COUNT(*) AS runs "
        "FROM ops.job_runs r GROUP BY r.job_id, r.dt) g GROUP BY g.job_id", '["job_id"]'),
    "a row_number Key, named beside the first": (
        "SELECT g.job_id, g.dt, ROW_NUMBER() OVER (PARTITION BY g.job_id ORDER BY g.dt) AS nth "
        "FROM (SELECT r.job_id, r.dt FROM ops.job_runs r GROUP BY r.job_id, r.dt) g",
        '["job_id", "dt"],' + PROPOSED + '; another: ["job_id", "nth"]'),
}


@pytest.mark.parametrize("case", list(PROPOSED_CASES))
def test_the_key_proposed_for_each_case(started: Path, case: str) -> None:
    query, key = PROPOSED_CASES[case]
    project.add_references(["ops.job_runs"], query=example_database.query)
    project.write_decisions({"ops.job_runs": {"key": ["run_id"]}})
    convert_script(started, f"CREATE TABLE ops_reports.counted AS\n{query};\n")
    lines = [line for line in reference(started, "mart_dev.counted_ops_reports").split("\n")
             if line.startswith("    key=")]
    if key is None:
        assert lines[0].startswith("    key=None,  # TODO:")
    elif PROPOSED in key:
        assert lines == [f"    key={key}"]
    else:
        assert lines == [f"    key={key},{PROPOSED}"]


def test_a_query_with_no_key_leaves_the_key_to_decide(started: Path, batch: str) -> None:
    # Its rows are job_runs', whose Table reference names no Key.
    text = reference(started, "mart_dev.failed_runs_ops_reports")
    assert "    key=None,  # TODO:" in text


def test_the_decisions_cell_changes_a_proposed_key(started: Path, batch: str) -> None:
    table = "mart_dev.fails_per_job_ops_reports"
    said = repr(project.write_decisions({table: {"key": ["job_id", "dt"]}}))
    assert "kept as" not in said
    assert '    key=["job_id", "dt"],\n' in reference(started, table)


# --- Staging tables, kept or folded (Toolbox 8.1, ticket 10) ----------------------------------

# A long script's staging table, read by the write after it, then DROPped: a scratch table.
STAGED = """\
CREATE TABLE ops_reports.failed AS
SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
INSERT OVERWRITE TABLE ops_reports.fails_per_job
SELECT f.job_id, COUNT(*) AS fails FROM ops_reports.failed f GROUP BY f.job_id;
DROP TABLE ops_reports.failed;
"""


def test_a_scratch_table_dropped_after_its_read_is_folded(started: Path) -> None:
    said = convert_script(started, STAGED)
    assert project.batch_tables("script") == ["mart_dev.fails_per_job_ops_reports"]
    assert "Folded ops_reports.failed, each a staging table, a Derived table" in said
    text = logic(started, "mart_dev.fails_per_job_ops_reports")
    assert "derived(" in text and "ops_reports.failed" not in text
    listed = (batch_folder(started).parent / "script" / "batch.md").read_text(encoding="utf-8")
    assert "folded into ops_reports.fails_per_job: a Derived table there" in listed


def test_a_temporary_staging_table_is_folded(started: Path) -> None:
    convert_script(started, STAGED.replace("CREATE TABLE ops_reports.failed AS",
                                           "CREATE TEMPORARY TABLE failed AS").replace(
        "FROM ops_reports.failed f", "FROM failed f").replace(
        "DROP TABLE ops_reports.failed;\n", ""))
    assert project.batch_tables("script") == ["mart_dev.fails_per_job_ops_reports"]


def test_a_staging_table_neither_temporary_nor_dropped_is_kept(started: Path) -> None:
    convert_script(started, STAGED.replace("DROP TABLE ops_reports.failed;\n", ""))
    assert project.batch_tables("script") == ["mart_dev.failed_ops_reports",
                                              "mart_dev.fails_per_job_ops_reports"]


def test_staging_keeps_or_folds_what_it_names(started: Path) -> None:
    (started / "script.hql").write_text(STAGED, encoding="utf-8")
    project.convert("script", files=["script.hql"], query=example_database.query,
                    database="ops", staging={"ops_reports.failed": "keep"})
    assert "mart_dev.failed_ops_reports" in project.batch_tables("script")


def test_staging_naming_no_staging_table_is_refused(started: Path) -> None:
    (started / "script.hql").write_text(STAGED, encoding="utf-8")
    with pytest.raises(ValueError, match="Its staging tables are ops_reports.failed"):
        project.convert("script", files=["script.hql"], query=example_database.query,
                        database="ops", staging={"fails_per_job": "fold"})


def test_staging_given_as_a_list_is_refused(started: Path) -> None:
    (started / "script.hql").write_text(STAGED, encoding="utf-8")
    with pytest.raises(TypeError, match=r'such as staging=\{"ops_reports.failed": "fold"\}'):
        project.convert("script", files=["script.hql"], query=example_database.query,
                        database="ops", staging=["ops_reports.failed"])


def test_a_staging_tables_own_ctes_come_before_it_in_the_table_that_reads_it(
        started: Path) -> None:
    convert_script(started, STAGED.replace(
        "SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r",
        "WITH r AS (SELECT * FROM ops.job_runs)\nSELECT r.run_id, r.job_id, r.dt FROM r"))
    assert project.batch_tables("script") == ["mart_dev.fails_per_job_ops_reports"]
    assert "derived(" in logic(started, "mart_dev.fails_per_job_ops_reports")


def test_a_staging_table_read_by_another_folds_into_both(started: Path) -> None:
    convert_script(started, """\
CREATE TEMPORARY TABLE failed AS
SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';
CREATE TEMPORARY TABLE per_job AS
SELECT f.job_id, COUNT(*) AS fails FROM failed f GROUP BY f.job_id;
INSERT OVERWRITE TABLE ops_reports.most_failed
SELECT p.job_id, p.fails FROM per_job p WHERE p.fails > 1;
""")
    assert project.batch_tables("script") == ["mart_dev.most_failed_ops_reports"]


def test_a_read_before_the_create_in_its_script_reads_the_table_as_it_was(
        started: Path) -> None:
    said = convert_script(started, "INSERT OVERWRITE TABLE ops_reports.before_it\n"
                          "SELECT f.job_id FROM ops_reports.failed f;\n" + STAGED)
    assert "Folded ops_reports.failed" in said
    # It still reads the table as it was, which the Example database doesn't hold.
    assert ("mart_dev.before_it_ops_reports (it reads ops_reports.failed, which has no Table "
            "reference)") in said


# --- A number and a string compared as Hive compares them (Toolbox 8.10, ticket 09) ---------


@pytest.mark.parametrize(("where", "as_its_rows"), [
    ("r.job_id = '3'", "c.job_id = 3"),
    ("r.status = 1", "c.status = '1'"),
], ids=["text_beside_a_number", "a_number_beside_text"])
def test_a_number_compared_with_text_converts_is_written_and_compares(
        started: Path, where: str, as_its_rows: str) -> None:
    # The user met it in the convert Workflow: the Toolbox refused job_id = '3', a comparison
    # Hive makes by reading '3' as 3, so the table couldn't be written.
    dev = "mart_dev.script"
    convert_script(started, "SELECT r.run_id, r.job_id FROM ops.job_runs r\n"
                            f"WHERE r.dt = '2026-09-24' AND {where};\n")
    assert "refused" not in checklist(started, dev)
    scan = started / "tables" / "mart_dev__script" / "conversion" / "scan.md"
    assert "Stopped" not in scan.read_text(encoding="utf-8")
    # Its Hive is the original's: the value as given.
    assert f"r.dt = '2026-09-24' AND {where}" in to_hive(project.load(dev).preview())
    project.write_decisions({dev: {"location": "/data/dev/script"}})
    project.run_tables(tables=[dev], execute=example_database.execute)
    # The dev table holds the rows Hive gives, read here from the Example database.
    rows = ("SELECT c.run_id, c.job_id FROM ops.job_runs c WHERE c.dt = '2026-09-24' AND "
            f"{as_its_rows}")
    assert len(example_database.query(rows)) == (1 if "job_id" in where else 0)

    def query(hive: str) -> pd.DataFrame:
        return example_database.query(hive.replace(dev, f"({rows})"))
    assert f"{dev}: passed" in repr(project.compare_batch("script", query=query))


# --- Hive 3's implicit conversions, as Hive 3.1.3 makes them (Toolbox 8.10, ticket 10) -----


def converted_written_and_compared(root: Path, select: str) -> str:
    """Convert a query alone, `select`, check it converts with no refusal, write its dev table
    and compare it: its Table reference, once the compare passed. The dev table's rows are its
    Statement's, read from the Example database, each table under a name of its own: sqlglot's
    optimizer, which the Example database runs on, mixes up one name read in both."""
    dev = "mart_dev.script"
    convert_script(root, select + ";\n")
    assert "refused" not in checklist(root, dev)
    scan = root / "tables" / "mart_dev__script" / "conversion" / "scan.md"
    assert "Stopped" not in scan.read_text(encoding="utf-8")
    project.write_decisions({dev: {"location": "/data/dev/script"}})
    project.run_tables(tables=[dev], execute=example_database.execute)
    written = re.sub(r"\b([rc])\b", r"dev_\1", to_hive(project.load(dev).preview()))

    def query(hive: str) -> pd.DataFrame:
        return example_database.query(hive.replace(dev, f"({written})"))
    assert f"{dev}: passed" in repr(project.compare_batch("script", query=query))
    return reference(root, dev)


def typed(reference_text: str, column: str) -> str | None:
    """The type a Table reference gives a column, or None where it is a guess."""
    line = re.search(rf'^\s*"{column}": "([^"]+)",(.*)$', reference_text, re.MULTILINE)
    if line is None or "guessed" in line.group(2):
        return None
    return line.group(1)


def test_a_case_of_a_number_and_text_converts_as_a_string_column(started: Path) -> None:
    # Hive gives a CASE of a number and text one type, string; ticket 09 still refused it.
    said = converted_written_and_compared(
        started, "SELECT r.run_id,\n"
        "  CASE WHEN r.job_id = 1 THEN 1 WHEN r.job_id = 2 THEN 'two' ELSE 0 END AS label,\n"
        "  CASE r.job_id WHEN '3' THEN 'three' WHEN 4 THEN 'four' END AS keyed\n"
        "FROM ops.job_runs r WHERE r.dt = '2026-09-24'")
    assert typed(said, "label") == "string"
    assert typed(said, "keyed") == "string"


def test_a_coalesce_and_text_added_up_convert_with_the_types_hive_gives(started: Path) -> None:
    # A bigint column made of COALESCE(job_id, 'x') would turn 'x' into NULL, and one of
    # NVL(job_id, 2.5) 2.5 into 2.
    said = converted_written_and_compared(
        started, "SELECT c.dt, COALESCE(MAX(c.job_id), 'x') AS filled,\n"
        "  NVL(MAX(c.job_id), 2.5) AS halved, MAX(c.dt) + 1 AS next_day,\n"
        "  SUM(c.dt) AS added, AVG(c.dt) AS averaged\n"
        "FROM ops.region_costs c WHERE c.dt = '20260911' GROUP BY c.dt")
    assert typed(said, "filled") == "string"
    assert typed(said, "halved") == "double"
    assert typed(said, "next_day") == "double"
    assert typed(said, "added") == "double"
    assert typed(said, "averaged") == "double"


def test_an_int_stacked_on_a_bigint_converts_as_a_bigint(started: Path) -> None:
    said = converted_written_and_compared(
        started, "SELECT r.duration_mins AS n FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
        "UNION ALL\nSELECT r.job_id AS n FROM ops.job_runs r WHERE r.dt = '2026-09-23'")
    assert typed(said, "n") == "bigint"


def test_text_in_arithmetic_converts_as_hive_reads_it(started: Path) -> None:
    # Hive reads text in arithmetic as a double: '3' + 1 is 4.0, where Python stops, and
    # '1' + '2' is 3.0, where Python joins them into '12'.
    said = converted_written_and_compared(
        started, "SELECT r.run_id, r.job_id + '1' AS plus, '2' * r.duration_mins AS twice,\n"
        "  '3' + 1 AS four\n"
        "FROM ops.job_runs r WHERE r.dt = '2026-09-24' AND r.job_id = '1' + '2'")
    assert typed(said, "plus") == "double"
    assert typed(said, "twice") == "double"
    found = example_database.query(to_hive(project.load("mart_dev.script").preview()))
    assert list(found["plus"]) == [4.0]
    assert list(found["four"]) == [4.0]
    assert "r.job_id + '1'" in to_hive(project.load("mart_dev.script").preview())


def test_a_number_naming_a_string_partition_converts_and_is_written(started: Path) -> None:
    # Hive writes PARTITION (dt=20260924) of a string dt as the text 20260924.
    dev = "mart_dev.daily_ops_reports"
    convert_script(started, "CREATE TABLE IF NOT EXISTS ops_reports.daily (job_id BIGINT)\n"
                            "PARTITIONED BY (dt STRING);\n"
                            "INSERT OVERWRITE TABLE ops_reports.daily\n"
                            "PARTITION (dt=20260911)\n"
                            "SELECT c.job_id FROM ops.region_costs c\n"
                            "WHERE c.dt = '20260911';\n")
    assert "refused" not in checklist(started, dev)
    project.write_decisions({dev: {"location": "/data/dev/daily"}})
    assert "PARTITION(dt = 20260911)" in to_hive(project.load(dev).write())
    said = project.run_tables(tables=[dev], execute=example_database.execute)
    assert "Wrote 1 table" in repr(said)


def test_an_int_equal_to_spaced_text_stops_its_conversion_as_it_matches_no_row(
        started: Path) -> None:
    # Hive 3 makes duration_mins = ' 30' false, since ' 30' is no number as Java writes one,
    # so it matches no row, and is refused as "one" is.
    convert_script(started, "SELECT r.run_id FROM ops.job_runs r\n"
                            "WHERE r.dt = '2026-09-24' AND r.duration_mins = ' 30';\n")
    said = checklist(started, "mart_dev.script")
    assert "refused" in said and "compares r.duration_mins, an int column, with ' 30'" in said
    with pytest.raises(TypeError, match="so the comparison would match no row"):
        project.load("mart_dev.script").preview()


@pytest.mark.parametrize("where", [
    "r.job_id = '3.0'",
    "r.job_id = r.status",
], ids=["a_bigint_and_text_it_isnt", "a_bigint_column_and_a_string_column"])
def test_a_compare_hive_3_refuses_as_unsafe_stops_its_conversion_with_hives_reason(
        started: Path, where: str) -> None:
    convert_script(started, "SELECT r.run_id FROM ops.job_runs r\n"
                            f"WHERE r.dt = '2026-09-24' AND {where};\n")
    said = checklist(started, "mart_dev.script")
    assert "refused" in said and "compares r.job_id, a bigint column, with" in said
    with pytest.raises(TypeError, match="Unsafe compares between different types"):
        project.load("mart_dev.script").preview()
