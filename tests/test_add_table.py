"""add_table in a Project on disk, from its folder or the onboarding notebook in admin/."""

from __future__ import annotations

import ast
import csv
import py_compile
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

from conftest import example_rows, project_on_the_path, unconnected_query
from sqlglot_composer import Project, check_table_reference
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.saved_tables import SavedTable, Table
from workflow_warehouse import Warehouse

SOURCE_FILE = "tables/ops/job_events.py"
SAVED_FILE = "tables/mart_dev/x.py"
TEMPLATE = "admin/templates/saved_table.py"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables",)):
        Project.start()
        yield tmp_path


def _warehouse() -> StandIn:
    events = Table("ops.job_events", columns={"event_id": "bigint", "minutes": "int",
                                            "dt": "string"}, partitioned_by=["dt"])
    return StandIn(events, partitions={"ops.job_events": ["dt=2026-09-24"]})


def _check_action(project: Path, table: str) -> None:
    with (project / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        actions = [row for row in csv.DictReader(log) if row["kind"] == "action"]
    assert actions[-1]["table"] == table
    assert "add_table" in actions[-1]["what"]


def test_a_source_in_the_project_matches_the_warehouses_columns_and_partitions(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    query = _warehouse()
    add_table("ops.job_events", query)

    assert "DESCRIBE ops.job_events" in query.sent
    assert "SHOW PARTITIONS ops.job_events" in query.sent
    assert "onboarding" not in (project / SOURCE_FILE).read_text(encoding="utf-8")
    source = Project(project).table("ops.job_events")
    assert isinstance(source, Table)
    assert not isinstance(source, SavedTable)
    assert str(check_table_reference(source, query=query)) == (
        "ops.job_events matches its Table reference.")


def test_adding_a_source_records_the_action_and_the_columns_in_the_lineage_state(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    add_table("ops.job_events", _warehouse())

    _check_action(project, "ops.job_events")
    state = project / "admin/lineage/lineage_state.csv"
    with state.open(encoding="utf-8", newline="") as rows:
        columns = {row["column"] for row in csv.DictReader(rows)
                   if row["table"] == "ops.job_events"}
    assert columns == {"event_id", "minutes", "dt"}


def test_after_overwrite_the_project_reads_the_new_source_in_the_same_session(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    add_table("ops.job_events", _warehouse())
    opened = Project(project)
    opened.table("ops.job_events")
    query = StandIn(Table("ops.job_events", columns={"event_code": "string"}))
    add_table("ops.job_events", query, overwrite={SOURCE_FILE: "overwrite"})

    source = opened.table("ops.job_events")
    assert str(check_table_reference(source, query=query)) == (
        "ops.job_events matches its Table reference.")


def test_overwriting_a_cached_source_records_its_new_column_type_in_lineage(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    add_table("ops.job_events", StandIn(Table("ops.job_events", columns={"id": "bigint"})))
    # Make Python reuse the old bytecode, as for a same-size write in the same second,
    # without depending on how fast this test runs.
    py_compile.compile(str(project / SOURCE_FILE), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    query = StandIn(Table("ops.job_events", columns={"id": "string"}))
    add_table("ops.job_events", query, overwrite={SOURCE_FILE: "overwrite"})

    state = project / "admin/lineage/lineage_state.csv"
    with state.open(encoding="utf-8", newline="") as rows:
        types = [row["type"].lower() for row in csv.DictReader(rows)
                 if row["table"] == "ops.job_events" and row["column"] == "id"]
    assert types == ["bigint", "string"]


def test_from_admin_a_saved_table_uses_the_projects_edited_template_leaving_logic_to_fill_in(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlglot_composer.onboarding import add_table

    monkeypatch.chdir(project / "admin")
    template = project / TEMPLATE
    with template.open("a", encoding="utf-8") as file:
        file.write("\n# Ask the reporting team about <DB>.<TABLE>.\n")

    add_table("mart_dev.x")

    text = (project / SAVED_FILE).read_text(encoding="utf-8")
    assert "# Ask the reporting team about mart_dev.x." in text
    assert "x = SavedTable(" in text and '"mart_dev.x"' in text
    assert "def write(" in text and "<SOURCE_TABLE>" in text
    assert "onboarding" not in text
    assert "<DB>.<TABLE>" in template.read_text(encoding="utf-8")
    _check_action(project, "mart_dev.x")


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_a_template_in_another_encoding_gives_a_file_python_reads(
        project: Path, encoding: str) -> None:
    from sqlglot_composer.onboarding import add_table

    template = project / TEMPLATE
    names_it = "# -*- coding: cp1252 -*-\n" if encoding == "cp1252" else ""
    text = f"{names_it}{template.read_text(encoding='utf-8')}\n# Ask Zo\u00e9.\n"
    template.write_bytes(text.encode(encoding))

    add_table("mart_dev.x")

    written = (project / SAVED_FILE).read_bytes().decode("utf-8")
    assert "# Ask Zo\u00e9." in written
    assert "coding:" not in written and not written.startswith("\ufeff")


def test_the_waiting_decision_lines_are_printed_with_the_file_to_edit(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from sqlglot_composer.onboarding import add_table

    with (project / TEMPLATE).open("a", encoding="utf-8") as template:
        template.write('\nPERIOD_END = "<last day>"\nREGION = <REGION>\n'
                       'COUNTRY = "UK"\nLABEL = "A <CODE> label"\nCHECK = low<CODE>high\n')

    add_table("mart_dev.x")

    printed_decisions = capsys.readouterr().out
    assert SAVED_FILE in printed_decisions
    assert "KIND" in printed_decisions and "PERIOD_END" in printed_decisions
    assert "Decision line REGION" in printed_decisions
    assert "REGION = <REGION>" in printed_decisions
    for answered in ("COUNTRY", "LABEL", "CHECK"):
        assert answered not in printed_decisions


def test_a_name_without_its_database_is_refused_before_writing(project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    with pytest.raises(ValueError, match="(?i)database"):
        add_table("x")

    assert list((project / "tables").rglob("*.py")) == [project / "tables/__init__.py"]


@pytest.mark.parametrize("name", ["write", "preview", "create"])
def test_a_saved_table_cannot_replace_a_name_in_the_template(
        project: Path, name: str) -> None:
    from sqlglot_composer.onboarding import add_table

    relative = f"tables/mart_dev/{name}.py"
    path = project / relative
    path.parent.mkdir()
    path.write_bytes(b"# My old table.\n")
    with pytest.raises(ValueError, match=name):
        add_table(f"mart_dev.{name}", overwrite={relative: "overwrite"})

    assert path.read_bytes() == b"# My old table.\n"
    assert not list((project / "admin/removed").rglob("*.py"))


@pytest.fixture
def existing_saved_file(project: Path) -> Path:
    file = project / SAVED_FILE
    file.parent.mkdir()
    file.write_bytes(b'"""My own description."""\r\n# Keep my edits.\r\n')
    return file


def test_an_existing_file_stops_with_its_overwrite_answer_and_keeps_the_file(
        project: Path, existing_saved_file: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    before = existing_saved_file.read_bytes()
    with pytest.raises(FileExistsError) as refused:
        add_table("mart_dev.x")

    assert existing_saved_file.read_bytes() == before
    assert not list((project / "admin/removed").rglob("*.py"))
    refusal_text = str(refused.value)
    answer = refusal_text[refusal_text.rindex("OVERWRITE = {"):]
    assert ast.literal_eval(answer.split("=", 1)[1].strip()) == {SAVED_FILE: "overwrite"}


def test_an_overwrite_answer_for_another_file_cannot_replace_a_source(project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    source = project / SOURCE_FILE
    source.parent.mkdir()
    source.write_text('"""My source."""\n', encoding="utf-8")
    before = source.read_bytes()

    with pytest.raises(ValueError, match=SAVED_FILE):
        add_table("ops.job_events", _warehouse(), overwrite={SAVED_FILE: "overwrite"})

    assert source.read_bytes() == before
    assert not list((project / "admin/removed").rglob("*.py"))


def test_keep_prints_waiting_decisions_without_changing_or_archiving_the_file(
        project: Path, existing_saved_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from sqlglot_composer.onboarding import add_table

    with existing_saved_file.open("a", encoding="utf-8") as file:
        file.write('REGION = "<which region>"\n')
    before = existing_saved_file.read_bytes()
    add_table("mart_dev.x", overwrite={SAVED_FILE: "keep"})

    printed_decisions = capsys.readouterr().out
    assert f"{SAVED_FILE}: its Decision line REGION" in printed_decisions
    assert existing_saved_file.read_bytes() == before
    assert not list((project / "admin/removed").rglob("*.py"))


def test_explicit_overwrite_archives_the_previous_file_byte_for_byte(
        project: Path, existing_saved_file: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    before = existing_saved_file.read_bytes()
    add_table("mart_dev.x", overwrite={SAVED_FILE: "overwrite"})

    assert "x = SavedTable(" in existing_saved_file.read_text(encoding="utf-8")
    archived = list((project / "admin/removed").rglob(SAVED_FILE))
    assert len(archived) == 1
    assert archived[0].read_bytes() == before
    _check_action(project, "mart_dev.x")


def test_a_saved_tables_location_is_in_the_dev_databases_own_folder(project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    (project / "admin/databases.py").write_text(
        'DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
        'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n',
        encoding="utf-8")

    add_table("mart_dev.x")

    text = (project / SAVED_FILE).read_text(encoding="utf-8")
    assert 'location="/data/team/dev/mart_dev.db/x"' in text
    assert "<LOCATION>" not in text


def test_a_saved_table_keeps_the_location_to_fill_in_while_dev_has_no_location_root(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    add_table("mart_dev.x")

    assert "<LOCATION>" in (project / SAVED_FILE).read_text(encoding="utf-8")


@pytest.mark.parametrize("columns, said", [
    ({"alert_id": "bigint", "severity": "string"}, "alert_id"),
    ({"severity": "string", "minutes": "int"}, " no "),
], ids=["one found", "none found"])
def test_a_source_says_in_one_line_which_column_looks_like_the_key(
        project: Path, capsys: pytest.CaptureFixture[str], columns: dict[str, str], said: str
) -> None:
    from sqlglot_composer.onboarding import add_table

    # Whatever it asks of the rows, each of the two has an id and a severity of its own.
    rows = pd.DataFrame({"rows_read": [2], "alert_id": [2]})
    add_table("ops.run_alerts", StandIn(Table("ops.run_alerts", columns=columns), rows=rows))

    [line] = [line for line in capsys.readouterr().out.splitlines()
              if "ops.run_alerts" in line and "Key" in line]
    assert said in line.lower()


def test_a_name_python_keeps_for_itself_is_refused_before_writing(project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    with pytest.raises(ValueError, match="class"):
        add_table("class.jobs", _warehouse())

    assert list((project / "tables").rglob("*.py")) == [project / "tables/__init__.py"]


@pytest.mark.parametrize("name", ["ops.2024_runs", "raw.global"])
def test_a_source_python_cannot_import_is_refused_with_a_view_to_make(
        project: Path, name: str) -> None:
    # The table is someone else's, so its own name can't be changed.
    from sqlglot_composer.onboarding import add_table

    source = StandIn(Table(name, columns={"job_id": "bigint", "minutes": "int"}))
    with pytest.raises(ValueError, match=name) as refused:
        add_table(name, source)

    said = " ".join(str(refused.value).split())
    assert " view" in said
    assert "Start each part with a letter" not in said
    assert list((project / "tables").rglob("*.py")) == [project / "tables/__init__.py"]


def test_outside_a_project_it_is_refused_saying_so_and_writes_nothing(
        tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlglot_composer.onboarding import add_table

    outside = tmp_path_factory.mktemp("outside")
    monkeypatch.chdir(outside)

    with pytest.raises((FileNotFoundError, ValueError), match="Project"):
        add_table("ops.job_events", _warehouse())

    assert list(outside.iterdir()) == []


def test_a_project_not_connected_is_told_to_connect_and_no_file_is_left(project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    with pytest.raises(Exception, match="connect"):
        add_table("ops.job_events", unconnected_query(project))

    assert not (project / SOURCE_FILE).exists()


def test_the_template_filled_in_for_a_table_with_no_partitions_writes_and_previews(
        project: Path) -> None:
    from sqlglot_composer.onboarding import add_table

    (project / "admin/databases.py").write_text(
        'DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
        'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n',
        encoding="utf-8")
    warehouse = Warehouse()
    add_table("ops.jobs", warehouse.query)
    add_table("mart_dev.x")
    path = project / SAVED_FILE
    code = path.read_text(encoding="utf-8")
    for blank, value in (("<SOURCE_DB>", "ops"), ("<SOURCE_TABLE>", "jobs"),
                         ("<COLUMN>", "job_name"), ("<TYPE>", "string"),
                         ("<rebuilt or history>", "rebuilt")):
        code = code.replace(blank, value)
    path.write_text(code, encoding="utf-8")

    x = Project(project).table("mart_dev.x")
    assert isinstance(x, SavedTable)
    x.create(warehouse.execute)
    x.write(warehouse.execute)

    names = {"job_name": sorted(example_rows("jobs")["job_name"])}
    assert warehouse.rows_of("mart_dev.x").sort_values("job_name").to_dict("list") == names
    assert x.preview(warehouse.query).sort_values("job_name").to_dict("list") == names
    assert not any("x.py" in line for line in Project(project).check().lines)
