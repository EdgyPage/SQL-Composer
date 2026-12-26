"""project.build_run: a Scheduled run built, apart from running it. Toolbox 8.6, ticket 04.

"I want to separate building out the sql and dependencies from actually running code" (the
map's Q3). build_run takes the run's statements() function, reads the parameters first, then
builds the Statements it gives, within run_values=, adds the writes of each Saved table they
read, all the way up, less leave_out=, puts them in lineage order, and prints the parameters,
then each one's heading and Hive. It sends nothing.

Each test calls build_run from this file, as a notebook's Loop cell calls it, so the names
this module holds stand for the notebook's.
"""

from __future__ import annotations

import datetime
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType

import pytest
from conftest import project_on_the_path, toolbox_module

from sqlglot_composer import (
    FROM,
    SELECT,
    WHERE,
    Project,
    equals,
    hive_settings,
    notebooks,
    project,
    run_value,
    statement,
    unchecked_hive,
)
from sqlglot_composer.scheduled_runs import BuiltRun
from example_database import jobs

NOW = datetime.datetime(2026, 11, 9, 9, 30, 0)
# Each Saved table's file, by its table: mart.team_jobs reads ops.jobs, outside the Project;
# mart.teams reads mart.team_jobs; mart.team_count reads mart.teams, two levels up.
IMPORTS = '''
from sqlglot_composer import (FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, AS, SavedTable,
                              count_rows, python_step, run_value, statement, WHERE, at_least)
'''
TABLE_FILES = {
    "mart.team_jobs": IMPORTS + '''from example_database import jobs

team_jobs = SavedTable("mart.team_jobs", columns={"job_id": "bigint", "team": "string"},
                       location="/data/your_team/mart.db/team_jobs")


def first_job() -> int:
    return 1


def write():
    return statement(INSERT_OVERWRITE(team_jobs), SELECT(jobs.job_id, jobs.team), FROM(jobs),
                     WHERE(at_least(jobs.job_id, run_value(first_job))))


def team_list():
    return statement(SELECT(team_jobs.team), FROM(team_jobs))
''',
    "mart.teams": IMPORTS + '''from tables.mart.team_jobs import team_jobs

teams = SavedTable("mart.teams", columns={"team": "string", "jobs": "bigint"},
                   location="/data/your_team/mart.db/teams")


def write():
    return statement(INSERT_OVERWRITE(teams), SELECT(team_jobs.team, AS(count_rows(), "jobs")),
                     FROM(team_jobs), GROUP_BY(team_jobs.team))


def busiest():
    return statement(SELECT(teams.team, teams.jobs), FROM(teams))
''',
    "mart.team_count": IMPORTS + '''from tables.mart.teams import teams

team_count = SavedTable("mart.team_count", columns={"teams": "bigint"},
                        location="/data/your_team/mart.db/team_count")


def write():
    return statement(INSERT_OVERWRITE(team_count), SELECT(AS(count_rows(), "teams")),
                     FROM(teams))
''',
}


def write_table_files(root: Path, files: dict[str, str]) -> None:
    """Write each table's file, tables/<db>/<table>.py, as you do in your editor."""
    for name, text in files.items():
        path = root / "tables" / f"{name.replace('.', '/')}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Project]:
    """A Project with three Saved tables, each reading the one before, and a Scheduled run,
    weekly, whose folder the test works in."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.chdir(tmp_path)
    Project.start()
    write_table_files(tmp_path, TABLE_FILES)
    Project(tmp_path).new_scheduled_run("weekly")
    monkeypatch.chdir(tmp_path / "scheduled_runs" / "weekly")
    with project_on_the_path(tmp_path, ("tables", "building_blocks", "warehouse")):
        yield Project(tmp_path)


def headings(printed: str) -> list[str]:
    """Each step's heading the build printed, such as -- 1 of 3: mart.team_jobs."""
    return [line for line in printed.splitlines() if re.match(r"-- \d+ of \d+: ", line)]


def logic(name: str) -> ModuleType:
    """A table's file, as a # scheduled cell imports it, for its functions; called from a
    Scheduled run's folder."""
    Project(Path.cwd().parents[1]).table(name)
    return sys.modules[f"tables.{name}"]


# --- What is added, and in what order ---------------------------------------------------------


def test_a_select_only_run_of_a_table_outside_the_project(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    def statements() -> dict[str, object]:
        return {"jobs": statement(SELECT(jobs.job_id), FROM(jobs))}

    built = run.build_run(statements)
    printed = capsys.readouterr().out
    assert printed.splitlines()[:2] == [
        "Parameters: none, as the parameters cell names none.", "-- 1 of 1: jobs"]
    assert "FROM ops.jobs AS jobs" in printed
    assert printed.splitlines()[-1] == (
        "Built 1 Statement in order, and sent nothing: results = built.run(query, execute) "
        "sends them.")
    assert [(step.name, step.result, step.table) for step in built.steps] == [
        ("jobs", "jobs", None)]
    assert repr(built) == ("A built run of 1 Statement, in order: jobs. Nothing is sent until "
                           "built.run(query, execute).")


def test_the_writes_of_each_saved_table_read_are_added_two_levels_up(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    def statements() -> dict[str, object]:
        return {"busiest": logic("mart.teams").busiest()}

    built = run.build_run(statements)
    assert headings(capsys.readouterr().out) == [
        "-- 1 of 3: mart.team_jobs (read by mart.teams)",
        "-- 2 of 3: mart.teams (read by busiest)",
        "-- 3 of 3: busiest",
    ]
    assert [step.table for step in built.steps] == ["mart.team_jobs", "mart.teams", None]


def test_a_table_hive_written_by_hand_lists_after_a_comma_is_written_first(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    """A FROM that lists tables by a comma reads each one, as a JOIN does (Toolbox 9 build,
    ticket 77): without mart.teams' write, the run would read yesterday's rows."""
    def statements() -> list[object]:
        return [unchecked_hive("INSERT OVERWRITE TABLE mart.job_teams SELECT j.job_id, t.jobs "
                               "FROM ops.jobs j, mart.teams t WHERE j.team = t.team")]

    run.build_run(statements)
    assert headings(capsys.readouterr().out) == [
        "-- 1 of 3: mart.team_jobs (read by mart.teams)",
        "-- 2 of 3: mart.teams (read by mart.job_teams)",
        "-- 3 of 3: mart.job_teams",
    ]


@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
def test_a_staging_table_is_dropped_only_once_what_waits_on_an_added_write_has_read_it(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    """The INSERT waits on mart.teams, whose write the build adds, and the DROP given after it
    waits on the INSERT (Toolbox 9 build, ticket 77)."""
    def statements() -> dict[str, object]:
        return {
            "stage": unchecked_hive("CREATE TABLE mart.staging AS SELECT team FROM ops.jobs"),
            "save": unchecked_hive("INSERT OVERWRITE TABLE mart.job_teams "
                                   "SELECT t.team, t.jobs FROM mart.staging s, mart.teams t "
                                   "WHERE s.team = t.team"),
            "clear": unchecked_hive("DROP TABLE mart.staging"),
        }

    built = run.build_run(statements)
    capsys.readouterr()
    assert [step.name for step in built.steps] == [
        "mart.staging", "mart.team_jobs", "mart.teams", "mart.job_teams", "mart.staging"]
    assert built.steps[-1].statement._text == "DROP TABLE mart.staging"


def test_a_view_made_by_hand_stays_between_what_it_reads_and_what_reads_it(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    """The view waits on mart.teams, which the build adds, so what reads the view waits on it
    too (Toolbox 9 build, ticket 77)."""
    def statements() -> list[object]:
        return [unchecked_hive("CREATE OR REPLACE VIEW mart.big_teams AS "
                               "SELECT team FROM mart.teams WHERE jobs > 1"),
                unchecked_hive("INSERT OVERWRITE TABLE mart.team_names "
                               "SELECT team FROM mart.big_teams")]

    run.build_run(statements)
    assert headings(capsys.readouterr().out) == [
        "-- 1 of 4: mart.team_jobs (read by mart.teams)",
        "-- 2 of 4: mart.teams (read by mart.big_teams)",
        "-- 3 of 4: mart.big_teams",
        "-- 4 of 4: mart.team_names",
    ]


def test_a_table_the_run_writes_itself_isnt_added_again(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    def statements() -> dict[str, object]:
        return {"busiest": logic("mart.teams").busiest(), "save": logic("mart.teams").write()}

    run.build_run(statements)
    assert headings(capsys.readouterr().out) == [
        "-- 1 of 3: mart.team_jobs (read by mart.teams)",
        "-- 2 of 3: mart.teams",
        "-- 3 of 3: busiest",
    ]


def test_leave_out_leaves_a_table_and_what_only_it_reads(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    def statements() -> dict[str, object]:
        return {"count": logic("mart.team_count").write()}

    run.build_run(statements, leave_out=["mart.teams"])
    assert headings(capsys.readouterr().out) == ["-- 1 of 1: mart.team_count"]


def test_a_leave_out_name_it_wouldnt_add_is_refused_naming_those_it_would(run: Project) -> None:
    def statements() -> dict[str, object]:
        return {"busiest": logic("mart.teams").busiest()}

    with pytest.raises(ValueError, match=r"leave_out= names mart\.team_count, whose writes the "
                                         r"build wouldn't add") as refused:
        run.build_run(statements, leave_out=["mart.team_count"])
    assert "It would add the writes of mart.teams and mart.team_jobs" in " ".join(
        str(refused.value).split())


# --- A DELETE and an UPDATE keep their place (Toolbox 9 build, ticket 88) ---------------------


@pytest.fixture(params=["made in 9", "made before 9"])
def build(run: Project, request: pytest.FixtureRequest) -> Callable[..., BuiltRun]:
    """The call that builds a run: Project(...).build_run, or, in a run made before 9, the
    module's own project.build_run (ADR 0022)."""
    return run.build_run if request.param == "made in 9" else project.build_run


def sent(built: BuiltRun) -> list[str | None]:
    """Each Statement the build sends, in order: its text, for one written by hand, or else
    the table it writes, None for a SELECT."""
    return [getattr(step.statement, "_text", step.table) for step in built.steps]


# Each run's Statements by hand, in the order given. The first one reads mart.team_jobs, whose
# write the build adds, so it waits, and what is given after it must still come after it.
DELETE_GONE_TEAMS = ("DELETE FROM mart.team_names "
                     "WHERE team NOT IN (SELECT team FROM mart.team_jobs)")
SAVE_TEAMS = "INSERT INTO mart.team_names SELECT team FROM ops.jobs"
SAVE_BUILT_TEAMS = "INSERT OVERWRITE TABLE mart.team_names SELECT team FROM mart.team_jobs"
IN_PLACE = {
    "DELETE then INSERT": [DELETE_GONE_TEAMS, SAVE_TEAMS],
    "DELETE then MERGE": [
        DELETE_GONE_TEAMS,
        "MERGE INTO mart.team_names n USING ops.jobs j ON n.team = j.team "
        "WHEN NOT MATCHED THEN INSERT VALUES (j.team)"],
    "INSERT then DELETE": [SAVE_BUILT_TEAMS, "DELETE FROM mart.team_names WHERE team = 'x'"],
    "UPDATE between two INSERTs": [
        SAVE_BUILT_TEAMS, "UPDATE mart.team_names SET team = 'y' WHERE team = 'x'", SAVE_TEAMS],
}


@pytest.mark.parametrize("given", IN_PLACE.values(), ids=IN_PLACE)
def test_a_delete_or_update_keeps_its_place_beside_each_other_write_of_its_table(
        build: Callable[..., BuiltRun], given: list[str]) -> None:
    def statements() -> list[object]:
        return [unchecked_hive(text) for text in given]

    assert sent(build(statements)) == ["mart.team_jobs", *given]


def test_a_delete_keeps_its_place_where_what_it_reads_waits_on_the_write_after_it(
        build: Callable[..., BuiltRun]) -> None:
    """The first INSERT reads mart.team_names, which the last one writes, and the DELETE reads
    what the first wrote: no order has each writer first, so they go as given, not refused."""
    given = ["INSERT INTO mart.left_teams SELECT team FROM mart.team_names",
             "DELETE FROM mart.team_names WHERE team IN (SELECT team FROM mart.left_teams)",
             SAVE_TEAMS]

    def statements() -> list[object]:
        return [unchecked_hive(text) for text in given]

    assert sent(build(statements)) == given


def test_a_delete_given_before_a_tables_write_is_sent_before_it(
        build: Callable[..., BuiltRun]) -> None:
    delete = "DELETE FROM mart.teams WHERE jobs = 0"

    def statements() -> list[object]:
        return [unchecked_hive(delete), logic("mart.teams").write()]

    in_order = sent(build(statements))
    assert sorted(in_order) == [delete, "mart.team_jobs", "mart.teams"]
    assert in_order.index(delete) < in_order.index("mart.teams")


def test_a_delete_a_tables_own_write_gives_first_is_sent_first(
        run: Project, build: Callable[..., BuiltRun]) -> None:
    """write() may give a list, so a table can delete a day's rows, then add them again."""
    delete = "DELETE FROM mart.recent WHERE team = 'x'"
    write_table_files(run.root, {"mart.recent": f'''
from example_database import jobs
from sqlglot_composer import FROM, INSERT_INTO, SELECT, SavedTable, statement, unchecked_hive

recent = SavedTable("mart.recent", columns={{"team": "string"}},
                    location="/data/your_team/mart.db/recent")


def write():
    return [unchecked_hive("{delete}"),
            statement(INSERT_INTO(recent), SELECT(jobs.team), FROM(jobs))]


def teams():
    return statement(SELECT(recent.team), FROM(recent))
'''})

    def statements() -> dict[str, object]:
        return {"teams": logic("mart.recent").teams()}

    assert sent(build(statements)) == [delete, "mart.recent", None]


def test_a_delete_alone_still_adds_its_tables_own_write_before_it(
        build: Callable[..., BuiltRun]) -> None:
    """It fills no table, so it takes no write's place."""
    delete = "DELETE FROM mart.team_jobs WHERE job_id = 1"

    def statements() -> list[object]:
        return [unchecked_hive(delete)]

    assert sent(build(statements)) == ["mart.team_jobs", delete]


def test_a_run_of_9_writes_the_table_a_merge_reads_and_says_nothing_of_9(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    """Only a run made before 9 keeps 8.10's order, and says what 9 would do."""
    merge = ("MERGE INTO mart.team_names n USING mart.team_jobs j ON n.team = j.team "
             "WHEN NOT MATCHED THEN INSERT VALUES (j.team)")

    def statements() -> list[object]:
        return [unchecked_hive(merge)]

    assert sent(run.build_run(statements)) == ["mart.team_jobs", merge]
    assert "run made in 9" not in capsys.readouterr().out


# --- Run values -------------------------------------------------------------------------------


def test_run_values_reaches_a_write_that_takes_nothing(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    def statements() -> dict[str, object]:
        return {"teams": logic("mart.team_jobs").team_list()}

    run.build_run(statements, run_values={"first_job": 7})
    printed = capsys.readouterr().out
    assert ("Run values given by run_values=, in place of what each one's function gives:\n"
            "  first_job = 7\n") in printed
    assert "jobs.job_id >= 7" in printed
    run.build_run(statements)
    assert "jobs.job_id >= 1" in capsys.readouterr().out


def test_a_parameter_given_in_run_values_is_read_by_its_run_values_hint(
        run: Project, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """run_values={"first_job": FIRST} is written before the build reads FIRST, so it holds
    the text the scheduler passed: the build reads it by first_job's hint, int."""
    path = run.root / "scheduled_runs" / "weekly" / "weekly.ipynb"
    notebooks.write_notebook(path, [("code", '# parameters\n'
                                     "FIRST: int = 1")])
    monkeypatch.setitem(globals(), "FIRST", "7")

    def statements() -> dict[str, object]:
        return {"teams": logic("mart.team_jobs").team_list()}

    built = run.build_run(statements, run_values={"first_job": globals()["FIRST"]})
    printed = capsys.readouterr().out
    assert '  FIRST = 7, read as int from "7"' in printed
    assert '  first_job = 7, read from "7"\n' in printed
    assert "jobs.job_id >= 7" in printed
    assert built.run_values == {"first_job": 7}
    assert globals()["FIRST"] == 7


def test_a_run_values_text_is_never_taken_for_a_parameters_value(
        run: Project, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """The scheduler passes FIRST "7", and run_values= gives a Run value whose function gives
    a str the same text, "7", one object in Python: it stays text, not FIRST's 7."""
    path = run.root / "scheduled_runs" / "weekly" / "weekly.ipynb"
    notebooks.write_notebook(path, [("code", '# parameters\n'
                                     "FIRST: int = 1")])
    monkeypatch.setitem(globals(), "FIRST", "7")

    def team_name() -> str:
        return "ops"

    def statements() -> dict[str, object]:
        return {"named": statement(SELECT(jobs.job_id), FROM(jobs),
                                   WHERE(equals(jobs.team, run_value(team_name))))}

    built = run.build_run(statements, run_values={"team_name": "7"})
    assert "jobs.team = '7'" in capsys.readouterr().out
    assert built.run_values == {"team_name": "7"}


def test_a_run_values_value_its_functions_hint_cant_read_is_refused(run: Project) -> None:
    def statements() -> dict[str, object]:
        return {"teams": logic("mart.team_jobs").team_list()}

    with pytest.raises(ValueError, match=r'run_values= gives first_job "seven", which can\'t '
                                         r"be read as an int, what first_job\(\) gives back"):
        run.build_run(statements, run_values={"first_job": "seven"})


def test_a_run_value_with_no_hint_takes_the_value_as_it_is(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    # A Run value's function with no hint of what it gives back, which this test is about.
    def team_name():
        return "ops"

    def statements() -> dict[str, object]:
        return {"named": statement(SELECT(jobs.job_id), FROM(jobs),
                                   WHERE(equals(jobs.team, run_value(team_name))))}

    built = run.build_run(statements, run_values={"team_name": "data"})
    assert "jobs.team = 'data'" in capsys.readouterr().out
    assert built.run_values == {"team_name": "data"}


def test_a_run_values_name_no_statement_has_is_refused_naming_those_it_has(
        run: Project) -> None:
    def statements() -> dict[str, object]:
        return {"teams": logic("mart.team_jobs").team_list()}

    with pytest.raises(ValueError, match="run_values= names period_end, which no Statement "
                                         "of this run has a Run value of") as refused:
        run.build_run(statements, run_values={"period_end": datetime.date(2026, 11, 1)})
    assert "Its Statements' Run values are first_job." in " ".join(str(refused.value).split())


# --- Names, and what statements() may give ----------------------------------------------------


def test_two_selects_under_one_name_are_refused(run: Project) -> None:
    def statements() -> dict[str, object]:
        return {"both": [logic("mart.teams").busiest(), logic("mart.team_jobs").team_list()]}

    with pytest.raises(ValueError, match='2 SELECTs under the one name "both"'):
        run.build_run(statements)


@pytest.mark.parametrize("given", [None, "SELECT 1", {"settings": hive_settings(
    "dynamic_partitions")}, [jobs]])
def test_what_no_run_sends_is_refused(run: Project, given: object) -> None:
    with pytest.raises((TypeError, ValueError), match=r"statements\(\) gave"):
        run.build_run(lambda: given)


def test_a_select_in_a_list_is_refused_as_it_has_no_name(run: Project) -> None:
    """Even one a table's file gives: a function of a file marks no SELECT with its name."""
    def statements() -> list[object]:
        return [logic("mart.teams").busiest()]

    with pytest.raises(ValueError, match="a SELECT in a list without a name") as refused:
        run.build_run(statements)
    assert "return a dict with a name for each SELECT" in " ".join(str(refused.value).split())


def test_a_statements_that_isnt_a_function_is_refused(run: Project) -> None:
    with pytest.raises(TypeError, match="takes the function itself"):
        run.build_run({"jobs": statement(SELECT(jobs.job_id), FROM(jobs))})


def test_outside_a_scheduled_run_it_is_refused(run: Project,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(run.root)
    with pytest.raises(FileNotFoundError, match="was run outside a Scheduled run"):
        run.build_run(lambda: {})


def test_nothing_is_sent(run: Project) -> None:
    """build_run is given no query or execute: it can't send."""
    def statements() -> dict[str, object]:
        return {"busiest": logic("mart.teams").busiest()}

    built = run.build_run(statements)
    assert not hasattr(built, "results")


# --- A variable nothing sets, in a write the file's own function gives (ticket 94) ------------

OF_ONE_TEAM = IMPORTS + '''from example_database import jobs
from sqlglot_composer import equals, hive_settings

one_team = SavedTable("mart.one_team", columns={"job_id": "bigint"},
                      location="/data/your_team/mart.db/one_team")


def write():
    return statement(INSERT_OVERWRITE(one_team), SELECT(jobs.job_id), FROM(jobs),
                     WHERE(equals(jobs.team, "${hivevar:team}")))
'''
SETS_IT = '''

def session_settings():
    return hive_settings("team", sets={"team": {"hivevar:team": "north"}})
'''
NOTHING_SETS_IT = "Nothing sets ${hivevar:team}"


def _write_of_its_file() -> dict[str, object]:
    """What a run gives that imports write from the table's file, as from tables.mart.one_team
    import write."""
    return {"one_team": logic("mart.one_team").write()}


def test_a_write_a_files_own_function_gives_is_refused_where_nothing_sets_its_variable(
        run: Project) -> None:
    """Sent, its WHERE would match no row, and the table would be left with none."""
    write_table_files(run.root, {"mart.one_team": OF_ONE_TEAM})

    with pytest.raises(ValueError) as refused:
        run.build_run(_write_of_its_file)

    said = " ".join(str(refused.value).split())
    assert "mart.one_team" in said and NOTHING_SETS_IT in said
    assert 'hivevars={"team": RUN_DATE}' in said


def test_a_run_made_before_9_is_warned_of_such_a_write_and_still_builds(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    """It may send the SET line itself first."""
    write_table_files(run.root, {"mart.one_team": OF_ONE_TEAM})

    assert sent(project.build_run(_write_of_its_file)) == ["mart.one_team"]
    assert f"Warning for mart.one_team. {NOTHING_SETS_IT}" in capsys.readouterr().out


def test_a_write_of_the_tables_logic_is_warned_of_once(
        run: Project, capsys: pytest.CaptureFixture[str]) -> None:
    write_table_files(run.root, {"mart.one_team": OF_ONE_TEAM})

    def statements() -> dict[str, object]:
        return {"one_team": logic("mart.one_team").one_team.logic.write()}

    project.build_run(statements)
    assert capsys.readouterr().out.count(NOTHING_SETS_IT) == 1


@pytest.mark.parametrize(("text", "hivevars"), [
    (OF_ONE_TEAM, {"team": "north"}), (OF_ONE_TEAM + SETS_IT, None),
], ids=["given_to_the_build", "set_by_the_tables_file"])
def test_a_files_own_write_whose_variable_is_set_builds(
        build: Callable[..., BuiltRun], run: Project, capsys: pytest.CaptureFixture[str],
        text: str, hivevars: dict[str, object] | None) -> None:
    write_table_files(run.root, {"mart.one_team": text})

    given = {} if hivevars is None else {"hivevars": hivevars}
    assert sent(build(_write_of_its_file, **given)) == ["mart.one_team"]
    assert NOTHING_SETS_IT not in capsys.readouterr().out
