"""What onboarding.convert makes of a script someone else wrote, and what it refuses (ported
from 8.x's tests of batches, Final queries, Staging tables and state-based scripts by
toolbox-9-build ticket 46).

A script's statements become tables in the Dev Database: later writes replace or stack on
earlier ones, Staging tables fold into their readers, each table's kind, write and Key are
proposed from its query, and a script that has no right order is refused before any file is
written. tests/test_convert.py holds the files a Conversion writes,
tests/test_conversions.py each shape of query, and
tests/journeys/test_conversion_journeys.py the rows the tables write."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest
import test_convert as hive_conversion
from conftest import project_on_the_path, unconnected_query

import example_database
from sqlglot_composer import Project, onboarding, to_hive
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.decision_types import TableKind, TableWrite, location_under
from sqlglot_composer.onboarding import converting
from sqlglot_composer.onboarding.script_events import ScriptEvents
from sqlglot_composer.saved_tables import SavedTable, Table

project = hive_conversion.project
tree_but_the_log = hive_conversion.tree_but_the_log
DEV = "tables/mart_dev"
JOBS = "SELECT j.job_id FROM ops.jobs j;\n"
RUNS_OF_23 = "SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n"
RUNS_OF_24 = RUNS_OF_23.replace("09-23", "09-24")


def convert(script: str, **given: object) -> None:
    """Convert a script, its tables read from the Example database unless `given` says."""
    onboarding.convert("report", script,
                       **{"query": example_database.query, "database": "ops"} | given)


def tables_made(root: Path) -> set[str]:
    return {path.stem for path in (root / DEV).glob("*.py")} - {"__init__"}


def code_of(root: Path, name: str) -> str:
    return (root / DEV / f"{name}.py").read_text(encoding="utf-8")


def saved_table(root: Path, name: str) -> SavedTable:
    table = Project(root).table(f"mart_dev.{name}")
    assert isinstance(table, SavedTable)
    return table


def preview_of(root: Path, name: str) -> str:
    return to_hive(saved_table(root, name).logic.preview())


def write_of(root: Path, name: str) -> str:
    return to_hive(saved_table(root, name).logic.write())


def line_of(root: Path, name: str, starts: str) -> str:
    """The one line of a table's file that starts so, once its spaces are taken off."""
    [line] = [line.strip() for line in code_of(root, name).splitlines()
              if line.strip().startswith(starts)]
    return line


# --- What convert needs before it starts ---------------------------------------------------


@pytest.mark.parametrize("unfilled", ["mart_dev", "/data/team/dev"],
                         ids=["database", "location_root"])
def test_a_dev_database_not_filled_in_is_refused_naming_its_setting(
        project: Path, unfilled: str) -> None:
    databases = Path("databases.py")
    databases.write_text(databases.read_text("utf-8").replace(unfilled, "<FILL_IN>"), "utf-8")
    before = tree_but_the_log(project)

    with pytest.raises(ValueError, match=r"DEV[\s\S]*databases\.py|databases\.py[\s\S]*DEV"):
        convert(JOBS)

    assert tree_but_the_log(project) == before


def test_a_project_not_connected_is_told_to_connect_and_writes_nothing(project: Path) -> None:
    before = tree_but_the_log(project)

    with pytest.raises(Exception, match="connect"):
        convert(JOBS, query=unconnected_query(project))

    assert tree_but_the_log(project) == before


@pytest.mark.parametrize("given", [{}, {"hive": JOBS, "file": "jobs.hql"}],
                         ids=["not at all", "twice"])
def test_the_hive_is_given_once(project: Path, given: dict[str, str]) -> None:
    before = tree_but_the_log(project)

    with pytest.raises((TypeError, ValueError), match="file="):
        onboarding.convert("report", query=example_database.query, **given)

    assert tree_but_the_log(project) == before


@pytest.mark.parametrize("name", ["team-runs", "mart.team", "class", "", 5])
def test_a_name_no_table_file_can_have_is_refused_before_anything_is_written(
        project: Path, name: object) -> None:
    before = tree_but_the_log(project)

    with pytest.raises((TypeError, ValueError)) as refused:
        onboarding.convert(name, JOBS, query=example_database.query)

    assert "What happened" in str(refused.value)
    assert tree_but_the_log(project) == before


# --- Which files are read, and in what order -----------------------------------------------


def test_an_empty_list_of_files_reads_every_hql_in_the_folder(project: Path) -> None:
    Path("sales.hql").write_text(JOBS, encoding="utf-8")
    Path("regions.hql").write_text(
        "SET hive.exec.parallel=true;\nSELECT j.region, COUNT(*) AS jobs FROM ops.jobs j "
        "GROUP BY j.region;\n", encoding="utf-8")

    onboarding.convert("report", files=[], query=example_database.query)

    # Each query alone is named for its own file, not for the Conversion.
    assert tables_made(project) == {"sales", "regions"}
    assert "GROUP BY" in preview_of(project, "regions")


def test_an_empty_list_of_files_in_a_folder_with_none_is_refused(project: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"no \.hql files"):
        onboarding.convert("report", files=[], query=example_database.query)


def test_a_file_outside_the_project_is_read_where_it_is(
        project: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    script = tmp_path_factory.mktemp("elsewhere") / "jobs.hql"
    script.write_text(JOBS, encoding="utf-8")

    onboarding.convert("report", file=str(script), query=example_database.query)

    assert tables_made(project) == {"report"}
    assert script.read_text(encoding="utf-8") == JOBS


CLASHES = {
    "two files of one name": (
        {"a/sales.hql": JOBS, "b/sales.hql": JOBS}, r"sales\.hql"),
    "a query named like a table another file reads": (
        {"job_runs.hql": JOBS, "failed.hql": RUNS_OF_24},
        r"job_runs\.hql line 1 would be named ops\.job_runs"),
    "a Final query named like a table its own file reads": (
        {"jobs.hql": "CREATE TABLE rep.teams AS SELECT j.team FROM ops.jobs j;\n"
                     "SELECT t.team FROM rep.teams t;\n", "other.hql": RUNS_OF_24},
        r"jobs\.hql line 2 would be named ops\.jobs"),
    "two tables with one name in dev": (
        {"clash.hql": f"CREATE TABLE a_b.x AS {JOBS}CREATE TABLE b.x_a AS {JOBS}"},
        r"a_b\.x[\s\S]*b\.x_a"),
    "two files whose tables read each other": (
        {"x.hql": "INSERT OVERWRITE TABLE rep.x SELECT y.job_id FROM rep.y y;\n",
         "y.hql": "INSERT OVERWRITE TABLE rep.y SELECT x.job_id FROM rep.x x;\n"},
        r"rep\.x[\s\S]*rep\.y"),
}


@pytest.mark.parametrize("clash", list(CLASHES))
def test_files_whose_tables_clash_are_refused_naming_both_and_write_nothing(
        project: Path, clash: str) -> None:
    scripts, named = CLASHES[clash]
    for file, hive in scripts.items():
        Path(file).parent.mkdir(exist_ok=True)
        Path(file).write_text(hive, encoding="utf-8")
    before = tree_but_the_log(project)

    with pytest.raises(ValueError, match=named):
        onboarding.convert("report", files=list(scripts), query=example_database.query,
                           database="ops")

    assert tree_but_the_log(project) == before


def test_a_query_given_the_name_of_the_table_it_reads_is_refused(project: Path) -> None:
    with pytest.raises(ValueError, match=r"ops\.jobs"):
        onboarding.convert("jobs", JOBS, query=example_database.query, database="ops")

    assert tables_made(project) == set()


def test_two_tables_with_one_name_in_dev_convert_once_one_is_renamed(project: Path) -> None:
    convert(CLASHES["two tables with one name in dev"][0]["clash.hql"],
            rename={"b.x_a": "x_a_other"})

    assert tables_made(project) == {"x_a_b", "x_a_other"}


def test_a_table_created_below_the_table_it_is_read_by_in_another_file_goes_first(
        project: Path) -> None:
    Path("a.hql").write_text("CREATE TABLE rep.top AS SELECT b.job_id FROM rep.base b;\n",
                             encoding="utf-8")
    Path("b.hql").write_text(f"CREATE TABLE rep.base AS {JOBS}", encoding="utf-8")

    onboarding.convert("report", files=["a.hql", "b.hql"], query=example_database.query,
                       database="ops")

    assert "FROM mart_dev.base_rep" in preview_of(project, "top_rep")


# --- One table written, read and written again ---------------------------------------------


def test_a_table_read_before_the_script_writes_it_is_read_as_it_was(project: Path) -> None:
    convert(f"CREATE TABLE rep.before AS {JOBS}"
            "INSERT OVERWRITE TABLE ops.jobs SELECT j.job_id, j.job_name, j.team, j.region "
            "FROM ops.jobs j WHERE j.team = 'web';\n")

    assert "FROM ops.jobs" in preview_of(project, "before_rep")
    assert "'web'" in preview_of(project, "jobs_ops")


def test_a_comment_above_a_truncate_still_makes_its_insert_an_overwrite(project: Path) -> None:
    convert("CREATE TABLE rep.tot (job_id BIGINT);\n-- empty it first\n"
            f"TRUNCATE TABLE rep.tot;\nINSERT INTO rep.tot {JOBS}")

    assert "INSERT OVERWRITE TABLE mart_dev.tot_rep" in write_of(project, "tot_rep")


def test_a_script_ending_with_msck_repair_converts_as_it_does_without_it(
        project: Path) -> None:
    convert(f"CREATE TABLE rep.tot AS {JOBS}MSCK REPAIR TABLE rep.tot;\n")

    assert tables_made(project) == {"tot_rep"}
    assert "MSCK" not in (project / DEV / "tot_rep.hql").read_text(encoding="utf-8")


@pytest.mark.parametrize("between", ["", f"CREATE TABLE rep.names AS {JOBS}"],
                         ids=["one after another", "another table between"])
def test_a_later_overwrite_replaces_the_writes_before_it(project: Path, between: str) -> None:
    convert(f"INSERT OVERWRITE TABLE rep.last {RUNS_OF_23}{between}"
            f"INSERT OVERWRITE TABLE rep.last {RUNS_OF_24}")

    assert "2026-09-24" in preview_of(project, "last_rep")
    assert "2026-09-23" not in preview_of(project, "last_rep")


def test_a_reader_in_another_file_sees_the_last_write(project: Path) -> None:
    Path("other.hql").write_text(
        "INSERT OVERWRITE TABLE rep.copy SELECT l.job_id FROM rep.last l;\n", encoding="utf-8")
    Path("first.hql").write_text(f"INSERT OVERWRITE TABLE rep.last {RUNS_OF_23}"
                                 f"INSERT OVERWRITE TABLE rep.last {RUNS_OF_24}",
                                 encoding="utf-8")

    onboarding.convert("report", files=["other.hql", "first.hql"],
                       query=example_database.query, database="ops")

    assert "2026-09-24" in preview_of(project, "last_rep")
    assert "FROM mart_dev.last_rep" in preview_of(project, "copy_rep")


def test_a_later_overwrite_of_one_partition_replaces_only_its_writes(project: Path) -> None:
    into_23, into_24 = (f"TABLE rep.days PARTITION (dt='2026-09-{day}') " for day in (23, 24))
    convert("CREATE TABLE rep.days (job_id BIGINT) PARTITIONED BY (dt STRING);\n"
            f"INSERT INTO {into_23}{RUNS_OF_23.replace('09-23', '09-22')}"
            f"INSERT OVERWRITE {into_23}{RUNS_OF_23}INSERT OVERWRITE {into_24}{RUNS_OF_24}")

    logic = preview_of(project, "days_rep")
    assert "2026-09-22" not in logic
    assert logic.count("UNION ALL") == 1 and "2026-09-23" in logic and "2026-09-24" in logic


def test_writes_whose_ctes_share_a_name_stack_each_reading_its_own(project: Path) -> None:
    into = "TABLE rep.ev PARTITION (dt='2026-09-24')\n"
    convert("CREATE TABLE rep.ev (run_id BIGINT, n BIGINT) PARTITIONED BY (dt STRING);\n"
            f"INSERT OVERWRITE {into}WITH x AS (SELECT r.run_id, r.job_id FROM ops.job_runs r "
            "WHERE r.dt = '2026-09-24') SELECT x.run_id, x.job_id AS n FROM x;\n"
            f"INSERT INTO {into}WITH x AS (SELECT a.run_id, a.alert_id FROM ops.run_alerts a "
            "WHERE a.dt = '2026-09-24') SELECT x.run_id, x.alert_id AS n FROM x;\n")

    rows = example_database.query(preview_of(project, "ev_rep"))
    each = [example_database.query(f"SELECT t.run_id, t.{n} AS n FROM ops.{table} t "
                                   "WHERE t.dt = '2026-09-24'")
            for table, n in (("job_runs", "job_id"), ("run_alerts", "alert_id"))]
    expected = pd.concat(each)
    assert sorted(rows.itertuples(index=False, name=None)) == sorted(
        expected.itertuples(index=False, name=None))


def test_a_read_between_inserts_and_the_overwrite_after_them_is_refused_naming_each(
        project: Path) -> None:
    """The read sees the rows held before the run too, which the last write replaces."""
    with pytest.raises(ValueError) as refusal:
        convert(f"INSERT INTO TABLE rep.events {RUNS_OF_24}"
                "INSERT INTO TABLE rep.events SELECT a.run_id FROM ops.run_alerts a "
                "WHERE a.dt = '2026-09-24';\n"
                "CREATE TABLE rep.counted AS SELECT e.job_id, COUNT(*) AS n FROM rep.events e "
                "GROUP BY e.job_id;\n"
                f"INSERT OVERWRITE TABLE rep.events {RUNS_OF_23}")

    message = str(refusal.value)
    assert "rep.events" in message
    assert all(f"given.hql line {line}" in message for line in (1, 2, 3, 4))


def test_a_tables_read_of_itself_doesnt_keep_the_write_a_later_overwrite_replaces(
        project: Path) -> None:
    stand_in = StandIn(Table("rep.grows", columns={"job_id": "bigint"}),
                       Table("ops.job_runs", columns=dict(example_database.job_runs._columns),
                             partitioned_by=["dt"]))
    first = RUNS_OF_24.replace(
        ";\n", " AND r.job_id NOT IN (SELECT g.job_id FROM rep.grows g);\n")
    convert(f"INSERT OVERWRITE TABLE rep.grows {first}"
            f"INSERT OVERWRITE TABLE rep.grows {RUNS_OF_23}", query=stand_in)

    assert "2026-09-23" in preview_of(project, "grows_rep")
    assert "2026-09-24" not in preview_of(project, "grows_rep")


def test_an_insert_of_the_rows_past_its_own_highest_reads_its_own_dev_table(
        project: Path) -> None:
    convert("CREATE TABLE rep.inc (run_id BIGINT, job_id BIGINT) PARTITIONED BY (dt STRING);\n"
            "INSERT INTO TABLE rep.inc PARTITION (dt='2026-09-24')\n"
            "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
            "  AND r.run_id > (SELECT MAX(i.run_id) FROM rep.inc i);\n")

    write = write_of(project, "inc_rep")
    assert write.startswith("INSERT INTO mart_dev.inc_rep PARTITION(dt = '2026-09-24')")
    assert "FROM mart_dev.inc_rep AS i" in write and "rep.inc " not in write


# --- What stays Hive, what is marked, and each table's own settings ------------------------


def test_a_statement_convert_cant_read_stays_hive_and_the_table_beside_it_converts(
        project: Path) -> None:
    convert("INSERT OVERWRITE TABLE rep.bad SELECT r.run_id, y FROM ops.job_runs r "
            "LATERAL VIEW explode(array(1, 2)) t AS y WHERE r.dt = '2026-09-24';\n"
            f"CREATE TABLE rep.tot AS {JOBS}")

    assert tables_made(project) == {"bad_rep", "tot_rep"}
    assert "LATERAL VIEW" in preview_of(project, "bad_rep")
    assert "unchecked_hive(" not in code_of(project, "tot_rep")
    assert '"run_id": "bigint"' in code_of(project, "bad_rep")


def test_each_opt_out_the_original_needs_is_marked_above_its_line(project: Path) -> None:
    convert("SELECT j.team, r.run_id FROM ops.jobs j JOIN ops.job_runs r "
            "ON j.job_id = r.job_id;")

    lines = [line.strip() for line in code_of(project, "report").splitlines()]
    opted_out = [place for place, line in enumerate(lines)
                 if re.search(r"(reads_all_partitions|many_matches)=True", line)
                 and not line.startswith("#")]
    assert opted_out
    for place in opted_out:
        assert any(line.startswith("# CONVERSION:") for line in lines[place - 2:place])


def test_a_set_line_goes_only_to_the_tables_written_under_it(project: Path) -> None:
    Path("weekly.hql").write_text("SET hive.exec.parallel=true;\n"
                                  f"CREATE TABLE rep.weekly AS {JOBS}", encoding="utf-8")
    Path("daily.hql").write_text(f"CREATE TABLE rep.daily AS {JOBS}", encoding="utf-8")
    onboarding.convert("report", files=["weekly.hql", "daily.hql"],
                       query=example_database.query, database="ops")

    for name, has_setting in (("weekly_rep", True), ("daily_rep", False)):
        sent: list[str] = []
        saved_table(project, name).write(sent.append)
        assert any("hive.exec.parallel" in hive for hive in sent) == has_setting


# --- Staging tables ------------------------------------------------------------------------

STAGED = """\
CREATE TABLE rep.failed AS
SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
INSERT OVERWRITE TABLE rep.fails_per_job
SELECT f.job_id, COUNT(*) AS fails FROM rep.failed f GROUP BY f.job_id;
DROP TABLE rep.failed;
"""
TEMPORARY = STAGED.replace("CREATE TABLE rep.failed", "CREATE TEMPORARY TABLE failed").replace(
    "rep.failed f", "failed f").replace("DROP TABLE rep.failed;\n", "")
WITH_A_CTE = STAGED.replace(
    "SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r",
    "WITH r AS (SELECT * FROM ops.job_runs)\nSELECT r.run_id, r.job_id, r.dt FROM r")
READ_BY_ANOTHER = """\
CREATE TEMPORARY TABLE failed AS
SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';
CREATE TEMPORARY TABLE per_job AS
SELECT f.job_id, COUNT(*) AS fails FROM failed f GROUP BY f.job_id;
INSERT OVERWRITE TABLE rep.fails_per_job SELECT p.job_id, p.fails FROM per_job p;
"""


@pytest.mark.parametrize("script", [STAGED, TEMPORARY, WITH_A_CTE, READ_BY_ANOTHER],
                         ids=["dropped", "temporary", "with a CTE", "read by another"])
def test_a_staging_table_is_folded_into_the_table_that_reads_it(
        project: Path, script: str) -> None:
    convert(script)

    assert tables_made(project) == {"fails_per_job_rep"}
    logic = preview_of(project, "fails_per_job_rep")
    assert not re.search(r"(rep|mart_dev)\.", logic)
    rows = example_database.query(logic)
    expected = example_database.query("SELECT job_id, COUNT(*) AS fails FROM ops.job_runs "
                                      "WHERE status = 'FAILED' GROUP BY job_id")
    assert sorted(rows.itertuples(index=False)) == sorted(expected.itertuples(index=False))


KEPT = STAGED.replace("DROP TABLE rep.failed;\n", "")


@pytest.mark.parametrize("script, staging, made", [
    (KEPT, None, {"failed_rep", "fails_per_job_rep"}),
    (STAGED, {"rep.failed": "keep"}, {"failed_rep", "fails_per_job_rep"}),
    (KEPT, {"rep.failed": "fold"}, {"fails_per_job_rep"}),
], ids=["not dropped", "keep", "fold"])
def test_staging_says_which_tables_stay_tables(
        project: Path, script: str, staging: dict[str, str] | None, made: set[str]) -> None:
    convert(script, staging=staging)

    assert tables_made(project) == made


@pytest.mark.parametrize("staging, message_pattern", [
    ({"fails_per_job": "fold"}, r"rep\.failed"),
    ({"rep.failed": "drop"}, '"keep"'),
], ids=["no staging table", "no such answer"])
def test_a_wrong_staging_answer_is_refused_naming_what_there_is(
        project: Path, staging: dict[str, str], message_pattern: str) -> None:
    before = tree_but_the_log(project)

    with pytest.raises(ValueError, match=message_pattern):
        convert(STAGED, staging=staging)

    assert tree_but_the_log(project) == before


# The user's own script (Toolbox 8.12): six staging tables, five of them with columns no one
# named, read by the table its CREATE names the columns of.
SIX_STAGING = """\
CREATE TABLE IF NOT EXISTS mart.job_day_health (job_id BIGINT, team STRING, runs BIGINT,
    fails BIGINT, total_mins BIGINT, alerts BIGINT, high_alerts BIGINT);
CREATE TEMPORARY TABLE day_runs AS SELECT r.run_id, r.job_id, r.status, r.duration_mins
FROM ops.job_runs r WHERE r.dt = '2026-09-24';
CREATE TEMPORARY TABLE run_counts AS SELECT d.job_id, COUNT(d.run_id), SUM(d.duration_mins)
FROM day_runs d GROUP BY d.job_id;
CREATE TEMPORARY TABLE fail_counts AS SELECT d.job_id, COUNT(d.run_id)
FROM day_runs d WHERE d.status = 'FAILED' GROUP BY d.job_id;
CREATE TEMPORARY TABLE day_alerts AS SELECT d.job_id, a.alert_id, a.severity
FROM ops.run_alerts a JOIN day_runs d ON a.run_id = d.run_id WHERE a.dt = '2026-09-24';
CREATE TEMPORARY TABLE alert_counts AS
SELECT a.job_id, COUNT(a.alert_id), SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END)
FROM day_alerts a GROUP BY a.job_id;
CREATE TEMPORARY TABLE job_teams AS SELECT j.job_id, j.team FROM ops.jobs j;
INSERT OVERWRITE TABLE mart.job_day_health
SELECT c.job_id, t.team, c._c1, COALESCE(f._c1, 0), c._c2, COALESCE(a._c1, 0),
       COALESCE(a._c2, 0)
FROM run_counts c JOIN job_teams t ON c.job_id = t.job_id
LEFT JOIN fail_counts f ON c.job_id = f.job_id
LEFT JOIN alert_counts a ON c.job_id = a.job_id;
"""


def test_the_users_six_staging_tables_fold_with_a_name_proposed_for_each_column(
        project: Path) -> None:
    convert(SIX_STAGING)

    assert tables_made(project) == {"job_day_health_mart"}
    table = saved_table(project, "job_day_health_mart")
    # The final's columns are the CREATE's, as Hive fills it by position.
    assert list(table._columns) == ["job_id", "team", "runs", "fails", "total_mins", "alerts",
                                    "high_alerts"]
    assert not re.search(r"\b_c\d\b", preview_of(project, "job_day_health_mart"))
    waiting = re.findall(r"^COLUMN_\d+_NAME = None", code_of(project, "job_day_health_mart"),
                         re.MULTILINE)
    # Each column a staging table left with no name: the CREATE names the final's own.
    assert len(waiting) == 5


def test_a_name_proposed_for_a_column_is_one_the_table_hasnt_already(project: Path) -> None:
    convert("SELECT r.job_id, SUM(r.duration_mins) AS sum_duration_mins, SUM(r.duration_mins) "
            "FROM ops.job_runs r WHERE r.dt = '2026-09-24' GROUP BY r.job_id;")

    columns = list(saved_table(project, "report")._columns)
    assert columns[:2] == ["job_id", "sum_duration_mins"]
    assert len(set(columns)) == 3 and columns[2] != "_c2"


def test_check_names_a_column_answered_with_a_name_another_column_has(project: Path) -> None:
    convert("SELECT r.job_id, SUM(r.duration_mins) FROM ops.job_runs r "
            "WHERE r.dt = '2026-09-24' GROUP BY r.job_id;")
    opened = Project(project)
    [column] = re.findall(r"^COLUMN_\d+_NAME", code_of(project, "report"), re.MULTILINE)

    opened.write_decision("mart_dev.report", column, "job_id")

    with project_on_the_path(project, ("tables",)):
        found = opened.check()
    assert any("report.py" in line and "job_id" in line for line in found.lines)


# --- Final queries -------------------------------------------------------------------------

FINAL = """\
CREATE TABLE rep.failed AS SELECT r.job_id, r.status FROM ops.job_runs r
WHERE r.status = 'FAILED' AND r.dt = '2026-09-24';
SELECT f.job_id, f.status FROM rep.failed f;
"""


@pytest.mark.parametrize("after", [
    "", "DROP TABLE rep.failed;\n", "SET hive.exec.parallel=false;\n"])
def test_a_final_query_is_named_for_its_file_and_adds_its_new_rows_to_a_history_table(
        project: Path, after: str) -> None:
    Path("fails.hql").write_text(FINAL + after, encoding="utf-8")
    Path("names.hql").write_text(FINAL.replace("rep.failed", "rep.other"), encoding="utf-8")

    onboarding.convert("report", files=["fails.hql", "names.hql"],
                       query=example_database.query, database="ops")

    assert {"fails", "names"} <= tables_made(project)
    assert "report" not in tables_made(project)
    assert line_of(project, "fails", "KIND =").startswith('KIND = "history"')
    assert line_of(project, "fails", "WRITE =").startswith('WRITE = "new_rows"')
    # Its query shows no Key, so a row is new when no row held is the same in every column.
    assert line_of(project, "fails", "key=") == 'key=["job_id", "status"],'
    assert "only_new_rows=True" in line_of(project, "fails", "return statement(INSERT_INTO")


@pytest.mark.parametrize("after", [
    f"CREATE TABLE rep.later AS {JOBS}", f"INSERT OVERWRITE TABLE rep.failed {JOBS}"],
    ids=["a create", "an insert"])
def test_a_query_a_write_follows_is_refused_naming_its_line(project: Path, after: str) -> None:
    before = tree_but_the_log(project)

    with pytest.raises(ValueError, match="line 3"):
        convert(FINAL + after)

    assert tree_but_the_log(project) == before


# --- The kind, the write and the Key proposed ----------------------------------------------

COUNTED = "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r"
# Each script, and the kind and the write of the table it writes, None where nothing says.
WRITES = {
    "create as": (f"CREATE TABLE mart.t AS {COUNTED} GROUP BY r.job_id;", "rebuilt", None),
    "overwrite with no partition": (
        f"INSERT OVERWRITE TABLE mart.t {COUNTED} GROUP BY r.job_id;", "rebuilt", None),
    "overwrite of one partition": (
        f"INSERT OVERWRITE TABLE mart.t PARTITION (dt = '2026-09-24') {COUNTED} "
        "WHERE r.dt = '2026-09-24' GROUP BY r.job_id;", "history", "replace_partition"),
    "insert into": (f"INSERT INTO TABLE mart.t {COUNTED} GROUP BY r.job_id;",
                    "history", "append"),
    "insert into reading itself": (
        f"INSERT INTO TABLE mart.t {COUNTED} LEFT JOIN mart.t s ON s.job_id = r.job_id "
        "WHERE s.job_id IS NULL GROUP BY r.job_id;", "history", "append"),
    "overwrite filled from the rows": (
        "INSERT OVERWRITE TABLE mart.t PARTITION (dt) SELECT r.job_id, COUNT(*) AS runs, r.dt "
        "FROM ops.job_runs r GROUP BY r.job_id, r.dt;", None, "replace_partition"),
}


@pytest.mark.parametrize("shape", list(WRITES))
def test_each_write_proposes_its_tables_kind_and_write_saying_why(
        project: Path, shape: str) -> None:
    script, kind, write = WRITES[shape]
    stand_in = StandIn(Table("mart.t", columns={"job_id": "bigint", "runs": "bigint"}),
                       Table("ops.job_runs", columns=dict(example_database.job_runs._columns),
                             partitioned_by=["dt"]))
    convert(script, query=stand_in)

    for name, proposed in (("KIND", kind), ("WRITE", write)):
        line = line_of(project, "t_mart", f"{name} =")
        value, _, why = line.partition("  # ")
        assert value == f"{name} = {'None' if proposed is None else repr(proposed)}".replace(
            "'", '"')
        assert why or (kind == "rebuilt" and name == "WRITE")


# Each query, and the Key its table is given, None where nothing shows one.
KEYS = {
    "several GROUP BY columns": (
        "SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
        "GROUP BY r.job_id, r.status", ["job_id", "status"]),
    "a GROUP BY column it doesn't return": (f"{COUNTED} GROUP BY r.job_id, r.status", None),
    "a column WHERE holds to one value": (
        "SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
        "WHERE r.status = 'FAILED' GROUP BY r.job_id, r.status", ["job_id"]),
    "a column another decides": (
        "SELECT r.run_id, r.job_id, COUNT(*) AS n FROM ops.job_runs r "
        "GROUP BY r.run_id, r.job_id", ["run_id"]),
    "rollup": ("SELECT r.job_id, r.status, COUNT(*) AS runs FROM ops.job_runs r "
               "GROUP BY r.job_id, r.status WITH ROLLUP", None),
    "a UNION ALL": (f"{COUNTED} GROUP BY r.job_id UNION ALL {COUNTED} GROUP BY r.job_id", None),
    "a nested grouping": (
        "SELECT g.job_id, SUM(g.runs) AS runs FROM (SELECT r.job_id, r.dt, COUNT(*) AS runs "
        "FROM ops.job_runs r GROUP BY r.job_id, r.dt) g GROUP BY g.job_id", ["job_id"]),
    "a row_number beside another": (
        "SELECT g.job_id, g.dt, ROW_NUMBER() OVER (PARTITION BY g.job_id ORDER BY g.dt) AS nth "
        "FROM (SELECT r.job_id, r.dt FROM ops.job_runs r GROUP BY r.job_id, r.dt) g",
        ["job_id", "dt"]),
}


@pytest.mark.parametrize("shape", list(KEYS))
def test_each_query_gives_its_table_the_key_it_shows(project: Path, shape: str) -> None:
    query, key = KEYS[shape]
    onboarding.add_table("ops.job_runs", example_database.query)
    source = project / "tables/ops/job_runs.py"
    code = source.read_text(encoding="utf-8")
    if "key=" not in code:
        source.write_text(code.replace('    partitioned_by=["dt"],',
                                       '    partitioned_by=["dt"],\n    key=["run_id"],'),
                          encoding="utf-8")
    convert(f"CREATE TABLE rep.counted AS {query};")

    table = saved_table(project, "counted_rep")
    assert (list(table._key) if table._key else None) == key


def test_a_table_written_by_partition_has_the_partition_in_its_key(project: Path) -> None:
    convert(WRITES["overwrite of one partition"][0])

    assert line_of(project, "t_mart", "key=") == 'key=["job_id", "dt"],'


# --- A state-based script, and the Newest-version write ------------------------------------

OWNER_COLUMNS = {"job_id": "bigint", "owner": "string", "version_n": "bigint"}


@pytest.fixture
def owners() -> StandIn:
    """The state-based script's tables, as the warehouse holds them at work."""
    return StandIn(
        Table("rep.changes", columns=OWNER_COLUMNS | {"dt": "string"}, partitioned_by=["dt"]),
        Table("rep.main", columns=OWNER_COLUMNS | {"dt": "string"}, partitioned_by=["dt"]),
        Table("rep.stage", columns=OWNER_COLUMNS),
        Table("rep.newest", columns={"job_id": "bigint", "version_n": "bigint"}))


NEW_AND_HELD = """(
  SELECT s.job_id, s.owner, s.version_n FROM rep.stage s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM rep.main h WHERE h.dt = '2026-09-24') u"""
# The user's staging load, its snapshot view by MAX(version_n), main's write and the fill of
# both again from main, for the next run (map Q13).
BY_MAX = f"""\
INSERT {{load}} TABLE rep.stage SELECT c.job_id, c.owner, c.version_n FROM rep.changes c
WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS rep.newest;
CREATE VIEW rep.newest AS SELECT u.job_id, MAX(u.version_n) AS version_n FROM {NEW_AND_HELD}
GROUP BY u.job_id;
INSERT OVERWRITE TABLE rep.main PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.owner, u.version_n FROM {NEW_AND_HELD}
JOIN rep.newest n ON {{on}};
INSERT OVERWRITE TABLE rep.stage SELECT h.job_id, h.owner, h.version_n FROM rep.main h
WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS rep.newest;
CREATE VIEW rep.newest AS SELECT h.job_id, MAX(h.version_n) AS version_n FROM rep.main h
GROUP BY h.job_id;
"""
BY_VERSION = "u.job_id = n.job_id AND u.version_n = n.version_n"
CREATE_MAIN = ("CREATE TABLE IF NOT EXISTS rep.main (job_id BIGINT, owner STRING, "
               "version_n BIGINT) PARTITIONED BY (dt STRING);\n")
RANKED = """\
INSERT OVERWRITE TABLE rep.main PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.owner, r.version_n FROM (SELECT u.job_id, u.owner, u.version_n,
  ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n {order}) AS rn
  FROM {rows}) r WHERE r.rn = 1;
"""
CHANGES_ALONE = "rep.changes u WHERE u.dt = '2026-09-24'"


@pytest.mark.parametrize("script", [
    BY_MAX.format(load="INTO", on=BY_VERSION), BY_MAX.format(load="OVERWRITE", on=BY_VERSION),
    CREATE_MAIN + BY_MAX.format(load="INTO", on=BY_VERSION)],
    ids=["insert into", "insert overwrite", "main created first"])
def test_a_script_keeping_each_keys_newest_becomes_a_newest_version_write_of_the_new_rows(
        project: Path, owners: StandIn, script: str) -> None:
    convert(script, query=owners)

    assert tables_made(project) == {"main_rep"}
    assert line_of(project, "main_rep", "WRITE =").startswith('WRITE = "newest_version"')
    # Its query is the new rows alone: write() reads the rows held and keeps the newest.
    query = preview_of(project, "main_rep")
    assert "FROM rep.changes AS c" in query and "UNION" not in query and "MAX" not in query
    write = write_of(project, "main_rep")
    assert "PARTITION BY job_id ORDER BY version_n DESC" in write
    assert "FROM mart_dev.main_rep" in write


def test_a_staging_table_kept_by_choice_is_read_by_the_newest_version_write(
        project: Path, owners: StandIn) -> None:
    convert(BY_MAX.format(load="OVERWRITE", on=BY_VERSION), query=owners,
            staging={"rep.stage": "keep"})

    assert tables_made(project) == {"main_rep", "stage_rep"}
    assert line_of(project, "main_rep", "WRITE =").startswith('WRITE = "newest_version"')
    assert "FROM mart_dev.stage_rep AS s" in preview_of(project, "main_rep")


@pytest.mark.parametrize("script", [
    BY_MAX.format(load="OVERWRITE", on="u.job_id = n.job_id"),
    RANKED.format(order="DESC", rows=CHANGES_ALONE),
    RANKED.format(order="ASC", rows=NEW_AND_HELD.replace(
        "FROM rep.stage s", "FROM rep.changes s WHERE s.dt = '2026-09-24'")),
], ids=["joined on the key alone", "the new rows alone", "lowest kept"])
def test_no_newest_version_write_is_proposed_where_the_newest_isnt_kept(
        project: Path, owners: StandIn, script: str) -> None:
    convert(script, query=owners)

    assert "newest_version" not in line_of(project, "main_rep", "WRITE =").split("#")[0]
    assert "is_new" not in write_of(project, "main_rep")


STATE_BASED = """\
INSERT {load} TABLE rep.stage SELECT c.job_id, c.owner, c.version_n FROM rep.changes c
WHERE c.dt = '2026-09-24';
CREATE VIEW rep.newest AS
SELECT s.job_id, MAX(s.version_n) AS version_n FROM rep.stage s GROUP BY s.job_id
UNION ALL
SELECT h.job_id, MAX(h.version_n) AS version_n FROM rep.main h GROUP BY h.job_id;
INSERT OVERWRITE TABLE rep.main PARTITION (dt='2026-09-24')
SELECT s.job_id, s.owner, s.version_n FROM rep.stage s JOIN rep.newest n ON s.job_id = n.job_id
UNION ALL
SELECT h.job_id, h.owner, h.version_n FROM rep.main h WHERE h.dt = '2026-09-24';
INSERT OVERWRITE TABLE rep.stage SELECT h.job_id, h.owner, h.version_n FROM rep.main h
WHERE h.dt = '2026-09-24';
"""


@pytest.mark.parametrize("load, kind", [("INTO", "history"), ("OVERWRITE", "rebuilt")])
def test_each_table_of_a_state_based_script_keeps_the_write_its_readers_saw(
        project: Path, owners: StandIn, load: str, kind: str) -> None:
    convert(STATE_BASED.format(load=load), query=owners, staging={"rep.newest": "keep"})

    def reads(name: str) -> set[str]:
        return set(re.findall(r"(?:FROM|JOIN) (\w+\.\w+)", preview_of(project, name)))

    # The stage's logic is its load, never its fill from main, so the two don't read each other.
    assert reads("stage_rep") == {"rep.changes"}
    # A view reads what its table holds when it is read, so it reads main in dev.
    assert reads("newest_rep") == {"mart_dev.stage_rep", "mart_dev.main_rep"}
    # main's write read the view before it changed main, so it holds the view's rows of then.
    assert reads("main_rep") == {"mart_dev.stage_rep", "mart_dev.main_rep"}
    assert line_of(project, "stage_rep", "KIND =").startswith(f'KIND = "{kind}"')
    # Only the tables read as they were get a source's file.
    assert {path.stem for path in (project / "tables/rep").glob("*.py")} - {"__init__"} == {
        "changes"}


# --- Script tags ---------------------------------------------------------------------------


def test_a_staging_tables_tag_waits_in_each_table_it_folds_into(project: Path) -> None:
    convert("""CREATE TEMPORARY TABLE day_runs AS SELECT r.run_id, r.job_id FROM ops.job_runs r
WHERE r.dt = <PARM="DAY"/>;
INSERT OVERWRITE TABLE rep.runs SELECT d.run_id FROM day_runs d;
INSERT OVERWRITE TABLE rep.jobs SELECT d.job_id FROM day_runs d;
""")

    assert tables_made(project) == {"runs_rep", "jobs_rep"}
    for name in tables_made(project):
        assert line_of(project, name, "DAY =").startswith("DAY = None")


def test_a_tag_where_no_value_goes_is_refused_naming_its_script_and_line(
        project: Path) -> None:
    Path("runs.hql").write_text('SELECT r.run_id\nFROM <PARM="SOURCE"/> r;\n', "utf-8")
    before = tree_but_the_log(project)

    with pytest.raises(ValueError) as refused:
        onboarding.convert("report", file="runs.hql", query=example_database.query)

    assert "runs.hql" in str(refused.value) and "line 2" in str(refused.value)
    assert '<PARM="SOURCE"/>' in str(refused.value)
    assert tree_but_the_log(project) == before


def test_check_names_a_bare_tag_answered_with_arithmetic_and_nothing_is_sent(
        project: Path) -> None:
    convert('SELECT r.run_id FROM ops.job_runs r WHERE r.duration_mins > <PARM="MINS"/>;')
    opened = Project(project)
    opened.write_decision("mart_dev.report", "MINS", "5-3")
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)):
        found = opened.check()
        with pytest.raises(ValueError, match="5-3"):
            opened.table("mart_dev.report").write(sent.append)

    assert sent == []
    assert any("report.py" in line and "5-3" in line for line in found.lines)


PERIOD_END = """import datetime

from sqlglot_composer import hivevar


def period_end() -> datetime.date:
    return datetime.date(2026, 9, 24)


"""


@pytest.mark.parametrize("tag, answer", [
    ('<PARM="END"/>', '''hivevar("END", default="'2026-09-24'")'''),
    ("""'<PARM="END"/>'""", 'hivevar("END", default="2026-09-24")'),
    ('<PARM="END"/>', 'hivevar("END", default=period_end)'),
    ("""'<PARM="END"/>'""", 'hivevar("END", default=period_end)'),
], ids=["bare, text", "quoted, text", "bare, Run value", "quoted, Run value"])
def test_a_tag_answered_with_a_hivevar_sends_its_value_before_the_write(
        project: Path, tag: str, answer: str) -> None:
    convert(f"SELECT r.run_id FROM ops.job_runs r WHERE r.dt = {tag};")
    path = project / DEV / "report.py"
    code = path.read_text(encoding="utf-8")
    path.write_text(code.replace("END = None", PERIOD_END + f"END = {answer}"), "utf-8")
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)):
        saved_table(project, "report").write(sent.append)

    setting, write = sent[-2:]
    assert setting.startswith("SET hivevar:END=")
    filled = write.replace("${hivevar:END}", setting.removeprefix("SET hivevar:END="))
    assert "${hivevar:END}" in write and "dt = '2026-09-24'" in filled


# --- OVERWRITE -----------------------------------------------------------------------------


@pytest.mark.parametrize("answer", [
    True, {f"{DEV}/report.py": "replace"}, [f"{DEV}/report.py"]],
    ids=["True", "no such answer", "a list"])
def test_an_overwrite_answer_that_isnt_one_is_refused_and_writes_nothing(
        project: Path, answer: object) -> None:
    convert(JOBS)
    before = tree_but_the_log(project)

    with pytest.raises((TypeError, ValueError), match="overwrite"):
        convert(RUNS_OF_24, overwrite=answer)

    assert tree_but_the_log(project) == before


def test_answering_some_files_stops_again_showing_the_answers_given_and_the_one_left(
        project: Path) -> None:
    convert(JOBS)
    before = tree_but_the_log(project)
    files = [f"{DEV}/report.{end}" for end in ("py", "hql", "original.hql", "drawing.json")]
    answers = dict.fromkeys(files[:3], "overwrite") | {files[1]: "keep"}

    with pytest.raises(FileExistsError) as stopped:
        convert(RUNS_OF_24, overwrite=answers)

    message = str(stopped.value)
    block = message[message.rindex("OVERWRITE = {"):]
    assert f'"{files[1]}": "keep"' in block
    assert all(f'"{file}": "overwrite"' in block for file in (files[0], *files[2:]))
    assert tree_but_the_log(project) == before


# --- What a proposal is worked out from ------------------------------------------------------


def test_the_location_under_a_root_is_its_database_folder_then_its_table() -> None:
    assert (location_under("/data/team", "mart_dev.weekly_ops")
            == "/data/team/mart_dev.db/weekly_ops")


def test_only_a_query_after_a_statement_that_writes_a_table_is_a_final_query() -> None:
    final = converting.batch_statements([("t.hql", FINAL)], "ops", "mart.t")
    alone = converting.batch_statements([("t.hql", JOBS)], "ops", "mart.t")

    assert converting.is_final_query(final[-1]) and final[-1].table == "mart.t"
    assert ScriptEvents(final, "ops").proposed_kind("mart.t")[0] == TableKind.HISTORY
    assert ScriptEvents(final, "ops").proposed_write("mart.t")[0] == TableWrite.NEW_ROWS
    assert not converting.is_final_query(alone[0])
    assert ScriptEvents(alone, "ops").proposed_kind("mart.t")[0] == TableKind.REBUILT
    assert ScriptEvents(alone, "ops").proposed_write("mart.t") == (None, "")
