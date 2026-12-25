"""A Scheduled run in a Project of 9, run from its folder as a scheduler runs it."""

from __future__ import annotations

import csv
import datetime
import re
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import example_database
import notebook_runner
import pandas as pd
import pytest
from conftest import ROOT, project_on_the_path, run_admin_notebook
from test_lineage_on_9 import make_table_reading

from sqlglot_composer import (
    AS, FROM, INSERT_INTO, SELECT, WHERE, PythonStep, Statement, UncheckedStatement, admin,
    days_between, equals, hivevar, notebooks, python_step,
    run_log, script_tag, set_admin_log, statement, today, today_in, unchecked_column,
    unchecked_hive,
)
from sqlglot_composer import project_log
from sqlglot_composer.project import Project
from sqlglot_composer.project_log import with_today
from sqlglot_composer.project_templates import CONNECT_PLACEHOLDER

JOB_RUNS = '''"""ops.job_runs - one row per run."""
from sqlglot_composer.saved_tables import Table

job_runs = Table(
    "ops.job_runs",
    columns={"run_id": "bigint", "job_id": "bigint", "status": "string",
             "duration_mins": "int", "avg_retry_secs": "double", "dt": "string"},
    partitioned_by=["dt"],
    key=["run_id"],
)
'''

SCHEDULED = '''# scheduled
import datetime

from sqlglot_composer import FROM, SELECT, WHERE, Statement, equals, run_value, statement, today
from tables.ops.job_runs import job_runs


def period_end() -> datetime.date:
    return today()


def statements() -> dict[str, Statement]:
    if today() == datetime.date(2026, 9, 22):
        raise RuntimeError("The source was late.")
    return {"runs": statement(SELECT(job_runs.run_id), FROM(job_runs),
                              WHERE(equals(job_runs.dt, run_value(period_end))))}
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Project]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    Project.start()
    source = tmp_path / "tables" / "ops"
    source.mkdir()
    (source / "job_runs.py").write_text(JOB_RUNS, encoding="utf-8")
    with project_on_the_path(tmp_path, ("tables", "warehouse", "building_blocks")):
        yield Project(tmp_path)


def _new_run(project: Project, name: str = "daily") -> Path:
    project.new_scheduled_run(name)
    return project.root / "scheduled_runs" / name / f"{name}.ipynb"


def _read_log(folder: Path) -> list[dict[str, str]]:
    with open(folder / "run_log.csv", encoding="utf-8", newline="") as rows:
        return list(csv.DictReader(rows))


def test_the_notebook_imports_a_tables_file_and_reruns_whole_days(project: Project) -> None:
    notebook = _new_run(project)
    code = "\n".join(notebook_runner.code_cells(notebook))
    assert any(line.startswith("from tables.") for line in code.splitlines())
    assert "days_between(" in code
    assert "for day in days:" in code
    assert "project.build_run(" in code
    assert "run_log()" in code
    text = "\n".join(source for _, source in notebooks.read_cells(notebook))
    for old in ["project.load(", "START_FROM", "run_values.json"]:
        assert old not in text
    assert not list(project.root.rglob("run_values.json"))


def test_missing_template_tells_the_user_how_to_restore_it(project: Project) -> None:
    (project.root / "admin" / "templates" / "scheduled_run.py").unlink()
    with pytest.raises(FileNotFoundError) as missing:
        project.new_scheduled_run("weekly")
    assert "`Project.start()`" in str(missing.value)
    assert "project.start()" not in str(missing.value)


def test_invalid_steps_point_to_the_scheduled_cell_and_imported_table(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    job_runs = project.table("ops.job_runs")

    def unnamed() -> list[Statement]:
        return [statement(SELECT(job_runs.run_id), FROM(job_runs),
                          WHERE(equals(job_runs.dt, "2026-09-24")))]

    def missing_return() -> None:
        pass

    for invalid in [unnamed, missing_return]:
        with pytest.raises((TypeError, ValueError)) as refused:
            project.build_run(invalid)
        message = str(refused.value)
        assert "Table notebook" not in message and "project.load" not in message
        assert "# scheduled" in message and "dict" in message


def test_the_loop_shows_the_fix_and_logs_only_what_happened(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> None:
        pass

    with run_log().day("2026-09-24"):
        project.build_run(statements)

    printed = capsys.readouterr().out
    assert "Usual fix:" in printed and "In # scheduled" in printed
    assert "return a dict" in printed
    error = _read_log(Path.cwd())[0]["error"]
    assert "statements() gave None" in error
    assert "\n" not in error and "Usual fix:" not in error


def _fill_in(notebook: Path, scheduled: str = SCHEDULED) -> None:
    """Fill in the connection, the Statements and the bounds of the Days cell."""
    for number, (kind, text) in enumerate(notebooks.read_cells(notebook), start=1):
        if kind != "code":
            continue
        filled = text.replace(CONNECT_PLACEHOLDER,
                              "import example_database\nconnect(example_database)")
        if text.startswith("# scheduled"):
            filled = scheduled
        if text.startswith("# Days"):
            filled = re.sub(r'(?m)^first_day = .*', 'first_day = "2026-09-22"', text)
            filled = re.sub(r'(?m)^last_day = .*', 'last_day = "2026-09-24"', filled)
        if filled != text:
            notebooks.write_cell_text(notebook, number, filled)


def test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    notebook = _new_run(project)
    _fill_in(notebook)
    monkeypatch.chdir(notebook.parent)
    namespace: dict[str, object] = {"__name__": "__main__"}
    for cell in notebook_runner.code_cells(notebook):
        notebook_runner.run_cell(cell, namespace)
    printed = capsys.readouterr().out
    assert str(namespace["days"]) in printed
    assert "The source was late." in printed
    assert 'days = ["2026-09-22"]' in printed
    assert "START_FROM" not in printed
    assert [(row["run_day"], row["result"], row["error_type"], row["error"])
            for row in _read_log(notebook.parent)] == [
        ("2026-09-22", "failed", "RuntimeError", "The source was late."),
        ("2026-09-23", "ok", "", ""),
        ("2026-09-24", "ok", "", ""),
    ]
    results = namespace["results"]
    first = results[datetime.date(2026, 9, 23)]["runs"]
    second = results[datetime.date(2026, 9, 24)]["runs"]
    assert first["run_id"].tolist() == [95, 96, 97, 98, 99]
    assert second["run_id"].tolist() == [101, 102, 103, 104]
    assert not list(project.root.rglob("run_values.json"))


def test_a_run_value_inside_statements_can_override_the_run_day(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    notebook = _new_run(project)
    _fill_in(notebook)
    monkeypatch.chdir(notebook.parent)
    namespace: dict[str, object] = {"__name__": "__main__"}
    for cell in notebook_runner.code_cells(notebook):
        if cell.startswith("# Days"):
            break
        notebook_runner.run_cell(cell, namespace)
    with run_log().day("2026-09-23"):
        built = project.build_run(namespace["statements"],
                                  run_values={"period_end": "2026-09-24"})
        results = built.run(example_database.query, example_database.execute)
    assert _read_log(notebook.parent)[0]["result"] == "ok"
    assert results["runs"]["run_id"].tolist() == [101, 102, 103, 104]


def test_the_admin_notebook_collates_the_runs_by_day_then_name(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    weekly = _new_run(project, "weekly")
    daily = _new_run(project)
    monkeypatch.chdir(weekly.parent)
    with run_log().day("2026-09-24"):
        raise RuntimeError("The source was late.")
    monkeypatch.chdir(daily.parent)
    log = run_log()
    for day in ["2026-09-24", "2026-09-23"]:
        with log.day(day):
            pass
    admin = project.root / "admin"
    run_admin_notebook(admin / "run_logs.ipynb")
    assert [(row["run_day"], row["scheduled_run"], row["result"], row["error"])
            for row in _read_log(admin)] == [
        ("2026-09-23", "daily", "ok", ""),
        ("2026-09-24", "daily", "ok", ""),
        ("2026-09-24", "weekly", "failed", "The source was late."),
    ]


RUN_HISTORY = '''"""mart_dev.run_history - the run ids saved each day."""
from sqlglot_composer import (
    FROM, INSERT_INTO, SELECT, WHERE, Statement, create_table, equals, run_value, statement,
    today,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_runs import job_runs

run_history = SavedTable(
    "mart_dev.run_history", columns={"run_id": "bigint", "dt": "string"},
    partitioned_by=["dt"], location="/data/your_team/mart_dev.db/run_history",
)
KIND = "history"
WRITE = "append"


def create() -> Statement:
    return create_table(run_history, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_runs.run_id, job_runs.dt), FROM(job_runs),
                     WHERE(equals(job_runs.dt, run_value(today))))


def write() -> Statement:
    return statement(INSERT_INTO(run_history), SELECT(job_runs.run_id, job_runs.dt),
                     FROM(job_runs), WHERE(equals(job_runs.dt, run_value(today))))
'''

ALL_RUNS = '''"""mart_dev.all_runs - one row per run."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
from tables.mart_dev.run_history import run_history

all_runs = SavedTable(
    "mart_dev.all_runs", columns={"run_id": "bigint"},
    location="/data/your_team/mart_dev.db/all_runs",
)
KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(all_runs, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(run_history.run_id), FROM(run_history, reads_all_partitions=True))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(all_runs), SELECT(run_history.run_id),
                     FROM(run_history, reads_all_partitions=True))
'''


def _make_run_history_file(project: Project, text: str = RUN_HISTORY) -> Path:
    file = project.root / "tables" / "mart_dev" / "run_history.py"
    file.parent.mkdir()
    file.write_text(text, encoding="utf-8")
    return file


@pytest.mark.parametrize(("hivevars", "expected"), [
    (None, "2026-09-24"),
    ({"PERIOD_END": ""}, "2026-09-24"),
    ({"PERIOD_END": "2026-09-23"}, "2026-09-23"),
])
def test_a_scheduled_write_sends_the_hivevar_default_or_the_value_given_by_name(
        project: Project, monkeypatch: pytest.MonkeyPatch,
        hivevars: dict[str, object] | None, expected: str) -> None:
    _make_run_history_file(project)
    job_runs = project.table("ops.job_runs")
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        end = hivevar("PERIOD_END", default="'2026-09-24'")
        return {"save": statement(INSERT_INTO(history), SELECT(job_runs.run_id, job_runs.dt),
                                  FROM(job_runs), WHERE(equals(job_runs.dt, script_tag(end))))}

    sent: list[str] = []
    with run_log().day("2026-09-22"):
        built = project.build_run(statements, hivevars=hivevars)
        built.run(example_database.query, sent.append)
    assert _read_log(Path.cwd())[0]["result"] == "ok"
    assert sent[-2] == f"SET hivevar:PERIOD_END={expected}"
    assert sent[-1].startswith("INSERT INTO mart_dev.run_history")
    assert sent[-1].endswith("job_runs.dt = '${hivevar:PERIOD_END}'")


def test_export_writes_the_hivevar_default_beside_the_hive_for_the_write_steps(
        project: Project) -> None:
    text = RUN_HISTORY.split("def write()")[0] + """
from sqlglot_composer import hivevar, script_tag


def write() -> Statement:
    end = hivevar("PERIOD_END", default="'2026-09-24'")
    return statement(INSERT_INTO(run_history), SELECT(job_runs.run_id, job_runs.dt),
                     FROM(job_runs), WHERE(equals(job_runs.dt, script_tag(end))))
"""
    file = _make_run_history_file(project, text)
    project.table("mart_dev.run_history").export()
    hive = file.with_suffix(".hql").read_text(encoding="utf-8")
    assert "job_runs.dt = '${hivevar:PERIOD_END}'" in hive
    lines = file.with_suffix(".hivevars").read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("--hivevar")] == [
        "--hivevar PERIOD_END=2026-09-24"]
    assert "run_history.hql is never run whole" in " ".join(lines)
    assert "write() steps" in " ".join(lines)


def test_a_python_step_with_no_rows_is_refused_before_anything_is_sent(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    _make_run_history_file(project)
    history = project.table("mart_dev.run_history")
    runs = project.table("ops.job_runs")
    monkeypatch.chdir(_new_run(project).parent)

    def latest_run(rows: pd.DataFrame) -> pd.DataFrame:
        return rows.sort_values("run_id").tail(1)

    def statements() -> dict[str, Statement | PythonStep]:
        return {"runs": history.logic.preview(),
                "latest": python_step(latest_run, reads=[runs.run_id, runs.dt], writes=history)}

    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame()

    with run_log().day("2026-09-24"):
        built = project.build_run(statements)
        with pytest.raises(ValueError, match="Python step writing mart_dev.run_history "
                                             "has no rows="):
            built.run(query, sent.append)
    assert not sent


def test_a_scheduled_python_step_saves_rows_changed_by_a_building_block(
        project: Project) -> None:
    _make_run_history_file(project)
    block = project.root / "building_blocks" / "latest_run.py"
    block.write_text("""import pandas as pd


def latest_run(rows: pd.DataFrame) -> pd.DataFrame:
    return rows.sort_values("run_id").tail(1)
""", encoding="utf-8")
    notebook = _new_run(project)
    _fill_in(notebook, """# scheduled
from building_blocks.latest_run import latest_run
from sqlglot_composer import PythonStep, python_step
from tables.mart_dev.run_history import run_history
from tables.ops.job_runs import job_runs


def statements() -> dict[str, PythonStep]:
    return {"latest": python_step(latest_run, reads=[job_runs.run_id, job_runs.dt],
                                  writes=run_history, rows=run_history.logic.preview())}
""")
    assert notebook_runner.run_notebook(notebook) == 0
    assert [row["result"] for row in _read_log(notebook.parent)] == ["ok", "ok", "ok"]
    with open(project.root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        writes = [row["what"] for row in csv.DictReader(rows)
                  if row["kind"] == "sent" and row["what"].startswith("INSERT OVERWRITE")]
    assert len(writes) == 2  # No job ran on September 22.
    assert "mart_dev.run_history PARTITION (dt)\nSELECT stack(1," in writes[0]
    assert "CAST(99 AS bigint), CAST('2026-09-23' AS string)" in writes[0]
    assert "CAST(104 AS bigint), CAST('2026-09-24' AS string)" in writes[1]


def _make_tables_and_build_read_of_all_runs(project: Project, leave_out: list[str],
                                            history: str = RUN_HISTORY) -> None:
    """Build a read of all_runs, two Saved tables up from ops.job_runs."""
    history_file = _make_run_history_file(project, history)
    history_file.with_name("all_runs.py").write_text(ALL_RUNS, encoding="utf-8")
    all_runs = project.table("mart_dev.all_runs")

    def statements() -> dict[str, Statement]:
        return {"runs": statement(SELECT(all_runs.run_id), FROM(all_runs))}

    project.build_run(statements, leave_out=leave_out)


def test_build_adds_both_writes_in_order_and_warns_that_append_repeats_rows(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    with run_log().day("2026-09-23"):
        _make_tables_and_build_read_of_all_runs(project, [])
    printed = capsys.readouterr().out
    assert _read_log(Path.cwd())[0]["result"] == "ok", printed
    history = printed.index("INSERT INTO mart_dev.run_history")
    rebuilt = printed.index("INSERT OVERWRITE TABLE mart_dev.all_runs")
    read = printed.index("FROM mart_dev.all_runs")
    assert history < rebuilt < read
    assert "job_runs.dt = '2026-09-23'" in printed
    assert "append" in printed and "replace_partition" in printed
    assert "again" in printed or "twice" in printed
    assert "every row in each Partition" in printed


def test_a_run_adds_the_write_even_when_a_column_is_named_logic(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    text = RUN_HISTORY.replace('"run_id":', '"logic":')
    text = text.replace("FROM, INSERT", "AS, FROM, INSERT")
    text = text.replace("SELECT(job_runs.run_id,", 'SELECT(AS(job_runs.run_id, "logic"),')
    _make_run_history_file(project, text)
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        return {"runs": statement(SELECT(history.logic),
                                  FROM(history, reads_all_partitions=True))}

    with run_log().day("2026-09-23"):
        project.build_run(statements)
    printed = capsys.readouterr().out
    assert "INSERT INTO mart_dev.run_history" in printed
    assert "FROM mart_dev.run_history" in printed


def test_leave_out_skips_a_table_and_what_only_it_reads(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    _make_tables_and_build_read_of_all_runs(project, ["mart_dev.all_runs"])
    printed = capsys.readouterr().out
    assert "FROM mart_dev.all_runs" in printed
    assert "INSERT" not in printed
    assert "replace_partition" not in printed


def test_leave_out_keeps_the_write_that_reads_the_table_left_out(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    _make_tables_and_build_read_of_all_runs(project, ["mart_dev.run_history"])
    printed = capsys.readouterr().out
    assert "INSERT OVERWRITE TABLE mart_dev.all_runs" in printed
    assert "INSERT INTO mart_dev.run_history" not in printed
    assert "replace_partition" not in printed


def test_a_named_append_warns_and_logs_its_settings_and_write(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    # The Statement sent determines the warning, even with an out-of-date Decision line.
    text = RUN_HISTORY.replace('WRITE = "append"', 'WRITE = "replace_partition"')
    text += """
from sqlglot_composer import SessionSettings, hive_settings


def session_settings() -> SessionSettings:
    return hive_settings("statistics_on_write")
"""
    _make_run_history_file(project, text)
    history = project.table("mart_dev.run_history")

    def statements() -> dict[str, Statement]:
        return {"save": history.logic.write()}

    sent: list[str] = []
    with run_log().day("2026-09-23"):
        project.build_run(statements).run(example_database.query, sent.append)
    printed = capsys.readouterr().out
    assert _read_log(Path.cwd())[0]["result"] == "ok", printed
    assert printed.count("append") == 1 and "replace_partition" in printed
    assert "SET hive.stats.autogather=true" in sent[:-1]
    assert sent[-1].startswith("INSERT INTO mart_dev.run_history")
    with open(project.root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        log = list(csv.DictReader(rows))
    assert any("new_scheduled_run" in row["what"] for row in log if row["kind"] == "action")
    assert [(row["table"], row["what"]) for row in log if row["kind"] == "sent"] == [
        ("mart_dev.run_history", hive) for hive in sent]
    assert not list(project.root.rglob("run_values.json"))


def test_a_new_rows_write_does_not_warn_that_a_rerun_repeats_rows(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    history = RUN_HISTORY.replace("INSERT_INTO(run_history)",
                                  "INSERT_INTO(run_history, only_new_rows=True)")
    _make_tables_and_build_read_of_all_runs(project, [], history)
    printed = capsys.readouterr().out
    assert "INSERT INTO mart_dev.run_history" in printed
    assert "replace_partition" not in printed


def test_the_build_refuses_an_admin_statement_in_the_scheduled_cell(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    _make_run_history_file(project)
    history = project.table("mart_dev.run_history")

    def statements() -> dict[str, Statement]:
        return {"first": history.logic.preview(), "drop": admin.drop_table(history)}

    with pytest.raises(ValueError, match=r"\.change\("):
        project.build_run(statements)


def test_the_build_refuses_an_admin_statement_in_an_upstream_write(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    history = RUN_HISTORY.split("def write()")[0] + """def write() -> Statement:
    from sqlglot_composer import admin
    return admin.drop_table(run_history)
"""
    with pytest.raises(ValueError, match=r"\.change\("):
        _make_tables_and_build_read_of_all_runs(project, [], history)


def test_a_tables_session_settings_cannot_send_an_admin_statement(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    history = RUN_HISTORY + """
def session_settings() -> Statement:
    from sqlglot_composer import admin
    return admin.drop_table(run_history)
"""
    with pytest.raises(ValueError, match=r"\.change\("):
        _make_tables_and_build_read_of_all_runs(project, [], history)


def test_a_broken_write_points_to_the_table_file(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    history = RUN_HISTORY.split("def write()")[0] + "def write() -> None:\n    pass\n"
    with pytest.raises(TypeError) as refused:
        _make_tables_and_build_read_of_all_runs(project, [], history)
    message = str(refused.value)
    assert "mart_dev.run_history" in message and "file" in message
    assert "Table notebook" not in message and "run_tables" not in message


def test_unchecked_hive_and_expressions_get_one_log_entry_per_send(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    job_runs = project.table("ops.job_runs")

    def statements() -> dict[str, Statement | UncheckedStatement]:
        number = unchecked_column("abs({id})", id=job_runs.run_id)
        return {
            "runs": statement(SELECT(AS(number, "number")), FROM(job_runs),
                              WHERE(equals(job_runs.dt, "2026-09-24"))),
            "save": unchecked_hive("INSERT INTO TABLE mart.history SELECT 1 "
                                   "-- INSERT INTO mart.ignored"),
        }

    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame()

    set_admin_log(project.root / "admin" / "admin_log.md")
    try:
        with run_log().day("2026-09-24"):
            project.build_run(statements).run(query, sent.append)
    finally:
        set_admin_log()
    printed = capsys.readouterr().out
    assert _read_log(Path.cwd())[0]["result"] == "ok", printed
    assert "Warning for mart.history" in printed
    assert "Warning for mart.ignored" not in printed
    assert len(sent) == 2
    with open(project.root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        assert [row["what"] for row in csv.DictReader(rows) if row["kind"] == "sent"] == sent
    assert not list(project.root.rglob("admin_log.md"))


def test_a_log_that_cant_be_written_after_the_build_stops_no_send(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    _make_run_history_file(project)
    history = project.table("mart_dev.run_history")

    def statements() -> dict[str, Statement]:
        return {"save": history.logic.write()}

    sent: list[str] = []
    built = project.build_run(statements)
    monkeypatch.setattr(project_log, "WARNED_ABOUT", set())
    log = project.root / "admin" / "log.csv"
    log.unlink()
    log.mkdir()
    with (pytest.warns(UserWarning, match="admin/log.csv can't be written") as warned,
          run_log().day("2026-09-24")):
        built.run(example_database.query, sent.append)
    assert len(sent) == 3  # the two SET lines, then the write
    assert len(warned) == 1
    assert _read_log(Path.cwd())[0]["result"] == "ok"


# --- A Run value or today() at the top of a table's file (ticket 39) -------------------------


def _with_the_day_at_the_top(day: str) -> str:
    """run_history's file, its day worked out once where the file is imported, as `day`."""
    text = RUN_HISTORY.replace("run_value(today)", "DAY").replace(
        'KIND = "history"', f'DAY = {day}\nKIND = "history"')
    assert text.count("DAY") == 3
    return text


@pytest.mark.parametrize("day", ["run_value(today)", "today()"])
@pytest.mark.parametrize("named", [False, True], ids=["write_added", "write_named"])
def test_a_day_at_the_top_of_a_tables_file_follows_each_run_day_of_one_loop(
        project: Project, monkeypatch: pytest.MonkeyPatch, day: str, named: bool) -> None:
    _make_run_history_file(project, _with_the_day_at_the_top(day))
    # Imported once, at the notebook's top, as from tables.mart_dev.run_history imports it.
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        if named:
            return {"save": history.logic.write()}
        return {"runs": statement(SELECT(history.run_id),
                                  FROM(history, reads_all_partitions=True))}

    days = ["2026-09-23", "2026-09-24"]
    writes: list[str] = []
    log = run_log()
    for run_day in days:
        sent: list[str] = []
        with log.day(run_day):
            project.build_run(statements).run(lambda hive: pd.DataFrame(), sent.append)
        writes += [hive for hive in sent if hive.startswith("INSERT")]

    assert [row["error"] for row in _read_log(Path.cwd())] == ["", ""]
    assert [re.findall(r"job_runs\.dt = '([^']*)'", hive) for hive in writes] == [
        [run_day] for run_day in days]


def test_run_values_gives_a_run_value_at_the_top_of_a_tables_file_its_value(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_run_history_file(project, _with_the_day_at_the_top("run_value(today)"))
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        return {"runs": statement(SELECT(history.run_id),
                                  FROM(history, reads_all_partitions=True))}

    with run_log().day("2026-09-24"):
        project.build_run(statements, run_values={"today": "2026-09-22"})

    printed = capsys.readouterr().out
    assert _read_log(Path.cwd())[0]["result"] == "ok", printed
    assert "job_runs.dt = '2026-09-22'" in printed


def test_an_upgraded_projects_day_at_the_top_follows_each_run_day_of_one_loop(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    copy = shutil.copytree(ROOT / "tests" / "in_use" / "8.10", tmp_path / "in_use")
    # A Run value that gives a different day on each Run day, with no warehouse, worked out at
    # the top of period_runs's logic cell.
    block = copy / "building_blocks" / "run_values.py"
    block.write_text(block.read_text(encoding="utf-8").replace(
        "return latest_partition(job_runs.dt, query)",
        "from sqlglot_composer import today\n    return today()"), encoding="utf-8")
    table = copy / "tables" / "mart_dev__period_runs" / "mart_dev__period_runs.ipynb"
    [(number, logic)] = [(number, text) for number, (kind, text) in
                         enumerate(notebooks.read_cells(table), start=1)
                         if kind == "code" and text.startswith("# logic")]
    logic = logic.replace('TAGS = {"PERIOD_END": period_end}', "DAY = run_value(period_end)")
    logic = logic.replace('script_tag(TAGS["PERIOD_END"])', "DAY")
    logic = logic.replace("    script_tag, statement,", "    run_value, statement,")
    assert "script_tag" not in logic and logic.count("DAY") == 2
    notebooks.write_cell_text(table, number, logic)
    set_admin_log()
    monkeypatch.setattr(sys, "path", list(sys.path))
    notebook = copy / "scheduled_runs" / "period_close" / "period_close.ipynb"
    names: dict[str, object] = {"__name__": "__main__"}
    printed = []
    with project_on_the_path(copy, ("tables", "references", "building_blocks", "warehouse")):
        Project(copy).upgrade()
        file = (copy / "tables" / "mart_dev" / "period_runs.py").read_text(encoding="utf-8")
        assert "DAY = run_value(period_end)" in file
        monkeypatch.chdir(notebook.parent)
        for cell in notebook_runner.code_cells(notebook)[:3]:  # parameters, Setup, scheduled
            notebook_runner.run_cell(cell, names)
        log = run_log()
        for run_day in ("2026-09-23", "2026-09-24"):
            capsys.readouterr()
            with log.day(run_day):
                notebook_runner.run_cell("built = project.build_run(statements)", names)
            printed.append(capsys.readouterr().out)

    assert [row["error"] for row in _read_log(notebook.parent)] == ["", ""]
    assert [set(re.findall(r"dt <= '([^']*)'", hive)) for hive in printed] == [
        {"2026-09-23"}, {"2026-09-24"}]


# --- Hive's own today in a table's file (ticket 44, A4) --------------------------------------

BUILT_READING_NOW = """statement(INSERT_INTO(run_history), SELECT(job_runs.run_id, job_runs.dt),
                     FROM(job_runs, reads_all_partitions=True),
                     WHERE(unchecked_condition("{dt} <= NOW", dt=job_runs.dt),
                           not_equals(job_runs.status, "current_date")))"""
TYPED_READING_NOW = ('''unchecked_hive("""INSERT INTO TABLE mart_dev.run_history PARTITION (dt)
SELECT run_id, dt FROM ops.job_runs WHERE dt <= NOW AND status <> 'current_date'""")''')
WRITE_LINES = """statement(INSERT_INTO(run_history), SELECT(job_runs.run_id, job_runs.dt),
                     FROM(job_runs), WHERE(equals(job_runs.dt, run_value(today))))"""


def _reading_now(now: str, write: str = BUILT_READING_NOW) -> str:
    """run_history's file, its preview and write reading Hive's own `now`."""
    text = RUN_HISTORY.replace("    today,\n", "    today, not_equals, unchecked_condition, "
                                               "unchecked_hive,\n")
    assert text.count(WRITE_LINES) == 1
    text = text.replace(WRITE_LINES, write)
    text = text.replace("FROM(job_runs),\n                     WHERE(equals(job_runs.dt, "
                        "run_value(today))))",
                        "FROM(job_runs, reads_all_partitions=True),\n                     "
                        'WHERE(unchecked_condition("{dt} <= NOW", dt=job_runs.dt)))')
    assert text.count("NOW") == 2
    return text.replace("NOW", now)


def _check_each_day_reads_as_that_day(hives: list[str], days: list[str]) -> None:
    assert len(hives) == len(days)
    for hive, run_day in zip(hives, days):
        assert run_day in hive
        # The same words in quotes are the user's text, left as written.
        assert not re.search(r"(?i)\bcurrent_(date|timestamp)\b",
                             hive.replace("'current_date'", ""))


@pytest.mark.parametrize("now", ["CURRENT_DATE", "current_date()", "CURRENT_TIMESTAMP",
                                 "current_timestamp()"])
@pytest.mark.parametrize("write", [BUILT_READING_NOW, TYPED_READING_NOW],
                         ids=["built", "typed"])
def test_hives_own_today_in_a_tables_write_follows_each_run_day_of_one_loop(
        project: Project, monkeypatch: pytest.MonkeyPatch, now: str, write: str) -> None:
    _make_run_history_file(project, _reading_now(now, write))
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        return {"runs": statement(SELECT(history.run_id),
                                  FROM(history, reads_all_partitions=True))}

    days = ["2026-09-22", "2026-09-24"]
    sent: list[str] = []
    log = run_log()
    for run_day in days:
        with log.day(run_day):
            project.build_run(statements).run(lambda hive: pd.DataFrame(), sent.append)

    assert [row["error"] for row in _read_log(Path.cwd())] == ["", ""]
    writes = [hive for hive in sent if hive.startswith("INSERT")]
    _check_each_day_reads_as_that_day(writes, days)
    assert all("'current_date'" in hive for hive in writes)


@pytest.mark.parametrize("step", ["write", "preview", "python_step"])
def test_hives_own_today_follows_the_run_day_in_a_step_statements_names(
        project: Project, monkeypatch: pytest.MonkeyPatch, step: str) -> None:
    _make_run_history_file(project, _reading_now("CURRENT_DATE"))
    history = project.table("mart_dev.run_history")
    job_runs = project.table("ops.job_runs")
    monkeypatch.chdir(_new_run(project).parent)

    def latest_run(rows: pd.DataFrame) -> pd.DataFrame:
        return rows.tail(1)

    def statements() -> dict[str, Statement | PythonStep]:
        if step == "python_step":
            return {"days": python_step(latest_run, reads=[job_runs.run_id, job_runs.dt],
                                        writes=history, rows=history.logic.preview())}
        return {"days": getattr(history.logic, step)()}

    days = ["2026-09-22", "2026-09-24"]
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame({"run_id": [1], "dt": ["2026-09-22"]})

    log = run_log()
    for run_day in days:
        with log.day(run_day):
            project.build_run(statements).run(query, sent.append)

    assert [row["error"] for row in _read_log(Path.cwd())] == ["", ""]
    _check_each_day_reads_as_that_day([hive for hive in sent if "ops.job_runs" in hive
                                       and not hive.startswith("SHOW")], days)


def test_the_build_shows_the_run_day_it_sends_in_place_of_hives_own_today(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_run_history_file(project, _reading_now("CURRENT_DATE"))
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)
    capsys.readouterr()

    with run_log().day("2026-09-22"):
        project.build_run(lambda: {"save": history.logic.write()})

    printed = capsys.readouterr().out
    assert _read_log(Path.cwd())[0]["result"] == "ok", printed
    [write] = re.findall(r"INSERT INTO [a-zA-Z].*?'current_date'", printed, re.DOTALL)
    assert "2026-09-22" in write
    assert "CURRENT_DATE" not in write


@pytest.mark.parametrize("before", [
    "/* the day's failed */",
    "/* the day's\n   failed */",
    "-- the day's failed\n",
    "'it''s', 'it\\'s', \"the day's\", `the day's``rows`,",
    "'two\\\nlines',",
], ids=["block_comment", "over_two_lines", "dash_comment", "quotes", "a_line_kept_open"])
def test_hives_own_today_is_found_after_an_apostrophe_wherever_it_stands(before: str) -> None:
    hive = f"SELECT {before} job_id FROM ops.job_runs WHERE dt = {{}} AND status = 'FAILED'"
    assert with_today(hive.format("CURRENT_DATE"), datetime.date(2026, 9, 24)) == hive.format(
        "DATE '2026-09-24'")


@pytest.mark.parametrize("kept", [
    "/* CURRENT_DATE */", "/* the day's\nCURRENT_DATE */", "-- CURRENT_DATE\n",
    "'CURRENT_DATE'", '"CURRENT_DATE"', "`CURRENT_DATE`"])
def test_hives_own_today_in_a_comment_or_in_quotes_stays_as_written(kept: str) -> None:
    hive = f"SELECT {kept} FROM ops.job_runs"
    assert with_today(hive, datetime.date(2026, 9, 24)) == hive


def test_the_build_shows_the_run_day_after_a_set_line_that_holds_an_open_comment(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Each SET line is sent alone, so the /* of a folder's name reaches no further.
    text = _reading_now("CURRENT_DATE").replace("    today, not",
                                                "    hive_settings, today, not")
    _make_run_history_file(project, text + """

def session_settings():
    return hive_settings("own", sets={"own": {"hivevar:folder": "/data/*"}})
""")
    history = project.table("mart_dev.run_history")
    monkeypatch.chdir(_new_run(project).parent)
    capsys.readouterr()

    with run_log().day("2026-09-22"):
        project.build_run(lambda: {"save": history.logic.write()})

    printed = capsys.readouterr().out
    assert "SET hivevar:folder=/data/*;" in printed
    assert "<= DATE '2026-09-22'" in printed and "CURRENT_DATE" not in printed


# --- Making a Scheduled run (ticket 47) ------------------------------------------------------


def test_a_scheduled_run_name_taken_is_refused_and_its_notebook_kept(project: Project) -> None:
    notebook = _new_run(project)
    notebook.write_text("mine", encoding="utf-8")
    with pytest.raises(FileExistsError, match="scheduled_runs/daily"):
        project.new_scheduled_run("daily")
    assert notebook.read_text(encoding="utf-8") == "mine"


@pytest.mark.parametrize("name", ["weekly-totals", "2weeks", "mart.weekly", "", 7, "class",
                                  "__init__"])
def test_a_scheduled_run_name_python_cant_import_is_refused_and_makes_no_folder(
        project: Project, name: object) -> None:
    with pytest.raises(ValueError, match="What happened"):
        project.new_scheduled_run(name)  # type: ignore[arg-type]
    assert list((project.root / "scheduled_runs").iterdir()) == []


def test_a_list_of_names_makes_each_scheduled_run(project: Project) -> None:
    project.new_scheduled_run(["daily", "weekly"])
    assert sorted(path.name for path in project.root.glob("scheduled_runs/*/*.ipynb")) == [
        "daily.ipynb", "weekly.ipynb"]


# --- The Days cell and the Run log (ticket 47) -----------------------------------------------


def _run_cells(notebook: Path, *, connection: object = example_database) -> dict[str, object]:
    """Run a filled-in notebook's cells top to bottom, as a scheduler does, its warehouse
    `connection`; the names it leaves."""
    names: dict[str, object] = {"__name__": "__main__"}
    for cell in notebook_runner.code_cells(notebook):
        notebook_runner.run_cell(cell, names)
        if cell.startswith("# Setup"):
            names["connect"](connection)
    return names


def test_the_days_cell_as_made_gives_today_in_the_zone_alone(project: Project) -> None:
    [days_cell] = [cell for cell in notebook_runner.code_cells(_new_run(project))
                   if cell.startswith("# Days")]
    zone = re.search(r'today_in\("([^"]+)"\)', days_cell)
    assert zone is not None
    names: dict[str, object] = {"today_in": today_in, "days_between": days_between}
    notebook_runner.run_cell(days_cell, names)
    assert list(names["days"]) == [today_in(zone[1])]


def test_a_second_run_adds_its_lines_to_the_run_log_under_the_one_header(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    for days in [["2026-09-22", "2026-09-23"], ["2026-09-24"]]:
        log = run_log()
        for day in days:
            with log.day(day):
                pass
    assert [row["run_day"] for row in _read_log(Path.cwd())] == [
        "2026-09-22", "2026-09-23", "2026-09-24"]


def test_done_says_no_day_failed_and_gives_no_line_to_paste(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    log = run_log()
    with log.day("2026-09-24"):
        pass
    capsys.readouterr()
    log.done()
    assert capsys.readouterr().out == "No Run day failed: 1 Run day ran.\n"


def test_the_run_log_says_when_the_run_started_in_utc(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_new_run(project).parent)
    # conftest pins the clock today() reads at noon, UTC.
    with run_log().day("2026-09-23"):
        pass
    assert _read_log(Path.cwd())[0]["run_started"] == f"{today().isoformat()} 12:00:00"


def test_a_run_log_outside_a_scheduled_run_is_refused_and_makes_no_file(
        project: Project) -> None:
    with pytest.raises(FileNotFoundError, match="outside a Scheduled run"):
        run_log()
    assert not list(project.root.rglob("run_log.csv"))


def test_collating_prints_the_failed_days_alone_and_passes_over_a_run_with_no_log(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _new_run(project, "weekly")
    monkeypatch.chdir(_new_run(project).parent)
    log = run_log()
    with log.day("2026-09-23"):
        pass
    with log.day("2026-09-24"):
        raise RuntimeError("The source was late.")
    capsys.readouterr()
    project.collate_run_logs()
    printed = capsys.readouterr().out
    assert "2026-09-24" in printed and "The source was late." in printed
    assert "2026-09-23" not in printed and "weekly" not in printed
    assert {row["scheduled_run"] for row in _read_log(project.root / "admin")} == {"daily"}


READS_HISTORY = '''# scheduled
from sqlglot_composer import FROM, SELECT, WHERE, Statement, equals, run_value, statement, today
from tables.mart_dev.run_history import run_history


def statements() -> dict[str, Statement]:
    return {"saved": statement(SELECT(run_history.run_id), FROM(run_history),
                               WHERE(equals(run_history.dt, run_value(today))))}
'''


class _FailingOneDay:
    """A warehouse that refuses the write of one day, and keeps what it is sent."""

    def __init__(self, refused_day: str = "") -> None:
        self.refused_day = refused_day
        self.sent: list[str] = []

    def query(self, hive: str) -> pd.DataFrame:
        self.sent.append(hive)
        return pd.DataFrame({"run_id": [1]})

    def execute(self, hive: str) -> None:
        if self.refused_day and hive.startswith("INSERT") and self.refused_day in hive:
            raise RuntimeError("The warehouse lost a node.")
        self.sent.append(hive)


def test_the_days_line_printed_after_a_failure_pasted_in_sends_that_day_alone_again(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_run_history_file(project)
    notebook = _new_run(project)
    _fill_in(notebook, READS_HISTORY)
    monkeypatch.chdir(notebook.parent)
    _run_cells(notebook, connection=_FailingOneDay("2026-09-23"))
    [pasted] = [line for line in capsys.readouterr().out.splitlines()
                if line.startswith("days = [")]
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), start=1):
        if text.startswith("# Days"):
            notebooks.write_cell_text(notebook, number,
                                      re.sub(r"(?m)^days = .*", lambda _: pasted, text))

    warehouse = _FailingOneDay()
    names = _run_cells(notebook, connection=warehouse)

    of_the_day = [hive for hive in warehouse.sent if not hive.startswith("SET ")]
    assert [hive.split()[0] for hive in of_the_day] == ["INSERT", "SELECT"]
    assert all("2026-09-23" in hive for hive in of_the_day)
    assert list(names["results"]) == ["2026-09-23"]  # as days lists it
    assert [(row["run_day"], row["result"]) for row in _read_log(notebook.parent)] == [
        ("2026-09-22", "ok"), ("2026-09-23", "failed"), ("2026-09-24", "ok"),
        ("2026-09-23", "ok")]


def test_inside_a_run_day_the_printed_line_names_the_rows_results_day_keeps(
        project: Project, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    notebook = _new_run(project)
    _fill_in(notebook)
    monkeypatch.chdir(notebook.parent)
    _run_cells(notebook)
    assert 'in results[day]["runs"]' in capsys.readouterr().out


# --- What the build refuses, and a Self-read (ticket 47) -------------------------------------


@pytest.mark.parametrize(("hivevars", "said"), [
    ({"PERIOD_START": "2026-09-23"}, "PERIOD_END"),  # the one its Statements hold
    ({"PERIOD_END": ["2026-09-23"]}, "PERIOD_END"),
], ids=["a name no Statement holds", "a list where one value goes"])
def test_a_hivevar_given_a_wrong_name_or_value_is_refused_naming_the_one_it_has(
        project: Project, monkeypatch: pytest.MonkeyPatch, hivevars: dict[str, object],
        said: str) -> None:
    job_runs = project.table("ops.job_runs")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        end = hivevar("PERIOD_END", default="'2026-09-24'")
        return {"runs": statement(SELECT(job_runs.run_id), FROM(job_runs),
                                  WHERE(equals(job_runs.dt, script_tag(end))))}

    with pytest.raises((TypeError, ValueError), match="hivevars= ") as refused:
        project.build_run(statements, hivevars=hivevars)
    assert said in str(refused.value)


@pytest.mark.parametrize("named", ["readers", "balances"])
def test_a_table_reading_itself_is_built_once_before_what_reads_it(
        project: Project, monkeypatch: pytest.MonkeyPatch, named: str) -> None:
    make_table_reading(project.root, "balances", reads="balances")
    make_table_reading(project.root, "readers", reads="balances")
    table = project.table(f"mart_dev.{named}")
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        return {"save": table.logic.write()}

    built = project.build_run(statements)

    assert [step.table for step in built.steps] == {
        "readers": ["mart_dev.balances", "mart_dev.readers"],
        "balances": ["mart_dev.balances"]}[named]


def test_two_tables_that_read_each_other_are_refused_naming_them_alone(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, reads in {"ping": "pong", "pong": "ping", "readers": "ping",
                        "balances": "balances"}.items():
        make_table_reading(project.root, name, reads)
    readers, balances = (project.table(f"mart_dev.{name}") for name in ("readers", "balances"))
    monkeypatch.chdir(_new_run(project).parent)

    def statements() -> dict[str, Statement]:
        return {"save": readers.logic.write(), "keep": balances.logic.write()}

    with pytest.raises(ValueError, match="loop") as refused:
        project.build_run(statements)
    message = str(refused.value)
    assert "mart_dev.ping" in message and "mart_dev.pong" in message
    assert "mart_dev.balances" not in message and "mart_dev.readers" not in message
