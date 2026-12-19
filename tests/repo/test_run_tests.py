"""Two shards per push job (Build and CI, ticket 04): `tools/run_tests.py` plans the suite's
test files into shards, each file whole to one shard and balanced by `tests/file_seconds.json`,
which `measure` rewrites from a `--durations=0` log; each of `dev.yml`'s jobs runs one shard.

The whole suite is every `test_*.py` file under `tests/`, as pytest's default `python_files`
finds them (no conftest ignores any); ticket 06 widens this to the nightly run's tests.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import ci_history
import run_tests

ROOT = Path(__file__).resolve().parents[2]
DEV_YML = ROOT / ".github" / "workflows" / "dev.yml"
# A shard's line of `run_tests.py plan`: "Shard 1: ... 4.8 minutes".
SHARD_LINE = re.compile(r"^shard (\d+)\b.*?(\d+(?:\.\d+)?) minutes",
                        re.IGNORECASE | re.MULTILINE)
# pytest's options that run fewer tests than the files given hold.
NARROWING = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob", "--lf", "--last-failed",
             "-x", "--exitfirst", "--maxfail", "--sw", "--stepwise")


def shard_seconds(plan: dict[int, list[str]], seconds: dict[str, float]) -> dict[int, float]:
    """The seconds of the files each shard of `plan` holds."""
    return {shard: sum(seconds[name] for name in names) for shard, names in plan.items()}


def test_plan_puts_each_file_whole_on_exactly_one_shard() -> None:
    files = [f"tests/test_{letter}.py" for letter in "abcdefg"]
    seconds = {name: float(index + 1) for index, name in enumerate(files)}
    plan = run_tests.plan_shards(files, seconds, 2)
    assert sorted(plan) == [1, 2]
    placed = [name for names in plan.values() for name in names]
    assert sorted(placed) == sorted(files)


def test_plan_places_a_file_no_log_measured() -> None:
    files = ["tests/test_old.py", "tests/test_new.py"]
    plan = run_tests.plan_shards(files, {"tests/test_old.py": 30.0}, 2)
    placed = [name for names in plan.values() for name in names]
    assert sorted(placed) == sorted(files)


def test_plan_keeps_files_that_share_a_worker_on_one_shard() -> None:
    files = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_d.py"]
    seconds = dict.fromkeys(files, 10.0)
    together = [{"tests/test_a.py", "tests/test_b.py"}]
    plan = run_tests.plan_shards(files, seconds, 2, together)
    shard_of = {name: shard for shard, names in plan.items() for name in names}
    # Alone, a and b would go to different shards; kept together, c and d balance them.
    assert shard_of["tests/test_a.py"] == shard_of["tests/test_b.py"]
    assert shard_of["tests/test_c.py"] == shard_of["tests/test_d.py"]
    assert shard_of["tests/test_c.py"] != shard_of["tests/test_a.py"]


def test_plan_keeps_a_file_two_groups_share_on_one_shard_once() -> None:
    files = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"]
    together = [{"tests/test_a.py"}, {"tests/test_a.py", "tests/test_b.py"}]
    plan = run_tests.plan_shards(files, dict.fromkeys(files, 10.0), 2, together)
    placed = [name for names in plan.values() for name in names]
    assert sorted(placed) == sorted(files)


def test_plan_balances_as_ci_history_replays_it() -> None:
    seconds = {"tests/test_a.py": 50.0, "tests/test_b.py": 40.0, "tests/test_c.py": 30.0,
               "tests/test_d.py": 20.0, "tests/test_e.py": 10.0}
    plan = run_tests.plan_shards(sorted(seconds), seconds, 2)
    replayed = ci_history.planned_minutes(seconds, 2)
    planned = {shard: total / ci_history.RUNNER_WORKERS / 60
               for shard, total in shard_seconds(plan, seconds).items()}
    assert planned == pytest.approx(replayed)


def test_measure_writes_each_files_seconds_from_a_durations_log(tmp_path: Path) -> None:
    stamp = "test\tRun tests\t2026-12-19T10:00:00.0000000Z "
    log = tmp_path / "job.txt"
    log.write_text(
        f"{stamp}============ slowest durations ====\n"
        f"{stamp}12.50s call     tests/test_a.py::test_one\n"
        f"{stamp}0.50s setup    tests/test_a.py::test_one\n"
        f"{stamp}3.00s call     tests/repo/test_b.py::test_two[x]\n"
        f"{stamp}1200 passed in 412.00s (0:06:52)\n",
        encoding="utf-8")
    seconds_file = tmp_path / "file_seconds.json"
    run_tests.measure([log], seconds_file)
    measured = json.loads(seconds_file.read_text(encoding="utf-8"))
    assert measured == pytest.approx({"tests/test_a.py": 13.0, "tests/repo/test_b.py": 3.0})


def test_the_committed_seconds_are_measured_for_the_suites_files() -> None:
    measured = run_tests.read_seconds()
    assert measured
    assert all(seconds > 0 for seconds in measured.values())
    assert set(measured) <= set(run_tests.suite_files())


def test_plan_prints_two_shards_within_a_fifth_of_each_other(
        capsys: pytest.CaptureFixture[str]) -> None:
    assert run_tests.main(["plan"]) == 0
    printed = capsys.readouterr().out
    minutes = {int(shard): float(value) for shard, value in SHARD_LINE.findall(printed)}
    assert sorted(minutes) == [1, 2]
    assert max(minutes.values()) <= 1.2 * min(minutes.values())
    for shard in (1, 2):
        for name in run_tests.shard_files(shard, 2):
            assert name in printed


def test_the_two_shards_together_hold_every_test_file_once() -> None:
    first, second = run_tests.shard_files(1, 2), run_tests.shard_files(2, 2)
    assert sorted(first + second) == run_tests.suite_files()


def test_a_push_job_runs_its_shards_files_and_narrows_nothing() -> None:
    for shard in (1, 2):
        args = run_tests.push_args(shard, 2)
        files = [arg for arg in args if arg.endswith(".py")]
        assert sorted(files) == sorted(run_tests.shard_files(shard, 2))
        assert not [arg for arg in args if arg.split("=")[0] in NARROWING]


def test_dev_yml_runs_each_sqlglot_version_in_two_shards() -> None:
    workflow = DEV_YML.read_text(encoding="utf-8")
    assert re.search(r"^\s+shard: \[1, 2\]$", workflow, re.MULTILINE)
    assert ("python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0"
            in workflow)
    assert "python -m pytest" not in workflow


def test_dev_yml_names_each_job_by_its_shard_as_ci_history_reads_it() -> None:
    workflow = DEV_YML.read_text(encoding="utf-8")
    name = re.search(r"^    name: (.+)$", workflow, re.MULTILINE)
    assert name
    job = {"name": name.group(1).replace("${{ matrix.sqlglot }}", "30.23.0")
                                .replace("${{ matrix.shard }}", "2")}
    assert ci_history.shard_of(job) == 2


def test_dev_yml_header_says_the_jobs_run_in_shards() -> None:
    header = DEV_YML.read_text(encoding="utf-8").split("\nname:")[0]
    assert "shard" in header
    assert "run_tests.py" in header
