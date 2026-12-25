"""ORC or PARQUET, by the user's choice (toolbox-9-build ticket 51).

`admin/databases.py`'s DEV and PROD may each give "stored_as", "ORC" or "PARQUET": the format
of each new Saved table 9 writes a file for. The file says it, `stored_as="PARQUET",`, with a
comment naming the other. The tests start a Project on disk, make tables with `add_table`,
`convert` and `convert_workbook`, take them through each Project action, and read back the
files, the Hive sent and what is printed.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import example_database
import pytest
import test_sql_builder as builder
import test_change_column as column_changes
import test_convert as hive_conversion
import test_upgrades
from builder_notebook import run_work
from conftest import project_on_the_path
from formula_workbook_examples import EXAMPLES_FOLDER
from standing_in import recording_query

from sqlglot_composer import Project, database_settings, onboarding
from sqlglot_composer.core.describe import INPUT_FORMATS, StandIn, of_table
from sqlglot_composer.notebooks import read_cells
from sqlglot_composer.saved_tables import SavedTable

project = hive_conversion.project
chain = column_changes.project
starter_at_8_13 = test_upgrades.starter_at_8_13
pinned = test_upgrades.pinned

FORMATS = ("ORC", "PARQUET")
OTHER = {"ORC": "PARQUET", "PARQUET": "ORC"}
RUNS = "SELECT r.run_id, r.job_id FROM ops.job_runs r"
NAME = "mart_dev.runs"
FILE = "tables/mart_dev/runs.py"
# What create(execute) prints when the table's rows can be written next.
NEXT = "Next, check the table's rows with its preview(query)"


def choose(root: Path, dev: str | None = None, prod: str | None = None) -> None:
    """Fill in admin/databases.py, each Database's "stored_as" given or left out."""
    def settings(database: str, folder: str, stored_as: str | None) -> str:
        chosen = "" if stored_as is None else f', "stored_as": "{stored_as}"'
        return f'{{"database": "{database}", "location_root": "/data/team/{folder}"{chosen}}}'

    (root / "admin/databases.py").write_text(
        f"DEV = {settings('mart_dev', 'dev', dev)}\n"
        f"PROD = {settings('mart_prod', 'prod', prod)}\n", encoding="utf-8")


def stored_as_line(root: Path, relative: str) -> str:
    """The one line of a table's file that gives its format."""
    text = (root / relative).read_text(encoding="utf-8")
    [line] = [line.strip() for line in text.splitlines()
              if line.strip().startswith("stored_as=")]
    return line


def check_line(line: str, stored_as: str) -> None:
    """The line gives this format, and its comment names both and says when to choose."""
    assert line == (f'stored_as="{stored_as}",  '
                    '# "ORC" or "PARQUET": choose before create()')


# --- The setting ------------------------------------------------------------------------------


def test_the_databases_file_start_writes_says_how_to_choose_the_format(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Project.start()
    text = (tmp_path / "admin/databases.py").read_text(encoding="utf-8")
    assert all(f'"{word}"' in text for word in ("stored_as", *FORMATS))


@pytest.mark.parametrize("database", ["DEV", "PROD"])
def test_a_format_that_is_neither_is_refused_naming_the_two_and_nothing_is_written(
        project: Path, database: str) -> None:
    choose(project, **{"dev": "ORC", "prod": "ORC", database.lower(): "TEXTFILE"})
    with pytest.raises(ValueError, match="TEXTFILE") as refused:
        onboarding.add_table(NAME)
    message = str(refused.value)
    assert "admin/databases.py" in message and database in message and "stored_as" in message
    assert all(f'"{stored_as}"' in message for stored_as in FORMATS)
    assert not (project / FILE).exists()


@pytest.mark.parametrize(("dev", "prod"), [("PARQUET", None), (None, "PARQUET")],
                         ids=["in DEV alone", "in PROD alone"])
def test_a_format_given_in_one_database_alone_leaves_the_others_new_tables_orc(
        project: Path, dev: str | None, prod: str | None) -> None:
    choose(project, dev=dev, prod=prod)
    onboarding.add_table(NAME)
    check_line(stored_as_line(project, FILE), dev or "ORC")
    onboarding.add_table("mart_prod.runs")
    check_line(stored_as_line(project, "tables/mart_prod/runs.py"), prod or "ORC")


def test_your_own_code_can_read_the_format_chosen_for_each_database(project: Path) -> None:
    choose(project, dev="PARQUET", prod="ORC")
    assert database_settings("mart_dev")["stored_as"] == "PARQUET"
    assert database_settings("mart_prod")["stored_as"] == "ORC"


# --- The file of each new table ---------------------------------------------------------------


@pytest.mark.parametrize(("chosen", "written"),
                         [(None, "ORC"), ("ORC", "ORC"), ("PARQUET", "PARQUET")])
def test_add_table_writes_the_dev_format_in_the_new_file(
        project: Path, chosen: str | None, written: str) -> None:
    choose(project, dev=chosen, prod=chosen)
    onboarding.add_table(NAME)
    check_line(stored_as_line(project, FILE), written)


def test_add_table_writes_prods_format_for_a_table_of_the_prod_database(project: Path) -> None:
    choose(project, dev="ORC", prod="PARQUET")
    onboarding.add_table("mart_prod.runs")
    check_line(stored_as_line(project, "tables/mart_prod/runs.py"), "PARQUET")


@pytest.mark.parametrize("call", [
    '    "<DB>.<TABLE>",\n    columns={"id": "bigint"},\n    # stored_as= is yours to choose\n'
    '    location="/data/x",\n',
    '"<DB>.<TABLE>", columns={"né": "bigint"}, location="/data/x"',
], ids=["a comment names it", "on one line"])
def test_add_table_adds_the_format_to_a_template_of_yours_without_it(
        project: Path, call: str) -> None:
    choose(project, dev="PARQUET", prod="PARQUET")
    (project / "admin/templates/saved_table.py").write_text(
        "from sqlglot_composer.saved_tables import SavedTable\n\n"
        f"<TABLE> = SavedTable({chr(10) if call.startswith(' ') else ''}{call})\n",
        encoding="utf-8")
    onboarding.add_table(NAME)
    check_line(stored_as_line(project, FILE), "PARQUET")
    assert Project(project).table(NAME)._stored_as == "PARQUET"


def test_add_table_leaves_a_template_of_yours_with_no_location_as_it_is(project: Path) -> None:
    """A table that gives stored_as= and no location= is refused."""
    (project / "admin/templates/saved_table.py").write_text(
        "from sqlglot_composer.saved_tables import SavedTable\n\n"
        '<TABLE> = SavedTable("<DB>.<TABLE>", columns={"id": "bigint"})\n', encoding="utf-8")
    onboarding.add_table(NAME)
    assert "stored_as" not in (project / FILE).read_text(encoding="utf-8")


@pytest.mark.parametrize("own", FORMATS)
def test_add_table_keeps_the_format_your_template_gives(project: Path, own: str) -> None:
    choose(project, dev=OTHER[own], prod=OTHER[own])
    template = project / "admin/templates/saved_table.py"
    template.write_text(template.read_text(encoding="utf-8").replace("<STORED_AS>", own),
                        encoding="utf-8")
    onboarding.add_table(NAME)
    assert stored_as_line(project, FILE).startswith(f'stored_as="{own}",')


@pytest.mark.parametrize(("chosen", "written"),
                         [(None, "ORC"), ("ORC", "ORC"), ("PARQUET", "PARQUET")])
def test_a_converted_query_takes_the_dev_format(
        project: Path, chosen: str | None, written: str) -> None:
    choose(project, dev=chosen, prod=chosen)
    onboarding.convert("runs", RUNS, query=example_database.query)
    check_line(stored_as_line(project, FILE), written)
    hive = (project / FILE).with_suffix(".hql").read_text(encoding="utf-8")
    assert f"STORED AS {written}\n" in hive


def script(storage: str) -> str:
    return (f"CREATE TABLE reports.runs (run_id BIGINT, job_id BIGINT) {storage};\n"
            f"INSERT OVERWRITE TABLE reports.runs {RUNS};")


def convert_script(storage: str) -> None:
    onboarding.convert("daily", script(storage), query=example_database.query,
                       rename={"reports.runs": "runs"})


@pytest.mark.parametrize("as_shown", [False, True], ids=["by name", "by its INPUTFORMAT"])
@pytest.mark.parametrize("own", FORMATS)
def test_a_scripts_own_format_wins_over_the_setting(
        project: Path, own: str, as_shown: bool) -> None:
    choose(project, dev=OTHER[own], prod=OTHER[own])
    # SHOW CREATE TABLE prints the class that reads the format in place of its name.
    said = f"INPUTFORMAT '{INPUT_FORMATS[own]}' OUTPUTFORMAT 'x'" if as_shown else own
    convert_script(f"STORED AS {said}")
    check_line(stored_as_line(project, FILE), own)


@pytest.mark.parametrize("comment", [
    "/* the team's */ COMMENT 'was STORED AS ORC'", "/* was STORED AS ORC */",
    "-- the team's, was STORED AS ORC\n"])
def test_a_format_only_named_in_a_comment_isnt_the_scripts(
        project: Path, capsys: pytest.CaptureFixture[str], comment: str) -> None:
    choose(project, dev="PARQUET", prod="PARQUET")
    capsys.readouterr()
    convert_script(f"{comment} STORED AS TEXTFILE")
    check_line(stored_as_line(project, FILE), "PARQUET")
    assert "your Hive says STORED AS TEXTFILE" in capsys.readouterr().out


def test_a_create_with_no_insert_takes_the_dev_format(project: Path) -> None:
    choose(project, dev="PARQUET", prod="PARQUET")
    onboarding.convert("daily", "CREATE TABLE reports.runs (run_id BIGINT);",
                       query=example_database.query, rename={"reports.runs": "runs"})
    check_line(stored_as_line(project, FILE), "PARQUET")


@pytest.mark.parametrize("chosen", FORMATS)
@pytest.mark.parametrize("own", ["TEXTFILE", "AVRO"])
def test_a_scripts_format_that_cannot_be_written_becomes_the_settings_and_is_reported(
        project: Path, capsys: pytest.CaptureFixture[str], own: str, chosen: str) -> None:
    choose(project, dev=chosen, prod=chosen)
    capsys.readouterr()
    convert_script(f"STORED AS {own}")
    check_line(stored_as_line(project, FILE), chosen)
    said = [line for line in capsys.readouterr().out.splitlines() if own in line]
    assert any(NAME in line and chosen in line for line in said)


def test_a_workbooks_tables_take_the_dev_format(project: Path) -> None:
    choose(project, dev="PARQUET", prod="PARQUET")
    file = "03_power_query.xlsx"
    (project / "admin" / file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())
    onboarding.convert_workbook(file, database="ops")
    for name in ("ok_runs", "ok_by_job"):
        check_line(stored_as_line(project, f"tables/mart_dev/{name}.py"), "PARQUET")


def test_a_table_drawn_in_sql_builder_takes_the_dev_format(project: Path) -> None:
    choose(project, dev="PARQUET", prod="PARQUET")
    drawn = run_work(builder.step_drawn("pick"))
    (project / "admin/drawing.xlsx").write_bytes(drawn.workbook)
    onboarding.convert_workbook("drawing.xlsx", database="ops")
    check_line(stored_as_line(project, "tables/mart_dev/result.py"), "PARQUET")


# --- Both formats through each action ---------------------------------------------------------


@pytest.fixture(params=FORMATS)
def stored_as(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture
def runs(project: Path, stored_as: str) -> SavedTable:
    """mart_dev.runs, converted under DEV's setting. PROD's is the other format."""
    choose(project, dev=stored_as, prod=OTHER[stored_as])
    onboarding.convert("runs", RUNS, query=example_database.query)
    return Project(project).table(NAME)


def creates(sent: list[str]) -> list[str]:
    return [hive for hive in sent if hive.startswith("CREATE")]


def test_create_makes_the_table_in_the_chosen_format(runs: SavedTable, stored_as: str) -> None:
    sent: list[str] = []
    runs.create(sent.append)
    [create] = creates(sent)
    assert create == ("CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.runs (\n"
                      "  run_id BIGINT,\n  job_id BIGINT\n)\n"
                      f"STORED AS {stored_as}\n"
                      "LOCATION '/data/team/dev/mart_dev.db/runs'")


def test_write_after_create_saves_the_rows_and_makes_no_other_table(
        runs: SavedTable, stored_as: str) -> None:
    sent: list[str] = []
    runs.create(sent.append)
    runs.write(sent.append)
    assert f"STORED AS {stored_as}\n" in sent[0]
    assert [hive.split("\n")[0] for hive in sent[1:]] == [f"INSERT OVERWRITE TABLE {NAME}"]


def test_export_writes_the_create_in_the_chosen_format(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    exported = (project / FILE).with_suffix(".hql")
    exported.unlink()
    runs.export()
    assert f"STORED AS {stored_as}\n" in exported.read_text(encoding="utf-8")


def test_compare_passes_for_a_table_in_the_chosen_format(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    query, _ = recording_query({NAME: "SELECT c.run_id, c.job_id FROM ops.job_runs c"})
    onboarding.compare(runs, query=query)
    report = (project / "tables/mart_dev/runs.compare.md").read_text(encoding="utf-8")
    assert "## Every row\n\nPassed:" in report
    check_line(stored_as_line(project, FILE), stored_as)


def test_a_promoted_table_keeps_its_dev_files_format_whatever_prods_setting(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    runs.promote()
    check_line(stored_as_line(project, "tables/mart_prod/runs.py"), stored_as)
    prod = Project(project).table("mart_prod.runs")
    sent: list[str] = []
    prod.create(sent.append)
    [create] = creates(sent)
    assert "mart_prod.runs" in create and f"STORED AS {stored_as}\n" in create


def test_a_promoted_table_keeps_its_format_when_dev_alone_gives_one(
        project: Path, stored_as: str) -> None:
    choose(project, dev=stored_as)
    onboarding.convert("runs", RUNS, query=example_database.query)
    Project(project).table(NAME).promote()
    check_line(stored_as_line(project, "tables/mart_prod/runs.py"), stored_as)


# Taking a column out of a Parquet table is tests/test_change_column.py's
# test_removing_a_column_warns_about_text_and_replaces_only_the_data_columns.
def test_a_column_added_by_change_column_keeps_the_format(
        chain: Project, stored_as: str) -> None:
    line = f'stored_as="{stored_as}",  # or "{OTHER[stored_as]}"'
    for name in column_changes.CHAIN:
        path = chain.root / f"tables/{name.replace('.', '/')}.py"
        text = re.sub(r"(^    |(?<=, ))location=", f"\n    {line}\n    location=",
                      path.read_text(encoding="utf-8"), count=1, flags=re.MULTILINE)
        path.write_text(text, encoding="utf-8")
    sent: list[str] = []
    change = chain.change_column("status", "string", from_table=column_changes.FIRST,
                                 to=column_changes.FINAL)
    change.run(column_changes._query, sent.append, days=column_changes.DAYS)
    for name in column_changes.CHAIN:
        assert any(hive.startswith(f"ALTER TABLE {name} ADD COLUMNS") for hive in sent)
        assert stored_as_line(chain.root, f"tables/{name.replace('.', '/')}.py") == line
        create = chain.table(name).hive().split(";")[0]
        assert "status STRING" in create and f"STORED AS {stored_as}\n" in create


def test_change_column_refuses_to_take_a_column_out_of_a_table_whose_file_says_orc(
        project: Path) -> None:
    choose(project, dev="ORC", prod="ORC")
    onboarding.convert("runs", RUNS, query=example_database.query)
    check_line(stored_as_line(project, FILE), "ORC")
    before = (project / FILE).read_bytes()
    with pytest.raises(ValueError, match="stored as ORC"):
        Project(project).change_column("job_id", from_table=NAME, to=NAME,
                                                 remove=True)
    assert (project / FILE).read_bytes() == before


def test_an_upgraded_table_keeps_the_format_it_had(starter_at_8_13: Path,
                                                   stored_as: str) -> None:
    reference = starter_at_8_13 / "references/mart__daily_job_runs.py"
    text = reference.read_text(encoding="utf-8")
    assert "stored_as" not in text
    if stored_as == "PARQUET":
        given = '    stored_as="PARQUET",\n    location='
        reference.write_text(re.sub(r"^    location=", given, text, count=1,
                                    flags=re.MULTILINE), encoding="utf-8")
    test_upgrades._run_to_9(starter_at_8_13)
    with project_on_the_path(starter_at_8_13, test_upgrades.PROJECT_MODULES):
        table = Project(starter_at_8_13).table("mart.daily_job_runs")
        assert f"STORED AS {stored_as}\n" in table.hive()


# --- The format changed in the file after the table was created -------------------------------


def change_format_in_the_file(root: Path, to: str) -> None:
    path = root / FILE
    text = path.read_text(encoding="utf-8")
    changed = text.replace(f'stored_as="{OTHER[to]}"', f'stored_as="{to}"')
    assert changed != text
    path.write_text(changed, encoding="utf-8")


def check_says_both_formats(said: str, in_the_warehouse: str) -> None:
    """Some line names the table, its format in the warehouse and its file's."""
    assert any(NAME in line and all(each in line for each in FORMATS)
               and "warehouse" in line for line in said.splitlines()), said
    assert "gives back those days alone: run it for each day" in said, said
    assert re.search(rf"\b{in_the_warehouse}\b[^.]*\bwarehouse\b"
                     rf"|\bwarehouse\b[^.]*\b{in_the_warehouse}\b", said), said


def test_check_names_a_table_the_warehouse_holds_in_the_other_format(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    warehouse = StandIn(of_table(runs, stored_as=OTHER[stored_as]),
                        Project(project).table("ops.job_runs"))
    report = Project(project).check(warehouse)
    assert not report.ok
    check_says_both_formats(str(report), OTHER[stored_as])
    assert f'stored_as="{OTHER[stored_as]}"' in str(report)  # the line that puts it right
    assert all(hive.startswith("DESCRIBE") for hive in warehouse.sent)


def test_check_says_nothing_of_a_table_the_warehouse_holds_in_its_files_format(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    check_line(stored_as_line(project, FILE), stored_as)
    opened = Project(project)
    warehouse = StandIn(runs, opened.table("ops.job_runs"))
    assert "stored_as" not in str(opened.check(warehouse))
    assert f"DESCRIBE FORMATTED {NAME}" in warehouse.sent


def test_check_says_nothing_of_the_format_of_a_table_not_created_yet(
        project: Path, runs: SavedTable, stored_as: str) -> None:
    check_line(stored_as_line(project, FILE), stored_as)
    opened = Project(project)
    report = opened.check(StandIn(opened.table("ops.job_runs")))
    assert "stored_as" not in str(report) and "Table not found" not in str(report)


def create_and_read(root: Path, capsys: pytest.CaptureFixture[str],
                    execute: Callable[[str], None]) -> str:
    capsys.readouterr()
    Project(root).table(NAME).create(execute)
    return capsys.readouterr().out


def test_create_again_after_the_format_changed_says_the_warehouse_has_the_other(
        project: Path, runs: SavedTable, stored_as: str,
        capsys: pytest.CaptureFixture[str]) -> None:
    sent: list[str] = []
    runs.create(sent.append)
    change_format_in_the_file(project, OTHER[stored_as])
    # Each time, as the second CREATE ... IF NOT EXISTS leaves the table as the first made it.
    for _ in range(2):
        said = create_and_read(project, capsys, sent.append)
        check_says_both_formats(said, stored_as)
        assert f'stored_as="{stored_as}"' in said
        assert NEXT not in said  # writing the rows waits until the formats agree
    assert not re.search(r"\b(DROP|ALTER|INSERT)\b", "\n".join(sent))


def test_create_says_nothing_of_the_format_when_it_is_the_one_created(
        project: Path, runs: SavedTable, stored_as: str,
        capsys: pytest.CaptureFixture[str]) -> None:
    check_line(stored_as_line(project, FILE), stored_as)
    runs.create(lambda hive: None)
    said = create_and_read(project, capsys, lambda hive: None)
    assert OTHER[stored_as] not in said and NEXT in said


def test_create_says_how_to_compare_the_format_of_a_table_the_log_has_no_create_of(
        project: Path, runs: SavedTable, stored_as: str,
        capsys: pytest.CaptureFixture[str]) -> None:
    check_line(stored_as_line(project, FILE), stored_as)
    said = create_and_read(project, capsys, lambda hive: None)
    assert any("file format" in line and "project.check(query)" in line
               for line in said.splitlines())


def test_create_says_nothing_of_the_format_once_the_old_table_was_dropped(
        project: Path, runs: SavedTable, stored_as: str,
        capsys: pytest.CaptureFixture[str]) -> None:
    runs.create(lambda hive: None)
    runs.change(lambda hive: None, drop_table=True)
    change_format_in_the_file(project, OTHER[stored_as])
    assert not re.search(rf"\b{stored_as}\b",
                         create_and_read(project, capsys, lambda hive: None))


def test_create_says_nothing_of_the_format_of_a_create_the_warehouse_refused(
        project: Path, runs: SavedTable, stored_as: str,
        capsys: pytest.CaptureFixture[str]) -> None:
    def refuses(hive: str) -> None:
        raise RuntimeError("The warehouse is down.")

    with pytest.raises(RuntimeError, match="down"):
        runs.create(refuses)
    change_format_in_the_file(project, OTHER[stored_as])
    assert not re.search(rf"\b{stored_as}\b",
                         create_and_read(project, capsys, lambda hive: None))


# --- How to choose ----------------------------------------------------------------------------


def test_the_onboarding_notebook_says_how_to_choose_the_format(project: Path) -> None:
    text = "\n".join(text for kind, text in read_cells(project / "admin/onboarding.ipynb")
                     if kind == "markdown")
    said = [part for part in re.split(r"\n(?=- |\n)", text) if "stored_as" in part]
    assert any(all(word in part for word in FORMATS) for part in said)


def test_the_help_of_a_saved_table_says_how_to_choose_the_format() -> None:
    said = SavedTable.__doc__ or ""
    assert all(word in said for word in ("stored_as", *FORMATS, "admin/databases.py"))
