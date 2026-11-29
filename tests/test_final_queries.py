"""A Final query becomes a Saved table (Toolbox 8.10, ticket 11): a script's last query,
after the statements that write the tables it reads, converted through the convert Workflow on
its stand-in warehouse, the Example database. And its Original, named by the user (ticket 13),
on the stand-in warehouse that keeps what each write gives it, which holds the outside table."""

from __future__ import annotations

import datetime
import json
import re
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import forget_the_projects_modules, toolbox_module
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import project, set_admin_log, to_hive

NOW = datetime.datetime(2026, 11, 28, 9, 30, 0)
DEV = "mart_dev"

# A long script as another team wrote it: a staging table, a table it writes, then the Final
# query, whose rows the system that runs it stores elsewhere.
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
    yield tmp_path
    forget_the_projects_modules()


def convert(root: Path, name: str, scripts: dict[str, str]) -> str:
    """Convert the scripts, each by its file's name, as one batch named `name`: the report."""
    for file, text in scripts.items():
        (root / file).write_text(text, encoding="utf-8")
    return repr(project.convert(name, files=list(scripts), query=example_database.query,
                                database="ops"))


def batch_md(root: Path, name: str) -> str:
    return (root / "admin" / "workflows" / "convert" / name / "batch.md").read_text(
        encoding="utf-8")


# --- Which query, and its name ---------------------------------------------------------------


def test_a_scripts_final_query_is_a_saved_table_named_for_the_batch(started: Path) -> None:
    report = convert(started, "fails", {"fails.hql": FAILS})
    assert f"{DEV}.fails" in report.splitlines()[0]
    assert project.batch_tables("fails")[-1] == f"{DEV}.fails"
    hive = to_hive(project.load(f"{DEV}.fails").preview())
    assert "FROM mart_dev.job_fails_ops_reports" in hive and "fails > 0" in hive


def test_of_several_scripts_each_final_query_is_named_for_its_file(started: Path) -> None:
    report = convert(started, "ops_fails", {
        "fails.hql": FAILS,
        "slow.hql": "CREATE TABLE ops_reports.slow_jobs AS\n"
                    "SELECT j.job_id, j.team FROM ops.jobs j;\n"
                    "SELECT s.team, COUNT(*) AS jobs FROM ops_reports.slow_jobs s\n"
                    "GROUP BY s.team;\n"})
    assert f"{DEV}.fails" in report and f"{DEV}.slow" in report
    assert f"{DEV}.ops_fails" not in report
    hive = to_hive(project.load(f"{DEV}.slow").preview())
    assert "GROUP BY" in hive


def test_drops_and_set_lines_after_it_leave_the_last_query_the_final_one(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS + "DROP TABLE ops_reports.failed_runs;\n"
                               "SET hive.exec.parallel=false;\n"})
    assert project.batch_tables("fails")[-1] == f"{DEV}.fails"


def test_a_staging_table_it_reads_is_folded_into_it(started: Path) -> None:
    script = ("CREATE TABLE ops_reports.failed_runs AS\n"
              "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';\n"
              "SELECT f.job_id, COUNT(*) AS fails FROM ops_reports.failed_runs f\n"
              "GROUP BY f.job_id;\n"
              "DROP TABLE ops_reports.failed_runs;\n")
    report = convert(started, "fails", {"fails.hql": script})
    assert project.batch_tables("fails") == [f"{DEV}.fails"]
    assert "Folded" in report or "folded" in report
    assert "WITH" in to_hive(project.load(f"{DEV}.fails").preview())


def test_a_query_a_create_or_an_insert_follows_is_listed_as_hive(started: Path) -> None:
    for after in ("CREATE TABLE ops_reports.later AS SELECT j.job_id FROM ops.jobs j;\n",
                  "INSERT OVERWRITE TABLE ops_reports.job_fails\n"
                  "SELECT j.job_id, 0 AS fails FROM ops.jobs j;\n"):
        name = "later" if after.startswith("CREATE") else "again"
        convert(started, name, {f"{name}.hql": FAILS + after})
        assert f"{DEV}.{name}" not in project.batch_tables(name)
        assert "fails > 0" in batch_md(started, name).split("kept as Hive")[-1]


# --- The clash refusal, as a query alone's ----------------------------------------------------


def test_a_final_query_named_for_the_batch_like_a_table_it_reads_is_refused(
        started: Path) -> None:
    with pytest.raises(ValueError, match=r"(?s)ops\.job_runs.*Name the batch otherwise"):
        convert(started, "job_runs", {"fails.hql": FAILS})
    assert not (started / "admin" / "workflows" / "convert" / "job_runs").exists()


def test_a_final_query_named_for_its_file_like_a_table_the_batch_reads_is_refused(
        started: Path) -> None:
    with pytest.raises(ValueError, match=r"(?s)ops\.jobs.*Rename jobs\.hql"):
        convert(started, "clash", {"fails.hql": FAILS,
                                   "jobs.hql": "CREATE TABLE ops_reports.teams AS\n"
                                   "SELECT j.team FROM ops.jobs j;\n"
                                   "SELECT t.team FROM ops_reports.teams t;\n"})


# --- Its rows, and its compare ----------------------------------------------------------------

# A script whose Final query reads its Staging table, which the script DROPs at its end. Its
# count is named failures: its Key is every column (ticket 12), and the Example database's
# executor can't group by a column named as its table, mart_dev.fails, is (fails.fails).
STAGED = """\
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
SELECT f.job_id, COUNT(*) AS failures FROM ops_reports.failed_runs f
GROUP BY f.job_id;
DROP TABLE ops_reports.failed_runs;
"""


def test_its_statement_gives_the_same_rows_and_is_compared_with_its_query(
        started: Path) -> None:
    dev = f"{DEV}.fails"
    convert(started, "fails", {"fails.hql": STAGED})
    project.write_decisions({dev: {"location": "/data/dev/fails"}})
    # Its write is the New-rows write proposed for it (ticket 12), which, as it has no
    # Partition, reads the whole table each time, and says so.
    with pytest.warns(UserWarning, match=r"INSERT_INTO\(fails, only_new_rows=True\) reads "
                      "every row mart_dev.fails holds"):
        project.run_tables(tables=[dev], execute=example_database.execute)
    # The Example database holds no dev table: it reads the dev table as its Statement.
    written = re.sub(r"\b([rf])\b", r"dev_\1", to_hive(project.load(dev).preview()))
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return example_database.query(hive.replace(dev, f"({written})"))
    report = repr(project.compare_batch("fails", query=query))
    assert f"{dev}: passed" in report
    # Its query is sent with its Staging table's query in it, as the script drops that table.
    assert sent and not any("ops_reports.failed_runs" in each for each in sent)


# --- Leaving it out: {"keep": False} ----------------------------------------------------------

FINAL = f"{DEV}.fails"


def answered(answers: dict[str, dict[str, object]], name: str = "fails") -> str:
    """Write the decisions cell's answers, as the convert Workflow's step 3 does: the report."""
    return repr(project.write_decisions(answers, tables=project.batch_tables(name),
                                        query=example_database.query))


def test_keep_false_takes_its_table_out_and_lists_its_query_as_hive(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    report = answered({FINAL: {"keep": False}})
    assert FINAL in report and "admin/removed/" in report
    assert not (started / "tables" / "mart_dev__fails").exists()
    assert not (started / "references" / "mart_dev__fails.py").exists()
    assert FINAL not in project.batch_tables("fails")
    assert f"{DEV}.job_fails_ops_reports" in project.batch_tables("fails")
    listed = batch_md(started, "fails")
    assert f"- {FINAL}, from its query: tables/" not in listed
    assert "fails > 0" in listed.split("kept as Hive")[-1]
    # Answered again with False, it stays out, and the step can run again.
    assert "left out already" in answered({FINAL: {"keep": False}})


def test_keep_true_once_left_out_brings_it_back_as_it_was(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    listed = batch_md(started, "fails")
    notebook = (started / "tables" / "mart_dev__fails" / "mart_dev__fails.ipynb").read_bytes()
    answered({FINAL: {"keep": False}})
    report = answered({FINAL: {"keep": True}})
    assert FINAL in report
    assert project.batch_tables("fails")[-1] == FINAL
    assert batch_md(started, "fails") == listed
    assert (started / "tables" / "mart_dev__fails" / "mart_dev__fails.ipynb").read_bytes() \
        == notebook
    assert (started / "references" / "mart_dev__fails.py").is_file()


def test_keep_true_or_no_answer_keeps_it_and_blocks_nothing(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    listed = batch_md(started, "fails")
    answered({FINAL: {"keep": True}})
    assert project.batch_tables("fails")[-1] == FINAL
    assert batch_md(started, "fails") == listed
    # Unanswered, it is no open Decision: check() asks nothing of it.
    assert f"{FINAL}: keep" not in repr(project.check())


def test_a_batch_converted_again_leaves_out_what_keep_false_left_out(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    answered({FINAL: {"keep": False}})
    report = convert(started, "fails", {"fails.hql": FAILS})
    assert FINAL not in project.batch_tables("fails")
    assert not (started / "tables" / "mart_dev__fails").exists()
    assert "keep" in report
    assert "fails > 0" in batch_md(started, "fails").split("kept as Hive")[-1]
    answered({FINAL: {"keep": True}})
    assert project.batch_tables("fails")[-1] == FINAL


def test_keep_for_a_table_no_final_query_made_is_refused(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    written = f"{DEV}.job_fails_ops_reports"
    with pytest.raises(ValueError, match=r"(?s)keep:.*Final query"):
        answered({written: {"keep": False}})
    assert written in project.batch_tables("fails")


def test_keep_that_is_no_bool_is_refused(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    with pytest.raises(ValueError, match=r"keep: .*True or False"):
        answered({FINAL: {"keep": "no"}})


def test_keep_true_once_its_moved_files_are_gone_says_to_convert_again(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    answered({FINAL: {"keep": False}})
    for moved in (started / "admin" / "removed").glob("*mart_dev__fails*"):
        if moved.is_dir():
            shutil.rmtree(moved)
        else:
            moved.unlink()
    assert "convert the batch fails again" in answered({FINAL: {"keep": True}})
    convert(started, "fails", {"fails.hql": FAILS})
    assert project.batch_tables("fails")[-1] == FINAL
    record = json.loads((started / "admin" / "workflows" / "convert" / "fails" /
                         "written.json").read_text(encoding="utf-8"))
    assert "left_out" not in record


# --- Its Original, named by the user: {"original": "ops.job_history"} (ticket 13) ------------

# The tables the system that runs STAGED adds its rows to, as the stand-in warehouse holds
# them: one with the Final query's columns, a second like it, and one whose columns differ.
OUTSIDE_TABLES = """\
CREATE TABLE ops.job_history (job_id BIGINT, failures BIGINT);
CREATE TABLE ops.job_history_old (job_id BIGINT, failures BIGINT);
CREATE TABLE ops.job_tallies (failures STRING, job_id BIGINT, dt STRING);
CREATE TABLE ops.job_order (failures BIGINT, job_id BIGINT);
"""


@pytest.fixture
def warehouse(started: Path) -> Warehouse:
    """The stand-in warehouse, holding OUTSIDE_TABLES, with STAGED converted through it."""
    held = Warehouse(database="ops")
    held.execute(OUTSIDE_TABLES)
    (started / "fails.hql").write_text(STAGED, encoding="utf-8")
    project.convert("fails", files=["fails.hql"], query=held.query, database="ops")
    return held


def answer_original(warehouse: Warehouse, original: object) -> str:
    """Answer FINAL's Original in the decisions cell, and write it in: the report."""
    return repr(project.write_decisions({FINAL: {"original": original}},
                                        tables=project.batch_tables("fails"),
                                        query=warehouse.query))


def recorded_original(root: Path) -> object:
    record = json.loads((root / "admin" / "workflows" / "convert" / "fails" /
                         "written.json").read_text(encoding="utf-8"))
    return record["originals"][FINAL]


def test_its_original_answered_is_recorded_for_its_seed_and_compare(
        started: Path, warehouse: Warehouse) -> None:
    assert recorded_original(started) is None
    report = answer_original(warehouse, "ops.job_history")
    assert f"{FINAL}: original: ops.job_history" in report
    assert recorded_original(started) == "ops.job_history"
    seeding = toolbox_module("seeding")
    assert seeding.source_to_copy(started, FINAL)[0] == "ops.job_history"


def test_its_original_answered_again_changes_it_and_none_forgets_it(
        started: Path, warehouse: Warehouse) -> None:
    reference = started / "references" / "mart_dev__fails.py"
    answer_original(warehouse, "ops.job_history")
    answer_original(warehouse, "ops.job_history_old")
    assert recorded_original(started) == "ops.job_history_old"
    assert "every row of ops.job_history_old" in reference.read_text(encoding="utf-8")
    # None: no Original again, compared with its query, its SEED proposed as before.
    report = answer_original(warehouse, None)
    assert "compares it with its query" in report
    assert recorded_original(started) is None
    assert ("SEED = {\"months\": 1}  # proposed: no Partitions, no Original"
            in reference.read_text(encoding="utf-8"))


def test_its_original_is_kept_when_the_batch_is_converted_again(
        started: Path, warehouse: Warehouse) -> None:
    answer_original(warehouse, "ops.job_history")
    project.convert("fails", files=["fails.hql"], query=warehouse.query, database="ops")
    assert recorded_original(started) == "ops.job_history"


def test_its_original_is_kept_while_keep_false_leaves_it_out(
        started: Path, warehouse: Warehouse) -> None:
    answer_original(warehouse, "ops.job_history")
    for keep in (False, True):
        project.write_decisions({FINAL: {"keep": keep}}, query=warehouse.query)
    assert recorded_original(started) == "ops.job_history"


def test_an_answered_seed_is_kept_when_its_original_is_answered(
        started: Path, warehouse: Warehouse) -> None:
    reference = started / "references" / "mart_dev__fails.py"
    project.write_decisions({FINAL: {"seed": {"months": 2}}}, query=warehouse.query)
    answer_original(warehouse, "ops.job_history")
    assert '\nSEED = {"months": 2}\n' in reference.read_text(encoding="utf-8")


def test_an_original_that_doesnt_exist_is_refused(started: Path,
                                                  warehouse: Warehouse) -> None:
    with pytest.raises(ValueError, match=r"(?s)wrote nothing.*original: DESCRIBE "
                       r"ops\.job_hist failed"):
        answer_original(warehouse, "ops.job_hist")
    assert recorded_original(started) is None


def test_an_original_whose_columns_differ_is_refused_naming_each_difference(
        started: Path, warehouse: Warehouse) -> None:
    with pytest.raises(ValueError) as refused:
        answer_original(warehouse, "ops.job_tallies")
    said = " ".join(str(refused.value).split())
    assert "ops.job_tallies has dt, which its Final query doesn't give" in said
    assert "failures is bigint in its Final query and string in ops.job_tallies" in said
    assert recorded_original(started) is None


def test_an_original_whose_columns_are_in_another_order_is_refused(
        started: Path, warehouse: Warehouse) -> None:
    with pytest.raises(ValueError) as refused:
        answer_original(warehouse, "ops.job_order")
    said = " ".join(str(refused.value).split())
    assert "in another order: failures, job_id, where its Final query gives job_id, " \
           "failures" in said


def test_an_original_that_lacks_a_column_is_refused(started: Path) -> None:
    held = Warehouse(database="ops")
    held.execute("CREATE TABLE ops.job_counts (job_id BIGINT);")
    (started / "fails.hql").write_text(STAGED, encoding="utf-8")
    project.convert("fails", files=["fails.hql"], query=held.query, database="ops")
    with pytest.raises(ValueError) as refused:
        answer_original(held, "ops.job_counts")
    assert "ops.job_counts lacks failures" in " ".join(str(refused.value).split())


def test_an_original_for_a_table_no_final_query_made_is_refused(started: Path) -> None:
    convert(started, "fails", {"fails.hql": FAILS})
    written = f"{DEV}.job_fails_ops_reports"
    with pytest.raises(ValueError, match=r"(?s)original: .*no Final query") as refused:
        project.write_decisions({written: {"original": "ops.jobs"}},
                                query=example_database.query)
    # Every converted table has an Original (CONTEXT.md): this one is compared with the
    # table its statement writes, so the refusal never says it has none (ticket 16).
    said = " ".join(str(refused.value).split())
    assert "only a Final query's table takes an Original you name" in said
    assert "compared with the table its statement writes" in said
    assert "has no Original" not in said


def test_an_original_that_is_no_tables_name_is_refused(started: Path,
                                                      warehouse: Warehouse) -> None:
    with pytest.raises(ValueError, match=r"original: .*database\.table"):
        answer_original(warehouse, ["ops.job_history"])
