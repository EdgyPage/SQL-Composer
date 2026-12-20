"""project.run_workflow: every step left of a Workflow, the warehouse's too, up to the first
that needs the user. Toolbox 8.1, ticket 07.

It runs on the Example database, whose execute changes nothing: the journeys
(tests/journeys/) run each Workflow through it to its end goal, on a warehouse that keeps what
each write gives it. These hold what it says where it stops, and the many it runs.
"""

from __future__ import annotations

import sys
import warnings
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module, tree_state, unconnected_query

import example_database
from sqlglot_composer import project

notebooks = toolbox_module("notebooks")
workflows = toolbox_module("workflows")
DEV = "mart_dev"
QUERY = "SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'"


def answers(table: str) -> dict[str, object]:
    """A table's answers: its own folder, no Key, as job_runs names none here, and its kind,
    a Rebuilt table, as proposed for a query alone (Toolbox 8.10)."""
    return {"location": f"/data/{table}", "key": None, "kind": "proposed"}


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def typed(root: Path, workflow: str, line: str, value: object) -> None:
    """Type a value into a Workflow notebook's names or decisions cell, in place of `line`'s
    empty one, and save it."""
    notebook = root / "admin" / "workflows" / workflow / f"{workflow}.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
        if line in text:
            notebooks.write_cell_text(notebook, number, text.replace(
                line, f"{line.split(' = ')[0]} = {value!r}", 1))
            return
    raise AssertionError(f"no cell of {notebook.name} holds {line}")


def run(workflow: str, **given: object) -> str:
    return repr(project.run_workflow(workflow, query=example_database.query,
                                     execute=example_database.execute, **given))


def test_a_name_no_workflow_has_is_refused(started: Path) -> None:
    with pytest.raises(ValueError, match="names no Workflow"):
        project.run_workflow("convrt")


def test_a_workflow_not_started_says_where_to_name_what_it_works_on(started: Path) -> None:
    assert ("references isn't started: name what it works on in the names cell of "
            "admin/workflows/references/references.ipynb") in run("references")


def test_it_stops_at_an_open_decision_and_goes_on_once_it_is_answered(started: Path) -> None:
    typed(started, "references", "TABLES = []", ["ops.job_events"])
    stopped = run("references")
    assert "references: 1. Write the Table references from DESCRIBE" in stopped
    assert "2. Answer each table's open Decisions in the decisions cell" in stopped
    assert "ops.job_events: key" in stopped
    typed(started, "references", "DECISIONS = {}", {"ops.job_events": {"key": ["event_id"]}})
    went_on = run("references")
    assert "1. Write" not in went_on
    assert "references: every step is done." in went_on
    written = (started / "references" / "ops__job_events.py").read_text(encoding="utf-8")
    assert 'key=["event_id"],' in written


def test_a_compare_that_cant_read_its_dev_table_stops_nothing(started: Path) -> None:
    # The Example database keeps no write, so the compare finds no dev table to read: a
    # result that failed, which stops nothing (Toolbox 8.10, ticket 03).
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    typed(started, "convert", "DECISIONS = {}", {f"{DEV}.spare": answers("spare")})
    said = run("convert")
    assert f"{DEV}.spare: failed, couldn't compare" in said
    assert "convert, spare: every step is done." in said
    assert (started / "admin" / "workflows" / "convert" / "finished" / "spare").is_dir()


def test_a_step_that_ran_and_isnt_done_stops_it(started: Path) -> None:
    # A batch whose record names no table it wrote, as one edited by hand: its compare
    # compares nothing, so the step ran and isn't done.
    project.convert("spare", QUERY, query=example_database.query, database="ops")
    record = started / "admin" / "workflows" / "convert" / "spare" / "written.json"
    record.write_text(record.read_text(encoding="utf-8").replace(
        f'"{DEV}.spare": null', ""), encoding="utf-8")
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "DECISIONS = {}", {f"{DEV}.spare": answers("spare")})
    stopped = run("convert")
    assert "convert, spare: 6. Compare each table with its original" in stopped
    assert "Stopped: it ran, and isn't done, as it says above" in stopped
    assert 'Then save the notebook, and run "Run the rest", the cell under' in stopped


def test_rename_in_the_names_cell_names_a_copy_in_dev(started: Path) -> None:
    # Toolbox 8.2, 14: the copy of mart.team_runs named as you name it, not team_runs_mart.
    (started / "weekly.hql").write_text(
        "INSERT OVERWRITE TABLE mart.team_runs SELECT r.job_id FROM ops.job_runs r "
        "WHERE r.dt = '2026-09-24';\n", encoding="utf-8")
    typed(started, "convert", "NAME = ''", "weekly")
    typed(started, "convert", "FILES = []", ["weekly.hql"])
    typed(started, "convert", "RENAME = {}", {"mart.team_runs": "team_runs"})
    run("convert")
    assert (started / "tables" / f"{DEV}__team_runs").is_dir()
    assert not (started / "tables" / f"{DEV}__team_runs_mart").exists()


def test_staging_given_as_a_list_is_refused_as_its_cell_refuses_it(started: Path) -> None:
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    typed(started, "convert", "STAGING = {}", ["weekly.staging"])
    stopped = run("convert")
    assert "Stopped by what this says: mend it." in stopped
    assert "was given staging=['weekly.staging']" in stopped
    assert "STAGING = {} in the convert notebook's names cell" in stopped


def test_a_names_cell_naming_several_batches_runs_each_and_a_stop_names_which(
        started: Path) -> None:
    for name in ("first", "second"):
        project.convert(name, QUERY, query=example_database.query, database="ops")
    typed(started, "convert", "NAME = ''", ["first", "second"])
    # The first batch's Decisions are left open, so it stops at them.
    typed(started, "convert", "DECISIONS = {}", {f"{DEV}.second": answers("second")})
    stopped = run("convert")
    assert "first: 2. Answer each table's open Decisions" in stopped
    assert "convert, second" not in stopped
    checked = repr(project.check())
    assert "convert.ipynb, first: 2. Answer" in checked
    assert "convert.ipynb, second: 3. Write" in checked


def test_a_dry_run_sends_nothing_and_says_each_hive(started: Path,
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    typed(started, "convert", "DECISIONS = {}", {f"{DEV}.spare": answers("spare")})
    capsys.readouterr()
    said = run("convert", dry_run=True)
    assert "execute:" not in capsys.readouterr().out
    assert said.startswith("A dry run: nothing is sent through your execute.")
    assert "would send: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.spare" in said
    assert "would compare each with its original, through your query: mart_dev.spare" in said
    assert "convert, spare: each step left is shown above." in said


def test_change_a_saved_table_with_no_change_given_says_to_pass_it(started: Path) -> None:
    typed(started, "change_a_saved_table", "TABLE = ''", "ops.job_runs")
    notebook = started / "admin" / "workflows" / "change_a_saved_table"
    path = notebook / "change_a_saved_table.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
        if "where=..." in text:  # step 1 written, so the files say it is done
            notebooks.write_cell_text(path, number, text.replace("where=...", "where=None"))
    stopped = repr(project.run_workflow("change_a_saved_table", query=example_database.query,
                                        execute=example_database.execute, change=None))
    assert "2. Print its Hive" in stopped
    assert "change=change" in stopped


def test_each_workflow_notebook_has_its_run_cell(started: Path) -> None:
    # One that reads straight down (Toolbox 8.5) runs it from its intended path, under its
    # names cell; any other from its last cell.
    straight_down = {each.name for each in workflows.WORKFLOWS
                     if workflows.reads_straight_down(each)}
    for notebook in sorted((started / "admin" / "workflows").glob("*/*.ipynb")):
        code = [text for kind, text in notebooks.read_cells(notebook) if kind == "code"]
        runs = code[2:5:2] if notebook.stem in straight_down else code[-1:]
        assert runs, notebook.stem
        for each in runs:
            assert each.split(chr(10))[-1].startswith(f'project.run_workflow("{notebook.stem}"')


def test_a_promote_named_in_a_project_with_a_reference_sheet_starts_at_its_first_step(
        started: Path) -> None:
    project.refresh_reference_sheet()  # a sheet, as any Project that has run a Workflow has
    typed(started, "promote", "TABLES = []", [f"{DEV}.spare"])
    assert "promote: 1. Promote each table" in run("promote")


# --- The names cell's defaults (Toolbox 8.5, ticket 03) -------------------------------------


def convert_folder(root: Path) -> Path:
    return root / "admin" / "workflows" / "convert"


def test_files_left_empty_reads_every_hql_beside_the_notebook_in_name_order(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("second", "first"):
        (convert_folder(started) / f"{name}.hql").write_text(
            QUERY.replace("r.job_id", f"r.job_id AS {name}_job"), encoding="utf-8")
    (convert_folder(started) / "notes.txt").write_text("not a script", encoding="utf-8")
    monkeypatch.chdir(convert_folder(started))  # as the notebook's run cell runs
    typed(started, "convert", "NAME = ''", "both")
    said = run("convert")
    assert ("FILES is left [], so it read every .hql file beside the notebook, in name order: "
            "first.hql and second.hql.") in said
    batch = (convert_folder(started) / "both" / "batch.md").read_text(encoding="utf-8")
    assert ("2 scripts, each read where it is: admin/workflows/convert/first.hql and "
            "admin/workflows/convert/second.hql.") in batch
    assert not (convert_folder(started) / "both" / "scripts").exists(), "a script was copied"


def test_files_left_empty_with_no_hql_beside_the_notebook_is_refused(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(convert_folder(started))
    typed(started, "convert", "NAME = ''", "none")
    said = run("convert")
    assert "Stopped by what this says: mend it." in said
    assert "FILES is left [] and HIVE is None, and there is no .hql file beside" in said
    assert not (convert_folder(started) / "none").exists()


def test_a_file_outside_the_project_is_read_where_it_is(
        started: Path, monkeypatch: pytest.MonkeyPatch,
        tmp_path_factory: pytest.TempPathFactory) -> None:
    outside = tmp_path_factory.mktemp("work") / "daily.hql"
    outside.write_text(QUERY, encoding="utf-8")
    monkeypatch.chdir(convert_folder(started))
    typed(started, "convert", "NAME = ''", "daily")
    typed(started, "convert", "FILES = []", [str(outside)])
    run("convert")
    batch = (convert_folder(started) / "daily" / "batch.md").read_text(encoding="utf-8")
    assert f"1 script, each read where it is: {outside.resolve().as_posix()}." in batch
    assert not (convert_folder(started) / "daily" / "scripts").exists(), "a script was copied"
    assert (started / "tables" / f"{DEV}__daily").is_dir()


def test_hive_given_as_text_is_kept_in_the_batchs_scripts(started: Path) -> None:
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    run("convert")
    kept = convert_folder(started) / "spare" / "scripts" / "hive.hql"
    assert kept.read_text(encoding="utf-8") == QUERY + "\n"


def test_each_its_own_batch_refuses_scripts_reading_each_others_tables(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Toolbox 8.5, ticket 05: refused before anything is written, naming the pair.
    (convert_folder(started) / "makes.hql").write_text(
        "INSERT OVERWRITE TABLE mart.team_runs SELECT r.job_id FROM ops.job_runs r;\n",
        encoding="utf-8")
    (convert_folder(started) / "reads.hql").write_text(
        "INSERT OVERWRITE TABLE mart.team_counts SELECT t.job_id FROM mart.team_runs t;\n",
        encoding="utf-8")
    monkeypatch.chdir(convert_folder(started))
    typed(started, "convert", "EACH_SCRIPT_ITS_OWN_BATCH = False", True)
    with pytest.raises(ValueError, match="makes.hql and reads.hql, each its own batch, read "
                       "each other's tables: reads.hql reads mart.team_runs, which makes.hql "
                       "writes"):
        run("convert")
    assert not (convert_folder(started) / "makes").exists()


def test_each_its_own_batch_refuses_two_files_of_one_name(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for folder in ("one", "two"):
        (started / folder).mkdir()
        (started / folder / "daily.hql").write_text(QUERY, encoding="utf-8")
    typed(started, "convert", "EACH_SCRIPT_ITS_OWN_BATCH = False", True)
    typed(started, "convert", "FILES = []", ["one/daily.hql", "two/daily.hql"])
    with pytest.raises(ValueError, match="two of FILES are named daily"):
        run("convert")
    assert not (convert_folder(started) / "daily").exists()


def test_each_its_own_batch_names_each_batch_in_check(started: Path,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("first", "second"):
        (convert_folder(started) / f"{name}.hql").write_text(QUERY, encoding="utf-8")
    monkeypatch.chdir(convert_folder(started))
    typed(started, "convert", "EACH_SCRIPT_ITS_OWN_BATCH = False", True)
    checked = repr(project.check())
    for name in ("first", "second"):
        assert (f'convert.ipynb, {name}: 1. Convert the scripts into a Table folder per '
                f'table they write. It is a call to the warehouse, yours to run: '
                f'project.convert("{name}", None, files=["{name}.hql"]') in checked


def test_promote_left_empty_with_no_finished_table_says_so_and_stops(started: Path) -> None:
    said = run("promote")
    assert said.startswith("  promote: TABLES is left [], and no table is finished")
    assert "nothing to promote" in said
    assert not (started / "admin" / "workflows" / "promote" / "promoted.json").exists()


def test_promote_given_no_table_is_refused(started: Path) -> None:
    databases = started / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<PROD_DATABASE>"', '"mart"'), encoding="utf-8")
    with pytest.raises(ValueError, match=r"project.promote\(\[\]\) names no table"):
        project.promote([])


# --- new_table from a query (Toolbox 8.1, ticket 09) ----------------------------------------


def test_new_table_makes_a_table_from_its_query_a_batch_of_one_in_dev(started: Path) -> None:
    project.add_references(["ops.job_runs"], query=example_database.query)
    said = repr(project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY}))
    assert f"into 1 Saved table in mart_dev: {DEV}.failed_jobs." in said
    assert ("admin/workflows/new_table/new_table.ipynb, then run its next steps.\n"
            "Paste this over the DECISIONS = ... line of") in said
    assert (started / "tables" / f"{DEV}__failed_jobs" / f"{DEV}__failed_jobs.ipynb").is_file()
    # convert's Workflow passes it over: new_table's takes it on.
    assert "convert.ipynb, failed_jobs" not in repr(project.check())


def test_a_table_made_from_its_query_has_files_naming_new_table(started: Path) -> None:
    # Toolbox 8.2, 11: its notebook, checklist, batch.md and scan name new_table, its Dev
    # Database and a query, where they named convert, default.<name> and an INSERT OVERWRITE.
    project.add_references(["ops.job_runs"], query=example_database.query)
    query = "SELECT r.run_id, r.job_id\nFROM ops.job_runs r\nWHERE r.dt = '2026-09-24'"
    project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": query})
    folder = started / "tables" / f"{DEV}__failed_jobs"
    notebook = (folder / f"{DEV}__failed_jobs.ipynb").read_text(encoding="utf-8")
    checklist = (folder / "conversion" / "checklist.md").read_text(encoding="utf-8")
    scan = (folder / "conversion" / "scan.md").read_text(encoding="utf-8")
    (batch,) = (started / "admin").rglob("batch.md")
    for text in (notebook, checklist):
        assert "admin/workflows/new_table/new_table.ipynb" in text
        assert "convert.ipynb" not in text
    assert "default." not in batch.read_text(encoding="utf-8")
    assert f"- {DEV}.failed_jobs, from its query: " in batch.read_text(encoding="utf-8")
    assert "3 lines of Hive" in scan
    assert "INSERT OVERWRITE" not in scan


def test_a_query_reading_a_list_typed_in_has_its_columns_typed(started: Path) -> None:
    # Toolbox 8.2, 13 and 16: Copilot's Hive for a typed-in team list, a sub-query with no
    # FROM, stays Hive alone, its columns typed as their values are; its Table reference has
    # the types its query gives, none guessed, and the list's Key.
    project.add_references(["ops.job_runs", "ops.jobs"], query=example_database.query)
    query = """\
WITH per_team AS (
  SELECT j.team, COUNT(*) AS runs, SUM(r.duration_mins) AS total_duration_mins
  FROM ops.job_runs r LEFT JOIN ops.jobs j ON r.job_id = j.job_id
  GROUP BY j.team
)
SELECT t.team, COALESCE(p.runs, 0) AS runs,
  COALESCE(p.total_duration_mins, 0) AS total_duration_mins,
  CAST(COALESCE(p.runs, 0) AS DECIMAL(10, 2)) AS runs_decimal
FROM (SELECT 'data' AS team UNION ALL SELECT 'finance' UNION ALL SELECT 'web') t
LEFT JOIN per_team p ON t.team = p.team"""
    project.new_table(f"{DEV}.team_report", queries={"team_report": query})
    reference = (started / "references" / f"{DEV}__team_report.py").read_text(encoding="utf-8")
    assert '"team": "string",\n' in reference
    assert '"runs": "bigint",\n' in reference
    assert '"total_duration_mins": "bigint",\n' in reference
    # A type with a precision, which the Toolbox doesn't write, is still yours to answer.
    assert '"runs_decimal": "string",  # TODO: guessed' in reference
    assert 'key=["team"],' in reference


def test_a_query_kept_whole_as_hive_has_its_columns_typed(started: Path) -> None:
    # Toolbox 8.2, 13: a query of values alone, which no Statement writes, stays an Unchecked
    # statement; its Table reference has the types its values give, none guessed.
    query = "SELECT 'data' AS team, 4 AS runs UNION ALL SELECT 'web', 0"
    project.new_table(f"{DEV}.team_list", queries={"team_list": query})
    reference = (started / "references" / f"{DEV}__team_list.py").read_text(encoding="utf-8")
    logic = next(text for kind, text in notebooks.read_cells(
        started / "tables" / f"{DEV}__team_list" / f"{DEV}__team_list.ipynb")
        if text.startswith("# logic"))
    assert "unchecked_hive(" in logic
    assert '"team": "string",\n' in reference
    assert '"runs": "int",\n' in reference


def test_new_table_from_a_query_refuses_a_table_outside_the_dev_database(started: Path) -> None:
    with pytest.raises(ValueError, match="not your Dev Database, mart_dev"):
        project.new_table("mart.failed_jobs", queries={"failed_jobs": QUERY})


def test_new_table_refuses_a_query_for_a_table_it_isnt_given(started: Path) -> None:
    with pytest.raises(ValueError, match="which the tables don't name"):
        project.new_table(f"{DEV}.failed_jobs", queries={"other": QUERY})


def test_new_table_from_a_query_adds_the_table_reference_of_a_source_with_none(
        started: Path) -> None:
    # Toolbox 8.10, ticket 02: written for you, as convert writes one, and said, its Key
    # proposed for you to accept, the Reference sheet rebuilt.
    said = repr(project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY},
                                  query=example_database.query))
    assert ("Added references/ops__job_runs.py: ops.job_runs had no Table reference, so it "
            "was written from its DESCRIBE.") in said
    assert "ops.job_runs: its Key proposed, (run_id)" in said
    reference = (started / "references" / "ops__job_runs.py").read_text(encoding="utf-8")
    assert '    key=None,  # TODO: proposed ["run_id"], checked' in reference
    sheet = (started / "references" / "reference_sheet.csv").read_text(encoding="utf-8")
    assert "ops.job_runs,run_id," in sheet
    assert (started / "tables" / f"{DEV}__failed_jobs").is_dir()
    log = (started / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert "created references/ops__job_runs.py" in log


def test_new_table_from_a_query_with_no_connection_is_refused_at_once(started: Path) -> None:
    # Usability run W11: a table read with no Table reference, and a query whose notebook
    # hasn't connected yet: nothing is written, and it says to fill in connect(...).
    before = tree_state(started)
    with pytest.raises(RuntimeError) as refused:
        project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY},
                          query=unconnected_query(started))
    said = " ".join(str(refused.value).split())
    assert ("project.new_table(..., queries=...) wrote nothing: this notebook hasn't connected "
            "to the warehouse yet, so your query couldn't send DESCRIBE ops.job_runs.") in said
    assert tree_state(started) == before


def test_convert_with_no_connection_stops_at_its_first_step_and_writes_no_batch(
        started: Path) -> None:
    # Usability run W11: the convert notebook run before its setup cell connected went on with
    # every table skipped. It stops at step 1, saying to fill in connect(...), and writes
    # nothing.
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    before = tree_state(started)
    stopped = repr(project.run_workflow("convert", query=unconnected_query(started)))
    assert "convert, spare: 1. Convert the scripts" in stopped
    assert "Stopped by what this says: mend it." in stopped
    assert "this notebook hasn't connected to the warehouse yet" in " ".join(stopped.split())
    assert "2. Answer each table's open Decisions" not in stopped
    assert 'run "Run up to your Decisions" again' in stopped
    assert tree_state(started) == before


def test_a_batch_that_made_no_saved_table_converts_again_when_its_notebook_runs_again(
        started: Path) -> None:
    # Usability run W11: once a DESCRIBE refused for another reason, as access not given yet,
    # the batch made none of its tables, and its notebook run again went on from step 2; the
    # user had to call convert(..., overwrite=True) from a script. Now step 1 isn't done
    # while the batch made none of its tables, so the run stops there, and runs it again once
    # mended.
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)

    def refused(hive: str) -> object:
        raise RuntimeError("Permission denied: ops.job_runs")

    stopped = repr(project.run_workflow("convert", query=refused))
    assert "ops.job_runs (DESCRIBE failed: RuntimeError: Permission denied" in stopped
    assert "Stopped: it ran, and isn't done, as it says above" in stopped
    # Its Next: line names the one cell that converts the batch again, and says the skipped
    # entries are tables the batch reads (the beginner reader of W11's fixes, 2026-11-28).
    assert ("Next: mend what the Skipped line above says of each table, such as a table the "
            "batch reads whose DESCRIBE failed, then convert the batch again: run \"Run up to "
            "your Decisions\" in admin/workflows/convert/convert.ipynb again") in " ".join(
                stopped.split())
    # And its last line too: stopped before any Decision, the same cell, never "Run the rest".
    assert ('Then save the notebook, and run "Run up to your Decisions" again: each step done '
            "is skipped.") in stopped
    assert '"Run the rest"' not in stopped
    assert not (started / "tables" / f"{DEV}__spare").exists()
    went_on = run("convert")
    assert "convert, spare: 1. Convert the scripts" in went_on
    assert "Saved table in dev: done already" not in went_on
    assert (started / "tables" / f"{DEV}__spare" / f"{DEV}__spare.ipynb").is_file()


def test_a_dry_run_shows_the_describe_of_a_reference_it_would_add_and_writes_nothing(
        started: Path) -> None:
    # Toolbox 8.10, ticket 02's story 13: a dry run shows the DESCRIBE that would be sent and
    # writes nothing, neither the Table reference nor what the step makes after it.
    typed(started, "new_table", "TABLES = []", [f"{DEV}.failed_jobs"])
    typed(started, "new_table", "QUERIES = {}", {"failed_jobs": QUERY})
    asked = []

    def query(hive: str) -> object:
        asked.append(hive)
        return example_database.query(hive)

    said = repr(project.run_workflow("new_table", query=query, dry_run=True))
    assert "would send: DESCRIBE ops.job_runs" in said
    assert ("would add references/ops__job_runs.py, each from its DESCRIBE, then run this "
            "step: a dry run writes neither") in said
    assert not [hive for hive in asked if hive.startswith("DESCRIBE")]
    assert not (started / "references" / "ops__job_runs.py").exists()
    assert not (started / "tables" / f"{DEV}__failed_jobs").exists()
    # Run for real, it adds the reference and goes on.
    assert "Added references/ops__job_runs.py" in run("new_table")


def test_new_table_from_a_query_keeps_a_table_reference_there_already(started: Path) -> None:
    project.add_references(["ops.job_runs"], query=example_database.query)
    reference = started / "references" / "ops__job_runs.py"
    reference.write_text(reference.read_text(encoding="utf-8") + "# mine\n", encoding="utf-8")
    said = repr(project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY}))
    assert "Added references/" not in said
    assert reference.read_text(encoding="utf-8").endswith("# mine\n")


def test_new_table_from_a_query_needs_your_query_for_a_source_with_no_table_reference(
        started: Path) -> None:
    with pytest.raises(TypeError, match=r"needs query=(.|\n)*ops.job_runs"):
        project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY})
    assert not (started / "tables" / f"{DEV}__failed_jobs").exists()


def test_new_table_from_a_query_refuses_a_source_whose_describe_fails(started: Path) -> None:
    def query(hive: str) -> object:
        if "ops.job_runs" in hive:
            raise RuntimeError("Table not found: ops.job_runs")
        return example_database.query(hive)

    with pytest.raises(ValueError, match=(
            r"ops.job_runs \(DESCRIBE failed: RuntimeError: Table not found: ops.job_runs\)")):
        project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY}, query=query)
    assert not (started / "references" / "ops__job_runs.py").exists()
    assert not (started / "tables" / f"{DEV}__failed_jobs").exists()


def test_new_table_from_a_query_refuses_hive_that_isnt_one_query(started: Path) -> None:
    with pytest.raises(ValueError, match="isn't one query"):
        project.new_table(f"{DEV}.failed_jobs", queries={
            "failed_jobs": "CREATE TABLE x.y AS " + QUERY})


def test_new_table_from_a_query_refuses_a_table_it_made_already(started: Path) -> None:
    project.add_references(["ops.job_runs"], query=example_database.query)
    project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY})
    with pytest.raises(FileExistsError, match="has a Table folder already"):
        project.new_table(f"{DEV}.failed_jobs", queries={"failed_jobs": QUERY})


# --- overwrite=True dropped (Toolbox 8.13, ticket 03) ----------------------------------------
# 8.12 kept convert's overwrite=True for one version, as {"all_files": "overwrite"} with a
# warning; 8.13 refuses it, its fix the OVERWRITE = {...} to paste, and warns no more.
PASTE_THIS = 'OVERWRITE = {"all_files": "overwrite"}'


def test_convert_given_overwrite_true_is_refused_with_the_overwrite_to_paste(
        started: Path) -> None:
    (started / "spare.hql").write_text(QUERY + ";\n", encoding="utf-8")
    before = tree_state(started)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(TypeError) as refused:
            project.convert("spare", files=["spare.hql"], query=example_database.query,
                            database="ops", overwrite=True)
    said = " ".join(str(refused.value).split())
    assert "overwrite=True" in said
    assert PASTE_THIS in said
    assert tree_state(started) == before


def test_overwrite_true_in_the_convert_notebooks_names_cell_stops_step_1(started: Path) -> None:
    typed(started, "convert", "NAME = ''", "spare")
    typed(started, "convert", "HIVE = None", QUERY)
    typed(started, "convert", "OVERWRITE = {}", True)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stopped = run("convert")
    assert "convert, spare: 1. Convert the scripts" in stopped
    assert PASTE_THIS in " ".join(stopped.split())
    assert not (started / "tables" / f"{DEV}__spare").exists()
