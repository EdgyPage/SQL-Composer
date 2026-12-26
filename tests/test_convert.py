"""Convert Hive in a Project from the onboarding notebook's folder (tickets 13 and 14)."""

from __future__ import annotations

import ast
import csv
import re
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

import pytest
from conftest import add_byte_order_mark, project_on_the_path, tree_state

import example_database
from sqlglot_composer import (
    AS, FROM, SELECT, Project, Statement, UncheckedStatement, compare_hive, onboarding,
    run_execute, run_log, statement, to_hive,
)
from sqlglot_composer import project as older_project
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.saved_tables import (
    SavedTable, Table, script_tag_answers, script_tag_function,
)

HIVE = "SELECT e.job_id, e.minutes FROM ops.job_events e WHERE e.minutes > 30;"
FIRST = "CREATE TABLE reports.delays AS " + HIVE
LAST = "SELECT d.job_id FROM reports.delays d WHERE d.minutes > 60;"
SLOW = "tables/mart_dev/slow"
STATE = "admin/lineage/lineage_state.csv"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables",)):
        Project.start()
        monkeypatch.chdir(tmp_path / "admin")
        Path("databases.py").write_text(
            'DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
            'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n',
            encoding="utf-8")
        yield tmp_path


def log_rows(root: Path) -> list[dict[str, str]]:
    with (root / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        return list(csv.DictReader(log))


def says_it_failed(row: dict[str, str], action: str) -> bool:
    """A failed send has a line of its own, "send: failed", which isn't the action's."""
    return (row["kind"] == "action" and row["what"].startswith(f"{action}:")
            and "failed" in row["what"])


def tree_but_the_log(root: Path) -> dict[str, str]:
    """Every file of the Project but admin/log.csv, which keeps what a refused action did."""
    state = tree_state(root)
    del state["admin/log.csv"]
    return state


@pytest.fixture
def warehouse() -> StandIn:
    return StandIn(Table("ops.job_events", columns={"job_id": "bigint", "minutes": "int"}))


def test_convert_writes_editable_logic_and_its_export_beside_it(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)

    assert "DESCRIBE ops.job_events" in warehouse.sent
    opened = Project(project)
    assert isinstance(opened.table("ops.job_events"), Table)
    slow = opened.table("mart_dev.slow")
    assert isinstance(slow, SavedTable)
    code = (project / f"{SLOW}.py").read_text(encoding="utf-8")
    assert ast.get_docstring(ast.parse(code))
    assert "KIND =" in code and "WRITE =" in code
    assert "statement(" in code and "WHERE(" in code
    assert "onboarding" not in code
    assert slow.logic.session_settings is None
    assert compare_hive(slow.logic.preview(), HIVE).ok
    assert "CREATE EXTERNAL TABLE" in slow.hive()
    exported = project / f"{SLOW}.hql"
    hive = exported.read_text(encoding="utf-8")
    assert "INSERT OVERWRITE TABLE mart_dev.slow" in hive
    assert "FROM ops.job_events" in hive and "minutes > 30" in hive
    slow.export()
    assert exported.read_text(encoding="utf-8") == hive


def test_a_column_named_logic_reaches_the_export_and_lineage_state(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", "SELECT job_id AS logic FROM ops.job_events", query=warehouse)

    assert "AS logic" in (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    with (project / STATE).open(encoding="utf-8", newline="") as state:
        columns = {(row["table"], row["column"]) for row in csv.DictReader(state)}
    assert ("mart_dev.slow", "logic") in columns


def test_export_of_an_existing_table_with_a_column_named_logic(project: Path) -> None:
    path = project / f"{SLOW}.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        'from sqlglot_composer import Statement, create_table\n'
        'from sqlglot_composer.saved_tables import SavedTable\n\n'
        'slow = SavedTable("mart_dev.slow", columns={"logic": "int"}, location="/dev/slow")\n\n'
        'def write() -> Statement:\n'
        '    return create_table(slow, may_exist=True)\n', encoding="utf-8")

    Project(project).table("mart_dev.slow").export()

    assert "logic INT" in path.with_suffix(".hql").read_text(encoding="utf-8")


def test_convert_keeps_the_original_and_writes_no_drawing_or_batch(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)

    assert (project / f"{SLOW}.original.hql").read_text(encoding="utf-8").strip() == HIVE
    obsolete = {"workflows", "batches", "finished", "batch.md", "written.json",
                "run_values.json", "references", "conversion"}
    assert obsolete.isdisjoint(path.name for path in project.rglob("*"))
    assert not list(project.rglob("*.drawing.json"))
    assert not list((project / "tables").rglob("*.ipynb"))


def test_a_script_writes_both_tables_and_records_both_in_the_log_and_lineage(
        project: Path, warehouse: StandIn) -> None:
    script = Path("delays.hql")
    script.write_text(FIRST + "\n" + LAST, encoding="utf-8")
    onboarding.convert("slow", file=script.name, query=warehouse)

    opened = Project(project)
    reads = [("delays_reports", "ops.job_events", FIRST),
             ("slow", "mart_dev.delays_reports", LAST)]
    for name, source, original_hive in reads:
        table = opened.table(f"mart_dev.{name}")
        assert isinstance(table, SavedTable)
        assert f"FROM {source}" in table.hive()
        exported = project / f"tables/mart_dev/{name}.hql"
        assert f"FROM {source}" in exported.read_text(encoding="utf-8")
        original = exported.with_suffix(".original.hql")
        assert original.read_text(encoding="utf-8").strip() == original_hive
    assert "DESCRIBE reports.delays" not in warehouse.sent
    with (project / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        actions = [row for row in csv.DictReader(log) if row["kind"] == "action"]
    converted = {row["table"] for row in actions if "convert" in row["what"]}
    assert converted >= {"mart_dev.delays_reports", "mart_dev.slow"}
    with (project / STATE).open(encoding="utf-8", newline="") as state:
        columns = {(row["table"], row["column"]) for row in csv.DictReader(state)}
    assert columns >= {("mart_dev.delays_reports", "minutes"), ("mart_dev.slow", "job_id")}


def test_the_original_final_query_can_run_after_its_staging_table_is_dropped(
        project: Path, warehouse: StandIn) -> None:
    script = ("CREATE TEMPORARY TABLE reports.recent_events AS " + HIVE + "\n"
              "SELECT r.job_id FROM reports.recent_events r;\n"
              "DROP TABLE reports.recent_events;")
    onboarding.convert("slow", script, query=warehouse)

    original = (project / f"{SLOW}.original.hql").read_text(encoding="utf-8")
    assert original.startswith("WITH ")
    assert "ops.job_events" in original and "minutes > 30" in original
    assert "reports.recent_events" not in original and "mart_dev" not in original
    assert original.strip().endswith(";")


def test_remove_archives_the_original_with_the_table(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)
    suffixes = ("py", "hql", "original.hql")
    paths = [project / f"{SLOW}.{suffix}" for suffix in suffixes]
    before = {path.name: path.read_bytes() for path in paths}

    Project(project).table("mart_dev.slow").remove()

    assert not any(path.exists() for path in paths)
    [archived] = (project / "admin/removed").rglob("slow.py")
    for name, content in before.items():
        assert (archived.parent / name).read_bytes() == content
    assert (project / "tables/ops/job_events.py").is_file()


def test_several_files_share_the_existing_source_without_a_connection(
        project: Path, warehouse: StandIn) -> None:
    onboarding.add_table("ops.job_events", warehouse)
    source = project / "tables/ops/job_events.py"
    before = source.read_bytes()
    Path("first.hql").write_text(FIRST.replace("ops.", ""), encoding="utf-8")
    Path("slow.hql").write_text(LAST, encoding="utf-8")

    onboarding.convert("reports", files=["slow.hql", "first.hql"], database="ops")

    opened = Project(project)
    assert "FROM ops.job_events" in opened.table("mart_dev.delays_reports").hive()
    assert "FROM mart_dev.delays_reports" in opened.table("mart_dev.slow").hive()
    assert source.read_bytes() == before


def test_a_missing_source_needs_query_and_leaves_the_project_unchanged(project: Path) -> None:
    before = tree_but_the_log(project)
    with pytest.raises(TypeError, match="query"):
        onboarding.convert("slow", HIVE)
    assert tree_but_the_log(project) == before


@pytest.mark.parametrize("name", ["ops.2024_runs", "raw.global"])
def test_a_source_python_cannot_import_is_refused_with_a_view_to_make(
        project: Path, name: str) -> None:
    # The table is someone else's, so its own name can't be changed.
    before = tree_but_the_log(project)
    source = StandIn(Table(name, columns={"job_id": "bigint", "minutes": "int"}))
    database, table = name.split(".")
    script = f"SELECT r.job_id FROM {database}.`{table}` r WHERE r.minutes > 30;"

    with pytest.raises(ValueError, match=name) as refused:
        onboarding.convert("slow", script, query=source)

    said = " ".join(str(refused.value).split())
    assert " view" in said
    assert "Start each part with a letter" not in said
    assert tree_but_the_log(project) == before


def test_a_rename_refusal_names_the_script_table_without_a_batch(project: Path) -> None:
    with pytest.raises(ValueError) as stopped:
        onboarding.convert("slow", HIVE, rename={"reports.unknown": "my_jobs"})

    message = str(stopped.value)
    assert "reports.unknown" in message and "rename=" in message
    assert "batch" not in message.lower()


def test_a_conflict_on_the_last_table_stops_every_write_and_lists_each_answer(
        project: Path, warehouse: StandIn) -> None:
    (project / "tables/mart_dev").mkdir()
    existing = [f"{SLOW}.{suffix}" for suffix in ("py", "hql", "original.hql")]
    for path in existing:
        (project / path).write_bytes(b"# My edits\r\n")
    before = tree_state(project)

    with pytest.raises(FileExistsError) as stopped:
        onboarding.convert("slow", FIRST + "\n" + LAST, query=warehouse)

    assert tree_state(project) == before
    message = str(stopped.value)
    block = message[message.rindex("OVERWRITE = {"):]
    answers = ast.literal_eval(block.split("=", 1)[1].strip())
    assert answers == dict.fromkeys(existing, "overwrite")


def test_keep_leaves_one_file_and_overwrite_archives_the_other_byte_for_byte(
        project: Path, warehouse: StandIn) -> None:
    (project / "tables/mart_dev").mkdir()
    kept = f"{SLOW}.hql"
    replaced = f"{SLOW}.original.hql"
    (project / kept).write_bytes(b"-- My notes\r\n")
    (project / replaced).write_bytes(b"-- An older original\r\n")
    answers = {kept: "keep", replaced: "overwrite"}

    onboarding.convert("slow", HIVE, query=warehouse, overwrite=answers)

    assert (project / kept).read_bytes() == b"-- My notes\r\n"
    removed = project / "admin/removed"
    assert not list(removed.rglob(kept))
    [old] = removed.rglob(replaced)
    assert old.read_bytes() == b"-- An older original\r\n"
    assert (project / replaced).read_text(encoding="utf-8").strip() == HIVE


def test_a_failed_lineage_recording_puts_the_files_and_archive_back_and_logs_the_failure(
        project: Path, warehouse: StandIn) -> None:
    onboarding.add_table("ops.job_events", warehouse)
    (project / "tables/mart_dev").mkdir()
    old = f"{SLOW}.py"
    (project / old).write_bytes(b"# My edits\r\n")
    (project / f"{SLOW}.compare.md").write_bytes(b"# Passed\r\n")
    (project / STATE).write_bytes(b"\xff")  # The Lineage CSV can no longer be read as UTF-8.
    before = tree_but_the_log(project)
    logged = log_rows(project)

    with pytest.raises(UnicodeDecodeError):
        onboarding.convert("slow", HIVE, overwrite={old: "overwrite"})

    assert tree_but_the_log(project) == before
    after = log_rows(project)
    assert after[:len(logged)] == logged
    assert says_it_failed(after[-1], "convert")


def test_the_preview_types_and_key_reach_the_file_after_a_join(project: Path) -> None:
    warehouse = StandIn(
        Table("ops.jobs", columns={"job_id": "bigint", "team": "string"}),
        Table("ops.events", columns={"job_id": "bigint", "minutes": "int", "dt": "string"},
              partitioned_by=["dt"]))
    hive = ("SELECT j.team, SUM(e.minutes) AS minutes FROM ops.jobs j "
            "JOIN ops.events e ON j.job_id=e.job_id WHERE e.dt='2026-09-24' GROUP BY j.team")

    onboarding.convert("slow", hive, query=warehouse)

    code = (project / f"{SLOW}.py").read_text(encoding="utf-8")
    assert 'key=["team"]' in code
    assert '"minutes": "bigint"' in code
    table = Project(project).table("mart_dev.slow")
    assert compare_hive(table.logic.preview(), hive).ok
    assert "minutes BIGINT" in table.hive()


def test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage(
        project: Path, warehouse: StandIn) -> None:
    create = ("CREATE TABLE reports.totals (job_id BIGINT, minutes INT) "
              "PARTITIONED BY (dt STRING) STORED AS PARQUET LOCATION '/production';")
    insert = ("INSERT INTO reports.totals PARTITION(dt='2026-09-24') "
              "SELECT job_id, minutes FROM ops.job_events;")
    script = "SET hive.exec.parallel=true;\n" + create + "\n" + insert
    onboarding.convert("daily", script, query=warehouse, rename={"reports.totals": "slow"})

    assert all(text.startswith("DESCRIBE ") for text in warehouse.sent)
    table = Project(project).table("mart_dev.slow")
    hive = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "CREATE EXTERNAL TABLE" in hive and "STORED AS PARQUET" in hive
    assert "/data/team/dev/mart_dev.db/slow" in hive and "/production" not in hive
    assert "PARTITIONED BY" in hive and "INSERT INTO mart_dev.slow" in hive
    assert hive.index("hive.exec.parallel") < hive.index("INSERT INTO")
    code = (project / f"{SLOW}.py").read_text(encoding="utf-8")
    assert "project.run_tables" not in code and "Scheduled run" in code
    assert "2026-09-24" in hive
    sent = []
    table.write(sent.append)
    assert "hive.exec.parallel" in sent[0] and "INSERT INTO" in sent[1]


def test_truncate_and_repeated_inserts_make_one_write_and_keep_the_originals(
        project: Path, warehouse: StandIn) -> None:
    first = "INSERT INTO reports.slow " + HIVE
    second = first.replace("> 30", "< 10")
    script = "TRUNCATE TABLE reports.slow;\n" + first + "\n" + second
    onboarding.convert("daily", script, query=warehouse)

    assert all(text.startswith("DESCRIBE ") for text in warehouse.sent)
    path = project / "tables/mart_dev/slow_reports.hql"
    hive = path.read_text(encoding="utf-8")
    assert "INSERT OVERWRITE TABLE mart_dev.slow_reports" in hive
    assert "UNION ALL" in hive and "TRUNCATE" not in hive
    original = path.with_suffix(".original.hql").read_text(encoding="utf-8")
    assert original.strip() == first + "\n" + second


def test_a_table_named_made_is_the_write_target_of_its_union(
        project: Path, warehouse: StandIn) -> None:
    hive = "SELECT job_id FROM ops.job_events UNION ALL SELECT job_id FROM ops.job_events"
    onboarding.convert("made", hive, query=warehouse)

    exported = (project / "tables/mart_dev/made.hql").read_text(encoding="utf-8")
    assert "INSERT OVERWRITE TABLE mart_dev.made" in exported
    assert "UNION ALL" in exported


def test_keeping_edited_python_exports_the_logic_as_kept(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)
    path = project / f"{SLOW}.py"
    edited = path.read_bytes().replace(b"30", b"45")
    path.write_bytes(edited)
    answers = {f"{SLOW}.py": "keep", f"{SLOW}.original.hql": "keep",
               f"{SLOW}.hql": "overwrite"}

    onboarding.convert("slow", HIVE, overwrite=answers)

    assert path.read_bytes() == edited
    assert "minutes > 45" in path.with_suffix(".hql").read_text(encoding="utf-8")
    assert not list((project / "admin/removed").rglob("slow.py"))


def test_a_history_write_without_a_proposal_waits_for_an_answer(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = ("CREATE TABLE reports.slow (job_id BIGINT);\n"
              "INSERT OVERWRITE TABLE reports.slow SELECT s.job_id FROM reports.slow s;")
    onboarding.convert("daily", script, rename={"reports.slow": "slow"})

    output = capsys.readouterr().out
    assert "Decision line WRITE" in output
    for choice in ("append", "replace_partition", "new_rows", "newest_version"):
        assert f'"{choice}"' in output
    assert "write()" in output
    opened = Project(project)
    assert any("Decision line WRITE" in line for line in opened.check().lines)
    opened.write_decision("mart_dev.slow", "WRITE", "new_rows")
    assert not any("Decision line WRITE" in line for line in opened.check().lines)


def test_keeping_every_file_still_names_the_decisions_to_answer(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)
    path = project / f"{SLOW}.py"
    path.write_bytes(path.read_bytes().replace(b'KIND = "rebuilt"', b'KIND = "<choose>"'))
    capsys.readouterr()
    before = tree_state(project)
    answers = {SLOW + end: "keep" for end in (".py", ".hql", ".original.hql")}

    onboarding.convert("slow", HIVE, overwrite=answers)

    assert f"{SLOW}.py: its Decision line KIND" in capsys.readouterr().out
    assert tree_state(project) == before


def test_a_whole_unchecked_query_names_the_type_its_functions_return(project: Path) -> None:
    onboarding.convert("slow", "SELECT 1 AS one")
    logic = Project(project).table("mart_dev.slow").logic

    assert logic.preview.__annotations__["return"] is type(logic.preview())
    code = (project / f"{SLOW}.py").read_text(encoding="utf-8")
    assert "def converted() -> UncheckedStatement:" in code


@pytest.mark.parametrize("answer, column", [(None, "sum_duration_mins"), ("mins", "mins")])
def test_the_reference_sheet_reads_a_columns_name_from_its_decision_line(
        project: Path, answer: str | None, column: str) -> None:
    onboarding.convert("slow", "SELECT job_id, SUM(duration_mins) FROM ops.job_runs "
                       "GROUP BY job_id", query=example_database.query)
    opened = Project(project)
    opened.write_decision("mart_dev.slow", "COLUMN_1_NAME", answer)

    report = opened.refresh_reference_sheet()

    assert "left out" not in repr(report)
    with (project / "tables/reference_sheet.csv").open(encoding="utf-8", newline="") as sheet:
        rows = [(row["column"], row["type"]) for row in csv.DictReader(sheet)
                if row["table"] == "mart_dev.slow"]
    assert rows == [("job_id", "bigint"), (column, "bigint")]


def test_a_guessed_type_waits_for_an_answer_and_the_table_imports(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", "SELECT local_label(1) AS label")

    output = capsys.readouterr().out
    opened = Project(project)
    assert isinstance(opened.table("mart_dev.slow"), SavedTable)
    pending = [line for line in opened.check().lines if "Decision line" in line]
    assert len(pending) == 2
    type_line, review = pending
    assert "label" in type_line and "type" in type_line and type_line in output
    assert '"bigint"' in type_line
    assert "Unchecked statement" in review and review in output
    assert "project.check()" in output
    assert 'project.table("mart_dev.slow").export()' in output
    opened.write_decision("mart_dev.slow", "COLUMN_1_TYPE", "bigint")
    assert [line for line in opened.check().lines if "Decision line" in line] == [review]
    opened.write_decision("mart_dev.slow", "REVIEWED", True)
    assert not any("Decision line" in line for line in opened.check().lines)


def _waiting_decision(opened: Project, printed: str, detail: str) -> str:
    """The Decision line convert and check() both point to in the table's file."""
    waiting = [line for line in opened.check().lines
               if f"{SLOW}.py" in line and "waits on you" in line and detail in line]
    assert len(waiting) == 1, printed
    assert waiting[0] in printed
    return waiting[0].split("Decision line ")[1].split()[0]


def test_script_tag_answers_at_import_keep_the_original_names_and_wait_for_the_run() -> None:
    def period_end() -> NoReturn:
        pytest.fail("The Run day is unknown while the table file is imported.")

    answers = script_tag_answers({
        "period-end": script_tag_function(period_end),
        "label": "",
        "cut-off": None,
    })

    assert answers == {"period-end": period_end, "label": "", "cut-off": '<PARM="cut-off"/>'}


def test_each_script_tag_waits_in_the_file_until_answered(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = ('SELECT e.job_id FROM ops.job_events e WHERE e.minutes > <PARM="MINUTES"/> '
            'AND e.job_id < <PARM="LIMIT_ID"/>;')
    onboarding.convert("slow", hive, query=warehouse)

    printed = capsys.readouterr().out
    opened = Project(project)
    assert isinstance(opened.table("mart_dev.slow"), SavedTable)
    assert _waiting_decision(opened, printed, "MINUTES") == "MINUTES"
    assert _waiting_decision(opened, printed, "LIMIT_ID") == "LIMIT_ID"
    opened.write_decision("mart_dev.slow", "MINUTES", "30")
    assert not any("Decision line MINUTES" in line for line in opened.check().lines)
    assert _waiting_decision(opened, printed, "LIMIT_ID") == "LIMIT_ID"
    opened.write_decision("mart_dev.slow", "LIMIT_ID", "100")

    with project_on_the_path(project, ("tables",)):
        assert not any("Decision line" in line for line in opened.check().lines)
        slow = opened.table("mart_dev.slow")
        assert compare_hive(slow.logic.preview(), "SELECT e.job_id FROM ops.job_events e "
                            "WHERE e.minutes > 30 AND e.job_id < 100").ok
        slow.export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "minutes > 30" in exported and "job_id < 100" in exported
    assert (project / f"{SLOW}.original.hql").read_text(encoding="utf-8").strip() == hive
    assert not list(project.rglob("run_values.json"))


PERIOD_END = """import datetime
from sqlglot_composer import today


def period_end() -> datetime.date:
    return today()


"""


def test_one_import_fills_bare_and_quoted_tags_on_each_run_day_and_with_an_override(
        project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    warehouse = StandIn(Table("ops.events", columns={"job_id": "bigint", "dt": "string",
                                                     "label": "string"}))
    hive = """SELECT e.job_id FROM ops.events e WHERE e.dt = <PARM="PERIOD_END"/>
              AND e.label = 'day-<PARM="LABEL"/>'"""
    onboarding.convert("slow", hive, query=warehouse)
    opened = Project(project)
    printed = capsys.readouterr().out
    assert _waiting_decision(opened, printed, "PERIOD_END") == "PERIOD_END"
    assert _waiting_decision(opened, printed, "LABEL") == "LABEL"
    assert '<PARM="PERIOD_END"/>' in printed and '<PARM="LABEL"/>' in printed
    assert "fixed values" in printed and "project.write_decision" in printed

    path = project / f"{SLOW}.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in PERIOD_END.splitlines():
        if line:
            assert f"# {line}" in lines
    tag_lines = []
    for number, line in enumerate(lines):
        if line.startswith(("PERIOD_END =", "LABEL =")):
            tag_lines.append(number)
            lines[number] = line.split()[0] + " = run_value(period_end)"
    assert len(tag_lines) == 2
    lines.insert(tag_lines[0], PERIOD_END)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    opened.new_scheduled_run("daily")
    monkeypatch.chdir(project / "scheduled_runs/daily")
    with project_on_the_path(project, ("tables",)):
        from tables.mart_dev.slow import slow

        def statements() -> dict[str, Statement]:
            return {"jobs": statement(SELECT(slow.job_id), FROM(slow))}

        assert not any("Decision line" in line for line in opened.check().lines)
        capsys.readouterr()
        for day, override, expected in [
            ("2026-09-23", None, "2026-09-23"),
            ("2026-09-24", None, "2026-09-24"),
            ("2026-09-24", {"period_end": "2026-09-30"}, "2026-09-30"),
        ]:
            with run_log().day(day):
                opened.build_run(statements, run_values=override)
            built = capsys.readouterr().out
            assert "INSERT OVERWRITE TABLE mart_dev.slow" in built
            assert f"dt = '{expected}'" in built and f"label = 'day-{expected}'" in built


def test_a_tag_and_unnamed_column_in_a_cte_reach_the_outer_query(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = """WITH totals AS (
                  SELECT e.job_id, SUM(e.minutes) FROM ops.job_events e
                  WHERE e.minutes > <PARM="cut-off"/> GROUP BY e.job_id
              )
              SELECT t.job_id, t._c1 FROM totals t"""
    onboarding.convert("slow", hive, query=warehouse)
    printed = capsys.readouterr().out
    opened = Project(project)
    tag = _waiting_decision(opened, printed, "cut-off")
    column = _waiting_decision(opened, printed, "sum_minutes")
    opened.write_decision("mart_dev.slow", tag, "10")
    opened.write_decision("mart_dev.slow", column, "duration")
    with project_on_the_path(project, ("tables",)):
        opened.table("mart_dev.slow").export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "minutes > 10" in exported
    assert "duration BIGINT" in exported
    assert "AS duration" in exported and "t.duration" in exported
    assert "sum_minutes" not in exported


def test_readers_use_the_source_tables_proposal_then_its_answer(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = """CREATE TABLE mart.run_counts AS
              SELECT job_id, COUNT(minutes) FROM ops.job_events GROUP BY job_id;
              SELECT c.job_id, c._c1 FROM mart.run_counts c WHERE c._c1 > 1;"""
    onboarding.convert("slow", hive, query=warehouse)
    opened = Project(project)
    printed = capsys.readouterr().out
    decisions = [line for line in opened.check().lines if "count_minutes" in line]
    assert len(decisions) == 1 and decisions[0] in printed
    assert "run_counts_mart.py" in decisions[0]
    proposed = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "count_minutes BIGINT" in proposed and "c.count_minutes > 1" in proposed
    answer = decisions[0].split("Decision line ")[1].split()[0]
    opened.write_decision("mart_dev.run_counts_mart", answer, "runs")
    with project_on_the_path(project, ("tables",)):
        opened.table("mart_dev.slow").export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "runs BIGINT" in exported and exported.count("c.runs") == 2
    assert "count_minutes" not in exported and "_c1" not in exported


def test_unqualified_read_of_a_cte_uses_the_answer(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = """WITH totals AS (
                  SELECT job_id, SUM(minutes) FROM ops.job_events GROUP BY job_id
              )
              SELECT _c1 FROM totals WHERE _c1 > 1"""
    onboarding.convert("slow", hive, query=warehouse)
    opened = Project(project)
    name = _waiting_decision(opened, capsys.readouterr().out, "sum_minutes")
    opened.write_decision("mart_dev.slow", name, "duration")
    with project_on_the_path(project, ("tables",)):
        opened.table("mart_dev.slow").export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "duration BIGINT" in exported and "AS duration" in exported
    assert "totals.duration > 1" in exported and "_c1" not in exported


@pytest.mark.parametrize("items, proposed, answered", [
    ("job_id, x + 1", ["job_id", "x"], ["job_id", "next_x"]),
    ("x + 1, job_id", ["x", "job_id"], ["next_x", "job_id"]),
])
def test_unchecked_query_keeps_unnamed_columns_in_place(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str],
        items: str, proposed: list[str], answered: list[str]) -> None:
    hive = f"SELECT {items} FROM ops.job_events LATERAL VIEW explode(array(1, 2)) t AS x"
    onboarding.convert("slow", hive, query=warehouse)
    opened = Project(project)
    printed = capsys.readouterr().out
    _waiting_decision(opened, printed, "Unchecked statement")
    name = _waiting_decision(opened, printed, "x + 1")
    assert list(opened.table("mart_dev.slow")._columns) == proposed
    opened.write_decision("mart_dev.slow", name, "next_x")
    with project_on_the_path(project, ("tables",)):
        slow = opened.table("mart_dev.slow")
        assert isinstance(slow.logic.preview(), UncheckedStatement)
        assert list(slow._columns) == answered
        slow.export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "next_x" in exported and "LATERAL VIEW" in exported
    assert (project / f"{SLOW}.original.hql").read_text(encoding="utf-8").strip() == hive + ";"


def test_one_unreadable_select_after_settings_still_has_a_target(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hive = "SELECT job_id FROM ops.job_events WHERE ("
    onboarding.convert("slow", "SET hive.exec.parallel=true;\n" + hive)
    opened = Project(project)
    printed = capsys.readouterr().out
    _waiting_decision(opened, printed, "Unchecked statement")
    _waiting_decision(opened, printed, "COLUMNS")
    slow = opened.table("mart_dev.slow")
    assert to_hive(slow.logic.preview()) == hive
    opened.write_decision("mart_dev.slow", "COLUMNS", {"job_id": "bigint"})
    with project_on_the_path(project, ("tables",)):
        opened.table("mart_dev.slow").export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert exported.index("hive.exec.parallel") < exported.index("INSERT OVERWRITE")


def test_a_tag_only_in_a_setting_waits_for_an_answer(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", 'SET hive.exec.parallel=<PARM="PARALLEL"/>;\n' + HIVE,
                       query=warehouse)
    opened = Project(project)
    name = _waiting_decision(opened, capsys.readouterr().out, "Script tag")
    opened.write_decision("mart_dev.slow", name, "true")
    with project_on_the_path(project, ("tables",)):
        sent = []
        opened.table("mart_dev.slow").write(sent.append)
    assert "hive.exec.parallel=true" in sent[0].replace(" ", "")


def test_a_kept_query_reads_each_run_day_after_an_apostrophe_in_its_comment(
        project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # sqlglot writes the -- comment as /* the day's failed */ in the Hive kept.
    warehouse = StandIn(Table("ops.job_runs", columns={
        "job_id": "bigint", "tags": "array<string>", "status": "string", "dt": "date"}))
    onboarding.convert("slow", """INSERT OVERWRITE TABLE mart.late
SELECT -- the day's failed
  job_id, tag FROM ops.job_runs LATERAL VIEW explode(tags) t AS tag
WHERE dt = CURRENT_DATE AND status = 'FAILED';""", query=warehouse,
                       rename={"mart.late": "slow"})
    opened = Project(project)
    _waiting_decision(opened, capsys.readouterr().out, "Unchecked statement")
    opened.write_decision("mart_dev.slow", "REVIEWED", "The query is as the script has it.")
    opened.new_scheduled_run("daily")
    monkeypatch.chdir(project / "scheduled_runs/daily")
    sent: list[str] = []
    with project_on_the_path(project, ("tables",)):
        slow = opened.table("mart_dev.slow")
        assert "/* the day's failed */" in to_hive(slow.logic.write())
        for day in ["2026-09-23", "2026-09-24"]:
            with run_log().day(day):
                slow.write(sent.append)

    assert ["CURRENT_DATE" in hive for hive in sent] == [False, False]
    assert ["DATE '2026-09-23'" in sent[0], "DATE '2026-09-24'" in sent[1]] == [True, True]


def test_a_set_value_holding_two_dashes_in_quotes_is_kept_whole(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("slow", "SET hivevar:label='late -- check';\nSELECT job_id, "
                       "${hivevar:label} AS label FROM ops.job_events;", query=warehouse)

    assert "SET hivevar:label='late -- check';" in (project / f"{SLOW}.hql").read_text(
        encoding="utf-8")


def test_a_variable_only_named_in_a_comment_stops_no_write(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    onboarding.convert("slow", "SELECT job_id -- AND dt = '${hivevar:old_day}'\n"
                       "FROM ops.job_events LATERAL VIEW explode(array(1, 2)) t AS x",
                       query=warehouse)

    assert "no SET line in your script" not in capsys.readouterr().out
    with project_on_the_path(project, ("tables",)):
        logic = Project(project).table("mart_dev.slow").logic
        assert "old_day" in to_hive(logic.write())
        assert logic.hivevar_problems([logic.write()], None) == []


@pytest.mark.parametrize("tag", ['<PARM="PERIOD_END"/>', """'<PARM="PERIOD_END"/>'"""])
def test_one_tag_in_a_setting_partition_and_where_changes_with_the_day(
        project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        tag: str) -> None:
    warehouse = StandIn(Table("ops.events", columns={"job_id": "bigint", "dt": "string"}))
    hive = f"""SET hivevar:end_day={tag};
               CREATE TABLE reports.totals (job_id BIGINT) PARTITIONED BY (dt STRING);
               INSERT INTO reports.totals PARTITION(dt={tag})
               SELECT job_id FROM ops.events WHERE dt = {tag};"""
    onboarding.convert("daily", hive, query=warehouse, rename={"reports.totals": "slow"})
    opened = Project(project)
    name = _waiting_decision(opened, capsys.readouterr().out, "Script tag")
    path = project / f"{SLOW}.py"
    source = path.read_text(encoding="utf-8")
    answer = PERIOD_END + f"{name} = run_value(period_end)"
    path.write_text(source.replace(f"{name} = None", answer), encoding="utf-8")
    opened.new_scheduled_run("daily")
    monkeypatch.chdir(project / "scheduled_runs/daily")
    with project_on_the_path(project, ("tables",)):
        slow = opened.table("mart_dev.slow")
        for day in ["2026-09-23", "2026-09-24"]:
            with run_log().day(day):
                sent = []
                slow.write(sent.append)
            assert day in sent[0] and "end_day" in sent[0]
            assert sent[-1].count(day) == 2


def test_script_tag_decisions_leave_run_value_available_for_logic(
        project: Path, warehouse: StandIn) -> None:
    hive = 'SELECT job_id FROM ops.job_events WHERE minutes > <PARM="N"/>'
    onboarding.convert("slow", hive, query=warehouse)
    with project_on_the_path(project, ("tables",)):
        from tables.mart_dev.slow import run_value

        def threshold() -> int:
            return 1

        def plus(left: int, right: int) -> int:
            return left + right

        source = Project(project).table("ops.job_events")
        built = statement(SELECT(AS(run_value(threshold), "first"),
                                 AS(run_value(plus, 1, 2), "second")), FROM(source))
        assert "1 AS first" in to_hive(built) and "3 AS second" in to_hive(built)


def test_a_limit_tag_waits_in_an_unchecked_query(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = 'SELECT job_id FROM ops.job_events LIMIT <PARM="N"/>'
    onboarding.convert("slow", hive, query=warehouse)
    opened = Project(project)
    printed = capsys.readouterr().out
    _waiting_decision(opened, printed, "Unchecked statement")
    name = _waiting_decision(opened, printed, "Script tag")
    opened.write_decision("mart_dev.slow", name, "10")
    with project_on_the_path(project, ("tables",)):
        slow = opened.table("mart_dev.slow")
        assert isinstance(slow.logic.preview(), UncheckedStatement)
        assert "LIMIT 10" in to_hive(slow.logic.preview())
        slow.export()
    assert "LIMIT 10" in (project / f"{SLOW}.hql").read_text(encoding="utf-8")


def test_a_tag_used_both_bare_and_quoted_is_still_refused(
        project: Path, warehouse: StandIn) -> None:
    hive = """SELECT job_id FROM ops.job_events WHERE minutes > <PARM="N"/>
              AND job_id = '<PARM="N"/>'"""
    before = tree_but_the_log(project)
    with pytest.raises(ValueError, match="both bare and inside quotes"):
        onboarding.convert("slow", hive, query=warehouse)
    assert tree_but_the_log(project) == before


def test_an_unnamed_column_uses_its_proposal_then_the_answer_in_both_table_and_query(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str]) -> None:
    hive = "SELECT e.job_id, SUM(e.minutes) FROM ops.job_events e GROUP BY e.job_id;"
    onboarding.convert("slow", hive, query=warehouse)

    opened = Project(project)
    decision = _waiting_decision(opened, capsys.readouterr().out, "sum_minutes")
    proposed = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "sum_minutes BIGINT" in proposed and "AS sum_minutes" in proposed
    opened.write_decision("mart_dev.slow", decision, "total_minutes")

    with project_on_the_path(project, ("tables",)):
        assert not any(f"Decision line {decision} " in line for line in opened.check().lines)
        slow = opened.table("mart_dev.slow")
        assert compare_hive(slow.logic.preview(), "SELECT e.job_id, SUM(e.minutes) "
                            "AS total_minutes FROM ops.job_events e GROUP BY e.job_id").ok
        slow.export()
    exported = (project / f"{SLOW}.hql").read_text(encoding="utf-8")
    assert "total_minutes BIGINT" in exported and "AS total_minutes" in exported
    assert "sum_minutes" not in exported
    assert (project / f"{SLOW}.original.hql").read_text(encoding="utf-8").strip() == hive


@pytest.mark.parametrize("hive", [
    "SELECT job_id, x FROM ops.job_events LATERAL VIEW explode(array(1, 2)) t AS x",
    "SELECT job_id FROM ops.job_events WHERE (",
])
def test_hive_convert_cannot_read_stays_an_unchecked_statement_waiting_for_review(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str], hive: str
) -> None:
    onboarding.convert("slow", hive, query=warehouse)

    opened = Project(project)
    slow = opened.table("mart_dev.slow")
    preview = slow.logic.preview()
    assert isinstance(preview, UncheckedStatement)
    assert to_hive(preview).lower() == hive.lower()
    original = (project / f"{SLOW}.original.hql").read_text(encoding="utf-8")
    assert original.strip().rstrip(";") == hive
    _waiting_decision(opened, capsys.readouterr().out, "Unchecked statement")


def test_an_unreadable_query_exports_only_its_preview_until_its_columns_are_known(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hive = "SELECT job_id, minutes FROM ops.job_events WHERE ("
    onboarding.convert("slow", hive)
    opened = Project(project)
    printed = capsys.readouterr().out
    assert _waiting_decision(opened, printed, "COLUMNS") == "COLUMNS"
    slow = opened.table("mart_dev.slow")
    exported = project / f"{SLOW}.hql"
    preview = exported.read_text(encoding="utf-8")
    assert hive in preview and "CREATE" not in preview and "INSERT" not in preview
    assert "<fill in COLUMNS>" not in preview
    slow.export()
    assert exported.read_text(encoding="utf-8") == preview
    sent = []
    with pytest.raises(ValueError, match="COLUMNS"):
        slow.write(sent.append)
    assert not sent
    with pytest.raises(ValueError, match="COLUMNS"):
        slow.logic.create()
    assert "converted()" in printed and "write()" in printed
    assert "SELECT order" in printed
    path = project / f"{SLOW}.py"
    fixed = path.read_text(encoding="utf-8").replace("WHERE (", "WHERE (minutes > 0)")
    path.write_text(fixed, encoding="utf-8")
    opened.write_decision("mart_dev.slow", "COLUMNS", {"job_id": "bigint", "minutes": "int"})
    opened.write_decision("mart_dev.slow", "REVIEWED", True)
    with project_on_the_path(project, ("tables",)):
        repaired = opened.table("mart_dev.slow")
        assert to_hive(repaired.logic.preview()) == hive + "minutes > 0)"
        repaired.export()
    full = exported.read_text(encoding="utf-8")
    assert full.index("job_id BIGINT") < full.index("minutes INT")
    assert "WHERE (minutes > 0)" in full and "<fill in COLUMNS>" not in full


def test_create_without_rows_exports_an_empty_external_table(project: Path) -> None:
    onboarding.convert("daily", "CREATE TABLE reports.days (job_id BIGINT);")

    path = project / "tables/mart_dev/days_reports.hql"
    hive = path.read_text(encoding="utf-8")
    assert "CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.days_reports" in hive
    assert "INSERT" not in hive


@pytest.mark.parametrize("name", ["write", "rows"])
def test_a_name_used_by_the_logic_needs_a_different_table_name_before_any_writes(
        project: Path, warehouse: StandIn, name: str) -> None:
    before = tree_state(project)
    with pytest.raises(ValueError, match="rename="):
        onboarding.convert(name, HIVE, query=warehouse)
    assert tree_state(project) == before
    assert not warehouse.sent


# --- A Script tag still unanswered is never sent (ticket 40, ONB-1) ---------------------------

QUOTED_TAG = """SELECT e.job_id FROM ops.job_events e WHERE e.dt = '<PARM="DAY"/>'"""
BARE_TAG = QUOTED_TAG.replace("'", "")
PARTITION_TAG = """CREATE TABLE reports.slow (job_id BIGINT) PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE reports.slow PARTITION(dt='<PARM="DAY"/>')
SELECT e.job_id FROM ops.job_events e"""
SETTING_TAG = """SET hive.query.name=<PARM="DAY"/>;
SELECT e.job_id FROM ops.job_events e"""


@pytest.fixture
def dated_warehouse() -> StandIn:
    return StandIn(Table("ops.job_events", columns={"job_id": "bigint", "dt": "string"}))


def table_waiting_for_its_day(project: Path, warehouse: StandIn, hive: str) -> SavedTable:
    onboarding.convert("slow", hive, query=warehouse, rename=(
        {"reports.slow": "slow"} if "reports.slow" in hive else None))
    [waiting] = [line for line in (project / f"{SLOW}.py").read_text("utf-8").splitlines()
                 if line.startswith("DAY = None")]
    assert '<PARM="DAY"/>' in waiting
    table = Project(project).table("mart_dev.slow")
    assert isinstance(table, SavedTable)
    return table


@pytest.mark.parametrize("hive", [QUOTED_TAG, BARE_TAG, PARTITION_TAG, SETTING_TAG],
                         ids=["quoted", "bare", "partition", "setting"])
def test_a_write_with_an_unanswered_tag_is_refused_naming_its_line_and_sends_nothing(
        project: Path, dated_warehouse: StandIn, hive: str) -> None:
    table = table_waiting_for_its_day(project, dated_warehouse, hive)
    sent: list[str] = []

    with pytest.raises(ValueError) as stopped:
        table.write(sent.append)

    assert sent == []
    assert "DAY = None" in str(stopped.value) and "slow.py" in str(stopped.value)


def test_an_unanswered_tag_is_refused_naming_its_line_in_a_file_with_a_byte_order_mark(
        project: Path, dated_warehouse: StandIn) -> None:
    table = table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    add_byte_order_mark(project / f"{SLOW}.py")
    sent: list[str] = []

    with pytest.raises(ValueError, match="What happened") as stopped:
        table.write(sent.append)

    assert sent == []
    assert "DAY = None" in str(stopped.value) and "slow.py" in str(stopped.value)


def test_create_with_an_unanswered_tag_is_refused_naming_its_line_and_sends_nothing(
        project: Path, dated_warehouse: StandIn) -> None:
    table = table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    sent: list[str] = []

    with pytest.raises(ValueError) as stopped:
        table.create(sent.append)

    assert sent == []
    assert "DAY = None" in str(stopped.value) and "slow.py" in str(stopped.value)


def test_a_table_whose_write_is_refused_still_shows_its_tag_in_hive_preview_and_export(
        project: Path, dated_warehouse: StandIn) -> None:
    table = table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    with pytest.raises(ValueError, match="DAY = None"):
        table.write(pytest.fail)

    assert '<PARM="DAY"/>' in table.hive()
    table.preview(dated_warehouse)
    assert '<PARM="DAY"/>' in dated_warehouse.sent[-1]
    exported = project / f"{SLOW}.hql"
    exported.unlink()
    table.export()
    assert '<PARM="DAY"/>' in exported.read_text(encoding="utf-8")


def test_a_write_is_sent_once_its_tag_is_answered_after_the_refusal(
        project: Path, dated_warehouse: StandIn) -> None:
    table = table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    with pytest.raises(ValueError, match="DAY = None"):
        table.write(pytest.fail)
    opened = Project(project)
    opened.write_decision("mart_dev.slow", "DAY", "2026-09-24")
    sent: list[str] = []

    with project_on_the_path(project, ("tables",)):
        opened.table("mart_dev.slow").write(sent.append)

    [write] = sent
    assert "= '2026-09-24'" in write and "<PARM=" not in write


@pytest.mark.parametrize("named", [True, False], ids=["its own step", "a table read"])
def test_a_scheduled_run_with_an_unanswered_tag_fails_naming_its_line_and_sends_nothing(
        project: Path, dated_warehouse: StandIn, monkeypatch: pytest.MonkeyPatch, named: bool
) -> None:
    slow = table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    opened = Project(project)
    opened.new_scheduled_run("daily")
    monkeypatch.chdir(project / "scheduled_runs/daily")
    sent: list[str] = []

    def statements() -> dict[str, Statement]:
        if named:
            return {"save": slow.logic.write()}
        return {"jobs": statement(SELECT(slow.job_id), FROM(slow))}

    with run_log().day("2026-09-23"):
        opened.build_run(statements).run(sent.append, sent.append)

    assert sent == []
    with Path("run_log.csv").open(encoding="utf-8", newline="") as rows:
        [day] = csv.DictReader(rows)
    assert day["result"] == "failed"
    assert "DAY = None" in day["error"] and "slow.py" in day["error"]


def test_a_run_made_before_9_never_sends_an_unanswered_tag(
        project: Path, dated_warehouse: StandIn, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """A table made again waits for its answers: that night's run would have sent the tag as
    text, matched no row and left the table with none."""
    table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    monkeypatch.chdir(project)
    sent: list[str] = []
    slow = older_project.load("mart_dev.slow")
    run_execute(slow.create(), sent.append)
    assert len(sent) == 1  # Its Hive holds no tag.
    capsys.readouterr()

    written = slow.write()
    assert "Script tag DAY" in capsys.readouterr().out
    with pytest.raises(ValueError) as stopped:
        run_execute(written, sent.append)

    assert len(sent) == 1
    assert "DAY = None" in str(stopped.value) and "slow.py" in str(stopped.value)


@pytest.mark.parametrize("is_read", [True, False],
                         ids=["its_hive_holds_it", "nothing_reads_it"])
def test_run_tables_refuses_a_table_only_for_a_tag_its_hive_holds(
        project: Path, dated_warehouse: StandIn, monkeypatch: pytest.MonkeyPatch, is_read: bool
        ) -> None:
    table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    monkeypatch.chdir(project)
    file = project / f"{SLOW}.py"
    text = file.read_text(encoding="utf-8")
    [reads] = re.findall(r'equals\(e\.dt, tag_text\(TAGS\["DAY"\]\)\)', text)
    if not is_read:
        file.write_text(text.replace(reads, 'equals(e.dt, "2026-09-24")'), encoding="utf-8")
    sent: list[str] = []
    if not is_read:
        older_project.run_tables(tables=["mart_dev.slow"], execute=sent.append)
        assert "'2026-09-24'" in sent[-1]
        return
    with pytest.raises(ValueError, match="DAY = None"):
        older_project.run_tables(tables=["mart_dev.slow"], execute=sent.append)
    assert sent == []


def test_a_run_made_before_9_that_fills_the_tag_in_itself_goes_on(
        project: Path, dated_warehouse: StandIn, monkeypatch: pytest.MonkeyPatch) -> None:
    table_waiting_for_its_day(project, dated_warehouse, QUOTED_TAG)
    monkeypatch.chdir(project)
    hive = to_hive(older_project.load("mart_dev.slow").write())
    assert '<PARM="DAY"/>' in hive


# --- A refusal loses nothing but what the action itself wrote (ONB-2) -------------------------

TWO_SOURCES = """SELECT e.job_id, o.team FROM ops.job_events e
JOIN ops.owners o ON e.job_id = o.job_id"""
RUN_LOG = "scheduled_runs/daily/run_log.csv"


class BusyProject:
    """A warehouse that goes down at the second table, in a Project another process and the
    user are saving files in while it answers the first."""

    def __init__(self, root: Path, *tables: Table) -> None:
        self.root = root
        self.warehouse = StandIn(*tables)
        self.sent: list[str] = []
        self.saved = {RUN_LOG: "run_day,result\n2026-09-23,ok\n",
                      "scheduled_runs/daily/notes.txt": "late today\n",
                      "tables/ops/mine.py": "# A file I saved meanwhile.\n"}
        path = root / RUN_LOG
        path.parent.mkdir(parents=True)
        path.write_text("run_day,result\n", encoding="utf-8")

    def __call__(self, hive: str) -> object:
        if not self.sent:
            for relative, text in self.saved.items():
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
            with (self.root / "admin/log.csv").open("a", encoding="utf-8", newline="") as log:
                csv.writer(log).writerow(["2026-09-23T06:00:00", "action", "ops.other",
                                          "another process"])
        self.sent.append(hive)
        return self.warehouse(hive)

    def check_nothing_was_lost(self, action: str) -> None:
        for relative, text in self.saved.items():
            assert (self.root / relative).read_text(encoding="utf-8") == text
        rows = log_rows(self.root)
        assert "another process" in [row["what"] for row in rows]
        assert self.sent
        assert [row["what"] for row in rows if row["kind"] == "sent"] == self.sent
        assert says_it_failed(rows[-1], action)


def test_a_refused_add_table_keeps_the_log_and_every_file_it_didnt_write(
        project: Path) -> None:
    busy = BusyProject(project)

    with pytest.raises(Exception, match="job_events"):
        onboarding.add_table("ops.job_events", busy)

    busy.check_nothing_was_lost("add_table")
    assert not (project / "tables/ops/job_events.py").exists()


def test_a_refused_convert_takes_out_only_the_source_it_wrote(project: Path) -> None:
    busy = BusyProject(project, Table("ops.job_events", columns={"job_id": "bigint",
                                                                "minutes": "int"}))

    with pytest.raises(Exception, match="owners"):
        onboarding.convert("slow", TWO_SOURCES, query=busy)

    busy.check_nothing_was_lost("convert")
    assert not (project / "tables/ops/job_events.py").exists()
    assert not (project / f"{SLOW}.py").exists()


# --- One file for each Hive table, whatever its capitals (ONB-4) ------------------------------


def table_files(root: Path) -> set[str]:
    """Each table's file with its capitals as the disk keeps them."""
    return {path.relative_to(root).as_posix() for path in (root / "tables").rglob("*.py")
            if path.name != "__init__.py"}


def test_a_source_added_in_capitals_is_the_one_a_conversion_reads(
        project: Path, warehouse: StandIn) -> None:
    onboarding.add_table("OPS.Job_Events", warehouse)

    onboarding.convert("slow", HIVE)

    assert table_files(project) == {"tables/ops/job_events.py", f"{SLOW}.py"}
    assert "FROM ops.job_events" in Project(project).table("mart_dev.slow").hive()


def test_convert_names_its_table_in_small_letters(project: Path, warehouse: StandIn) -> None:
    onboarding.convert("Slow", HIVE, query=warehouse)

    assert f"{SLOW}.py" in table_files(project)
    assert "INSERT OVERWRITE TABLE mart_dev.slow\n" in (
        project / f"{SLOW}.hql").read_text(encoding="utf-8")


def test_a_rename_in_capitals_names_the_table_in_small_letters(
        project: Path, warehouse: StandIn) -> None:
    onboarding.convert("jobs", FIRST, query=warehouse, rename={"reports.delays": "My_Jobs"})

    assert "tables/mart_dev/my_jobs.py" in table_files(project)


def test_a_rename_may_name_the_dev_database_too(project: Path, warehouse: StandIn) -> None:
    onboarding.convert("jobs", FIRST, query=warehouse,
                       rename={"reports.delays": "mart_dev.my_jobs"})

    assert "tables/mart_dev/my_jobs.py" in table_files(project)


def test_a_rename_to_another_database_says_where_convert_writes(
        project: Path, warehouse: StandIn) -> None:
    with pytest.raises(ValueError, match="writes each table to your Dev Database, mart_dev"):
        onboarding.convert("jobs", FIRST, query=warehouse,
                           rename={"reports.delays": "team_prod.my_jobs"})


# --- Converting again takes every file the old logic made (ONB-5, ONB-8, ONB-9) ---------------

THREE_FILES = [f"{SLOW}.{suffix}" for suffix in ("py", "hql", "original.hql")]


@pytest.mark.parametrize("suffix", ["compare.md", "hivevars"])
def test_converting_again_archives_the_report_and_hivevars_of_the_old_logic(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture[str], suffix: str
) -> None:
    onboarding.convert("slow", HIVE, query=warehouse)
    old = project / f"{SLOW}.{suffix}"
    old.write_bytes(b"Of the old logic\r\n")
    capsys.readouterr()

    onboarding.convert("slow", HIVE.replace("30", "45"),
                       overwrite=dict.fromkeys(THREE_FILES, "overwrite"))

    assert not old.exists()
    [archived] = (project / "admin/removed").rglob(old.name)
    assert archived.read_bytes() == b"Of the old logic\r\n"
    [logic] = (project / "admin/removed").rglob("slow.py")
    assert archived.parent == logic.parent
    assert f"{SLOW}.{suffix}" in capsys.readouterr().out


def test_convert_writes_the_hivevars_that_export_would(
        project: Path, dated_warehouse: StandIn) -> None:
    onboarding.convert("slow", QUOTED_TAG, query=dated_warehouse)
    path = project / f"{SLOW}.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    [number] = [number for number, line in enumerate(lines) if line.startswith("DAY = None")]
    lines[number:number + 1] = ["from sqlglot_composer import hivevar",
                                'DAY = hivevar("DAY", default="2026-01-01")']
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    answers = dict.fromkeys(THREE_FILES, "keep") | {f"{SLOW}.hql": "overwrite"}

    with project_on_the_path(project, ("tables",)):
        onboarding.convert("slow", QUOTED_TAG, overwrite=answers)

        assert "${hivevar:DAY}" in path.with_suffix(".hql").read_text(encoding="utf-8")
        hivevars = path.with_suffix(".hivevars")
        assert hivevars.is_file()
        written = hivevars.read_bytes()
        assert b"2026-01-01" in written
        Project(project).table("mart_dev.slow").export()
        assert hivevars.read_bytes() == written


def test_a_file_with_a_byte_order_mark_converts_through_files(
        project: Path, warehouse: StandIn) -> None:
    Path("slow.hql").write_text(HIVE, encoding="utf-8-sig")

    onboarding.convert("slow", files=["slow.hql"], query=warehouse)

    slow = Project(project).table("mart_dev.slow")
    assert compare_hive(slow.logic.preview(), HIVE).ok


def test_check_names_a_converted_table_whose_columns_in_the_warehouse_are_others(
        project: Path, warehouse: StandIn) -> None:
    # A write goes in by place, so another order puts each value in the wrong column.
    onboarding.convert("slow", HIVE, query=warehouse)
    opened = Project(project)
    as_the_file = {"job_id": "bigint", "minutes": "int"}

    def says_other_columns(held: dict[str, str]) -> bool:
        query = StandIn(Table("ops.job_events", columns=as_the_file),
                        Table("mart_dev.slow", columns=held))
        said = [line for line in str(opened.check(query)).splitlines()
                if line.startswith("tables/mart_dev/slow.py")]
        return any("columns are in the order minutes and job_id" in line for line in said)

    assert says_other_columns({"minutes": "int", "job_id": "bigint"})
    assert not says_other_columns(as_the_file)
