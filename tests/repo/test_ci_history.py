"""CI's run history (Build and CI, ticket 03): `tools/ci_history.py` reads only the files the
`gh` commands it prints saved, adds a row per job of each finished run runs.csv doesn't hold
yet, and draws report.html from runs.csv alone.

The saved runs in `tests/fixtures/ci_history/` are `gh`'s output cut down to what is read:
101, a dev run before sharding, one job failing, at a commit with no seconds file; 202, a dev
run in two shards, at a commit whose seconds file plans them, with `--durations` lines; 303, a
nightly run measuring coverage; and 404, a run still going.
"""

from __future__ import annotations

import ast
import shutil
from pathlib import Path

import ci_history
import local_paths
import offline_policy

ROOT = Path(__file__).resolve().parents[2]
SAVED = ROOT / "tests" / "fixtures" / "ci_history"
# The first run of dev's CI, on 2026-09-26, which runs.csv holds from the first.
FIRST_DEV_RUN = "36207606254"


def rows_by_job(runs_file: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    """runs.csv's rows at `runs_file`, by their run, configuration and shard."""
    return {(row["run"], row["configuration"], row["shard"]): row
            for row in ci_history.read_runs(runs_file)}


def test_add_writes_a_row_per_job_of_each_finished_run(tmp_path: Path) -> None:
    runs_file = tmp_path / "runs.csv"
    assert ci_history.add_runs(SAVED, runs_file) == 3
    rows = rows_by_job(runs_file)
    assert sorted(rows) == [("101", "sqlglot 30.23.0", ""), ("101", "sqlglot 30.34.0", ""),
                            ("202", "sqlglot 30.23.0", "1"), ("202", "sqlglot 30.23.0", "2"),
                            ("303", "sqlglot 30.19.0", "")]
    assert rows["101", "sqlglot 30.34.0", ""] == {
        "run": "101", "commit": "1" * 40, "date": "2026-12-01T09:00:00Z", "workflow": "dev",
        "configuration": "sqlglot 30.34.0", "shard": "", "wall_minutes": "9.0",
        "conclusion": "failure", "planned_minutes": "", "slowest_file": "",
        "tests": "10880", "coverage": ""}
    assert rows["101", "sqlglot 30.23.0", ""]["wall_minutes"] == "8.0"
    assert rows["303", "sqlglot 30.19.0", ""]["workflow"] == "nightly"


def test_the_columns_are_the_tickets() -> None:
    assert ci_history.COLUMNS == (
        "run", "commit", "date", "workflow", "configuration", "shard", "wall_minutes",
        "conclusion", "planned_minutes", "slowest_file", "tests", "coverage")


def test_a_run_still_going_waits_for_a_later_add(tmp_path: Path) -> None:
    folder = tmp_path / "saved"
    shutil.copytree(SAVED, folder)
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(folder, runs_file)
    assert "404" not in {row["run"] for row in ci_history.read_runs(runs_file)}
    finished = (folder / "404" / "run.json").read_text(encoding="utf-8").replace(
        '"completedAt":""', '"completedAt":"2026-12-04T09:06:00Z"').replace(
        '"conclusion":""', '"conclusion":"success"').replace("in_progress", "completed")
    (folder / "404" / "run.json").write_text(finished, encoding="utf-8")
    assert ci_history.add_runs(folder, runs_file) == 1
    assert rows_by_job(runs_file)["404", "sqlglot 30.23.0", ""]["wall_minutes"] == "6.0"


def test_a_run_already_held_keeps_its_rows(tmp_path: Path) -> None:
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(SAVED, runs_file)
    rows = ci_history.read_runs(runs_file)
    rows[0]["wall_minutes"] = "99.0"
    ci_history.write_runs(rows, runs_file)
    assert ci_history.add_runs(SAVED, runs_file) == 0
    assert ci_history.read_runs(runs_file) == rows


def test_the_plan_is_replayed_from_the_seconds_file_the_run_saved(tmp_path: Path) -> None:
    # 600 and 240 seconds to shard 1, 480 and 360 to shard 2: 840 each, over 4 workers.
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(SAVED, runs_file)
    rows = rows_by_job(runs_file)
    assert rows["202", "sqlglot 30.23.0", "1"]["planned_minutes"] == "3.5"
    assert rows["202", "sqlglot 30.23.0", "2"]["planned_minutes"] == "3.5"


def test_each_file_goes_whole_to_the_shard_with_the_fewest_seconds() -> None:
    seconds = {"a.py": 240.0, "b.py": 240.0, "c.py": 120.0, "d.py": 120.0, "e.py": 120.0}
    planned = ci_history.planned_minutes(seconds, 2)
    assert planned == {1: 480 / 4 / 60, 2: 360 / 4 / 60}
    assert ci_history.planned_minutes(seconds, 1) == {1: 840 / 4 / 60}


def test_the_slowest_file_adds_up_its_tests_seconds(tmp_path: Path) -> None:
    # test_keys.py's 100 s set-up and 250 s call add to 350 s, more than test_joins.py's 300.
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(SAVED, runs_file)
    rows = rows_by_job(runs_file)
    assert rows["202", "sqlglot 30.23.0", "1"]["slowest_file"] == "tests/test_keys.py"
    assert rows["202", "sqlglot 30.23.0", "2"]["slowest_file"] == "tests/test_tables.py"


def test_tests_and_coverage_are_read_from_the_log() -> None:
    log = (SAVED / "303" / "3031.txt").read_text(encoding="utf-8")
    assert ci_history.tests_in(log) == 10880
    assert ci_history.coverage_in(log) == 95.12
    assert ci_history.tests_in("Run python -m pytest\nError: the job was cancelled") is None
    assert ci_history.coverage_in(log.replace("TOTAL", "total")) is None


def test_the_commands_save_what_add_reads_and_the_tool_runs_none_of_them() -> None:
    commands = ci_history.download_commands()
    for saved in ('"$run/run.json"', '"$run/$job.txt"', '"$run/file_seconds.json"',
                  "-w dev.yml -b dev", "-w nightly.yml", "-s completed",
                  "databaseId,headSha,createdAt,workflowName,jobs", ".eval-local/ci"):
        assert saved in commands
    source = Path(ci_history.__file__).read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported & {"subprocess", "os", "socket", "urllib", "http", "shutil"} == set()
    assert offline_policy.findings_in(source, "tools/ci_history.py") == []


def test_the_report_draws_each_part_the_ticket_asks_for(tmp_path: Path) -> None:
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(SAVED, runs_file)
    page = ci_history.report_page(ci_history.read_runs(runs_file))
    for heading in ("Wall minutes per job", "Plan against actual", "The slowest files",
                    "Coverage", "Failed runs"):
        assert f"<h2>{heading}</h2>" in page
    assert "1 of 3 runs had a job that didn" in page
    assert "dev, sqlglot 30.23.0, shard 1" in page
    assert "tests/test_keys.py" in page
    assert page.count("<polyline") == 5 + 1  # five jobs' minutes, one coverage
    assert "style=" not in page


def test_an_empty_history_still_draws() -> None:
    page = ci_history.report_page([])
    assert "No run has recorded it yet." in page
    assert "Every job succeeded." in page


def test_the_report_escapes_what_it_shows(tmp_path: Path) -> None:
    runs_file = tmp_path / "runs.csv"
    ci_history.add_runs(SAVED, runs_file)
    rows = ci_history.read_runs(runs_file)
    rows[0]["slowest_file"] = "tests/<b>.py"
    assert "tests/&lt;b&gt;.py" in ci_history.report_page(rows)


def test_runs_csv_holds_every_dev_run_since_the_first() -> None:
    rows = ci_history.read_runs()
    runs = {row["run"] for row in rows}
    assert FIRST_DEV_RUN in runs
    assert {row["workflow"] for row in rows} <= {"dev", "nightly"}
    assert [tuple(row) for row in rows[:1]] == [ci_history.COLUMNS]


def test_ci_history_holds_no_local_path_or_person() -> None:
    for path in sorted((ROOT / "ci-history").iterdir()):
        text = path.read_text(encoding="utf-8")
        assert local_paths.findings_in(text, path.name) == []
        assert "Runner name" not in text and "Machine name" not in text


def test_the_committed_report_is_drawn_from_runs_csv() -> None:
    committed = ci_history.REPORT_FILE.read_text(encoding="utf-8")
    assert committed == ci_history.report_page(ci_history.read_runs())


def test_the_configuration_is_what_the_jobs_name_says_in_brackets() -> None:
    run = {"databaseId": 1, "headSha": "a" * 40, "createdAt": "2026-10-01T00:00:00Z",
           "workflowName": "dev"}
    names = {"sqlglot Composer (sqlglot 30.23.0, shard 2)": ("sqlglot 30.23.0", "2"),
             "Spark Composer (pyspark 4.0.4)": ("pyspark 4.0.4", ""),
             "sqlglot is gone": ("sqlglot is gone", "")}
    for name, (configuration, shard) in names.items():
        row = ci_history.job_row(run, {"name": name, "status": "completed"}, "", {})
        assert (row["configuration"], row["shard"]) == (configuration, shard)
