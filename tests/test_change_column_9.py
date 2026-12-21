"""A Project carries a column through History and Rebuilt tables to a final SELECT."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterator
from pathlib import Path

import example_database
import pandas as pd
import pytest
from conftest import project_on_the_path, standing_in, without_the_write

from sqlglot_composer import (
    FROM, SELECT, GuardRefused, Statement, as_of, days_between, project_9, statement,
)
from sqlglot_composer import column_changes
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.project_9 import Project

SOURCE = "ops.job_runs"
FIRST = "mart.run_history"
SECOND = "mart.checked_runs"
FINAL = "mart.all_runs"
CHAIN = [FIRST, SECOND, FINAL]
DAYS = days_between("2026-09-23", "2026-09-24")

JOB_RUNS = '''"""One row per run."""
from sqlglot_composer.tables_9 import Table

job_runs = Table(
    "ops.job_runs",
    columns={"run_id": "bigint", "job_id": "bigint", "status": "string",
             "duration_mins": "int", "avg_retry_secs": "double", "dt": "string"},
    partitioned_by=["dt"], key=["run_id"],
)
'''


def _history(name: str, source: str) -> str:
    database, table = source.split(".")
    return f'''"""One row per run on the Run day."""
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Statement, create_table, equals, run_value,
    statement, today,
)
from sqlglot_composer.tables_9 import SavedTable
from tables.{database}.{table} import {table}

{name} = SavedTable(
    "mart.{name}", columns={{"run_id": "bigint", "job_id": "bigint", "dt": "string"}},
    partitioned_by=["dt"], location="/data/your_team/mart.db/{name}",
)
KIND = "history"
WRITE = "replace_partition"


def create() -> Statement:
    return create_table({name}, may_exist=True)


def preview() -> Statement:
    return statement(SELECT({table}.run_id, {table}.job_id, {table}.dt),
                     FROM({table}), WHERE(equals({table}.dt, run_value(today))))


def write() -> Statement:
    return statement(INSERT_OVERWRITE({name}),
                     SELECT({table}.run_id, {table}.job_id, {table}.dt),
                     FROM({table}), WHERE(equals({table}.dt, run_value(today))))
'''


ALL_RUNS = '''"""One row per run, across all days."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.tables_9 import SavedTable
from tables.mart.checked_runs import checked_runs

all_runs = SavedTable(
    "mart.all_runs", columns={"run_id": "bigint", "job_id": "bigint"},
    location="/data/your_team/mart.db/all_runs",
)
KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(all_runs, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(checked_runs.run_id, checked_runs.job_id),
                     FROM(checked_runs, reads_all_partitions=True))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(all_runs),
                     SELECT(checked_runs.run_id, checked_runs.job_id),
                     FROM(checked_runs, reads_all_partitions=True))
'''


def _file(root: Path, name: str) -> Path:
    return root / "tables" / (name.replace(".", "/") + ".py")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Project]:
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables",)):
        project_9.start()
        _file(tmp_path, SOURCE).parent.mkdir()
        _file(tmp_path, FIRST).parent.mkdir()
        _file(tmp_path, SOURCE).write_text(JOB_RUNS, encoding="utf-8")
        _file(tmp_path, FIRST).write_text(_history("run_history", SOURCE), encoding="utf-8")
        _file(tmp_path, SECOND).write_text(_history("checked_runs", FIRST), encoding="utf-8")
        _file(tmp_path, FINAL).write_text(ALL_RUNS, encoding="utf-8")
        yield Project(tmp_path)


def _files(root: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in root.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts}


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as rows:
        return list(csv.DictReader(rows))


def _changes(sent: list[str]) -> list[str]:
    assert not re.search(r"\bDROP\b", "\n".join(sent), re.IGNORECASE)
    return [hive for hive in sent if hive.startswith(("ALTER", "INSERT"))]


def _altered(sent: list[str]) -> list[str]:
    return [hive.split()[2] for hive in _changes(sent) if hive.startswith("ALTER TABLE")]


def _writes(sent: list[str]) -> list[str]:
    return [hive for hive in _changes(sent) if hive.startswith("INSERT")]


def _final_select(project: Project, sent: list[str]) -> pd.DataFrame:
    """Give the final Scheduled run the rows the writes saved on the Example database."""
    saved: dict[str, pd.DataFrame] = {}

    def query(hive: str) -> pd.DataFrame:
        inputs = {name: rows for name, rows in saved.items() if f"mart.{name} AS " in hive}
        return example_database.query(standing_in(hive, inputs))

    for hive in _writes(sent):
        name = hive.split()[3].split(".")[1]
        rows = query(without_the_write(hive))
        if name in saved:
            rows = pd.concat([saved[name], rows])
        saved[name] = rows
    all_runs = project.table(FINAL)

    def statements() -> dict[str, Statement]:
        return {"runs": statement(SELECT(all_runs.run_id, all_runs.status), FROM(all_runs))}

    built = project.build_run(statements, leave_out=[FINAL])
    return built.run(query, example_database.execute)["runs"]


def test_preview_shows_each_edit_and_alter_without_writing(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    before = _files(project.root)
    project.change_column("status", "string", from_table=FIRST, to=FINAL)
    preview = capsys.readouterr().out
    assert _files(project.root) == before
    for name, source in zip(CHAIN, ["job_runs", "run_history", "checked_runs"]):
        assert _file(project.root, name).relative_to(project.root).as_posix() in preview
        assert f"{source}.status" in preview
        assert f"ALTER TABLE {name} ADD COLUMNS" in preview
    assert preview.count('"status": "string"') >= 3
    assert preview.count("CASCADE") >= 2
    assert not re.search(r"\bDROP\s+(TABLE|PARTITION)\b", preview, re.IGNORECASE)


def test_two_history_tables_as_of_each_day_then_one_rebuild_and_the_final_select(
        project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    project.new_scheduled_run("daily")
    scheduled = project.root / "scheduled_runs" / "daily"
    before = _files(scheduled)
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, sent.append, days=DAYS)

    assert _files(scheduled) == before
    assert _altered(sent) == CHAIN
    alters = _changes(sent)[:3]
    assert all("ADD COLUMNS" in hive and "status STRING" in hive for hive in alters)
    assert all("CASCADE" in hive for hive in alters[:2])
    writes = _writes(sent)
    assert len(writes) == 5
    assert writes[-1].startswith(f"INSERT OVERWRITE TABLE {FINAL}")
    for day in DAYS:
        daily = [hive for hive in writes if str(day) in hive]
        assert [hive.split()[3] for hive in daily] == [FIRST, SECOND]
    assert all(".status" in hive for hive in writes)
    assert project.check().ok
    with as_of("2026-09-24"):
        preview = project.table(FIRST).preview(example_database.query)
        assert preview.loc[preview.status == "FAILED", "run_id"].tolist() == [102]
    monkeypatch.chdir(scheduled)
    rows = _final_select(project, sent)
    assert rows["run_id"].tolist() == [95, 96, 97, 98, 99, 101, 102, 103, 104]
    assert rows.loc[rows.status == "FAILED", "run_id"].tolist() == [97, 102]
    assert rows.loc[rows.status.isna(), "run_id"].tolist() == [98]


def test_the_request_file_edits_sends_days_and_column_lineage_are_recorded(
        project: Project) -> None:
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, sent.append, days=DAYS)
    log = _rows(project.root / "admin/log.csv")
    actions = [row for row in log if row["kind"] == "action"]
    assert any("change_column" in row["what"] and "status" in row["what"] for row in actions)
    assert [row["what"] for row in log if row["kind"] == "sent"] == sent
    state = _rows(project.root / "admin/lineage/lineage_state.csv")
    for name, source in zip(CHAIN, [SOURCE, FIRST, SECOND]):
        file = _file(project.root, name)
        assert any(row["table"] == name and file.name in row["what"] for row in actions)
        assert any(row["table"] == name and row["column"] == "status"
                   and f"{source}.status" in row["reads"] for row in state)
        assert any(row["table"] == name and row["what"].startswith("ALTER TABLE")
                   for row in log if row["kind"] == "sent")
        assert f"{source.split('.')[1]}.status" in file.read_text(encoding="utf-8")
    for name in [FIRST, SECOND]:
        for day in DAYS:
            assert any(row["table"] == name and str(day) in row["what"] for row in actions)


def test_removing_a_column_warns_about_text_and_replaces_only_the_data_columns(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    from sqlglot_composer.lineage import record_lineage_state

    warehouse = StandIn(*(project.table(name) for name in CHAIN))
    record_lineage_state(project.root, "before removal")
    before = _files(project.root)
    change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    preview = capsys.readouterr().out
    assert "text" in preview.lower() and "position" in preview.lower()
    assert "wrong headings" in preview and "ORC" in preview and "Parquet" in preview
    assert "History" in preview and "each missing day" in preview
    assert "Rebuilt" in preview and "replaces the whole table once" in preview
    assert preview.count("REPLACE COLUMNS") >= 3
    assert not re.search(r"\bDROP\s+(TABLE|PARTITION)\b", preview, re.IGNORECASE)
    assert _files(project.root) == before
    sent: list[str] = []
    change.run(warehouse, sent.append, days=DAYS)
    assert warehouse.sent == [f"DESCRIBE {name}" for name in CHAIN]
    assert _altered(sent) == CHAIN
    for name, hive in zip(CHAIN, _changes(sent)):
        assert f"ALTER TABLE {name} REPLACE COLUMNS" in hive
        assert "job_id BIGINT" in hive and "run_id" not in hive and "dt" not in hive
        if name != FINAL:
            assert "CASCADE" in hive
        assert "run_id" not in _file(project.root, name).read_text(encoding="utf-8")
    assert len(_writes(sent)) == 5
    assert all(".job_id" in hive and ".run_id" not in hive for hive in _writes(sent))
    state = _rows(project.root / "admin/lineage/lineage_state.csv")
    assert {row["table"] for row in state
            if row["column"] == "run_id" and row["change"] == "removed"} == set(CHAIN)


def test_check_offers_a_new_warehouse_column_and_the_source_only_gets_a_file_edit(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    source = _file(project.root, SOURCE)
    source.write_text(JOB_RUNS.replace('"status": "string",', ''), encoding="utf-8")
    before = _files(project.root)
    report = project.check(example_database.query)
    assert any("project.change_column(" in line and SOURCE in line and "status" in line
               and "string" in line and "to=" in line for line in report.lines)
    assert "Optional" in str(report) and "leave the local file alone" in str(report)
    assert str(report).index("leave the local file alone") < str(report).index("change = ")
    assert _files(project.root) == before
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=SOURCE, to=FINAL)
    preview = capsys.readouterr().out
    assert "source stays unchanged in the warehouse" in preview
    second_cell = 'change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))'
    assert second_cell in preview
    change.run(example_database.query, sent.append, days=DAYS)
    assert _altered(sent) == CHAIN
    assert not any(hive.startswith(f"INSERT OVERWRITE TABLE {SOURCE}") for hive in sent)
    assert "status" in source.read_text(encoding="utf-8")
    assert project.check(example_database.query).ok
    state = _rows(project.root / "admin/lineage/lineage_state.csv")
    assert any(row["table"] == SOURCE and row["column"] == "status" for row in state)


def test_two_finals_share_one_upstream_change_and_a_third_branch_is_untouched(
        project: Project) -> None:
    for name in ["other_runs", "unused_runs"]:
        text = ALL_RUNS.replace("all_runs", name).replace("checked_runs", "run_history")
        _file(project.root, f"mart.{name}").write_text(text, encoding="utf-8")
    untouched = _file(project.root, "mart.unused_runs")
    before = untouched.read_bytes()
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST,
                                   to=[FINAL, "mart.other_runs"])
    change.run(example_database.query, sent.append, days=DAYS)
    assert sorted(_altered(sent)) == sorted([*CHAIN, "mart.other_runs"])
    assert sum(hive.startswith(f"INSERT OVERWRITE TABLE {FIRST}") for hive in sent) == 2
    assert sum(hive.startswith("INSERT OVERWRITE TABLE mart.other_runs") for hive in sent) == 1
    assert untouched.read_bytes() == before
    assert not any("unused_runs" in hive for hive in sent)


def _two_paths() -> str:
    """Keep only the runs that appear in another History table."""
    text = ALL_RUNS.replace("from sqlglot_composer import FROM,",
                            "from sqlglot_composer import SEMI_JOIN, equals, FROM,")
    text = text.replace("from tables.mart.checked_runs",
                        "from tables.mart.other_runs import other_runs\n"
                        "from tables.mart.checked_runs")
    return text.replace("reads_all_partitions=True))",
                        "reads_all_partitions=True),\n"
                        "                   SEMI_JOIN(other_runs, reads_all_partitions=True,\n"
                        "                             ON=equals(checked_runs.run_id, "
                        "other_runs.run_id)))")


def test_leave_out_excludes_a_table_on_one_of_two_paths_to_the_final_select(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    other = _file(project.root, "mart.other_runs")
    other.write_text(_history("other_runs", FIRST), encoding="utf-8")
    _file(project.root, FINAL).write_text(_two_paths(), encoding="utf-8")
    before = other.read_bytes()
    project.change_column("status", "string", from_table=FIRST, to=FINAL)
    assert "ALTER TABLE mart.other_runs" in capsys.readouterr().out
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL,
                                   leave_out=["mart.other_runs"])
    preview = capsys.readouterr().out
    assert "ALTER TABLE mart.other_runs" not in preview
    assert all(f"ALTER TABLE {name}" in preview for name in CHAIN)
    sent: list[str] = []
    change.run(example_database.query, sent.append, days=DAYS)
    assert other.read_bytes() == before
    assert "mart.other_runs" not in _altered(sent)
    assert not any(hive.startswith("INSERT OVERWRITE TABLE mart.other_runs") for hive in sent)


def _group_by_job() -> str:
    """This table counts runs. Only the user can decide what status means for a total."""
    text = ALL_RUNS.replace("from sqlglot_composer import FROM,",
                            "from sqlglot_composer import AS, GROUP_BY, count_rows, FROM,")
    text = text.replace('"run_id": "bigint", "job_id": "bigint"',
                        '"job_id": "bigint", "runs": "bigint"')
    text = text.replace("checked_runs.run_id, checked_runs.job_id",
                        'checked_runs.job_id, AS(count_rows(), "runs")')
    return text.replace("reads_all_partitions=True))",
                        "reads_all_partitions=True), GROUP_BY(checked_runs.job_id))")


def test_a_total_needs_a_decision_then_the_users_own_logic_before_any_send(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    file = _file(project.root, FINAL)
    file.write_text(_group_by_job(), encoding="utf-8")
    before = _files(project.root)
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    preview = capsys.readouterr().out
    assert "Decision" in preview and "checked_runs.status" in preview
    assert "Wait for the second cell to pause" in preview
    assert _files(project.root) == before
    sent: list[str] = []
    change.run(example_database.query, sent.append, days=DAYS)
    assert not sent
    marked = file.read_text(encoding="utf-8")
    decision = next(line for line in marked.splitlines() if "# Decision:" in line)
    assert "status" in decision and "None" in decision
    assert "GROUP_BY" in decision and "True to confirm both SELECTs" in decision
    assert marked.split("def preview()")[1] == _group_by_job().split("def preview()")[1]
    report = project.check()
    assert not report.ok and "status" in report.lines[0] and file.name in report.lines[0]
    assert "project.change_column(" in str(report)
    assert "preview()" in report.lines[0] and "write()" in report.lines[0]
    assert "ADD_STATUS = True" in report.lines[0] and "repeat the two cells" in report.lines[0]

    # The user decides to count runs separately for each status, in preview and write.
    text = file.read_text(encoding="utf-8")
    text = text.replace('AS(count_rows(), "runs")', 'AS(count_rows(), "runs"), '
                        'checked_runs.status')
    text = text.replace("GROUP_BY(checked_runs.job_id)",
                        "GROUP_BY(checked_runs.job_id, checked_runs.status)")
    file.write_text(text, encoding="utf-8")
    project.write_decision(FINAL, decision.split("=")[0].strip(), True)
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        resumed.run(example_database.query, sent.append, days=DAYS)
        assert _altered(sent) == CHAIN
        assert "COUNT(*)" in _writes(sent)[-1] and "checked_runs.status" in _writes(sent)[-1]
        assert reopened.check().ok


def test_swapped_callbacks_name_the_column_change_before_it_edits_any_file(
        project: Project) -> None:
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    before = _files(project.root)
    with pytest.raises(TypeError, match="the other way round") as error:
        change.run(example_database.execute, example_database.query, days=DAYS)
    assert "change.run(query, execute, days=days)" in str(error.value)
    assert _files(project.root) == before


def test_an_edit_since_the_preview_stops_the_whole_change_before_the_first_send(
        project: Project) -> None:
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    _file(project.root, FINAL).write_text(_group_by_job(), encoding="utf-8")
    before = _files(project.root)
    sent: list[str] = []
    with pytest.raises(ValueError, match="all_runs"):
        change.run(example_database.query, sent.append, days=DAYS)
    assert not sent and _files(project.root) == before


def test_removing_a_partition_column_is_refused_before_any_change(project: Project) -> None:
    before = _files(project.root)
    with pytest.raises(ValueError, match="dt"):
        project.change_column("dt", remove=True, from_table=FIRST, to=SECOND)
    assert _files(project.root) == before


def test_a_failed_day_runs_the_next_day_and_retries_only_the_missing_write(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    sent: list[str] = []

    def execute(hive: str) -> None:
        sent.append(hive)
        if hive.startswith(f"INSERT OVERWRITE TABLE {SECOND}") and "2026-09-23" in hive:
            raise RuntimeError("The source was late.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, execute, days=DAYS)
    assert 'days = ["2026-09-23"]' in capsys.readouterr().out
    assert _altered(sent) == CHAIN
    writes = _writes(sent)
    assert len(writes) == 4 and not any(FINAL in hive for hive in writes)
    assert any(SECOND in hive and "2026-09-24" in hive for hive in writes)
    log = _rows(project.root / "admin/log.csv")
    assert any(row["kind"] == "action" and row["table"] == SECOND
               and "2026-09-23" in row["what"] and "fail" in row["what"].lower() for row in log)
    days = _rows(next(project.root.rglob("run_log.csv")))
    assert any(row["run_day"] == "2026-09-23" and row["result"] == "failed"
               and "The source was late." in row["error"] for row in days)
    assert any(row["run_day"] == "2026-09-24" and row["result"] == "ok" for row in days)

    # An unrelated Decision also waits. The interrupted change has to come first.
    other = _file(project.root, "ops.jobs")
    other.write_text('from sqlglot_composer.tables_9 import Table\n'
                     'jobs = Table("ops.jobs", columns={"job_id": "bigint"})\n'
                     'KEY = None  # Decision: choose the Key.\n', encoding="utf-8")
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        report = reopened.check()
        assert not report.ok and "jobs.py" in str(report)
        assert "status" in report.lines[0] and SECOND in report.lines[0]
        assert "2026-09-23" in report.lines[0] and "project.change_column(" in str(report)
        assert 'change.run(query, execute, days=["2026-09-23"])' in str(report)
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        retry: list[str] = []
        resumed.run(example_database.query, retry.append, days=["2026-09-23"])
        assert not _altered(retry)
        assert [hive.split()[3] for hive in _writes(retry)] == [SECOND, FINAL]
        assert "2026-09-23" in _writes(retry)[0]
        assert "jobs.py" in reopened.check().lines[0]


def test_interruption_after_alters_keeps_the_file_records_and_resumes_without_alters(
        project: Project) -> None:
    sent: list[str] = []

    def execute(hive: str) -> None:
        if hive.startswith("INSERT"):
            raise KeyboardInterrupt
        sent.append(hive)

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(KeyboardInterrupt):
        change.run(example_database.query, execute, days=DAYS)
    assert _altered(sent) == CHAIN and not _writes(sent)
    state = _rows(project.root / "admin/lineage/lineage_state.csv")
    assert {row["table"] for row in state if row["column"] == "status"} >= set(CHAIN)
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        report = reopened.check()
        assert not report.ok and "status" in report.lines[0]
        assert "project.change_column(" in str(report) and "change.run(" in str(report)
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        retry: list[str] = []
        resumed.run(example_database.query, retry.append, days=DAYS)
        assert not _altered(retry) and len(_writes(retry)) == 5
        assert reopened.check().ok


def test_an_alter_the_warehouse_refused_is_retried_but_the_first_is_not(
        project: Project) -> None:
    sent: list[str] = []
    before = StandIn(project.table(SECOND))

    def execute(hive: str) -> None:
        sent.append(hive)
        if hive.startswith(f"ALTER TABLE {SECOND} "):
            raise RuntimeError("The warehouse refused the ALTER.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(RuntimeError, match="warehouse refused"):
        change.run(example_database.query, execute, days=DAYS)
    assert _altered(sent) == [FIRST, SECOND] and not _writes(sent)
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        report = reopened.check()
        assert not report.ok and SECOND in report.lines[0] and "status" in report.lines[0]
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        retry: list[str] = []
        resumed.run(before, retry.append, days=DAYS)
        assert before.sent == [f"DESCRIBE {SECOND}"]
        assert _altered(retry) == [SECOND, FINAL]
        assert len(_writes(retry)) == 5 and reopened.check().ok


def test_an_alter_with_a_lost_reply_needs_the_warehouse_columns_before_resuming(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    sent: list[str] = []

    def execute(hive: str) -> None:
        sent.append(hive)
        if hive.startswith(f"ALTER TABLE {SECOND} "):
            raise RuntimeError("The driver lost its connection after the ALTER.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(RuntimeError, match="driver lost"):
        change.run(example_database.query, execute, days=DAYS)
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        instruction = reopened.check().lines[0]
        assert "repeat the two cells" in instruction and "Project reads DESCRIBE" in instruction
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        preview = capsys.readouterr().out
        assert "Project sends this ALTER only if the old columns remain" in preview
        with pytest.raises(ValueError, match="DESCRIBE"):
            resumed.run(_unrecognised_columns, sent.append, days=DAYS)
        assert _altered(sent) == [FIRST, SECOND] and not _writes(sent)
        assert SECOND in reopened.check().lines[0]
        after = StandIn(reopened.table(SECOND))
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        resumed.run(after, sent.append, days=DAYS)
        assert after.sent == [f"DESCRIBE {SECOND}"]
        assert _altered(sent) == CHAIN
        assert len(_writes(sent)) == 5 and reopened.check().ok


def _unrecognised_columns(hive: str) -> pd.DataFrame:
    assert hive == f"DESCRIBE {SECOND}"
    return pd.DataFrame([("job_id", "int", "")])


def test_a_decision_answer_alone_cannot_authorise_an_alter(project: Project) -> None:
    file = _file(project.root, FINAL)
    file.write_text(_group_by_job(), encoding="utf-8")
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, sent.append, days=DAYS)
    lines = file.read_text(encoding="utf-8").splitlines()
    decision = next(line for line in lines if "# Decision:" in line)
    project.write_decision(FINAL, decision.split("=")[0].strip(), True)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(GuardRefused, match="status"):
        resumed.run(example_database.query, sent.append, days=DAYS)
    assert not sent and not project.check().ok


def test_a_decision_on_a_partitioned_table_explains_what_each_select_returns(
        project: Project) -> None:
    file = _file(project.root, FIRST)
    text = _history("run_history", SOURCE).replace("FROM, INSERT_", "AS, FROM, INSERT_")
    text = text.replace("job_runs.job_id, job_runs.dt", 'AS(job_runs.job_id, "job_id")')
    text = text.replace("INSERT_OVERWRITE(run_history)",
                        'INSERT_OVERWRITE(run_history, partition={"dt": "2026-09-23"})')
    file.write_text(text, encoding="utf-8")
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, sent.append, days=DAYS[:1])
    # Only write() includes the new column. The Project still needs it in preview().
    before, write = file.read_text(encoding="utf-8").split("def write()")
    write = write.replace("SELECT(", "SELECT(job_runs.status, ")
    file.write_text(before + "def write()" + write, encoding="utf-8")
    project.write_decision(FIRST, "ADD_STATUS", True)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="status") as error:
        resumed.run(example_database.query, sent.append, days=DAYS[:1])
    assert "leave out any column supplied by partition=" in str(error.value)
    assert not sent and not project.check().ok


def test_a_misplaced_admin_statement_is_refused_before_editing(project: Project) -> None:
    file = _file(project.root, FINAL)
    file.write_text(ALL_RUNS + "\nfrom sqlglot_composer import admin\n"
                    "def session_settings() -> Statement:\n"
                    "    return admin.drop_table(all_runs)\n",
                    encoding="utf-8")
    before = _files(project.root)
    with pytest.raises(ValueError, match="session_settings"):
        project.change_column("status", "string", from_table=FIRST, to=FINAL)
    assert _files(project.root) == before


def test_removal_checks_even_the_last_warehouse_table_before_the_first_alter(
        project: Project) -> None:
    warehouse = StandIn(*(project.table(name) for name in CHAIN))
    warehouse.tables[FINAL].columns["keep_me"] = "string"
    sent: list[str] = []
    before = _files(project.root / "tables")
    change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    with pytest.raises(ValueError, match="DESCRIBE"):
        change.run(warehouse, sent.append, days=DAYS)
    assert warehouse.sent == [f"DESCRIBE {name}" for name in CHAIN]
    assert not sent and _files(project.root / "tables") == before
    assert project.check().ok


@pytest.mark.parametrize("extra", ["", ", only_new_rows=True"])
def test_an_append_cannot_rewrite_existing_days(project: Project, extra: str) -> None:
    file = _file(project.root, FIRST)
    text = _history("run_history", SOURCE).replace("INSERT_OVERWRITE", "INSERT_INTO")
    text = text.replace("INSERT_INTO(run_history)", f"INSERT_INTO(run_history{extra})")
    file.write_text(text.replace("replace_partition", "append"), encoding="utf-8")
    before = _files(project.root)
    with pytest.raises(ValueError, match="INSERT_OVERWRITE"):
        project.change_column("status", "string", from_table=FIRST, to=FINAL)
    assert _files(project.root) == before


def test_a_run_value_in_the_file_is_built_afresh_for_each_day(project: Project) -> None:
    file = _file(project.root, FIRST)
    text = _history("run_history", SOURCE).replace("run_value(today)", "DAY")
    file.write_text(text.replace("KIND =", "DAY = run_value(today)\nKIND ="), encoding="utf-8")
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(example_database.query, sent.append, days=DAYS)
    writes = [hive for hive in _writes(sent) if hive.split()[3] == FIRST]
    assert len(writes) == len(DAYS)
    for day, hive in zip(DAYS, writes):
        assert str(day) in hive and "1970-01-01" not in hive
    assert project.check().ok


def test_partition_columns_out_of_order_stop_the_preview(project: Project) -> None:
    file = _file(project.root, SECOND)
    text = _history("checked_runs", FIRST).replace('"run_id": "bigint", "job_id": "bigint", '
                                                  '"dt": "string"', '"dt": "string", '
                                                  '"run_id": "bigint", "job_id": "bigint"')
    file.write_text(text, encoding="utf-8")
    before = _files(project.root)
    with pytest.raises(ValueError, match="Partition"):
        project.change_column("status", "string", from_table=FIRST, to=FINAL)
    assert _files(project.root) == before


def test_an_answer_cannot_make_a_final_depend_on_another_final(project: Project) -> None:
    other = "mart.other_runs"
    _file(project.root, other).write_text(_history("other_runs", FIRST), encoding="utf-8")
    file = _file(project.root, FINAL)
    # A calculated output needs a Decision. Keep the output name and type.
    text = ALL_RUNS.replace("import FROM,", "import AS, FROM,")
    text = text.replace("SELECT(checked_runs.run_id,",
                        'SELECT(AS(checked_runs.run_id, "run_id"),')
    file.write_text(text, encoding="utf-8")
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=[FINAL, other])
    change.run(example_database.query, sent.append, days=DAYS)
    assert not sent
    project.write_decision(FINAL, "ADD_STATUS", True)
    text = _two_paths().replace("checked_runs.job_id)", "checked_runs.job_id, "
                                "checked_runs.status)")
    text = text.replace('"job_id": "bigint"}', '"job_id": "bigint", "status": "string"}')
    file.write_text(text + "\nADD_STATUS = True  # Decision: Give status.\n", encoding="utf-8")
    resumed = project.change_column("status", "string", from_table=FIRST, to=[FINAL, other])
    with pytest.raises(ValueError, match="inputs"):
        resumed.run(example_database.query, sent.append, days=DAYS)
    assert not sent and not project.check().ok


@pytest.mark.parametrize("record", ["progress", "log"])
def test_a_failed_record_keeps_the_day_pending(
        project: Project, monkeypatch: pytest.MonkeyPatch, record: str) -> None:
    sent: list[str] = []
    save = column_changes.Progress.save
    log = project_9.log_action
    day = "2026-09-23"

    failed = False

    def fail_save(progress: column_changes.Progress, root: Path) -> None:
        nonlocal failed
        if not failed and day in progress.changes[1].written:
            failed = True
            raise OSError("Could not record the write")
        save(progress, root)

    def fail_log(root: str | Path, action: str, table: str, detail: str) -> None:
        if table == SECOND and detail == f"wrote {day}":
            raise OSError("Could not record the write")
        log(root, action, table, detail)

    with monkeypatch.context() as patch:
        if record == "progress":
            patch.setattr(column_changes.Progress, "save", fail_save)
        else:
            patch.setattr(project_9, "log_action", fail_log)
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
        change.run(example_database.query, sent.append, days=DAYS)
    assert not any(FINAL in hive for hive in _writes(sent))
    report = project.check()
    assert not report.ok and SECOND in report.lines[0] and day in report.lines[0]
    actions = _rows(project.root / "admin/log.csv")
    assert not any("completed status" in row["what"] for row in actions)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    retry: list[str] = []
    resumed.run(example_database.query, retry.append, days=[day])
    assert not _altered(retry)
    assert [hive.split()[3] for hive in _writes(retry)] == [SECOND, FINAL]
    assert project.check().ok


@pytest.mark.parametrize("remove", [False, True])
def test_a_literal_list_passes_columns_through(project: Project, remove: bool) -> None:
    file = _file(project.root, SECOND)
    outputs = "run_history.run_id, run_history.job_id, run_history.dt"
    text = _history("checked_runs", FIRST).replace(f"SELECT({outputs})", f"SELECT([{outputs}])")
    file.write_text(text, encoding="utf-8")
    warehouse = StandIn(*(project.table(name) for name in CHAIN))
    sent: list[str] = []
    if remove:
        change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    else:
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(warehouse, sent.append, days=DAYS)
    changed = file.read_text(encoding="utf-8")
    assert changed.count("SELECT([") == 2 and "Decision" not in changed
    if remove:
        assert "run_id" not in changed
    else:
        assert changed.count("run_history.status") == 2
    assert _altered(sent) == CHAIN and len(_writes(sent)) == 5
    assert project.check().ok


def test_lost_reply_to_removal_checks_every_table_on_retry(project: Project) -> None:
    warehouse = StandIn(*(project.table(name) for name in CHAIN))
    sent: list[str] = []

    def execute(hive: str) -> None:
        sent.append(hive)
        name = hive.split()[2]
        del warehouse.tables[name].columns["run_id"]
        if name == SECOND:
            raise RuntimeError("The driver lost its connection.")

    change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    with pytest.raises(RuntimeError, match="driver lost"):
        change.run(warehouse, execute, days=DAYS)
    assert _altered(sent) == [FIRST, SECOND]
    warehouse.tables[FINAL].columns["keep_me"] = "string"
    resumed = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    with pytest.raises(ValueError, match="DESCRIBE"):
        resumed.run(warehouse, sent.append, days=DAYS)
    assert _altered(sent) == [FIRST, SECOND] and not _writes(sent)
    del warehouse.tables[FINAL].columns["keep_me"]
    resumed = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    resumed.run(warehouse, sent.append, days=DAYS)
    assert warehouse.sent == [f"DESCRIBE {name}" for name in CHAIN] * 3
    assert _altered(sent) == CHAIN and len(_writes(sent)) == 5
    assert project.check().ok


def test_an_append_on_just_one_run_day_stops_before_edits(project: Project) -> None:
    file = _file(project.root, FIRST)
    text = _history("run_history", SOURCE).replace("FROM, INSERT_OVERWRITE,",
                                                  "FROM, INSERT_INTO, INSERT_OVERWRITE,")
    text = text.replace("INSERT_OVERWRITE(run_history)",
                        'INSERT_INTO(run_history) if today().isoformat() == "2026-09-23" '
                        'else INSERT_OVERWRITE(run_history)')
    file.write_text(text, encoding="utf-8")
    sent: list[str] = []
    before = _files(project.root)
    with as_of("2026-10-01"):
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
        with pytest.raises(ValueError, match="INSERT_OVERWRITE"):
            change.run(example_database.query, sent.append, days=DAYS)
    assert not sent and _files(project.root) == before
