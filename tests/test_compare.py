"""Compare one converted Saved table through the Project's own query function."""

from __future__ import annotations

import csv
import re
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pandas as pd
import pytest
import test_convert as hive_conversion
from conftest import project_on_the_path
from standing_in import recording_query, stand_in_query
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import Project, onboarding, project as project_module

project = hive_conversion.project

TAGGED = """SELECT r.run_id, r.job_id FROM ops.job_runs r
WHERE r.dt = <PARM="period-end"/> AND r.status = '<PARM="state"/>';"""
ONE_RUN = "SELECT c.run_id, c.job_id FROM ops.job_runs c WHERE c.run_id = 102"
DAILY = """SET hive.exec.parallel=true;
CREATE TABLE reports.failed (run_id BIGINT, job_id BIGINT) PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE reports.failed PARTITION(dt='2026-09-24')
SELECT run_id, job_id FROM ops.job_runs WHERE dt='2026-09-24' AND status='FAILED';"""
FAILED = "SELECT run_id, job_id, dt FROM ops.job_runs WHERE status = 'FAILED'"


def report(root: Path, name: str) -> str:
    return (root / f"tables/mart_dev/{name}.compare.md").read_text(encoding="utf-8")


def partitioned_warehouse(partitions: dict[str, list[str]], rows: dict[str, str]
                          ) -> tuple[Callable[[str], pd.DataFrame], list[str]]:
    read = stand_in_query(partitions, rows)
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return read(hive)

    return query, sent


def check_logged_reads(root: Path, dev: str, sent: list[str]) -> None:
    with (root / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        reads = [row["what"] for row in csv.DictReader(log)
                 if row["kind"] == "sent" and row["table"] == dev]
    assert reads == sent
    for hive in sent:
        assert hive.split()[0].upper() in {"WITH", "SELECT", "SHOW", "DESCRIBE"}
        assert not re.search(r"\b(SET|CREATE|INSERT|DROP|TRUNCATE|ALTER)\b", hive, re.I)
        assert "<PARM=" not in hive


def test_query_uses_original_tag_names_and_both_kinds_of_quotes(project: Path) -> None:
    onboarding.convert("slow", TAGGED, query=example_database.query)
    opened = Project(project)
    # A hyphen in the original name needs a different name for its Decision line.
    opened.write_decision("mart_dev.slow", "SCRIPT_TAG_1", "'2026-09-24'")
    opened.write_decision("mart_dev.slow", "STATE", "FAILED")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table("mart_dev.slow"), query=query)

    check_logged_reads(project, "mart_dev.slow", sent)
    [comparison] = sent
    assert "mart_dev.slow" in comparison and "ops.job_runs" in comparison
    assert "'2026-09-24'" in comparison and "'FAILED'" in comparison
    text = report(project, "slow")
    assert text.startswith("# mart_dev.slow against its query")
    assert "slow.original.hql" in text
    assert "## Every row\n\nPassed:" in text
    assert "give the same rows: 1 row each" in text
    original = project / "tables/mart_dev/slow.original.hql"
    assert original.read_text(encoding="utf-8").strip() == TAGGED
    obsolete = {"workflows", "batches", "batch.md", "finished", "conversion", "run_values.json"}
    assert obsolete.isdisjoint(path.name for path in project.rglob("*"))


def test_compare_reads_the_admin_log_after_a_long_entry(project: Path) -> None:
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    project_module.log_action(project, "preview", dev, "SELECT '" + "x" * 150_000 + "'")
    days = ["dt=2026-09-24"]
    query, sent = partitioned_warehouse({dev: days, "reports.failed": days},
                                        {dev: FAILED, "reports.failed": FAILED})
    limit = csv.field_size_limit()

    onboarding.compare(Project(project).table(dev), query=query)

    assert csv.field_size_limit() == limit
    assert len([hive for hive in sent if not hive.startswith("SHOW")]) == 1
    assert "Passed:" in report(project, "failed_reports")


def test_compare_reads_a_long_entry_where_a_c_long_holds_32_bits(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Python 3.11 on Windows refuses a field limit over 2**31 - 1."""
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    project_module.log_action(project, "preview", dev, "SELECT '" + "x" * 150_000 + "'")
    days = ["dt=2026-09-24"]
    query = stand_in_query({dev: days, "reports.failed": days},
                           {dev: FAILED, "reports.failed": FAILED})
    set_limit = csv.field_size_limit

    def limit_in_32_bits(*new: int) -> int:
        if new and new[0] > 2**31 - 1:
            raise OverflowError("Python int too large to convert to C long")
        return set_limit(*new)

    monkeypatch.setattr(csv, "field_size_limit", limit_in_32_bits)

    onboarding.compare(Project(project).table(dev), query=query)

    assert "Passed:" in report(project, "failed_reports")


def test_unanswered_tag_names_what_to_answer_and_sends_nothing(project: Path) -> None:
    onboarding.convert("slow", TAGGED, query=example_database.query)
    opened = Project(project)
    opened.write_decision("mart_dev.slow", "STATE", "FAILED")
    query, sent = recording_query({})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table("mart_dev.slow"), query=query)

    assert not sent
    text = report(project, "slow")
    assert "Not compared:" in text and "Warning:" in text
    assert '<PARM="period-end"/>' in text and "SCRIPT_TAG_1" in text
    assert '<PARM="state"/>' not in text


def test_a_run_value_fills_the_original_from_its_decision_line(project: Path) -> None:
    hive = 'SELECT r.run_id FROM ops.job_runs r WHERE r.dt = <PARM="PERIOD_END"/>;'
    onboarding.convert("slow", hive, query=example_database.query)
    path = project / "tables/mart_dev/slow.py"
    code = path.read_text(encoding="utf-8")
    answer = """import datetime


def period_end() -> datetime.date:
    return datetime.date(2026, 9, 24)


PERIOD_END = run_value(period_end)"""
    path.write_text(code.replace("PERIOD_END = None", answer), encoding="utf-8")
    query, sent = recording_query({"mart_dev.slow": "SELECT c.run_id FROM ops.job_runs c "
                                                    "WHERE c.dt = '2026-09-24'"})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "'2026-09-24'" in comparison and "<PARM=" not in comparison
    assert "give the same rows: 4 rows each" in report(project, "slow")
    assert not list(project.rglob("run_values.json"))


def test_table_compares_warehouse_rows_and_shows_the_missing_run(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = ('CREATE TABLE reports.late AS SELECT run_id, job_id FROM ops.job_runs '
              'WHERE run_id > <PARM="MINIMUM"/>;')
    onboarding.convert("late", script, query=example_database.query)
    opened = Project(project)
    dev = "mart_dev.late_reports"
    opened.write_decision(dev, "MINIMUM", "103")
    # The original's last run used 102. Replaying the SELECT would miss run 103.
    rows = "SELECT run_id, job_id FROM ops.job_runs WHERE run_id > "
    query, sent = recording_query({dev: rows + "103", "reports.late": rows + "102"})
    monkeypatch.chdir(project)

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table(dev), query=query)

    check_logged_reads(project, dev, sent)
    [comparison] = sent
    assert dev in comparison and "reports.late" in comparison
    assert "ops.job_runs" not in comparison
    text = report(project, "late_reports")
    assert text.startswith("# mart_dev.late_reports against reports.late")
    assert "Warning:" in text and "MINIMUM" in text
    assert "batch" not in text.lower() and "decisions cell" not in text.lower()
    assert "## Every row\n\nFailed:" in text and "Compared at " in text
    assert "1 row is in the original and not in the Statement" in text
    assert "in_statement" in text and "in_original" in text
    assert re.search(r"\b103\s+3\s+0\s+1\b", text)


def test_compare_reads_the_latest_partition_both_tables_hold(project: Path) -> None:
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    both = ["dt=2026-09-23", "dt=2026-09-24"]
    partitions = {dev: both, "reports.failed": [*both, "dt=2026-09-25"]}
    # An older Partition differs. A comparison of every row would fail.
    rows = {dev: FAILED + " AND dt = '2026-09-24'", "reports.failed": FAILED}
    query, sent = partitioned_warehouse(partitions, rows)

    onboarding.compare(Project(project).table(dev), query=query)

    check_logged_reads(project, dev, sent)
    assert {hive for hive in sent if hive.startswith("SHOW")} == {
        f"SHOW PARTITIONS {dev}", "SHOW PARTITIONS reports.failed"}
    text = report(project, "failed_reports")
    assert "Passed: compared on dt = '2026-09-24', the latest Partition both hold" in text
    assert "1 other Partition" in text
    assert "give the same rows where dt = '2026-09-24': 1 row each" in text


def test_no_partition_in_common_names_the_last_of_each_table(project: Path) -> None:
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    query = stand_in_query({dev: ["dt=2026-09-23"], "reports.failed": ["dt=2026-09-24"]}, {})

    onboarding.compare(Project(project).table(dev), query=query)

    text = report(project, "failed_reports")
    assert "Failed: no Partition in common" in text
    assert "dt=2026-09-23" in text and "dt=2026-09-24" in text


def workbook_for_team_data(project: Path) -> Project:
    workbook = (Path(__file__).resolve().parents[1]
                / "example_projects/intermediate/admin/job_hours.xlsx")
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "batch"}})
    opened = Project(project)
    dev = "mart_dev.teams_pivot"
    opened.write_decision(dev, "TEAM", "data")
    return opened


def test_missing_workbook_partition_explains_how_to_choose_a_team(project: Path) -> None:
    opened = workbook_for_team_data(project)
    dev = "mart_dev.teams_pivot"
    query, sent = partitioned_warehouse({dev: ["team=ops"]}, {})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table(dev), query=query)

    assert sent == [f"SHOW PARTITIONS {dev}"]
    text = report(project, "teams_pivot")
    assert "there is no Partition where team = 'data'" in text
    assert "team=ops" in text and "Decision" in text and "teams_pivot.py" in text
    assert "reload" not in text and "onboarding.compare" in text
    assert "list one" not in text and "PARTITIONS" not in text


def test_workbook_insert_compares_the_selected_team_with_its_query(project: Path) -> None:
    opened = workbook_for_team_data(project)
    dev = "mart_dev.teams_pivot"
    # The workbook INSERT targets Dev itself. Its filtered query gives two different jobs.
    rows = ("SELECT d.job_id, 0 AS sum_of_hours, 'data' AS team "
            "FROM ops.job_runs d WHERE d.run_id = 102")
    query, sent = partitioned_warehouse({dev: ["team=data", "team=ops"]}, {dev: rows})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table(dev), query=query)

    check_logged_reads(project, dev, sent)
    [comparison] = [hive for hive in sent if not hive.startswith("SHOW")]
    assert "ops.job_events" in comparison and "ops.job_owners" in comparison
    assert dev in comparison and "'data'" in comparison
    text = report(project, "teams_pivot")
    assert text.startswith(f"# {dev} against its query")
    assert "rows as stored in the warehouse" in text
    assert "query returns when you compare" in text
    assert "does not block Promotion" in text
    assert "Failed:" in text and "team = 'data'" in text
    assert "The Statement gives 1 row, and the original 2." in text


def test_warehouse_failure_is_kept_in_full_in_the_report(project: Path) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)

    def unavailable(hive: str) -> NoReturn:
        raise RuntimeError("The warehouse refused the read.\nAsk for access to ops.job_runs.")

    onboarding.compare(Project(project).table("mart_dev.slow"), query=unavailable)

    text = report(project, "slow")
    assert "Failed:" in text and "The warehouse refused the read." in text
    assert "Ask for access to ops.job_runs." in text


def test_a_missing_original_names_the_file_before_any_read(project: Path) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)
    original = project / "tables/mart_dev/slow.original.hql"
    original.rename(original.with_suffix(".bak"))
    query, sent = recording_query({})

    with pytest.raises((ValueError, FileNotFoundError)) as caught:
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert original.name in str(caught.value) and "Usual fix:" in str(caught.value)
    assert not sent


def test_remove_archives_the_optional_report_with_the_table(project: Path) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)
    path = project / "tables/mart_dev/slow.compare.md"
    assert not path.exists()
    slow = Project(project).table("mart_dev.slow")
    query, _ = recording_query({"mart_dev.slow": "SELECT r.run_id, r.job_id "
                                                 "FROM ops.job_runs r WHERE r.run_id = 102"})
    onboarding.compare(slow, query=query)
    compared = path.read_bytes()

    slow.remove()

    assert not path.exists()
    [archived] = (project / "admin/removed").rglob("slow.py")
    assert (archived.parent / path.name).read_bytes() == compared


def test_compare_uses_the_database_chosen_for_an_unqualified_source(project: Path) -> None:
    hive = ("WITH late AS (SELECT run_id, job_id FROM job_runs WHERE run_id = 102) "
            "SELECT run_id, job_id FROM late")
    onboarding.convert("slow", hive, query=example_database.query, database="ops")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "ops.job_runs" in comparison
    assert "ops.late" not in comparison
    assert "give the same rows: 1 row each" in report(project, "slow")


@pytest.mark.parametrize("original", [
    "CREATE TABLE reports.late AS " + ONE_RUN + "; DROP TABLE reports.late",
    "CREATE TABLE reports.late AS " + ONE_RUN + "; INSERT INTO other.late " + ONE_RUN,
    "CREATE TABLE other.reports.late AS " + ONE_RUN,
    "INSERT INTO mart_dev.slow SELECT run_id, job_id FROM mart_dev.slow",
    "INSERT INTO mart_dev.slow PARTITION(dt='2026-09-24', team) " + ONE_RUN,
    "SELECT run_id, job_id INTO reports.late FROM ops.job_runs",
    "SELECT FROM ops.job_runs",
    "CREATE TABLE reports.late AS SELECT",
    "FROM ops.job_runs INSERT INTO reports.late SELECT run_id INSERT INTO reports.slow",
])
def test_an_ambiguous_or_unsafe_original_sends_nothing(project: Path, original: str) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)
    path = project / "tables/mart_dev/slow.original.hql"
    path.write_text(original, encoding="utf-8")
    query, sent = recording_query({})

    with pytest.raises(ValueError) as caught:
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert "Usual fix:" in str(caught.value) and path.name in str(caught.value)
    assert not sent
    assert path.read_text(encoding="utf-8") == original


def test_a_tag_in_a_setting_used_by_the_query_waits_for_its_decision(project: Path) -> None:
    hive = ('SET hivevar:which=<PARM="RUN_NUMBER"/>;\n'
            'SELECT run_id, job_id FROM ops.job_runs WHERE run_id = ${hivevar:which}')
    onboarding.convert("slow", hive, query=example_database.query)
    opened = Project(project)
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(opened.table("mart_dev.slow"), query=query)
    assert not sent
    waiting = report(project, "slow")
    assert "RUN_NUMBER" in waiting and "Not compared:" in waiting

    opened.write_decision("mart_dev.slow", "RUN_NUMBER", "102")
    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table("mart_dev.slow"), query=query)
    check_logged_reads(project, "mart_dev.slow", sent)
    [comparison] = sent
    assert "102" in comparison and "hivevar" not in comparison
    assert "give the same rows: 1 row each" in report(project, "slow")


@pytest.mark.parametrize("join", ["LEFT SEMI", "LEFT ANTI"])
def test_a_join_cannot_read_dev_even_when_it_only_tests_for_a_match(
        project: Path, join: str) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)
    path = project / "tables/mart_dev/slow.original.hql"
    hive = (f"SELECT r.run_id, r.job_id FROM ops.job_runs r {join} JOIN mart_dev.slow s "
            "ON r.run_id = s.run_id")
    path.write_text(hive, encoding="utf-8")
    query, sent = recording_query({})

    with pytest.raises(ValueError, match="reads mart_dev.slow itself"):
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert not sent


def test_a_semi_join_uses_the_chosen_database_only_for_warehouse_sources(project: Path) -> None:
    hive = ("WITH matching AS (SELECT job_id FROM ops.job_runs) "
            "SELECT r.run_id FROM ops.job_runs r LEFT SEMI JOIN job_events e "
            "ON e.job_id = r.job_id LEFT SEMI JOIN matching m ON m.job_id = r.job_id")
    onboarding.convert("slow", hive, query=example_database.query, database="ops")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "ops.job_events" in comparison
    assert "ops.matching" not in comparison
    check_logged_reads(project, "mart_dev.slow", sent)


def test_each_insert_keeps_just_its_own_original_with_the_shared_from(project: Path) -> None:
    hive = """WITH runs AS (SELECT run_id, status, dt FROM ops.job_runs)
FROM runs r
INSERT OVERWRITE TABLE reports.failed SELECT r.run_id WHERE r.status = 'FAILED'
INSERT OVERWRITE TABLE reports.passed SELECT r.run_id WHERE r.status = 'SUCCESS'
  AND r.dt = <PARM="RUN_DAY"/>;"""
    onboarding.convert("jobs", hive, query=example_database.query)
    opened = Project(project)
    for name, status in [("failed", "FAILED"), ("passed", "SUCCESS")]:
        dev = f"mart_dev.{name}_reports"
        path = project / f"tables/mart_dev/{name}_reports.original.hql"
        original = path.read_text(encoding="utf-8")
        assert original.count("INSERT") == 1 and f"reports.{name}" in original
        assert "WITH runs AS" in original and "FROM ops.job_runs" in original
        assert "FROM runs" in original and status in original
        assert ('<PARM="RUN_DAY"/>' in original) == (name == "passed")
        rows = f"SELECT run_id FROM ops.job_runs WHERE status = '{status}'"
        query, sent = recording_query({dev: rows, f"reports.{name}": rows})

        onboarding.compare(opened.table(dev), query=query)

        # The script has no CREATE TABLE, so the original is asked for its columns first.
        [asked, comparison] = sent
        assert asked == f"DESCRIBE reports.{name}"
        assert f"reports.{name}" in comparison and dev in comparison
        assert "Passed:" in report(project, f"{name}_reports")
        check_logged_reads(project, dev, sent)


@pytest.mark.parametrize("create, name", [
    ("", "counts"), ("CREATE TABLE reports.counts AS ", "counts_reports"),
])
def test_the_compare_pairs_an_unnamed_column_with_its_answer(
        project: Path, create: str, name: str) -> None:
    counts = "SELECT job_id, COUNT(run_id) {alias} FROM ops.job_runs GROUP BY job_id"
    onboarding.convert("counts", create + counts.format(alias=""), query=example_database.query)
    opened = Project(project)
    dev = f"mart_dev.{name}"
    opened.write_decision(dev, "COLUMN_1_NAME", "runs")
    query, sent = recording_query({dev: counts.format(alias="AS runs"),
                                   "reports.counts": counts.format(alias="AS _c1")})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table(dev), query=query)

    # The matching rows can be followed by a separate Key check.
    comparison = sent[0]
    if create:
        assert "`_c1` AS runs" in comparison
    text = report(project, name)
    assert "Passed:" in text
    assert "its _c1 is runs" in text and f"{dev}' rows" in text
    check_logged_reads(project, dev, sent)


# A table as convert wrote it before ticket 79, which asked for a name for the column in
# brackets, with your answer.
ANSWERED_BEFORE = """from sqlglot_composer import (
    AS, FROM, INSERT_OVERWRITE, SELECT, SavedTable, create_table, statement,
)
from tables.ops.job_runs import job_runs

COLUMN_1_NAME = "minutes"  # Decision: Name the column for "(duration_mins)".

{name} = SavedTable(
    "mart_dev.{name}",
    columns={{"run_id": "bigint", COLUMN_1_NAME or "duration_mins": "bigint"}},
    stored_as="ORC",
    location="/data/team/dev/mart_dev.db/{name}",
)

KIND = "rebuilt"
WRITE = None


def rows():
    return [
        SELECT(job_runs.run_id,
               AS((job_runs.duration_mins), COLUMN_1_NAME or "duration_mins")),
        FROM(job_runs, reads_all_partitions=True),
    ]


def converted():
    return statement(*rows())


def create():
    return create_table({name}, may_exist=True)


def preview():
    return converted()


def write():
    return statement(INSERT_OVERWRITE({name}), *rows())
"""


def _compared_as_answered_before(project: Path, create: str, name: str) -> tuple[str, str]:
    """The compare's report on such a table, and the Hive that compared the rows."""
    onboarding.convert("lengths", f"{create}SELECT run_id, (duration_mins) FROM ops.job_runs",
                       query=example_database.query)
    path = project / f"tables/mart_dev/{name}.py"
    path.write_text(ANSWERED_BEFORE.format(name=name), encoding="utf-8")
    query, sent = recording_query({
        f"mart_dev.{name}": "SELECT run_id, duration_mins AS minutes FROM ops.job_runs",
        "reports.lengths": "SELECT run_id, duration_mins FROM ops.job_runs"})
    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table(f"mart_dev.{name}"), query=query)
    return report(project, name), " ".join(sent[0].split())


def test_a_created_tables_column_in_brackets_is_compared_by_the_name_hive_gave_it(
        project: Path) -> None:
    """Hive calls it duration_mins, and compare read a _c1 the table doesn't have."""
    said, _ = _compared_as_answered_before(project, "CREATE TABLE reports.lengths AS ",
                                           "lengths_reports")

    assert "Passed:" in said


def test_a_querys_column_in_brackets_is_still_compared_by_the_name_you_gave_it(
        project: Path) -> None:
    _, compared = _compared_as_answered_before(project, "", "lengths")

    assert "SELECT run_id, (duration_mins) AS minutes FROM ops.job_runs" in compared.replace(
        "( duration_mins )", "(duration_mins)")


def test_the_compare_pairs_your_own_column_name_with_the_created_tables(project: Path) -> None:
    minutes = ("SELECT job_id, SUM(duration_mins) {alias} dt FROM ops.job_runs "
               "GROUP BY job_id, dt")
    onboarding.convert(
        "minutes", "CREATE TABLE team_x.failed_minutes (job_id BIGINT, mins BIGINT) "
        "PARTITIONED BY (dt STRING);\nINSERT OVERWRITE TABLE team_x.failed_minutes "
        f"PARTITION (dt) {minutes.format(alias=',')};", query=example_database.query)
    opened = Project(project)
    dev = "mart_dev.failed_minutes_team_x"
    path = project / "tables/mart_dev/failed_minutes_team_x.py"
    path.write_text(path.read_text("utf-8").replace('"mins"', '"minutes"'), "utf-8")
    days = ["dt=2026-09-24"]
    query, sent = partitioned_warehouse(
        {dev: days, "team_x.failed_minutes": days},
        {dev: minutes.format(alias="AS minutes,"),
         "team_x.failed_minutes": minutes.format(alias="AS mins,")})

    onboarding.compare(opened.table(dev), query=query)

    assert any("mins AS minutes" in hive for hive in sent)
    text = report(project, "failed_minutes_team_x")
    assert "Passed:" in text
    assert ("Each column with another name here is compared with the original's: its mins is "
            "minutes.") in text


def test_the_compare_quotes_names_that_are_words_of_hives_own(project: Path) -> None:
    onboarding.convert(
        "orders", "CREATE TABLE ops.`order` (`date` BIGINT, job_id BIGINT) "
        "PARTITIONED BY (dt STRING);\nINSERT OVERWRITE TABLE ops.`order` PARTITION (dt) "
        "SELECT run_id AS `date`, job_id, dt FROM ops.job_runs;", query=example_database.query)
    [file] = (project / "tables/mart_dev").glob("order*.py")
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame({"partition": ["dt=2026-09-24"]})

    onboarding.compare(Project(project).table(f"mart_dev.{file.stem}"), query=query)

    assert "SHOW PARTITIONS ops.`order`" in sent
    assert "FROM ops.`order`" in sent[-1] and "`date`" in sent[-1]


def test_partition_results_last_until_replaced_or_the_table_is_written(project: Path) -> None:
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    table = Project(project).table(dev)
    writes: list[str] = []
    table.write(writes.append)
    days = ["dt=2026-09-23"]
    partitions = {dev: days, "reports.failed": days}
    rows = {dev: FAILED, "reports.failed": FAILED}
    query = stand_in_query(partitions, rows)
    first = "## dt = '2026-09-23'"
    second = "## dt = '2026-09-24'"
    onboarding.compare(table, query=query)
    assert "Passed:" in report(project, "failed_reports")

    days.append("dt=2026-09-24")
    rows[dev] = FAILED + " AND run_id < 0"
    onboarding.compare(table, query=query)
    failed = report(project, "failed_reports")
    assert failed.index("Warning:") < failed.index(second) < failed.index(first)
    assert "Failed:" in failed and "Passed:" in failed
    assert "batch" not in failed.lower()

    rows[dev] = FAILED
    onboarding.compare(table, query=query)
    passed = report(project, "failed_reports")
    assert passed.count("Passed:") == 2 and passed.count(second) == 1
    assert "Warning:" not in passed and "Failed:" not in passed

    table.write(writes.append)
    assert sum("INSERT" in write for write in writes) == 2
    onboarding.compare(table, query=query)
    current = report(project, "failed_reports")
    assert second in current and first not in current


def test_a_failed_write_keeps_the_partition_results_compared_before_it(project: Path) -> None:
    """No row reached the table, so what compare found of its other Partition still holds."""
    onboarding.convert("days", DAILY, query=example_database.query)
    dev = "mart_dev.failed_reports"
    table = Project(project).table(dev)
    days = ["dt=2026-09-23"]
    query = stand_in_query({dev: days, "reports.failed": days},
                           {dev: FAILED, "reports.failed": FAILED})
    onboarding.compare(table, query=query)

    def failing(hive: str) -> None:
        if "INSERT" in hive:
            raise RuntimeError("the warehouse is down")

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        table.write(failing)
    days.append("dt=2026-09-24")
    onboarding.compare(table, query=query)

    current = report(project, "failed_reports")
    assert "## dt = '2026-09-24'" in current
    assert "## dt = '2026-09-23'" in current


def test_two_run_values_from_one_function_use_their_own_answers(project: Path) -> None:
    hive = ('SELECT run_id, job_id FROM ops.job_runs WHERE run_id > <PARM="LOW"/> '
            'AND run_id < <PARM="HIGH"/>')
    onboarding.convert("slow", hive, query=example_database.query)
    path = project / "tables/mart_dev/slow.py"
    answer = """from collections.abc import Callable


def limit(number: int) -> Callable[[], int]:
    def amount() -> int:
        return number
    return amount


LOW = run_value(limit(101))"""
    code = path.read_text(encoding="utf-8").replace("LOW = None", answer)
    code = code.replace("HIGH = None", "HIGH = run_value(limit(103))")
    path.write_text(code, encoding="utf-8")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "> 101" in comparison and "< 103" in comparison
    assert "give the same rows: 1 row each" in report(project, "slow")


def test_an_unanswered_tag_names_its_escaped_decision_line(project: Path) -> None:
    hive = 'SELECT run_id FROM ops.job_runs WHERE run_id = <PARM="número"/>'
    onboarding.convert("slow", hive, query=example_database.query)
    query, sent = recording_query({})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert not sent
    text = report(project, "slow")
    assert "Not compared:" in text and "SCRIPT_TAG_1" in text
    assert r'<PARM="n\u00famero"/>' in text


# Each spelling of a variable, after the SET line that gives it. A bare SET is a hiveconf's.
SPELLINGS = [("SET hivevar:day=2026-09-24", "${day}"),
             ("SET hivevar:day=2026-09-24", "${hivevar:day}"),
             ("SET hiveconf:day=2026-09-24", "${hiveconf:day}"),
             ("SET day=2026-09-24", "${hiveconf:day}")]


@pytest.mark.parametrize(("setting", "variable"), SPELLINGS)
def test_each_spelling_of_a_variable_a_set_line_gives_is_filled_in_as_hive_fills_it(
        project: Path, setting: str, variable: str) -> None:
    """In the compare's query and the preview's, as neither sends the SET line."""
    onboarding.convert("slow", f"{setting};\nSELECT run_id, job_id FROM ops.job_runs "
                       f"WHERE dt = '{variable}'", query=example_database.query)
    table = Project(project).table("mart_dev.slow")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(table, query=query)
    rows = table.preview(query)

    comparison, preview = sent
    assert "dt = '2026-09-24'" in comparison and "dt = '2026-09-24'" in preview
    assert "${" not in comparison + preview
    assert len(rows) == 4
    check_logged_reads(project, "mart_dev.slow", sent)


@pytest.mark.parametrize(("setting", "variable"), SPELLINGS)
def test_a_variable_in_the_partition_an_original_writes_is_filled_in(
        project: Path, setting: str, variable: str) -> None:
    """The original writes Dev itself, as a workbook's does, so its query is compared, in the
    Partition it names."""
    opened = workbook_for_team_data(project)
    dev = "mart_dev.teams_pivot"
    path = project / "tables/mart_dev/teams_pivot.py"
    original = path.with_suffix(".original.hql")
    value = variable.replace("day", "chosen")
    hive = original.read_text(encoding="utf-8").replace("""'<PARM="TEAM"/>'""", f"'{value}'")
    assert value in hive and re.search(rf"PARTITION\s*\(team ?= ?'{re.escape(value)}'\)", hive)
    original.write_text(hive, encoding="utf-8")
    name = setting.removeprefix("SET ").partition("=")[0].replace("day", "chosen")
    path.write_text(path.read_text(encoding="utf-8") + (
        "\n\ndef session_settings() -> SessionSettings:\n"
        '    """The value of the original\'s variable."""\n'
        f'    return hive_settings("own", sets={{"own": {{"{name}": "data"}}}})\n'
    ).replace("def session", "from sqlglot_composer import SessionSettings, hive_settings\n\n\n"
              "def session", 1), encoding="utf-8")
    rows = ("SELECT d.job_id, 0 AS sum_of_hours, 'data' AS team "
            "FROM ops.job_runs d WHERE d.run_id = 102")
    query, sent = partitioned_warehouse({dev: ["team=data", "team=ops"]}, {dev: rows})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(opened.table(dev), query=query)

    assert not [hive for hive in sent if "${" in hive]
    assert "team = 'data'" in report(project, "teams_pivot")


@pytest.mark.parametrize(("setting", "variable", "to_set"), [
    ("", "${day}", "SET hivevar:day=..."),
    ("", "${hiveconf:day}", "SET hiveconf:day=..."),
    ("SET day=2026-09-24;\n", "${day}", "SET hivevar:day=..."),
], ids=["bare", "hiveconf", "a_bare_set_and_a_bare_variable"])
def test_a_variable_nothing_sets_is_named_by_compare_and_not_sent(
        project: Path, setting: str, variable: str, to_set: str) -> None:
    onboarding.convert("slow", f"{setting}SELECT run_id, job_id FROM ops.job_runs "
                       f"WHERE dt = '{variable}'", query=example_database.query)
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert not sent
    text = report(project, "slow")
    assert f"Not compared: no SET line gives {variable}" in text and to_set in text


def test_a_set_lines_value_that_reads_another_variable_is_filled_in(project: Path) -> None:
    onboarding.convert("slow", (
        "SET hivevar:month=2026-09;\nSET hivevar:day=${month}-24;\n"
        "SELECT run_id, job_id FROM ops.job_runs WHERE dt = '${day}'"),
        query=example_database.query)
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "dt = '2026-09-24'" in comparison


@pytest.mark.parametrize("missing", ["hivevar", "value"])
def test_a_missing_value_names_the_table_file_and_how_to_retry(
        project: Path, missing: str) -> None:
    hive = 'SELECT run_id FROM ops.job_runs WHERE run_id = <PARM="RUN_NUMBER"/>'
    onboarding.convert("slow", hive, query=example_database.query)
    path = project / "tables/mart_dev/slow.py"
    if missing == "hivevar":
        path.with_suffix(".original.hql").write_text(
            hive.replace('<PARM="RUN_NUMBER"/>', '${hivevar:which}'), encoding="utf-8")
    else:
        answer = """def run_number() -> None:
    return None


RUN_NUMBER = run_value(run_number)"""
        code = path.read_text(encoding="utf-8")
        path.write_text(code.replace("RUN_NUMBER = None", answer), encoding="utf-8")
    query, sent = recording_query({})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    assert not sent
    text = report(project, "slow")
    assert "Not compared:" in text and "slow.py" in text and "onboarding.compare" in text
    assert "notebook" not in text and "compare_batch" not in text
    if missing == "hivevar":
        assert "${hivevar:which}" in text
    else:
        assert "None" in text


def test_a_compare_stopped_halfway_keeps_its_report_and_the_log_of_what_it_sent(
        project: Path) -> None:
    onboarding.convert("slow", ONE_RUN, query=example_database.query)
    slow = Project(project).table("mart_dev.slow")
    query, _ = recording_query({"mart_dev.slow": "SELECT r.run_id, r.job_id "
                                                 "FROM ops.job_runs r WHERE r.run_id = 102"})
    onboarding.compare(slow, query=query)
    before = report(project, "slow")
    logged = hive_conversion.log_rows(project)
    sent: list[str] = []

    def stopped(hive: str) -> NoReturn:
        """The user stops the notebook's cell while the warehouse is still reading."""
        sent.append(hive)
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        onboarding.compare(slow, query=stopped)

    assert report(project, "slow") == before
    rows = hive_conversion.log_rows(project)
    assert rows[:len(logged)] == logged
    assert [row["what"] for row in rows[len(logged):] if row["kind"] == "sent"] == sent
    assert hive_conversion.says_it_failed(rows[-1], "compare")


# --- What promote() says of the compare (ticket 44) -------------------------------------------


def _said_of_the_compare(project: Path, capsys: pytest.CaptureFixture[str],
                         stored: str | None) -> list[str]:
    """The lines promote() prints that name the compare of mart_dev.slow, converted from
    FAILED and compared on the rows `stored` reads; None compares nothing."""
    onboarding.convert("slow", FAILED, query=example_database.query)
    opened = Project(project)
    with project_on_the_path(project, ("tables",)):
        if stored is not None:
            query, _ = recording_query({"mart_dev.slow": stored})
            onboarding.compare(opened.table("mart_dev.slow"), query=query)
        capsys.readouterr()
        opened.table("mart_dev.slow").promote()
    assert (project / "tables/mart_prod/slow.py").is_file()
    return [line for line in capsys.readouterr().out.splitlines() if "compare" in line]


def test_promote_names_a_failed_compare_in_one_line(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    [line] = _said_of_the_compare(project, capsys, FAILED + " AND dt = '2026-09-24'")

    assert "Failed:" in report(project, "slow")
    assert "failed" in line and "tables/mart_dev/slow.compare.md" in line


def test_promote_names_a_converted_table_not_compared_yet_in_one_line(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    [line] = _said_of_the_compare(project, capsys, None)

    assert "mart_dev.slow" in line and "failed" not in line


def test_promote_says_a_compare_with_a_result_not_compared_checked_only_some_rows(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", FAILED, query=example_database.query)
    (project / "tables/mart_dev/slow.compare.md").write_text(
        "# mart_dev.slow against its query\n\n## dt = '2026-09-23'\n\nNot compared: no value.\n"
        "\n## dt = '2026-09-24'\n\nPassed: compared.\n", encoding="utf-8")
    capsys.readouterr()

    with project_on_the_path(project, ("tables",)):
        Project(project).table("mart_dev.slow").promote()

    [line] = [line for line in capsys.readouterr().out.splitlines() if "compare" in line]
    assert "No compare has checked" not in line
    assert "tables/mart_dev/slow.compare.md" in line


@pytest.mark.parametrize("run_ids, expected_message", [
    ("run_id", "the key (run_id) holds"), ("7", "its Key (run_id) repeats")],
    ids=["a Key that holds", "a Key that repeats"])
def test_a_compare_checks_the_tables_key_on_the_rows(
        project: Path, run_ids: str, expected_message: str) -> None:
    onboarding.convert("days", DAILY, query=example_database.query)
    path = project / "tables/mart_dev/failed_reports.py"
    code = path.read_text(encoding="utf-8")
    keyed = re.sub(r"\n    key=\[[^\n]*", "", code).replace(
        '    partitioned_by=["dt"],', '    partitioned_by=["dt"],\n    key=["run_id"],')
    assert 'key=["run_id"]' in keyed
    path.write_text(keyed, encoding="utf-8")
    dev = "mart_dev.failed_reports"
    days = ["dt=2026-09-24"]
    # The rows are the original's either way: every run of the day, or each given one run_id.
    rows = f"SELECT {run_ids} AS run_id, job_id, dt FROM ops.job_runs"
    query = stand_in_query({dev: days, "reports.failed": days},
                           {dev: rows, "reports.failed": rows})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table(dev), query=query)

    text = report(project, "failed_reports")
    assert expected_message in text
    assert ("Failed:" in text) == (run_ids == "7")


@pytest.mark.parametrize("day, state", [
    ("'2026-09-24'", "FAILED"), ("ending", "failed_state")], ids=["text", "a function"])
def test_a_compare_writes_each_hivevars_default_in_the_originals_tag(
        project: Path, day: str, state: str) -> None:
    onboarding.convert("slow", TAGGED, query=example_database.query)
    path = project / "tables/mart_dev/slow.py"
    functions = """import datetime

from sqlglot_composer import hivevar


def ending() -> datetime.date:
    return datetime.date(2026, 9, 24)


def failed_state() -> str:
    return "FAILED"


"""
    given = [f'"{day}"' if "'" in day else day, state if "_" in state else f'"{state}"']
    code = path.read_text(encoding="utf-8")
    code = code.replace("SCRIPT_TAG_1 = None",
                        f'{functions}SCRIPT_TAG_1 = hivevar("END_DAY", default={given[0]})')
    code = code.replace("STATE = None", f'STATE = hivevar("STATE", default={given[1]})')
    path.write_text(code, encoding="utf-8")
    query, sent = recording_query({"mart_dev.slow": ONE_RUN})

    with project_on_the_path(project, ("tables",)):
        onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "r.dt = '2026-09-24'" in comparison and "r.status = 'FAILED'" in comparison
    assert "hivevar" not in comparison and "<PARM=" not in comparison
    assert "Passed:" in report(project, "slow")


# --- The table's file as it is on disk now (ticket 52) ----------------------------------------

BY_RUN = 'SELECT r.run_id FROM ops.job_runs r WHERE r.run_id = <PARM="RUN_NUMBER"/>'
RUN_102 = "SELECT c.run_id FROM ops.job_runs c WHERE c.run_id = 102"


def _answer_in_the_file(project: Path, answer: str) -> None:
    """Type `answer` over the open Decision line of slow.py, as the user does, and save it."""
    path = project / "tables/mart_dev/slow.py"
    code = path.read_text(encoding="utf-8")
    assert code.count("RUN_NUMBER = None") == 1
    path.write_text(code.replace("RUN_NUMBER = None", answer), encoding="utf-8")


def test_compare_right_after_convert_uses_the_decision_lines_as_saved(project: Path) -> None:
    onboarding.convert("slow", BY_RUN, query=example_database.query)
    _answer_in_the_file(project, 'RUN_NUMBER = "102"')
    query, sent = recording_query({"mart_dev.slow": RUN_102})

    onboarding.compare(Project(project).table("mart_dev.slow"), query=query)

    [comparison] = sent
    assert "= 102" in comparison
    assert "give the same rows: 1 row each" in report(project, "slow")


def test_compare_uses_an_answer_changed_after_the_table_was_loaded(project: Path) -> None:
    onboarding.convert("slow", BY_RUN, query=example_database.query)
    _answer_in_the_file(project, 'RUN_NUMBER = "101"')
    opened = Project(project)
    with project_on_the_path(project, ("tables",)):
        slow = opened.table("mart_dev.slow")
        opened.write_decision("mart_dev.slow", "RUN_NUMBER", "102")
        query, sent = recording_query({"mart_dev.slow": RUN_102})

        onboarding.compare(slow, query=query)

    [comparison] = sent
    assert "= 102" in comparison and "= 101" not in comparison


def test_compare_uses_a_building_block_changed_after_the_table_was_loaded(
        project: Path) -> None:
    onboarding.convert("slow", BY_RUN, query=example_database.query)
    _answer_in_the_file(project, "from building_blocks.run_chosen import run_chosen\n"
                                 "RUN_NUMBER = run_value(run_chosen)")
    block = project / "building_blocks/run_chosen.py"
    block.write_text("def run_chosen() -> int:\n    return 101\n", encoding="utf-8")
    with project_on_the_path(project, ("tables", "building_blocks")):
        slow = Project(project).table("mart_dev.slow")
        block.write_text("def run_chosen() -> int:\n    return 102\n", encoding="utf-8")
        query, sent = recording_query({"mart_dev.slow": RUN_102})

        onboarding.compare(slow, query=query)

    [comparison] = sent
    assert "= 102" in comparison and "= 101" not in comparison


def test_compare_refuses_a_file_that_no_longer_imports_and_sends_nothing(
        project: Path) -> None:
    onboarding.convert("slow", BY_RUN, query=example_database.query)
    query, sent = recording_query({"mart_dev.slow": RUN_102})
    with project_on_the_path(project, ("tables",)):
        slow = Project(project).table("mart_dev.slow")
        _answer_in_the_file(project, "RUN_NUMBER = no_such_name")

        with pytest.raises(ValueError, match="no_such_name") as refused:
            onboarding.compare(slow, query=query)

    assert "tables/mart_dev/slow.py" in str(refused.value)
    assert sent == []


# --- Partitions and columns paired by place (toolbox-9-build ticket 53) -----------------------

BY_PLACE = "mart_dev.m_team_x"
A_DAY = "PARTITION (dt = '2026-09-24')"
OF_THE_DAY = "FROM ops.job_runs WHERE dt = '2026-09-24' GROUP BY job_id"
# The two SELECT items, as convert writes them in the table's file.
_BOTH_SELECTED = ('            job_runs.job_id,\n'
                  '            AS(sum_of(job_runs.duration_mins), "mins"),\n')
TWO_COLUMNS = "CREATE TABLE team_x.m (job_id BIGINT, mins BIGINT) PARTITIONED BY (dt STRING)"


def _compared_by_place(project: Path, create: str, insert: str,
                       edits: dict[str, str] | None = None, *,
                       create_in_script: bool = True) -> str:
    """The compare's report, once the script and the converted table, edited, each ran."""
    insert = f"INSERT OVERWRITE TABLE team_x.m {insert}"
    onboarding.convert("m", f"{create};\n{insert};" if create_in_script else insert,
                       query=example_database.query)
    path = project / "tables/mart_dev/m_team_x.py"
    code = path.read_text(encoding="utf-8")
    for old, new in (edits or {}).items():
        assert old in code
        code = code.replace(old, new)
    path.write_text(code, encoding="utf-8")
    table = Project(project).table(BY_PLACE)
    warehouse = Warehouse()
    warehouse.execute("SET hive.exec.dynamic.partition.mode=nonstrict")
    for hive in (create, insert):
        warehouse.execute(hive)
    table.create(warehouse.execute)
    table.write(warehouse.execute)

    onboarding.compare(table, query=warehouse.query)

    return report(project, "m_team_x")


@pytest.mark.parametrize(("setting", "variable"), SPELLINGS)
def test_a_table_written_by_a_variables_day_is_compared_in_that_partition(
        project: Path, setting: str, variable: str) -> None:
    """The original and the converted write() each fill the day the SET line gives."""
    insert = (f"{setting};\nINSERT OVERWRITE TABLE team_x.m PARTITION (dt='{variable}') "
              "SELECT job_id, SUM(duration_mins) AS mins FROM ops.job_runs "
              f"WHERE dt = '{variable}' GROUP BY job_id")
    onboarding.convert("m", f"{TWO_COLUMNS};\n{insert};", query=example_database.query)
    table = Project(project).table(BY_PLACE)
    original, ours = Warehouse(), Warehouse()
    original.execute(f"{TWO_COLUMNS};\n{insert}")
    ours.tables["team_x.m"] = original.tables["team_x.m"]
    table.create(ours.execute)
    table.write(ours.execute)

    onboarding.compare(table, query=ours.query)

    text = report(project, "m_team_x")
    assert "Passed:" in text and "dt = '2026-09-24'" in text


def test_a_compare_reads_an_int_partitions_value_as_an_int(project: Path) -> None:
    printed_report = _compared_by_place(
        project, "CREATE TABLE team_x.m (job_id BIGINT, mins BIGINT) PARTITIONED BY (day INT)",
        f"PARTITION (day = 20260924) SELECT job_id, SUM(duration_mins) AS mins {OF_THE_DAY}")

    assert "Passed:" in printed_report and "20260924" in printed_report


def test_a_compares_latest_partition_is_the_highest_number_not_the_last_text(
        project: Path) -> None:
    printed_report = _compared_by_place(
        project, "CREATE TABLE team_x.m (job_id BIGINT) PARTITIONED BY (run INT)",
        "PARTITION (run) SELECT job_id, run_id AS run FROM ops.job_runs")

    runs = example_database.query("SELECT run_id FROM ops.job_runs")["run_id"]
    assert max(runs) != int(max(map(str, runs)))
    assert re.search(rf"Passed: compared on run = '?{max(runs)}\b", printed_report)


def test_a_compare_pairs_a_partition_column_renamed_in_the_file(project: Path) -> None:
    printed_report = _compared_by_place(
        project, TWO_COLUMNS,
        f"{A_DAY} SELECT job_id, SUM(duration_mins) AS mins {OF_THE_DAY}",
        {'"dt"': '"day"'})

    assert "Passed:" in printed_report and "its dt is day" in printed_report


def test_a_compare_names_each_column_of_the_originals_it_left_out(project: Path) -> None:
    printed_report = _compared_by_place(
        project, "CREATE TABLE team_x.m (job_id BIGINT, mins BIGINT, note STRING) "
                 "PARTITIONED BY (dt STRING)",
        f"{A_DAY} SELECT job_id, SUM(duration_mins) AS mins, 'a' AS note {OF_THE_DAY}",
        {'        "note": "string",\n': "",
         '            AS(unchecked_column("\'a\'"), "note"),\n': ""})

    assert "Passed:" in printed_report
    assert re.search(r"\bnote\b[^\n]*\b(wasn't|not) compared", printed_report)


def test_a_compare_pairs_by_place_the_names_a_select_gave_the_other_way_round(
        project: Path) -> None:
    printed_report = _compared_by_place(
        project, TWO_COLUMNS, f"{A_DAY} SELECT job_id AS mins, SUM(duration_mins) {OF_THE_DAY}",
        create_in_script=False)

    assert "Passed:" in printed_report
    assert "its job_id is mins" in printed_report
    assert "its mins is sum_duration_mins" in printed_report


def test_a_compare_never_pairs_two_renamed_and_moved_columns_the_wrong_way_round(
        project: Path) -> None:
    """It pairs them rightly, or says it can't tell them apart and compares nothing."""
    printed_report = _compared_by_place(
        project, TWO_COLUMNS,
        f"{A_DAY} SELECT job_id, SUM(duration_mins) AS mins {OF_THE_DAY}",
        {'        "job_id": "bigint",\n        "mins": "bigint",\n':
             '        "minutes": "bigint",\n        "job": "bigint",\n',
         'key=["job_id", "dt"]': 'key=["job", "dt"]',
         _BOTH_SELECTED:
             '            AS(sum_of(job_runs.duration_mins), "minutes"),\n'
             '            AS(job_runs.job_id, "job"),\n'})

    assert "Failed:" not in printed_report and "its job_id is minutes" not in printed_report
    assert "Not compared:" in printed_report or "its job_id is job" in printed_report


def test_columns_renamed_back_as_a_compare_not_sure_of_its_guesses_says_are_compared(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    insert = f"{A_DAY} SELECT job_id, SUM(duration_mins) AS mins {OF_THE_DAY}"
    printed_report = _compared_by_place(project, TWO_COLUMNS, insert, {
        '        "job_id": "bigint",\n        "mins": "bigint",\n':
            '        "minutes": "bigint",\n        "job": "bigint",\n',
        'key=["job_id", "dt"]': 'key=["job", "dt"]',
        _BOTH_SELECTED: '            AS(sum_of(job_runs.duration_mins), "minutes"),\n'
                        '            AS(job_runs.job_id, "job"),\n'})
    assert 'table.change(execute, rename={"minutes": "...", "job": "..."})' in printed_report
    assert "rename the columns back the same way" in printed_report
    assert "Do what that result says" in printed_report
    warehouse = Warehouse()
    warehouse.execute("SET hive.exec.dynamic.partition.mode=nonstrict")
    for hive in (TWO_COLUMNS, f"INSERT OVERWRITE TABLE team_x.m {insert}"):
        warehouse.execute(hive)
    table = Project(project).table(BY_PLACE)
    table.create(warehouse.execute)
    table.write(warehouse.execute)

    table.change(warehouse.execute, rename={"minutes": "mins", "job": "job_id"})
    path = project / "tables/mart_dev/m_team_x.py"
    code = path.read_text(encoding="utf-8")
    path.write_text(code.replace('"minutes"', '"mins"').replace('"job"', '"job_id"'),
                    encoding="utf-8")
    onboarding.compare(Project(project).table(BY_PLACE), query=warehouse.query)

    assert "Passed:" in report(project, "m_team_x")


def test_a_compare_says_it_guessed_the_pairs_of_columns_renamed_in_the_file(
        project: Path) -> None:
    printed_report = _compared_by_place(
        project, TWO_COLUMNS,
        f"{A_DAY} SELECT job_id, SUM(duration_mins) AS mins {OF_THE_DAY}",
        {'        "job_id": "bigint",\n        "mins": "bigint",\n':
             '        "job": "bigint",\n        "minutes": "bigint",\n',
         'key=["job_id", "dt"]': 'key=["job", "dt"]',
         _BOTH_SELECTED:
             '            AS(job_runs.job_id, "job"),\n'
             '            AS(sum_of(job_runs.duration_mins), "minutes"),\n'})

    assert "Passed:" in printed_report
    assert "its job_id is job" in printed_report and "its mins is minutes" in printed_report
    assert "guess" in printed_report


def test_a_compare_reads_a_partitions_escaped_value_as_it_is(project: Path) -> None:
    """SHOW PARTITIONS lists a: as a%3A, so its %XX escapes are undone before it is compared."""
    insert = ("INSERT OVERWRITE TABLE team_x.m PARTITION (dt) SELECT job_id, "
              "CONCAT('a:', dt) AS dt FROM ops.job_runs")
    create = "CREATE TABLE team_x.m (job_id BIGINT) PARTITIONED BY (dt STRING)"
    onboarding.convert("m", f"{create};\n{insert};", query=example_database.query)
    asked = []

    def query(hive: str) -> pd.DataFrame:
        asked.append(hive)
        if hive.startswith("SHOW PARTITIONS"):
            return pd.DataFrame({"partition": ["dt=a%3A2026-09-24"]})
        return example_database.query(hive)

    onboarding.compare(Project(project).table(BY_PLACE), query=query)

    assert "dt = 'a:2026-09-24'" in report(project, "m_team_x")
    assert not [hive for hive in asked if "%3A" in hive]
