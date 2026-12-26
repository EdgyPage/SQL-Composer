"""A Project carries a column through History and Rebuilt tables to a final SELECT."""

from __future__ import annotations

import csv
import datetime
import importlib
import os
import re
import stat
import tokenize
from collections.abc import Iterator
from pathlib import Path

import example_database
import pandas as pd
import pytest
from conftest import (
    add_byte_order_mark, project_on_the_path, standing_in, without_the_write,
)

from sqlglot_composer import (
    FROM, SELECT, GuardRefused, Statement, as_of, days_between, project as project_module,
    statement,
)
from sqlglot_composer import column_changes, notebooks
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.project import Project

SOURCE = "ops.job_runs"
FIRST = "mart.run_history"
SECOND = "mart.checked_runs"
FINAL = "mart.all_runs"
CHAIN = [FIRST, SECOND, FINAL]
DAYS = days_between("2026-09-23", "2026-09-24")

JOB_RUNS = '''"""One row per run."""
from sqlglot_composer.saved_tables import Table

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
from sqlglot_composer.saved_tables import SavedTable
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
from sqlglot_composer.saved_tables import SavedTable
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
    with project_on_the_path(tmp_path, ("tables", "building_blocks")):
        Project.start()
        _file(tmp_path, SOURCE).parent.mkdir()
        _file(tmp_path, FIRST).parent.mkdir()
        _file(tmp_path, SOURCE).write_text(JOB_RUNS, encoding="utf-8")
        _file(tmp_path, FIRST).write_text(_history("run_history", SOURCE), encoding="utf-8")
        _file(tmp_path, SECOND).write_text(_history("checked_runs", FIRST), encoding="utf-8")
        _file(tmp_path, FINAL).write_text(ALL_RUNS, encoding="utf-8")
        yield Project(tmp_path)


def _query(hive: str) -> pd.DataFrame:
    """Your query. The Example database holds no Saved table, so a count of the rows a
    SELECT reads from one gives 1."""
    if re.search(r"\bmart\.", hive):
        return pd.DataFrame({"rows": [1]})
    return example_database.query(hive)


def _stand_in(project: Project, names: list[str]) -> StandIn:
    """A warehouse holding these tables, which counts 1 row in any SELECT."""
    return StandIn(*(project.table(name) for name in names), rows=pd.DataFrame({"rows": [1]}))


def _described(warehouse: StandIn) -> list[str]:
    return [hive for hive in warehouse.sent if hive.startswith("DESCRIBE")]


def _store_as_parquet(project: Project) -> None:
    """Hive takes a column out of a Parquet table, and never out of an ORC one."""
    for name in CHAIN:
        file = _file(project.root, name)
        text = file.read_text(encoding="utf-8").replace("    location=",
                                                        '    stored_as="PARQUET", location=')
        text = text.replace('partitioned_by=["dt"], location=', 'partitioned_by=["dt"], '
                            'stored_as="PARQUET", location=')
        file.write_text(text, encoding="utf-8")


def _refuse_as_hive_does(project: Project, hive: str) -> None:
    """Hive's own refusal of REPLACE COLUMNS with fewer columns on an ORC table."""
    if "REPLACE COLUMNS" in hive:
        name = hive.split()[2]
        if project.table(name)._stored_as == "ORC":
            raise RuntimeError(f"Replacing columns cannot drop columns for table {name}. "
                               "SerDe may be incompatible")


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
    change.run(_query, sent.append, days=DAYS)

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
    change.run(_query, sent.append, days=DAYS)
    log = _rows(project.root / "admin/log.csv")
    actions = [row for row in log if row["kind"] == "action"]
    assert any("change_column" in row["what"] and "status" in row["what"] for row in actions)
    assert [row["what"] for row in log if row["kind"] == "sent"
            and row["what"].startswith(("ALTER", "INSERT", "SET"))] == sent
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

    _store_as_parquet(project)
    warehouse = _stand_in(project, CHAIN)
    record_lineage_state(project.root, "before removal")
    before = _files(project.root)
    change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    preview = capsys.readouterr().out
    assert "text" in preview.lower() and "position" in preview.lower()
    assert "wrong headings" in preview and "ORC" in preview and "Parquet" in preview
    assert "History" in preview and "each day in days= not written yet" in preview
    assert "Rebuilt" in preview and "replaces the whole table once" in preview
    assert preview.count("REPLACE COLUMNS") >= 3
    assert not re.search(r"\bDROP\s+(TABLE|PARTITION)\b", preview, re.IGNORECASE)
    assert _files(project.root) == before
    sent: list[str] = []

    def execute(hive: str) -> None:
        _refuse_as_hive_does(project, hive)
        sent.append(hive)

    change.run(warehouse, execute, days=DAYS)
    assert _described(warehouse) == [f"DESCRIBE {name}" for name in CHAIN]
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
    change.run(_query, sent.append, days=DAYS)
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
    change.run(_query, sent.append, days=DAYS)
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
    change.run(_query, sent.append, days=DAYS)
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
    change.run(_query, sent.append, days=DAYS)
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
        resumed.run(_query, sent.append, days=DAYS)
        assert _altered(sent) == CHAIN
        assert "COUNT(*)" in _writes(sent)[-1] and "checked_runs.status" in _writes(sent)[-1]
        assert reopened.check().ok


def test_a_change_that_waits_says_the_runs_over_its_tables_stop_meanwhile(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    _file(project.root, FINAL).write_text(_group_by_job(), encoding="utf-8")
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    capsys.readouterr()
    change.run(_query, lambda hive: None, days=DAYS)
    meanwhile = ("Until this is finished or cancelled, a Scheduled run that writes these "
                 "tables stops.")
    assert meanwhile in " ".join(capsys.readouterr().out.split())
    assert meanwhile in " ".join(" ".join(project.check().lines).split())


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
        change.run(_query, sent.append, days=DAYS)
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
    change.run(_query, execute, days=DAYS)
    assert 'days=["2026-09-23"]' in capsys.readouterr().out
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
    other.write_text('from sqlglot_composer.saved_tables import Table\n'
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
        resumed.run(_query, retry.append, days=["2026-09-23"])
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
        change.run(_query, execute, days=DAYS)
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
        resumed.run(_query, retry.append, days=DAYS)
        assert not _altered(retry) and len(_writes(retry)) == 5
        assert reopened.check().ok


def test_an_alter_the_warehouse_refused_is_retried_but_the_first_is_not(
        project: Project) -> None:
    sent: list[str] = []
    before = _stand_in(project, [SECOND])

    def execute(hive: str) -> None:
        sent.append(hive)
        if hive.startswith(f"ALTER TABLE {SECOND} "):
            raise RuntimeError("The warehouse refused the ALTER.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(RuntimeError, match="warehouse refused"):
        change.run(_query, execute, days=DAYS)
    assert _altered(sent) == [FIRST, SECOND] and not _writes(sent)
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        report = reopened.check()
        assert not report.ok and SECOND in report.lines[0] and "status" in report.lines[0]
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        retry: list[str] = []
        resumed.run(before, retry.append, days=DAYS)
        assert _described(before) == [f"DESCRIBE {SECOND}"]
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
        change.run(_query, execute, days=DAYS)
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
        after = _stand_in(reopened, [SECOND])
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        resumed.run(after, sent.append, days=DAYS)
        assert _described(after) == [f"DESCRIBE {SECOND}"]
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
    change.run(_query, sent.append, days=DAYS)
    lines = file.read_text(encoding="utf-8").splitlines()
    decision = next(line for line in lines if "# Decision:" in line)
    project.write_decision(FINAL, decision.split("=")[0].strip(), True)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(GuardRefused, match="status"):
        resumed.run(_query, sent.append, days=DAYS)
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
    change.run(_query, sent.append, days=DAYS[:1])
    # Only write() includes the new column. The Project still needs it in preview().
    before, write = file.read_text(encoding="utf-8").split("def write()")
    write = write.replace("SELECT(", "SELECT(job_runs.status, ")
    file.write_text(before + "def write()" + write, encoding="utf-8")
    project.write_decision(FIRST, "ADD_STATUS", True)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="status") as error:
        resumed.run(_query, sent.append, days=DAYS[:1])
    assert "leave out any column supplied by partition=" in str(error.value)
    assert not sent and not project.check().ok


@pytest.mark.parametrize("logic, kind", [
    ("job_runs.price * job_runs.rate", "decimal(10,2)"),
    ("job_runs.price * job_runs.avg_retry_secs", "decimal(12,2)"),
    ("job_runs.price - job_runs.tax", "double"),
])
def test_a_decimals_calculation_fills_a_column_of_the_size_you_ask_for(
        project: Project, logic: str, kind: str) -> None:
    # Hive makes price * rate a decimal(21,4), and rounds it as it saves it in a decimal(10,2):
    # the size of the new column is yours to choose (Toolbox 9, ticket 75).
    source = _file(project.root, SOURCE)
    source.write_text(JOB_RUNS.replace('"dt": "string"', '"dt": "string", "price": '
                                       '"decimal(10,2)", "rate": "decimal(10,2)", '
                                       '"tax": "decimal(5,4)"'),
                      encoding="utf-8")
    file = _file(project.root, FIRST)
    sent: list[str] = []
    change = project.change_column("cost", kind, from_table=FIRST, to=FIRST)
    change.run(_rows_counted, sent.append, days=DAYS[:1])
    assert not sent
    text = file.read_text(encoding="utf-8").replace("FROM, INSERT_", "AS, FROM, INSERT_")
    text = text.replace("job_runs.job_id, job_runs.dt",
                        f'job_runs.job_id, AS({logic}, "cost"), job_runs.dt')
    file.write_text(text, encoding="utf-8")
    project.write_decision(FIRST, "ADD_COST", True)

    resumed = project.change_column("cost", kind, from_table=FIRST, to=FIRST)
    resumed.run(_rows_counted, sent.append, days=DAYS[:1])
    assert _altered(sent) == [FIRST]
    assert [logic in hive for hive in _writes(sent)] == [True]


def _rows_counted(hive: str) -> pd.DataFrame:
    """Your query, on a warehouse where any SELECT gives 1 row."""
    return pd.DataFrame({"rows": [1]})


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
    _store_as_parquet(project)
    warehouse = _stand_in(project, CHAIN)
    warehouse.tables[FINAL].columns["keep_me"] = "string"
    sent: list[str] = []
    before = _files(project.root / "tables")
    change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    with pytest.raises(ValueError, match="DESCRIBE"):
        change.run(warehouse, sent.append, days=DAYS)
    assert _described(warehouse) == [f"DESCRIBE {name}" for name in CHAIN]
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
    change.run(_query, sent.append, days=DAYS)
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
    change.run(_query, sent.append, days=DAYS)
    assert not sent
    project.write_decision(FINAL, "ADD_STATUS", True)
    text = _two_paths().replace("checked_runs.job_id)", "checked_runs.job_id, "
                                "checked_runs.status)")
    text = text.replace('"job_id": "bigint"}', '"job_id": "bigint", "status": "string"}')
    file.write_text(text + "\nADD_STATUS = True  # Decision: Give status.\n", encoding="utf-8")
    resumed = project.change_column("status", "string", from_table=FIRST, to=[FINAL, other])
    with pytest.raises(ValueError, match="inputs"):
        resumed.run(_query, sent.append, days=DAYS)
    assert not sent and not project.check().ok


@pytest.mark.parametrize("record", ["progress", "log"])
def test_a_failed_record_keeps_the_day_pending(
        project: Project, monkeypatch: pytest.MonkeyPatch, record: str) -> None:
    sent: list[str] = []
    save = column_changes.Progress.save
    log = project_module.log_action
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
            patch.setattr(project_module, "log_action", fail_log)
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
        change.run(_query, sent.append, days=DAYS)
    assert not any(FINAL in hive for hive in _writes(sent))
    report = project.check()
    assert not report.ok and SECOND in report.lines[0] and day in report.lines[0]
    actions = _rows(project.root / "admin/log.csv")
    assert not any("completed status" in row["what"] for row in actions)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    retry: list[str] = []
    resumed.run(_query, retry.append, days=[day])
    assert not _altered(retry)
    assert [hive.split()[3] for hive in _writes(retry)] == [SECOND, FINAL]
    assert project.check().ok


@pytest.mark.parametrize("remove", [False, True])
def test_a_literal_list_passes_columns_through(project: Project, remove: bool) -> None:
    file = _file(project.root, SECOND)
    outputs = "run_history.run_id, run_history.job_id, run_history.dt"
    text = _history("checked_runs", FIRST).replace(f"SELECT({outputs})", f"SELECT([{outputs}])")
    file.write_text(text, encoding="utf-8")
    _store_as_parquet(project)
    warehouse = _stand_in(project, CHAIN)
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
    _store_as_parquet(project)
    warehouse = _stand_in(project, CHAIN)
    sent: list[str] = []

    def execute(hive: str) -> None:
        _refuse_as_hive_does(project, hive)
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
    assert _described(warehouse) == [f"DESCRIBE {name}" for name in CHAIN] * 3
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
            change.run(_query, sent.append, days=DAYS)
    assert not sent and _files(project.root) == before


# A Building block a table's file reads


def _any_day_has_rows(hive: str) -> pd.DataFrame:
    """Your query, on a warehouse that holds rows for every day, today's among them."""
    return pd.DataFrame({"rows": [1]})


def _take_the_day_from_a_block(project: Project, name: str, day: str,
                               imported_in_write: bool = False) -> None:
    """Have a table's file take its day from building_blocks/the_day.py, worked out there as
    Python imports it."""
    block = project.root / "building_blocks/the_day.py"
    block.write_text('"""The day a SELECT reads."""\n'
                     f"from sqlglot_composer import run_value, today\n\nDAY = {day}\n",
                     encoding="utf-8")
    file = _file(project.root, name)
    text = file.read_text(encoding="utf-8").replace("run_value(today)", "DAY")
    line = "from building_blocks.the_day import DAY\n"
    if imported_in_write:
        text = text.replace("    return statement(", f"    {line}    return statement(")
    else:
        text = text.replace("from sqlglot_composer.saved_tables",
                            f"{line}from sqlglot_composer.saved_tables")
    file.write_text(text, encoding="utf-8")


def _read_one_day(project: Project) -> None:
    """The Rebuilt table keeps just today's runs."""
    text = ALL_RUNS.replace("FROM(checked_runs, reads_all_partitions=True)",
                            "FROM(checked_runs), WHERE(equals(checked_runs.dt, "
                            "run_value(today)))")
    text = text.replace("import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, "
                        "statement\n",
                        "import (\n    FROM, INSERT_OVERWRITE, SELECT, WHERE, Statement, "
                        "create_table, equals,\n    run_value, statement, today,\n)\n")
    _file(project.root, FINAL).write_text(text, encoding="utf-8")


def _days_written(sent: list[str], name: str) -> list[list[str]]:
    """The days each write of a table names."""
    return [re.findall(r"\d{4}-\d\d-\d\d", hive) for hive in _writes(sent)
            if hive.split()[3] == name]


@pytest.mark.parametrize("day", ["today().isoformat()", "run_value(today)"])
def test_a_day_in_a_building_block_is_worked_out_for_each_run_day(
        project: Project, day: str) -> None:
    _take_the_day_from_a_block(project, FIRST, day)
    project.table(FIRST)  # as a notebook that has used the table holds it
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_any_day_has_rows, sent.append, days=DAYS)
    assert _days_written(sent, FIRST) == [["2026-09-23"], ["2026-09-24"]]
    assert project.check().ok


@pytest.mark.parametrize("day", ["today().isoformat()", "run_value(today)"])
def test_a_building_block_imported_in_write_is_read_for_each_run_day(
        project: Project, day: str) -> None:
    _take_the_day_from_a_block(project, FIRST, day, imported_in_write=True)
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_any_day_has_rows, sent.append, days=DAYS)
    assert not sent  # write() does more than return a statement, so its SELECT is the user's

    file = _file(project.root, FIRST)
    file.write_text(file.read_text(encoding="utf-8").replace(
        "job_runs.job_id,", "job_runs.job_id, job_runs.status,"), encoding="utf-8")
    project.write_decision(FIRST, "ADD_STATUS", True)
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_any_day_has_rows, sent.append, days=DAYS)
    assert _days_written(sent, FIRST) == [["2026-09-23"], ["2026-09-24"]]
    assert project.check().ok


def test_an_append_a_building_block_chooses_on_one_run_day_stops_before_edits(
        project: Project) -> None:
    _take_the_day_from_a_block(project, FIRST, "today().isoformat()", imported_in_write=True)
    file = _file(project.root, FIRST)
    text = file.read_text(encoding="utf-8").replace("FROM, INSERT_OVERWRITE,",
                                                    "FROM, INSERT_INTO, INSERT_OVERWRITE,")
    file.write_text(text.replace(
        "INSERT_OVERWRITE(run_history)", 'INSERT_INTO(run_history) if DAY == "2026-09-24" '
        "else INSERT_OVERWRITE(run_history)"), encoding="utf-8")
    before = _files(project.root)
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="INSERT_INTO cannot rewrite"):
        change.run(_any_day_has_rows, sent.append, days=DAYS)
    assert not sent and _files(project.root) == before


@pytest.mark.parametrize(("day", "open_since"), [
    ("today().isoformat()", "2026-09-20"),
    ("run_value(today)", "2026-09-20"),
    ("run_value(today)", None),
])
def test_a_rebuilt_table_reads_a_building_blocks_day_as_of_now(
        project: Project, day: str, open_since: str | None) -> None:
    _read_one_day(project)
    _take_the_day_from_a_block(project, FINAL, day)
    if open_since is not None:
        with as_of(open_since):
            project.table(FINAL)  # a notebook left open since then
    sent: list[str] = []
    with as_of("2026-09-25"):
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
        change.run(_any_day_has_rows, sent.append, days=DAYS)
    assert _writes(sent)[-1].startswith(f"INSERT OVERWRITE TABLE {FINAL}")
    assert "checked_runs.dt = '2026-09-25'" in _writes(sent)[-1]


@pytest.mark.parametrize("edited_while_waiting", [False, True])
def test_a_preview_leaves_no_stand_in_for_the_notebooks_next_import(
        project: Project, edited_while_waiting: bool) -> None:
    if edited_while_waiting:
        _file(project.root, FINAL).write_text(_group_by_job(), encoding="utf-8")
        change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
        change.run(_query, example_database.execute, days=DAYS)
    _take_the_day_from_a_block(project, FIRST, "run_value(today)", imported_in_write=True)
    project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with as_of("2026-09-25"):
        block = importlib.import_module("building_blocks.the_day")
        assert "2026-09-25" in str(block.DAY)


@pytest.mark.parametrize("alter_works", [False, True])
def test_a_run_leaves_no_stand_in_for_the_notebooks_next_import(
        project: Project, alter_works: bool) -> None:
    _take_the_day_from_a_block(project, FIRST, "run_value(today)")

    def execute(hive: str) -> None:
        if not alter_works:
            raise RuntimeError("The warehouse refused the ALTER.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    if alter_works:
        change.run(_any_day_has_rows, execute, days=DAYS)
    else:
        with pytest.raises(RuntimeError, match="warehouse refused"):
            change.run(_any_day_has_rows, execute, days=DAYS)
    with as_of("2026-09-25"):
        block = importlib.import_module("building_blocks.the_day")
        assert "2026-09-25" in str(block.DAY)


RUN_COLUMNS = '''"""The columns of each run."""
from sqlglot_composer import Column
from tables.mart.checked_runs import checked_runs


def run_columns() -> list[Column]:
    return [checked_runs.run_id, checked_runs.job_id]
'''


def test_a_building_block_edited_while_the_change_waits_is_read_as_it_is_now(
        project: Project) -> None:
    block = project.root / "building_blocks/run_columns.py"
    block.write_text(RUN_COLUMNS, encoding="utf-8")
    text = ALL_RUNS.replace("SELECT(checked_runs.run_id, checked_runs.job_id)",
                            "SELECT(*run_columns())")
    _file(project.root, FINAL).write_text(
        text.replace("from sqlglot_composer.saved_tables",
                     "from building_blocks.run_columns import run_columns\n"
                     "from sqlglot_composer.saved_tables"), encoding="utf-8")
    project.table(FINAL)  # as a notebook that has used the table holds it
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, sent.append, days=DAYS)
    assert not sent

    # The SELECT is in the block, so the user adds the column there.
    block.write_text(RUN_COLUMNS.replace("checked_runs.job_id]",
                                         "checked_runs.job_id, checked_runs.status]"),
                     encoding="utf-8")
    project.write_decision(FINAL, "ADD_STATUS", True)
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    resumed.run(_query, sent.append, days=DAYS)
    assert _altered(sent) == CHAIN and "checked_runs.status" in _writes(sent)[-1]
    assert project.check().ok
    block_now = importlib.import_module("building_blocks.run_columns")
    assert len(block_now.run_columns()) == 3


# A column taken out of an ORC table


def test_taking_a_column_out_of_an_orc_table_is_refused_with_the_way_that_works(
        project: Project) -> None:
    before = _files(project.root)
    sent: list[str] = []

    def execute(hive: str) -> None:
        sent.append(hive)
        _refuse_as_hive_does(project, hive)

    with pytest.raises(ValueError, match="ORC") as error:
        change = project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
        change.run(_stand_in(project, CHAIN), execute, days=DAYS)
    assert FIRST in str(error.value) and "REPLACE COLUMNS" in str(error.value)
    fix = str(error.value).split("Usual fix:")[1]
    assert "run_id" in fix and "NULL" in fix and "keep" in fix.lower()
    assert not sent and _files(project.root) == before


# A table's file edited while a change waits


def _fail_the_second_table_on_the_first_day(project: Project) -> None:
    """The change waits: the first table has both days, the second only the later one."""
    def execute(hive: str) -> None:
        if hive.startswith(f"INSERT OVERWRITE TABLE {SECOND}") and "2026-09-23" in hive:
            raise RuntimeError("The SELECT was wrong.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, execute, days=DAYS)


@pytest.mark.parametrize(("edited", "written_again"), [
    (SOURCE, [FIRST, SECOND, FIRST, SECOND, FINAL]),
    (FIRST, [FIRST, SECOND, FIRST, SECOND, FINAL]),
    (SECOND, [SECOND, SECOND, FINAL]),
])
def test_a_file_edited_while_the_change_waits_writes_it_and_its_readers_again(
        project: Project, capsys: pytest.CaptureFixture[str], edited: str,
        written_again: list[str]) -> None:
    _fail_the_second_table_on_the_first_day(project)
    file = _file(project.root, edited)
    text = file.read_text(encoding="utf-8")
    file.write_text(text + "# The SELECT is right now.\n", encoding="utf-8")
    capsys.readouterr()
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        sent: list[str] = []
        resumed.run(_query, sent.append, days=DAYS)
        assert "+# The SELECT is right now." in capsys.readouterr().out
        assert not _altered(sent)
        assert [hive.split()[3] for hive in _writes(sent)] == written_again
        assert reopened.check().ok


def test_the_mended_select_is_the_one_the_resumed_change_sends(project: Project) -> None:
    _fail_the_second_table_on_the_first_day(project)
    file = _file(project.root, SECOND)
    text = file.read_text(encoding="utf-8").replace("equals,", "all_of, at_least, equals,")
    text = text.replace("WHERE(equals(run_history.dt, run_value(today)))",
                        "WHERE(all_of(equals(run_history.dt, run_value(today)),\n"
                        "                                  at_least(run_history.run_id, 90)))")
    file.write_text(text, encoding="utf-8")
    with project_on_the_path(project.root, ("tables",)):
        reopened = Project(project.root)
        resumed = reopened.change_column("status", "string", from_table=FIRST, to=FINAL)
        sent: list[str] = []
        resumed.run(_query, sent.append, days=DAYS)
        second = [hive for hive in _writes(sent) if hive.split()[3] == SECOND]
        assert len(second) == 2 and all("run_id >= 90" in hive for hive in second)
        assert reopened.check().ok


# A Building block edited while a change waits, or while it runs (ticket 80)

LEAST_RUN = "building_blocks/least_run.py"


def _write_least_run(project: Project, run_id: int) -> None:
    (project.root / LEAST_RUN).write_text(
        f'"""The first run a SELECT reads."""\nLEAST_RUN = {run_id}\n', encoding="utf-8")


def _take_the_least_run_from_a_block(project: Project, name: str,
                                     module: str = "building_blocks.least_run") -> None:
    """Have a History table's file read runs from LEAST_RUN on, as a Building block gives it."""
    file = _file(project.root, name)
    text = file.read_text(encoding="utf-8").replace("equals,", "all_of, at_least, equals,")
    text = re.sub(r"WHERE\((equals\((\w+)\.dt, run_value\(today\)\))\)",
                  r"WHERE(all_of(\1, at_least(\2.run_id, LEAST_RUN)))", text)
    file.write_text(text.replace("from sqlglot_composer.saved_tables",
                                 f"from {module} import LEAST_RUN\n"
                                 "from sqlglot_composer.saved_tables"), encoding="utf-8")


def _with_status(name: str, text: str) -> str:
    """A table's file with the column status, as the change writes it in its columns and in both
    of its SELECTs."""
    if name == FINAL:
        text = text.replace('"job_id": "bigint"}', '"job_id": "bigint", "status": "string"}')
        return text.replace("checked_runs.job_id)", "checked_runs.job_id, checked_runs.status)")
    text = text.replace('"job_id": "bigint", ', '"job_id": "bigint", "status": "string", ')
    return re.sub(r"(\w+)\.job_id, ", r"\1.job_id, \1.status, ", text)


def _change_again(project: Project, days: list[datetime.date | int | str] = DAYS
                  ) -> list[str]:
    """Repeat the two cells in a notebook opened since, and give what they send."""
    sent: list[str] = []
    with project_on_the_path(project.root, ("tables", "building_blocks")):
        resumed = Project(project.root).change_column("status", "string", from_table=FIRST,
                                                      to=FINAL)
        resumed.run(_query, sent.append, days=days)
    return sent


@pytest.mark.parametrize(("read_by", "written_again"), [
    (FIRST, [FIRST, SECOND, FIRST, SECOND, FINAL]),
    (SECOND, [SECOND, SECOND, FINAL]),
])
def test_a_building_block_edited_while_the_change_waits_writes_its_readers_again(
        project: Project, capsys: pytest.CaptureFixture[str], read_by: str,
        written_again: list[str]) -> None:
    _write_least_run(project, 1)
    _take_the_least_run_from_a_block(project, read_by)
    _fail_the_second_table_on_the_first_day(project)
    _write_least_run(project, 90)
    capsys.readouterr()

    sent = _change_again(project)

    printed = capsys.readouterr().out
    assert LEAST_RUN in printed and "+LEAST_RUN = 90" in printed
    assert not _altered(sent)
    assert [hive.split()[3] for hive in _writes(sent)] == written_again
    from_the_block = [hive for hive in _writes(sent) if hive.split()[3] == read_by]
    assert all("run_id >= 90" in hive for hive in from_the_block)
    assert project.check().ok


def test_check_gives_each_day_again_once_a_building_block_is_edited(project: Project) -> None:
    _write_least_run(project, 1)
    _take_the_least_run_from_a_block(project, FIRST)
    _fail_the_second_table_on_the_first_day(project)
    assert 'days=["2026-09-23"])' in str(project.check())

    _write_least_run(project, 90)

    assert 'days=["2026-09-23", "2026-09-24"])' in str(project.check())


def test_a_building_block_another_block_imports_counts_as_the_tables_own(
        project: Project) -> None:
    _write_least_run(project, 1)
    (project.root / "building_blocks/limits.py").write_text(
        "from building_blocks.least_run import LEAST_RUN\n", encoding="utf-8")
    _take_the_least_run_from_a_block(project, SECOND, "building_blocks.limits")
    _fail_the_second_table_on_the_first_day(project)
    _write_least_run(project, 90)

    second = [hive for hive in _writes(_change_again(project)) if hive.split()[3] == SECOND]

    assert len(second) == 2 and all("run_id >= 90" in hive for hive in second)


def test_a_building_block_first_read_while_the_change_waits_is_held_from_then_on(
        project: Project) -> None:
    _fail_the_second_table_on_the_first_day(project)
    _write_least_run(project, 1)
    _take_the_least_run_from_a_block(project, SECOND)
    _fail_the_second_table_on_the_first_day(project)
    _write_least_run(project, 90)

    second = [hive for hive in _writes(_change_again(project)) if hive.split()[3] == SECOND]

    assert len(second) == 2 and all("run_id >= 90" in hive for hive in second)


def test_a_building_block_no_table_reads_any_more_can_go_while_the_change_waits(
        project: Project) -> None:
    _write_least_run(project, 1)
    text = _file(project.root, SECOND).read_text(encoding="utf-8")
    _take_the_least_run_from_a_block(project, SECOND)
    _fail_the_second_table_on_the_first_day(project)
    _file(project.root, SECOND).write_text(_with_status(SECOND, text), encoding="utf-8")
    (project.root / LEAST_RUN).unlink()

    sent = _change_again(project)

    assert [hive.split()[3] for hive in _writes(sent)] == [SECOND, SECOND, FINAL]
    assert project.check().ok


def test_a_building_block_edited_while_the_change_runs_leaves_no_day_as_the_old_one_wrote_it(
        project: Project) -> None:
    _write_least_run(project, 1)
    _take_the_least_run_from_a_block(project, FIRST)
    sent: list[str] = []

    def execute(hive: str) -> None:
        sent.append(hive)
        if hive.startswith(f"INSERT OVERWRITE TABLE {FIRST}") and "2026-09-23" in hive:
            _write_least_run(project, 90)

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, execute, days=DAYS)
    assert not project.check().ok  # it waits, as when a table's own file is edited
    sent += _change_again(project)

    last_write = {}  # of each day of the table the block's reader fills
    for hive in _writes(sent):
        if hive.split()[3] == FIRST:
            [day] = set(re.findall(r"2026-09-\d\d", hive))
            last_write[day] = hive
    assert sorted(last_write) == [day.isoformat() for day in DAYS]
    assert all("run_id >= 90" in hive for hive in last_write.values())
    assert project.check().ok


# A file with a byte order mark, or in another encoding (ticket 80)


@pytest.mark.parametrize(("has_the_mark", "newline"), [
    (True, "\n"), (True, "\r\n"), (False, "\r\n"),
], ids=["mark", "mark_and_windows_lines", "windows_lines"])
def test_a_file_is_written_without_its_byte_order_mark_and_every_other_byte_kept(
        project: Project, has_the_mark: bool, newline: str) -> None:
    texts = {}
    for name in CHAIN:
        file = _file(project.root, name)
        texts[name] = file.read_text(encoding="utf-8").replace("\n", newline)
        file.write_bytes(texts[name].encode("utf-8"))
        if has_the_mark:
            add_byte_order_mark(file)
    sent: list[str] = []

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, sent.append, days=DAYS)

    assert _altered(sent) == CHAIN and len(_writes(sent)) == 5
    for name, text in texts.items():
        written = _file(project.root, name).read_bytes()
        assert written == _with_status(name, text).encode("utf-8")
    assert project.check().ok


def test_a_change_leaves_python_the_text_of_a_file_in_the_encoding_it_names(
        project: Project) -> None:
    """Written in UTF-8 under a line that names another, each accent would turn into others."""
    file = _file(project.root, FIRST)
    text = file.read_text(encoding="utf-8")
    file.write_bytes(f"# -*- coding: cp1252 -*-\n# Les runs de Zoé\n{text}".encode("cp1252"))

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, example_database.execute, days=DAYS)

    with tokenize.open(file) as written:
        code = written.read()
    assert "# Les runs de Zoé\n" in code and "job_runs.status" in code
    assert project.check().ok


def test_a_refused_change_leaves_a_file_with_a_byte_order_mark_as_it_was(
        project: Project) -> None:
    _file(project.root, FIRST).write_text(_into_the_days_partition(
        "run_history", SOURCE, "FROM(job_runs, reads_all_partitions=True)"), encoding="utf-8")
    for name in CHAIN:
        add_byte_order_mark(_file(project.root, name))
    before = _files(project.root)
    sent: list[str] = []

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="Run day"):
        change.run(_query, sent.append, days=DAYS)

    assert not sent and _files(project.root) == before


def test_a_byte_order_mark_added_while_the_change_waits_writes_no_row_again(
        project: Project) -> None:
    _fail_the_second_table_on_the_first_day(project)
    for name in [SOURCE, FIRST]:
        add_byte_order_mark(_file(project.root, name))

    sent = _change_again(project, ["2026-09-23"])

    assert [hive.split()[3] for hive in _writes(sent)] == [SECOND, FINAL]


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_a_run_that_reads_the_column_in_a_block_of_a_block_is_named_in_any_encoding(
        project: Project, capsys: pytest.CaptureFixture[str], encoding: str) -> None:
    _store_as_parquet(project)
    (project.root / "building_blocks/run_ids.py").write_text(
        "from tables.mart.run_history import run_history\n\nRUN_ID = run_history.run_id\n",
        encoding="utf-8")
    first_line = "# -*- coding: cp1252 -*-\n" if encoding == "cp1252" else ""
    (project.root / "building_blocks/team.py").write_bytes(
        f"{first_line}# Les runs de Zoé\nfrom building_blocks.run_ids import RUN_ID\n"
        .encode(encoding))
    project.new_scheduled_run("weekly_ids")
    notebooks.write_notebook(project.root / "scheduled_runs/weekly_ids/weekly_ids.ipynb",
                             [("code", "from building_blocks.team import RUN_ID")])
    capsys.readouterr()

    project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)

    assert "Scheduled run weekly_ids" in capsys.readouterr().out


# Cancelling a change


def test_cancelling_puts_back_the_file_whose_alter_was_not_sent_and_says_which_were(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    before = _files(project.root / "tables")

    def execute(hive: str) -> None:
        if hive.startswith(f"ALTER TABLE {SECOND} "):
            raise RuntimeError("The warehouse refused the ALTER.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(RuntimeError, match="warehouse refused"):
        change.run(_query, execute, days=DAYS)
    capsys.readouterr()
    report = project.cancel_column_change()

    said = f"{capsys.readouterr().out}\n{report}".splitlines()
    for name in [FIRST, SECOND]:
        assert any("ALTER" in line and name in line for line in said)
        assert "status" in _file(project.root, name).read_text(encoding="utf-8")
    final = _file(project.root, FINAL)
    assert final.read_bytes() == before[final]
    assert any(final.relative_to(project.root).as_posix() in line for line in said)


def test_a_cancelled_change_is_archived_and_logged_and_another_can_start(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    _fail_the_second_table_on_the_first_day(project)
    project.cancel_column_change()
    assert not (project.root / "admin/change_column/pending.json").exists()
    assert len(list((project.root / "admin/removed").rglob("pending.json"))) == 1
    log = _rows(project.root / "admin/log.csv")
    assert any(row["kind"] == "action" and "cancel" in row["what"] and "status" in row["what"]
               for row in log)
    assert project.check().ok
    capsys.readouterr()
    project.change_column("note", "string", from_table=FIRST, to=FINAL)
    assert f"ALTER TABLE {FIRST} ADD COLUMNS" in capsys.readouterr().out


def test_cancelling_while_a_decision_waits_puts_every_file_back(project: Project) -> None:
    _file(project.root, FINAL).write_text(_group_by_job(), encoding="utf-8")
    before = _files(project.root / "tables")
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, sent.append, days=DAYS)
    project.cancel_column_change()
    assert not sent and _files(project.root / "tables") == before
    assert project.check().ok


# Days that can't be made again


def _into_the_days_partition(name: str, source: str, where: str) -> str:
    """A History table written into the Run day's Partition, whatever rows its SELECT gives."""
    table = source.split(".")[1]
    text = _history(name, source).replace(f"{table}.job_id, {table}.dt)", f"{table}.job_id)")
    text = text.replace(f"INSERT_OVERWRITE({name})",
                        f'INSERT_OVERWRITE({name}, partition={{"dt": run_value(today)}})')
    text = text.replace("equals, run_value", "equals, last_n_days, run_value")
    return text.replace(f"FROM({table}), WHERE(equals({table}.dt, run_value(today)))", where)


def test_a_day_that_gives_no_rows_is_not_written_until_you_accept_it(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    where = "FROM(job_runs), WHERE(equals(job_runs.dt, run_value(today)))"
    _file(project.root, FIRST).write_text(
        _into_the_days_partition("run_history", SOURCE, where), encoding="utf-8")
    counted: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        counted.append(hive)
        return _query(hive)

    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    capsys.readouterr()
    change.run(query, sent.append, days=["2020-01-01", "2026-09-24"])
    printed = capsys.readouterr().out
    assert any("COUNT(" in hive and "2020-01-01" in hive and "ops.job_runs" in hive
               for hive in counted)
    first = [hive for hive in _writes(sent) if hive.split()[3] == FIRST]
    assert len(first) == 1 and "2026-09-24" in first[0]
    assert any(FIRST in line and "2020-01-01" in line and "no rows" in line
               for line in printed.splitlines())
    assert 'empty_days=["2020-01-01"]' in printed and "switched off" not in printed

    accepted: list[str] = []
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    resumed.run(query, accepted.append, days=["2020-01-01"], empty_days=["2020-01-01"])
    assert [hive.split()[3] for hive in _writes(accepted)] == [FIRST, SECOND, FINAL]
    assert "2020-01-01" in _writes(accepted)[0]
    assert project.check().ok


@pytest.mark.parametrize("where", [
    "FROM(job_runs, reads_all_partitions=True)",
    'FROM(job_runs), WHERE(equals(job_runs.dt, "2026-09-24"))',
])
def test_a_history_write_that_reads_nothing_by_the_run_day_is_refused_unless_you_say_so(
        project: Project, where: str) -> None:
    _file(project.root, FIRST).write_text(
        _into_the_days_partition("run_history", SOURCE, where), encoding="utf-8")
    before = _files(project.root)
    sent: list[str] = []
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="Run day") as error:
        change.run(_query, sent.append, days=DAYS)
    assert FIRST in str(error.value) and SECOND not in str(error.value)
    assert f'same_rows_each_day=["{FIRST}"]' in str(error.value)
    assert "switched off" not in str(error.value)
    assert not sent and _files(project.root) == before

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, sent.append, days=DAYS, same_rows_each_day=[FIRST])
    assert len(_writes(sent)) == 5 and project.check().ok


def test_a_select_mended_to_read_nothing_by_the_run_day_is_refused_on_resuming(
        project: Project) -> None:
    _fail_the_second_table_on_the_first_day(project)
    _file(project.root, FIRST).write_text(
        _file(project.root, FIRST).read_text(encoding="utf-8").replace(
            "WHERE(equals(job_runs.dt, run_value(today)))",
            'WHERE(equals(job_runs.dt, "2026-09-24"))'),
        encoding="utf-8")
    sent: list[str] = []
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    with pytest.raises(ValueError, match="Run day") as error:
        resumed.run(_query, sent.append, days=DAYS)
    assert f'same_rows_each_day=["{FIRST}"]' in str(error.value) and not sent

    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    resumed.run(_query, sent.append, days=DAYS, same_rows_each_day=[FIRST])
    assert len(_writes(sent)) == 5 and project.check().ok


def test_the_preview_says_the_days_rows_are_replaced(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    project.change_column("status", "string", from_table=FIRST, to=SECOND)
    lines = capsys.readouterr().out.splitlines()
    assert any("replace" in line and "rows" in line and "day" in line for line in lines)


# A day written again


def _fail_the_first_day_then_retry_it(project: Project) -> list[str]:
    """The writes a retry of 2026-09-23 sends, after the first table failed on that day."""
    def execute(hive: str) -> None:
        if hive.startswith(f"INSERT OVERWRITE TABLE {FIRST}") and "2026-09-23" in hive:
            raise RuntimeError("The source was late.")

    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, execute, days=DAYS)
    sent: list[str] = []
    resumed = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    resumed.run(_query, sent.append, days=["2026-09-23"])
    return _writes(sent)


def test_a_retried_day_writes_the_later_days_of_a_table_with_a_rolling_window_again(
        project: Project) -> None:
    where = "FROM(run_history), WHERE(last_n_days(run_history.dt, 2))"
    _file(project.root, SECOND).write_text(
        _into_the_days_partition("checked_runs", FIRST, where), encoding="utf-8")
    writes = _fail_the_first_day_then_retry_it(project)
    assert [hive.split()[3] for hive in writes] == [FIRST, SECOND, SECOND, FINAL]
    assert "PARTITION(dt = '2026-09-23')" in writes[1]
    assert "PARTITION(dt = '2026-09-24')" in writes[2]
    assert project.check().ok


def test_a_retried_day_writes_the_later_days_of_a_table_that_reads_itself_again(
        project: Project) -> None:
    where = ("FROM(run_history), ANTI_JOIN(checked_runs, ON=all_of(\n"
             "                         equals(checked_runs.run_id, run_history.run_id),\n"
             "                         last_n_days(checked_runs.dt, 1))),\n"
             "                     WHERE(equals(run_history.dt, run_value(today)))")
    text = _into_the_days_partition("checked_runs", FIRST, where)
    text = text.replace("import (\n    FROM,", "import (\n    ANTI_JOIN, FROM, all_of,")
    _file(project.root, SECOND).write_text(text, encoding="utf-8")
    writes = _fail_the_first_day_then_retry_it(project)
    assert [hive.split()[3] for hive in writes] == [FIRST, SECOND, SECOND, FINAL]
    assert "PARTITION(dt = '2026-09-24')" in writes[2]
    assert project.check().ok


# Readers of a column taken out


def _weekly_run(project: Project, name: str, column: str) -> None:
    """A Scheduled run whose SELECT reads one column of the first table."""
    project.new_scheduled_run(name)
    notebook = project.root / "scheduled_runs" / name / f"{name}.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), start=1):
        if text.startswith("# scheduled"):
            notebooks.write_cell_text(notebook, number, f"""# scheduled
from sqlglot_composer import FROM, SELECT, WHERE, Statement, equals, statement
from tables.mart.run_history import run_history


def statements() -> dict[str, Statement]:
    return {{"runs": statement(SELECT(run_history.{column}), FROM(run_history),
                              WHERE(equals(run_history.dt, "2026-09-24")))}}
""")


def test_taking_a_column_out_lists_each_reader_outside_the_path_before_any_edit(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    _store_as_parquet(project)
    text = ALL_RUNS.replace("checked_runs", "run_history")
    _file(project.root, "mart.unused_runs").write_text(text.replace("all_runs", "unused_runs"),
                                                       encoding="utf-8")
    text = text.replace('"run_id": "bigint", ', "").replace("run_history.run_id, ", "")
    _file(project.root, "mart.job_list").write_text(text.replace("all_runs", "job_list"),
                                                    encoding="utf-8")
    _weekly_run(project, "weekly_ids", "run_id")
    _weekly_run(project, "weekly_jobs", "job_id")
    before = _files(project.root)
    capsys.readouterr()
    project.change_column("run_id", from_table=FIRST, to=FINAL, remove=True)
    preview = capsys.readouterr().out
    assert "mart.unused_runs" in preview and "weekly_ids" in preview
    assert "mart.job_list" not in preview and "weekly_jobs" not in preview
    assert _files(project.root) == before


# Files while a Decision waits, and after an edit


def test_only_the_file_that_needs_the_decision_is_edited_while_it_waits(
        project: Project) -> None:
    final = _file(project.root, FINAL)
    final.write_text(_group_by_job(), encoding="utf-8")
    before = _files(project.root / "tables")
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, example_database.execute, days=DAYS)
    after = _files(project.root / "tables")
    assert [path for path in after if after[path] != before[path]] == [final]
    with project_on_the_path(project.root, ("tables",)):
        assert "status" not in Project(project.root).table(FIRST).hive()


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no permission bits for a file")
def test_an_edited_file_keeps_its_permissions(project: Project) -> None:
    for name in CHAIN:
        _file(project.root, name).chmod(0o664)
    change = project.change_column("status", "string", from_table=FIRST, to=FINAL)
    change.run(_query, example_database.execute, days=DAYS)
    for name in CHAIN:
        assert stat.S_IMODE(_file(project.root, name).stat().st_mode) == 0o664


def test_a_failed_day_speaks_of_the_column_change_and_never_of_a_days_cell(
        project: Project, capsys: pytest.CaptureFixture[str]) -> None:
    _fail_the_second_table_on_the_first_day(project)
    printed = capsys.readouterr().out
    # The one line on Scheduled runs says what the waiting change does to them (ticket 92).
    meanwhile = ("Until this is finished or cancelled, a Scheduled run that writes these "
                 "tables stops.\n")
    assert printed.count(meanwhile) == 1
    assert "Days cell" not in printed
    assert "Scheduled run" not in printed.replace(meanwhile, "")
    failed = next(line for line in printed.splitlines() if "The SELECT was wrong." in line)
    assert "column change" in failed.lower() and "2026-09-23" in failed
    assert 'change.run(query, execute, days=["2026-09-23"])' in printed
