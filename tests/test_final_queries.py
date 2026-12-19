"""A Final query becomes a Saved table (Toolbox 8.10, ticket 11): a script's last query,
after the statements that write the tables it reads, converted through the convert Workflow on
its stand-in warehouse, the Example database. And its Original, named by the user (ticket 13),
on the stand-in warehouse that keeps what each write gives it, which holds the outside table.
And its Partition, picked by the user or proposed from a partitioned Original (ticket 15)."""

from __future__ import annotations

import datetime
import json
import re
import shutil
import sys
import warnings
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import forget_the_projects_modules, toolbox_module
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import project, run_execute, set_admin_log, to_hive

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


def convert(root: Path, name: str, scripts: dict[str, str], **answers: object) -> str:
    """Convert the scripts, each by its file's name, as one batch named `name`: the report."""
    for file, text in scripts.items():
        (root / file).write_text(text, encoding="utf-8")
    return repr(project.convert(name, files=list(scripts), query=example_database.query,
                                database="ops", **answers))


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
        # The second batch writes the tables the first wrote: since 8.12, answered.
        convert(started, name, {f"{name}.hql": FAILS + after},
                overwrite={"all_files": "overwrite"} if name == "again" else None)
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


# --- Its Partition, picked by the user: {"partition": "dt"} (ticket 15) ----------------------

# STAGED with each failed run's day: its Final query gives job_id, dt and failures, in that
# order, so a Partition on dt moves dt last, where Hive keeps a partition column.
STAGED_BY_DAY = """\
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
SELECT f.job_id, f.dt, COUNT(*) AS failures FROM ops_reports.failed_runs f
GROUP BY f.job_id, f.dt;
DROP TABLE ops_reports.failed_runs;
"""
# Outside tables the system that runs STAGED_BY_DAY could store its rows in: one partitioned by
# dt, as most are, and one with no Partition.
OUTSIDE_BY_DAY = """\
CREATE TABLE ops.job_history_by_day (job_id BIGINT, failures BIGINT) PARTITIONED BY (dt STRING);
CREATE TABLE ops.job_history_whole (job_id BIGINT, dt STRING, failures BIGINT);
"""


@pytest.fixture
def by_day(started: Path) -> Warehouse:
    """The stand-in warehouse, holding OUTSIDE_BY_DAY, with STAGED_BY_DAY converted through it
    and its table's location answered, so its write() builds."""
    held = Warehouse(database="ops")
    held.execute(OUTSIDE_BY_DAY)
    (started / "fails.hql").write_text(STAGED_BY_DAY, encoding="utf-8")
    project.convert("fails", files=["fails.hql"], query=held.query, database="ops")
    project.write_decisions({FINAL: {"location": "/data/dev/fails"}}, query=held.query)
    return held


def answer(warehouse: Warehouse, answers: dict[str, object]) -> str:
    """Answer FINAL in the decisions cell with `answers`, and write them in: the report."""
    return repr(project.write_decisions({FINAL: answers}, tables=project.batch_tables("fails"),
                                        query=warehouse.query))


def reference_text(root: Path) -> str:
    return (root / "references" / "mart_dev__fails.py").read_text(encoding="utf-8")


def columns_in_order(root: Path) -> list[str]:
    """FINAL's columns, in the order its Table reference lists them."""
    listed = reference_text(root).split("    columns={\n")[1].split("\n    },")[0]
    return re.findall(r'^        "([^"]+)":', listed, flags=re.MULTILINE)


def write_hive(root: Path) -> str:
    """FINAL's write()'s Hive, a Warning raised as an error."""
    forget_the_projects_modules()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return to_hive(project.load(FINAL).write())


def test_a_partition_answered_partitions_its_table_and_its_write(started: Path,
                                                                 by_day: Warehouse) -> None:
    with pytest.warns(UserWarning, match="reads every row mart_dev.fails holds"):
        to_hive(project.load(FINAL).write())
    report = answer(by_day, {"partition": "dt"})
    assert f"{FINAL}: partition: dt" in report
    assert 'partitioned_by=["dt"],\n' in reference_text(started)
    assert columns_in_order(started) == ["job_id", "failures", "dt"]
    # Its New-rows write fills dt from its rows, and no longer warns.
    assert "INSERT INTO mart_dev.fails PARTITION(dt)" in write_hive(started)


def test_a_partition_answered_again_changes_it_and_none_takes_it_away(
        started: Path, by_day: Warehouse) -> None:
    answer(by_day, {"partition": "dt"})
    answer(by_day, {"partition": ["job_id", "dt"]})
    assert 'partitioned_by=["job_id", "dt"],\n' in reference_text(started)
    assert columns_in_order(started) == ["failures", "job_id", "dt"]
    assert f"{FINAL}: partition: None: it has no Partition now" in answer(
        by_day, {"partition": None})
    assert "partitioned_by=" not in reference_text(started)


def test_with_no_partition_answered_its_table_stays_as_it_was(started: Path,
                                                             by_day: Warehouse) -> None:
    answer(by_day, {"kind": "proposed"})
    assert "partitioned_by=" not in reference_text(started)
    assert columns_in_order(started) == ["job_id", "dt", "failures"]
    with pytest.warns(UserWarning, match="reads every row mart_dev.fails holds"):
        to_hive(project.load(FINAL).write())


@pytest.mark.parametrize(("picked", "why"), [
    ("region", r"its Final query gives no column region: it gives job_id, dt and failures\. "
               r"To partition it on another, such as a date from a table it joins, add it"),
    (["dt", "dt"], r"name each column once"),
    (["job_id", "dt", "failures"], r"a table needs at least one column that isn't a "
                                   r"partition column"),
    (3, r'give the column to partition it on, such as "dt", .* or "proposed" to accept'),
])
def test_a_partition_that_cant_be_picked_is_refused(started: Path, by_day: Warehouse,
                                                    picked: object, why: str) -> None:
    with pytest.raises(ValueError) as refused:
        answer(by_day, {"partition": picked})
    assert re.search(why, " ".join(str(refused.value).split()))
    assert "partitioned_by=" not in reference_text(started)


def test_a_partition_for_a_table_no_final_query_made_is_refused(started: Path,
                                                                by_day: Warehouse) -> None:
    with pytest.raises(ValueError, match=r"partition: .* made by no Final query"):
        project.write_decisions({"ops.job_runs": {"partition": "dt"}}, query=by_day.query)


def test_a_partition_answered_once_its_dev_table_exists_is_refused(started: Path,
                                                                    by_day: Warehouse) -> None:
    run_execute(project.load(FINAL).create(), by_day.execute)
    with pytest.raises(ValueError) as refused:
        answer(by_day, {"partition": "dt"})
    said = " ".join(str(refused.value).split())
    assert "mart_dev.fails is created in dev already" in said
    assert 'drop it with admin.drop_table first, then answer "partition" again' in said
    assert "partitioned_by=" not in reference_text(started)


def test_a_partitioned_original_proposes_its_partition(started: Path,
                                                      by_day: Warehouse) -> None:
    # Its Original lists dt last, as Hive lists a partition column, so the order check reads
    # the table's columns with the Partition proposed, dt moved last, and accepts it.
    report = answer(by_day, {"original": "ops.job_history_by_day"})
    assert f"{FINAL}: partition: proposed dt" in report
    assert ('partitioned_by=["dt"],  # proposed: ops.job_history_by_day, its Original, is '
            'partitioned by dt; answer "partition" in the decisions cell to change it\n'
            ) in reference_text(started)
    assert columns_in_order(started) == ["job_id", "failures", "dt"]
    # It is made, and blocks nothing: check() lists it among the lines proposed.
    assert "partitioned_by=" in repr(project.check()).split("Proposed by the Toolbox")[1]
    assert "INSERT INTO mart_dev.fails PARTITION(dt)" in write_hive(started)


def test_an_original_with_no_partition_proposes_none(started: Path, by_day: Warehouse) -> None:
    report = answer(by_day, {"original": "ops.job_history_whole"})
    assert "partition:" not in report
    assert "partitioned_by=" not in reference_text(started)


def test_an_original_taken_away_takes_its_proposal_with_it(started: Path,
                                                           by_day: Warehouse) -> None:
    answer(by_day, {"original": "ops.job_history_by_day"})
    report = answer(by_day, {"original": None})
    assert (f"{FINAL}: partition: its proposed Partition taken out of "
            "references/mart_dev__fails.py, as it has no Original now") in report
    assert "partitioned_by=" not in reference_text(started)
    # Its columns keep the order the Partition gave them, so an Original with dt among its
    # own columns is in another order now, which its Seed's copy by place would mix up.
    assert columns_in_order(started) == ["job_id", "failures", "dt"]
    with pytest.raises(ValueError, match="in another order"):
        answer(by_day, {"original": "ops.job_history_whole"})


def test_an_original_with_no_partition_named_after_takes_the_proposal_away_saying_so(
        started: Path, by_day: Warehouse) -> None:
    # Ticket 19: the reason says what the Original has, where it said it was "partitioned by no
    # column its Final query gives" of one partitioned by none.
    answer(by_day, {"original": "ops.job_history_by_day"})
    by_day.execute("CREATE TABLE ops.job_history_flat (job_id BIGINT, failures BIGINT, "
                   "dt STRING);")
    report = answer(by_day, {"original": "ops.job_history_flat"})
    assert (f"{FINAL}: partition: its proposed Partition taken out of "
            "references/mart_dev__fails.py, as ops.job_history_flat, its Original, has no "
            "Partition") in report
    assert "partitioned_by=" not in reference_text(started)


def test_a_partition_answered_is_kept_over_any_proposal(started: Path,
                                                        by_day: Warehouse) -> None:
    answer(by_day, {"original": "ops.job_history_by_day"})
    answer(by_day, {"partition": "dt"})
    assert 'partitioned_by=["dt"],\n' in reference_text(started)
    answer(by_day, {"original": None})
    answer(by_day, {"original": "ops.job_history_by_day"})
    assert 'partitioned_by=["dt"],\n' in reference_text(started)


def test_an_original_and_its_partition_answered_together(started: Path,
                                                         by_day: Warehouse) -> None:
    # The order check reads the columns as the answer leaves them: unpartitioned, dt stays
    # where its Final query gives it, which the partitioned Original lists last.
    with pytest.raises(ValueError, match="in another order"):
        answer(by_day, {"original": "ops.job_history_by_day", "partition": None})
    report = answer(by_day, {"original": "ops.job_history_by_day", "partition": "dt"})
    assert "partition: proposed" not in report
    assert 'partitioned_by=["dt"],\n' in reference_text(started)


# Two days of ops.job_history_by_day, a month and more apart, so a SEED of one month loads the
# later alone.
BY_DAY_ROWS = """\
INSERT INTO TABLE ops.job_history_by_day PARTITION (dt = '2026-08-10')
SELECT j.job_id, 1 AS failures FROM ops.jobs j WHERE j.job_id = 1;
INSERT INTO TABLE ops.job_history_by_day PARTITION (dt = '2026-09-24')
SELECT j.job_id, 2 AS failures FROM ops.jobs j WHERE j.job_id = 1;
"""


def test_its_seed_is_proposed_again_from_its_partition_and_original(
        started: Path, by_day: Warehouse) -> None:
    by_day.execute(BY_DAY_ROWS)
    answer(by_day, {"original": "ops.job_history_by_day"})
    assert ('SEED = {"months": 1}  # proposed: dt holds dates in ops.job_history_by_day\n'
            in reference_text(started))
    # Taken away, it has no Partition to limit: its Seed copies the whole Original again.
    answer(by_day, {"partition": None})
    assert ("SEED = {}  # proposed: no Partitions: its Seed copies every row of "
            "ops.job_history_by_day\n") in reference_text(started)


def test_its_seed_is_proposed_from_its_partition_with_no_original(started: Path,
                                                                  by_day: Warehouse) -> None:
    # With no Original, ticket 05's rule reads the tables its write reads for a column of
    # dates: ops.job_runs, partitioned by dt.
    answer(by_day, {"partition": "dt"})
    assert ('SEED = {"months": 1}  # proposed: dt holds dates in ops.job_runs\n'
            in reference_text(started))


def test_an_answered_seed_is_kept_when_its_partition_is_answered(started: Path,
                                                                 by_day: Warehouse) -> None:
    answer(by_day, {"seed": {"months": 2}})
    answer(by_day, {"partition": "dt"})
    assert '\nSEED = {"months": 2}\n' in reference_text(started)


def test_proposed_accepts_the_partition_its_original_proposed(started: Path,
                                                              by_day: Warehouse) -> None:
    answer(by_day, {"original": "ops.job_history_by_day"})
    answer(by_day, {"partition": "proposed"})
    assert 'partitioned_by=["dt"],\n' in reference_text(started)
    # Accepted, it is kept as an answer is: the Original named again proposes nothing over it.
    answer(by_day, {"original": "ops.job_history_by_day"})
    assert 'partitioned_by=["dt"],\n' in reference_text(started)


def test_proposed_where_no_partition_is_proposed_is_refused(started: Path,
                                                           by_day: Warehouse) -> None:
    with pytest.raises(ValueError, match=r'partition: "proposed" accepts a Partition proposed '
                       "from its Original, and none is proposed for it"):
        answer(by_day, {"partition": "proposed"})


def test_a_partition_answered_alone_is_checked_against_the_original_named_before(
        started: Path, by_day: Warehouse) -> None:
    # Its Seed copies the Original by place, so a Partition that moves its columns out of the
    # Original's order is refused, though "original" isn't in the cell this time.
    answer(by_day, {"original": "ops.job_history_by_day"})
    with pytest.raises(ValueError) as refused:
        answer(by_day, {"partition": "failures"})
    said = " ".join(str(refused.value).split())
    assert "or one named before whose table's Partition it answers" in said
    assert "ops.job_history_by_day holds them in another order" in said
    assert 'partitioned_by=["dt"],  # proposed' in reference_text(started)


def test_a_partition_answered_once_its_dev_table_is_dropped_is_written(
        started: Path, by_day: Warehouse) -> None:
    run_execute(project.load(FINAL).create(), by_day.execute)
    by_day.execute("DROP TABLE mart_dev.fails;")
    answer(by_day, {"partition": "dt"})
    assert 'partitioned_by=["dt"],\n' in reference_text(started)


# --- What usability scenario W12 found (ticket 20) --------------------------------------------


def test_proposed_beside_its_original_accepts_the_partition_the_original_proposes(
        started: Path, by_day: Warehouse) -> None:
    # How-to 09 says to answer both in one cell: the proposal is worked out from the Original
    # answered beside it, as if "original" had been written in first.
    report = answer(by_day, {"original": "ops.job_history_by_day", "partition": "proposed"})
    assert f"{FINAL}: partition: dt, written into" in report
    assert 'partitioned_by=["dt"],\n' in reference_text(started)
    assert columns_in_order(started) == ["job_id", "failures", "dt"]


def test_proposed_beside_an_original_with_no_partition_is_refused_saying_why(
        started: Path, by_day: Warehouse) -> None:
    with pytest.raises(ValueError) as refused:
        answer(by_day, {"original": "ops.job_history_whole", "partition": "proposed"})
    said = " ".join(str(refused.value).split())
    assert ('partition: "proposed" accepts the Partition proposed from its Original, and '
            "ops.job_history_whole, its Original, has no Partition") in said
    assert "partitioned_by=" not in reference_text(started)


@pytest.mark.parametrize("answers", [
    {"original": "ops.job_history_by_day", "write": "replace_partition"},
    {"partition": "dt", "write": "replace_partition"},
])
def test_replace_partition_beside_the_partition_it_replaces_is_written(
        started: Path, by_day: Warehouse, answers: dict[str, object]) -> None:
    # Its Partition, answered or proposed from its Original in the same cell, is the one each
    # write replaces: "replace_partition" reads it as written in.
    answer(by_day, answers)
    assert "WRITE = \"replace_partition\"" in reference_text(started)
    assert "INSERT OVERWRITE TABLE mart_dev.fails PARTITION(dt)" in write_hive(started)


def test_append_for_a_final_query_whose_rows_have_a_key_of_their_own_is_written(
        started: Path, by_day: Warehouse) -> None:
    # Its GROUP BY gives one row for each job_id and dt, so no row comes twice in one write.
    answer(by_day, {"partition": "dt", "write": "append"})
    assert "INSERT INTO mart_dev.fails PARTITION(dt)" in write_hive(started)


# W12's shape: a temporary table of each event's job and day, folded into the Final query, which
# gives a row for each event, so a job's day comes as often as it had events.
EVENT_DAYS = """\
CREATE TEMPORARY TABLE ops_reports.recent_events AS
SELECT e.job_id, e.dt FROM ops.job_events e WHERE e.dt = '2026-09-24';
SELECT r.job_id, r.dt FROM ops_reports.recent_events r;
DROP TABLE ops_reports.recent_events;
"""
EVENT_DAYS_TABLE = f"{DEV}.event_days"


@pytest.fixture
def by_event(started: Path) -> Warehouse:
    """The stand-in warehouse, holding an outside table partitioned by dt, with EVENT_DAYS
    converted through it."""
    held = Warehouse(database="ops")
    held.execute("CREATE TABLE ops.event_days_kept (job_id BIGINT) PARTITIONED BY (dt STRING);")
    (started / "event_days.hql").write_text(EVENT_DAYS, encoding="utf-8")
    project.convert("event_days", files=["event_days.hql"], query=held.query, database="ops")
    return held


@pytest.mark.parametrize(("answers", "write"), [
    ({"write": "append"}, "append"),
    ({"original": "ops.event_days_kept", "write": "replace_partition"}, "replace_partition"),
])
def test_a_write_that_would_save_a_row_its_final_query_gives_twice_is_refused(
        started: Path, by_event: Warehouse, answers: dict[str, object], write: str) -> None:
    # Right to refuse: its rows repeat, so their Key, every column, isn't one of each. The
    # refusal names the answer and the table, not the staging table folded into it.
    with pytest.raises(ValueError) as refused:
        project.write_decisions(
            {EVENT_DAYS_TABLE: {"location": "/data/dev/event_days", **answers}},
            tables=project.batch_tables("event_days"), query=by_event.query)
    said = " ".join(str(refused.value).split())
    assert (f'{EVENT_DAYS_TABLE}: write: "{write}" saves every row its Final query gives, '
            "and the Toolbox can't see that no row comes twice") in said
    assert 'Answer "new_rows", which saves each row once' in said
    assert "recent_events" not in said
    reference = (started / "references" / "mart_dev__event_days.py").read_text(encoding="utf-8")
    assert 'WRITE = "new_rows"  # proposed' in reference


def test_new_rows_for_a_final_query_whose_rows_repeat_is_written(started: Path,
                                                                 by_event: Warehouse) -> None:
    project.write_decisions({EVENT_DAYS_TABLE: {"location": "/data/dev/event_days",
                                                "write": "new_rows"}},
                            tables=project.batch_tables("event_days"), query=by_event.query)
    forget_the_projects_modules()
    with pytest.warns(UserWarning, match="reads every row"):
        assert "INSERT INTO mart_dev.event_days" in to_hive(
            project.load(EVENT_DAYS_TABLE).write())


def test_a_write_after_its_cell_was_refused_says_its_location_wasnt_written(
        started: Path, by_event: Warehouse) -> None:
    # W12's stop: "location" was in the refused cell, so nothing was written, and the write
    # step then met a Table reference with no location=. It says why, and what to answer.
    with pytest.raises(ValueError):
        project.write_decisions(
            {EVENT_DAYS_TABLE: {"location": "/data/dev/event_days", "write": "append"}},
            tables=project.batch_tables("event_days"), query=by_event.query)
    forget_the_projects_modules()
    with pytest.raises(ValueError) as refused:
        project.load(EVENT_DAYS_TABLE).write()
    said = " ".join(str(refused.value).split())
    assert "its Table reference has no location=" in said
    assert (f'answer its location in the decisions cell of the Workflow you are in, such as '
            f'DECISIONS = {{"{EVENT_DAYS_TABLE}": {{"location": '
            '"/data/your_team/mart_dev.db/event_days"}}, then run its step that writes each '
            "answer in. If that step refused another answer, it wrote none of the cell's "
            "answers, your location too: mend that answer first") in said


def test_append_is_written_once_write_opts_out_with_unproven_key(started: Path,
                                                               by_event: Warehouse) -> None:
    # The refusal's way out, for rows the user knows don't repeat: unproven_key=True in
    # write() by hand, then "append" answered again, which keeps it.
    notebooks = toolbox_module("notebooks")
    notebook = started / "tables" / "mart_dev__event_days" / "mart_dev__event_days.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
        if text.startswith("# logic"):
            notebooks.write_cell_text(notebook, number, text.replace(
                "only_new_rows=True)", "only_new_rows=True, unproven_key=True)"))
    project.write_decisions({EVENT_DAYS_TABLE: {"location": "/data/dev/event_days",
                                                "write": "append"}},
                            tables=project.batch_tables("event_days"), query=by_event.query)
    forget_the_projects_modules()
    assert "INSERT INTO mart_dev.event_days" in to_hive(project.load(EVENT_DAYS_TABLE).write())
