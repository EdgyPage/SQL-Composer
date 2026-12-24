"""What convert refuses, keeps and says of the user's Hive in 9 (toolbox-9-build ticket 45).

Each test makes a fault of the audit of the old shell again, by its letter there
(`.scratch/toolbox-9-build/reports/audit-of-the-old-shell/checked.md`), on a started Project,
through convert, the table's own calls and project.check(). The user reads what convert prints,
so the tests read that."""

from __future__ import annotations

import csv
import logging
import re
from pathlib import Path

import pandas as pd
import pytest
import test_convert as hive_conversion
from conftest import project_on_the_path, tree_state

import example_database
from formula_workbook_examples import EXAMPLES_FOLDER
from sqlglot_composer import (
    FROM, SELECT, Project, Statement, UncheckedStatement, compare_hive, onboarding, run_log,
    statement, to_hive,
)
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.saved_tables import SavedTable, Table

project = hive_conversion.project
SLOW = hive_conversion.SLOW
FAILS = ("SELECT r.job_id, COUNT(*) AS fails FROM ops.job_runs r "
         "WHERE r.status = 'FAILED' GROUP BY r.job_id")


def saved_table(root: Path, name: str) -> SavedTable:
    table = Project(root).table(f"mart_dev.{name}")
    assert isinstance(table, SavedTable)
    return table


def lines_with(text: str, *words: str) -> list[str]:
    return [line for line in text.splitlines() if all(word in line for word in words)]


# --- A5: a value that would match no row is never sent ----------------------------------------

QUOTED_DAY = """SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '<PARM="DAY"/>'"""
BARE_DAY = QUOTED_DAY.replace("'", "")
NEVER_SET = "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '${hivevar:run_date}'"
TWO_DAYS = """SELECT r.run_id FROM ops.job_runs r
WHERE r.dt >= <PARM="FIRST"/> AND r.dt <= <PARM="LAST"/>"""

# The Hive, the user's answers as Python and the names the refusal and check() give.
WRONG_VALUES = {
    "quotes in quotes": (QUOTED_DAY, {"DAY": '''"'2026-09-24'"'''}, ["DAY"]),
    "a Hivevar's quotes in quotes": (
        QUOTED_DAY, {"DAY": '''hivevar("DAY", default="'2026-09-24'")'''}, ["DAY"]),
    "a Hivevar the script never sets": (NEVER_SET, {}, ["${hivevar:run_date}"]),
    "a Hivevar an answer names and nothing sets": (
        BARE_DAY, {"DAY": '''"'${hivevar:period_end}'"'''}, ["${hivevar:period_end}"]),
    "two defaults for one Hivevar": (
        TWO_DAYS, {"FIRST": '''hivevar("RUN_DAY", default="'2026-09-23'")''',
                   "LAST": '''hivevar("RUN_DAY", default="'2026-09-24'")'''}, ["RUN_DAY"]),
}
each_wrong_value = pytest.mark.parametrize("hive, answers, named", list(WRONG_VALUES.values()),
                                           ids=list(WRONG_VALUES))


def convert_and_answer(root: Path, hive: str, answers: dict[str, str]) -> None:
    """Convert the Hive, then edit each tag's Decision line by hand, as the file asks."""
    onboarding.convert("slow", hive, query=example_database.query)
    path = root / f"{SLOW}.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    for name, answer in answers.items():
        [place] = [number for number, line in enumerate(lines)
                   if line.startswith(f"{name} = None")]
        lines[place] = f"{name} = {answer}"
    if any("hivevar(" in answer for answer in answers.values()):
        lines.insert(1, "from sqlglot_composer import hivevar")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@each_wrong_value
def test_a_write_with_a_value_that_matches_no_row_is_refused_and_sends_nothing(
        project: Path, hive: str, answers: dict[str, str], named: list[str]) -> None:
    convert_and_answer(project, hive, answers)
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)), pytest.raises(ValueError) as stopped:
        saved_table(project, "slow").write(sent.append)

    assert sent == []
    assert "slow.py" in str(stopped.value)
    assert all(name in str(stopped.value) for name in named)


@each_wrong_value
def test_a_preview_with_a_value_that_matches_no_row_is_refused_and_sends_nothing(
        project: Path, hive: str, answers: dict[str, str], named: list[str]) -> None:
    convert_and_answer(project, hive, answers)
    sent: list[str] = []

    def query(text: str) -> pd.DataFrame:
        sent.append(text)
        return example_database.query(text)

    with project_on_the_path(project, ("tables",)), pytest.raises(ValueError) as stopped:
        saved_table(project, "slow").preview(query)

    assert sent == []
    assert all(name in str(stopped.value) for name in named)


@each_wrong_value
def test_check_names_the_file_and_the_value_that_matches_no_row(
        project: Path, hive: str, answers: dict[str, str], named: list[str]) -> None:
    convert_and_answer(project, hive, answers)

    with project_on_the_path(project, ("tables",)):
        report = Project(project).check()

    assert not report.ok
    assert any("slow.py" in line and all(name in line for name in named)
               for line in report.lines)


@each_wrong_value
def test_a_scheduled_run_with_a_value_that_matches_no_row_fails_and_sends_nothing(
        project: Path, monkeypatch: pytest.MonkeyPatch, hive: str, answers: dict[str, str],
        named: list[str]) -> None:
    convert_and_answer(project, hive, answers)
    opened = Project(project)
    opened.new_scheduled_run("daily")
    monkeypatch.chdir(project / "scheduled_runs/daily")
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)):
        slow = saved_table(project, "slow")

        def statements() -> dict[str, Statement]:
            return {"runs": statement(SELECT(slow.run_id), FROM(slow))}

        with run_log().day("2026-09-24"):
            opened.build_run(statements).run(sent.append, sent.append)

    assert sent == []
    with Path("run_log.csv").open(encoding="utf-8", newline="") as rows:
        [day] = csv.DictReader(rows)
    assert day["result"] == "failed"
    assert all(name in day["error"] for name in named)


@pytest.mark.parametrize("hive, answers, where", [
    ("SET hivevar:run_date=2026-09-24;\n" + NEVER_SET, {}, "r.dt = '${hivevar:run_date}'"),
    (TWO_DAYS, dict.fromkeys(("FIRST", "LAST"),
                             '''hivevar("RUN_DAY", default="'2026-09-24'")'''),
     "r.dt <= '${hivevar:RUN_DAY}'"),
], ids=["set by the script", "one default given twice"])
def test_a_hivevar_with_one_value_is_set_before_the_write_that_reads_it(
        project: Path, hive: str, answers: dict[str, str], where: str) -> None:
    convert_and_answer(project, hive, answers)
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)):
        assert Project(project).check().ok
        saved_table(project, "slow").write(sent.append)

    settings, write = sent
    assert settings.startswith("SET hivevar:") and settings.endswith("=2026-09-24")
    assert where in write


# --- A7: convert says what it changed and what it left out ------------------------------------


def test_convert_names_an_expression_whose_rows_may_differ(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", "SELECT r.job_id, SUM(CASE WHEN r.status = 'FAILED' THEN 1 END) "
                       "AS n FROM ops.job_runs r GROUP BY r.job_id",
                       query=example_database.query)

    [said] = lines_with(capsys.readouterr().out, "SUM(CASE WHEN r.status = 'FAILED'")
    assert "mart_dev.slow" in said
    assert "0" in said and "NULL" in said


def test_convert_names_a_write_that_only_the_next_run_would_read(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", """\
CREATE TABLE rep.stage AS SELECT j.job_id FROM ops.jobs j WHERE j.team = 'data';
CREATE TABLE rep.main AS SELECT s.job_id FROM rep.stage s;
INSERT OVERWRITE TABLE rep.stage SELECT j.job_id FROM ops.jobs j WHERE j.team = 'finance';
""", query=example_database.query, staging={"rep.stage": "keep"})

    assert "finance" not in (project / "tables/mart_dev/stage_rep.hql").read_text("utf-8")
    assert lines_with(capsys.readouterr().out, "mart_dev.stage_rep", "given.hql line 3")


def test_convert_names_a_write_that_a_later_overwrite_replaces(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", """\
INSERT OVERWRITE TABLE rep.teams SELECT j.job_id FROM ops.jobs j WHERE j.team = 'data';
INSERT OVERWRITE TABLE rep.teams SELECT j.job_id FROM ops.jobs j WHERE j.team = 'finance';
""", query=example_database.query)

    hive = (project / "tables/mart_dev/teams_rep.hql").read_text(encoding="utf-8")
    assert "finance" in hive and "'data'" not in hive
    printed = capsys.readouterr().out
    assert lines_with(printed, "mart_dev.teams_rep", "given.hql line 1")
    assert not lines_with(printed, "given.hql line 2")


def test_convert_counts_the_opt_outs_it_added_and_the_file_names_each(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", "SELECT r.run_id, a.alert_id FROM ops.job_runs r "
                       "JOIN ops.run_alerts a ON a.dt = r.dt", query=example_database.query)

    printed = capsys.readouterr().out
    code = (project / f"{SLOW}.py").read_text(encoding="utf-8")
    added = re.findall(r"# CONVERSION: (\w+=True)", code)
    assert {"reads_all_partitions=True", "many_matches=True"} <= set(added)
    assert "=True" not in printed
    [line] = lines_with(printed, "# CONVERSION:")
    assert re.search(rf"\b{len(added)}\b", line) and "slow.py" in line


def test_convert_names_no_change_in_hive_it_kept_as_it_was(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", "SELECT j.job_id, j.team FROM ops.jobs j",
                       query=example_database.query)

    printed = capsys.readouterr().out
    assert "NULL" not in printed and "=True" not in printed
    assert "given.hql line" not in printed


# --- B1: a query that reads its own table -----------------------------------------------------

# The owners' tables as the warehouse holds them, which DESCRIBE answers for.
VERSIONS = {"job_id": "bigint", "owner": "string", "version_n": "bigint"}
OWNERS = StandIn(
    Table("ops.jobs", columns={"job_id": "bigint", "team": "string"}),
    Table("rep.stage", columns={"job_id": "bigint", "team": "string"}),
    Table("rep.main", columns={"job_id": "bigint", "team": "string"}),
    *[Table(f"rep.owner_{name}", columns={**VERSIONS, "dt": "string"}, partitioned_by=["dt"])
      for name in ("changes", "history")],
    Table("rep.owner_staging", columns=VERSIONS),
    partitions={"rep.owner_changes": ["dt=2026-09-24"], "rep.owner_history": ["dt=2026-09-24"]})

STACKED = """SELECT s.job_id, s.team FROM rep.stage s
UNION ALL SELECT m.job_id, m.team FROM rep.main m"""
NEW_JOBS = """SELECT s.job_id, s.team FROM rep.stage s
LEFT JOIN rep.main m ON s.job_id = m.job_id WHERE m.job_id IS NULL"""
STAGE_THEN_MAIN = """INSERT OVERWRITE TABLE rep.stage SELECT j.job_id, j.team FROM ops.jobs j;
INSERT OVERWRITE TABLE rep.main {query};"""


@pytest.mark.parametrize("query", [STACKED, NEW_JOBS], ids=["stacked", "joined"])
def test_a_query_reading_a_converted_table_and_its_own_converts_with_no_create(
        project: Path, query: str) -> None:
    onboarding.convert("slow", STAGE_THEN_MAIN.format(query=query), query=OWNERS)

    main = saved_table(project, "main_rep")
    in_dev = query.replace("rep.stage", "mart_dev.stage_rep").replace(
        "rep.main", "mart_dev.main_rep")
    assert compare_hive(main.logic.preview(), in_dev).ok
    assert "job_id BIGINT" in main.hive() and "team STRING" in main.hive()


def test_a_table_stacked_with_itself_converts_with_no_create(project: Path) -> None:
    onboarding.convert("slow", "INSERT OVERWRITE TABLE rep.main SELECT j.job_id, j.team FROM "
                       "ops.jobs j UNION ALL SELECT m.job_id, m.team FROM rep.main m",
                       query=OWNERS)

    hive = saved_table(project, "main_rep").hive()
    assert "job_id BIGINT" in hive and "UNION ALL" in hive
    assert "FROM mart_dev.main_rep" in hive


# Each job's lowest version of the day's changes and the rows held.
LOWEST_KEPT = """\
INSERT OVERWRITE TABLE rep.owner_history PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.owner, r.version_n FROM (
  SELECT u.job_id, u.owner, u.version_n,
    ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n) AS rn
  FROM (
    SELECT c.job_id, c.owner, c.version_n FROM rep.owner_changes c WHERE c.dt = '2026-09-24'
    UNION ALL
    SELECT h.job_id, h.owner, h.version_n FROM rep.owner_history h
    WHERE h.dt = '2026-09-24') u) r
WHERE r.rn = 1;
"""
# The newest version of each job worked out in a view, joined on the job alone.
JOINED_ON_THE_KEY = """\
INSERT OVERWRITE TABLE rep.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM rep.owner_changes c WHERE c.dt = '2026-09-24';
CREATE VIEW rep.owner_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM (
  SELECT s.job_id, s.version_n FROM rep.owner_staging s
  UNION ALL
  SELECT h.job_id, h.version_n FROM rep.owner_history h WHERE h.dt = '2026-09-24') u
GROUP BY u.job_id;
INSERT OVERWRITE TABLE rep.owner_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.owner, u.version_n FROM (
  SELECT s.job_id, s.owner, s.version_n FROM rep.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM rep.owner_history h
  WHERE h.dt = '2026-09-24') u
JOIN rep.owner_snapshot n ON u.job_id = n.job_id;
"""
# The 8.11 state-based script: staging is read, then filled again for the next run.
STATE_BASED = """\
INSERT OVERWRITE TABLE rep.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM rep.owner_changes c WHERE c.dt = '2026-09-24';
CREATE VIEW rep.owner_snapshot AS
SELECT s.job_id, MAX(s.version_n) AS version_n FROM rep.owner_staging s GROUP BY s.job_id
UNION ALL
SELECT h.job_id, MAX(h.version_n) AS version_n FROM rep.owner_history h GROUP BY h.job_id;
INSERT OVERWRITE TABLE rep.owner_history PARTITION (dt = '2026-09-24')
SELECT s.job_id, s.owner, s.version_n FROM rep.owner_staging s
JOIN rep.owner_snapshot n ON s.job_id = n.job_id
UNION ALL
SELECT h.job_id, h.owner, h.version_n FROM rep.owner_history h WHERE h.dt = '2026-09-24';
INSERT OVERWRITE TABLE rep.owner_staging
SELECT h.job_id, h.owner, h.version_n FROM rep.owner_history h WHERE h.dt = '2026-09-24';
"""


@pytest.mark.parametrize("script", [LOWEST_KEPT, JOINED_ON_THE_KEY, STATE_BASED],
                         ids=["lowest kept", "joined on the key alone", "state-based"])
def test_a_history_table_read_by_its_own_write_converts_with_no_create(
        project: Path, script: str) -> None:
    onboarding.convert("slow", script, query=OWNERS)

    history = saved_table(project, "owner_history_rep")
    hive = history.hive()
    assert "job_id BIGINT" in hive and "version_n BIGINT" in hive
    assert "PARTITIONED BY" in hive and "FROM mart_dev.owner_history_rep" in hive


# --- B2: a statement the engine refuses doesn't stop the others -------------------------------

ROLLUP = ("SELECT r.job_id, r.status, COUNT(*) AS n FROM ops.job_runs r "
          "GROUP BY r.job_id, r.status WITH ROLLUP")


def test_a_statement_the_engine_refuses_is_kept_unchecked_beside_the_tables_that_convert(
        project: Path) -> None:
    onboarding.convert("slow", f"CREATE TABLE rep.good AS {FAILS};\n"
                       f"CREATE TABLE rep.totals AS {ROLLUP};", query=example_database.query)

    assert compare_hive(saved_table(project, "good_rep").logic.preview(), FAILS).ok
    totals = saved_table(project, "totals_rep")
    preview = totals.logic.preview()
    assert isinstance(preview, UncheckedStatement)
    assert "ROLLUP" in to_hive(preview).upper()
    assert "INSERT OVERWRITE TABLE mart_dev.totals_rep" in totals.hive()


def test_the_reviewed_line_of_a_refused_statement_names_its_script_and_why(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Path("totals.hql").write_text(f"CREATE TABLE rep.good AS {FAILS};\n"
                                  f"CREATE TABLE rep.totals AS {ROLLUP};", encoding="utf-8")
    onboarding.convert("slow", file="totals.hql", query=example_database.query)

    printed = capsys.readouterr().out
    [waiting] = lines_with(str(Project(project).check()), "Decision line REVIEWED")
    assert "totals_rep.py" in waiting
    assert "totals.hql line 2" in waiting and "rollup" in waiting.lower()
    assert waiting in printed


def test_a_comparison_hive_refuses_is_named_and_the_table_beside_it_converts(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", f"CREATE TABLE rep.good AS {FAILS};\n"
                       "CREATE TABLE rep.bad AS SELECT r.run_id FROM ops.job_runs r "
                       "WHERE r.job_id = r.status;", query=example_database.query)

    assert compare_hive(saved_table(project, "good_rep").logic.preview(), FAILS).ok
    # Hive refuses it too, so there is nothing to keep.
    assert not (project / "tables/mart_dev/bad_rep.py").exists()
    [said] = lines_with(capsys.readouterr().out, "given.hql line 2")
    assert "rep.bad" in said and "r.job_id" in said and "r.status" in said


# --- B3: a CREATE above the load of the table it reads ----------------------------------------


def test_a_table_created_before_the_table_it_is_loaded_from_converts(project: Path) -> None:
    onboarding.convert("slow", """\
CREATE TABLE rep.fails (job_id BIGINT, fails BIGINT);
CREATE TABLE rep.failed AS SELECT r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';
INSERT OVERWRITE TABLE rep.fails
SELECT f.job_id, COUNT(*) AS fails FROM rep.failed f GROUP BY f.job_id;
""", query=example_database.query, staging={"rep.failed": "keep"})

    fails = saved_table(project, "fails_rep").hive()
    assert "FROM mart_dev.failed_rep" in fails and "fails BIGINT" in fails
    assert "FROM ops.job_runs" in saved_table(project, "failed_rep").hive()


# --- Two SELECTs in one script ----------------------------------------------------------------

TWO_SELECTS = ("SELECT job_id, team FROM ops.jobs", FAILS)


def test_two_selects_in_one_script_are_refused_saying_to_give_each_a_file(
        project: Path) -> None:
    before = tree_state(project)
    with pytest.raises(ValueError) as refused:
        onboarding.convert("both", ";\n".join(TWO_SELECTS) + ";", query=example_database.query)
    said = " ".join(str(refused.value).split())
    assert "line 1 is a SELECT on its own, and isn't the script's last statement" in said
    assert "save it in a .hql file of its own" in said and "files=[...]" in said
    changed = {path for path, content in tree_state(project).items()
               if before.get(path) != content}
    assert changed <= {"admin/log.csv"}


def test_two_selects_each_in_a_file_of_its_own_make_a_table_each(project: Path) -> None:
    for name, select in zip(("job_teams", "job_fails"), TWO_SELECTS):
        Path(f"{name}.hql").write_text(select, encoding="utf-8")
    onboarding.convert("both", files=["job_teams.hql", "job_fails.hql"],
                       query=example_database.query)
    assert "FROM ops.jobs" in saved_table(project, "job_teams").hive()
    assert "fails" in saved_table(project, "job_fails").hive()


@pytest.mark.parametrize("folder", ["", "admin/"])
def test_a_script_is_found_from_the_notebooks_folder_or_the_projects_top(
        project: Path, monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    monkeypatch.chdir(project / "admin")
    (project / "admin" / "fails.hql").write_text(FAILS, encoding="utf-8")
    onboarding.convert("fails", file=f"{folder}fails.hql", query=example_database.query)
    assert "fails" in saved_table(project, "fails").hive()


# --- C6: a Pivot filter Copilot marked --------------------------------------------------------


def test_a_pivot_filter_marked_in_copilots_hive_is_a_decision(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Path("pivot.hql").write_text("""\
SELECT r.job_id, COUNT(*) AS n
FROM ops.job_runs r
WHERE
  -- Pivot filter: slicer status
  r.status IN ('FAILED')
GROUP BY r.job_id;
""", encoding="utf-8")
    onboarding.convert("pivot", files=["pivot.hql"], query=example_database.query)

    printed = capsys.readouterr().out
    opened = Project(project)
    [waiting] = lines_with(str(opened.check()), "Decision line PIVOT_FILTER_1")
    assert "status" in waiting and "FAILED" in waiting
    assert waiting in printed
    opened.write_decision("mart_dev.pivot", "PIVOT_FILTER_1", "keep")
    with project_on_the_path(project, ("tables",)):
        assert not lines_with(str(opened.check()), "PIVOT_FILTER_1")
        assert "'FAILED'" in saved_table(project, "pivot").hive()


# --- D: refusals and texts --------------------------------------------------------------------


@pytest.mark.parametrize("argument", ["staging", "rename"])
def test_a_list_of_tables_is_refused_naming_the_argument_that_takes_a_dictionary(
        project: Path, argument: str) -> None:
    before = tree_state(project)

    with pytest.raises(TypeError) as stopped:
        onboarding.convert("slow", FAILS, query=example_database.query,
                           **{argument: ["rep.stage"]})

    assert f"{argument}=" in str(stopped.value) and "dictionary" in str(stopped.value)
    assert tree_state(project) == before


@pytest.mark.parametrize("given", [{"file": "runs.xlsx"}, {"files": ["runs.xlsx"]}],
                         ids=["file", "files"])
def test_a_workbook_given_to_convert_is_refused_naming_convert_workbook(
        project: Path, given: dict[str, str | list[str]]) -> None:
    Path("runs.xlsx").write_bytes((EXAMPLES_FOLDER / "01_formulas.xlsx").read_bytes())
    before = tree_state(project)

    with pytest.raises(ValueError, match="convert_workbook") as stopped:
        onboarding.convert("slow", query=example_database.query, **given)

    assert "runs.xlsx" in str(stopped.value)
    assert tree_state(project) == before


def test_a_name_with_its_database_is_refused_naming_the_table_name_to_give(
        project: Path) -> None:
    before = tree_state(project)

    with pytest.raises(ValueError) as stopped:
        onboarding.convert("mart.spare", FAILS, query=example_database.query)

    assert 'convert("spare"' in str(stopped.value)
    assert "ops.job_events" not in str(stopped.value)
    assert tree_state(project) == before


def test_a_create_as_that_cannot_be_read_is_refused_for_that_and_names_its_table(
        project: Path) -> None:
    before = tree_state(project)

    with pytest.raises(ValueError) as stopped:
        onboarding.convert("slow", "CREATE TABLE rep.flags AS SELECT IF(AND(r.job_id), 1, 2) "
                           f"AS x FROM ops.job_runs r;\nCREATE TABLE rep.good AS {FAILS};",
                           query=example_database.query)

    message = str(stopped.value)
    assert "given.hql line 1" in message and "rep.flags" in message
    assert "can't read" in message and "no table to write" not in message
    assert tree_state(project) == before


def test_a_final_querys_file_says_which_script_it_came_from(project: Path) -> None:
    Path("fails.hql").write_text(FAILS, encoding="utf-8")
    onboarding.convert("fails", file="fails.hql", query=example_database.query,
                       database="ops")

    first_line = (project / "tables/mart_dev/fails.py").read_text("utf-8").splitlines()[0]
    assert "mart_dev.fails, converted from" in first_line and "fails.hql" in first_line
    assert "ops.fails" not in first_line


def test_a_script_setting_a_hivevar_converts_without_sqlglots_own_warning(
        project: Path, caplog: pytest.LogCaptureFixture, capfd: pytest.CaptureFixture[str]
) -> None:
    with caplog.at_level(logging.WARNING):
        onboarding.convert("slow", "SET hivevar:job=1;\nSELECT r.run_id FROM ops.job_runs r "
                           "WHERE r.dt = '2026-09-24' AND r.job_id = ${hivevar:job}",
                           query=example_database.query)

    printed = capfd.readouterr()
    for text in (caplog.text, printed.out, printed.err):
        assert "unsupported syntax" not in text
    assert "SET hivevar:job=1" in (project / f"{SLOW}.hql").read_text(encoding="utf-8")


# --- The Key convert found, or that it found none ---------------------------------------------


@pytest.mark.parametrize("hive, said", [
    (FAILS, "job_id"),
    ("SELECT r.status FROM ops.job_runs r WHERE r.dt = '2026-09-24'", " no "),
], ids=["one found", "none found"])
def test_convert_says_in_one_line_which_column_looks_like_the_key(
        project: Path, capsys: pytest.CaptureFixture[str], hive: str, said: str) -> None:
    onboarding.convert("slow", hive, query=example_database.query)

    [line] = lines_with(capsys.readouterr().out, "mart_dev.slow", "Key")
    assert said in line.lower()
