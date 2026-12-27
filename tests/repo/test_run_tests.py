"""Two shards per push job (Build and CI, ticket 04): `tools/run_tests.py` plans the suite's
test files into shards, each file whole to one shard and balanced by `tests/file_seconds.json`,
which `measure` rewrites from a `--durations=0` log; each of `dev.yml`'s jobs runs one shard.

The whole suite is every `test_*.py` file under `tests/`, as pytest's default `python_files`
finds them (no conftest ignores any).

Every test runs somewhere (ticket 06): the push jobs, `dev.yml`, and the nightly jobs,
`nightly.yml`, together run every shard of the plan, and every sqlglot version the Toolbox
supports at its ends: engine.py's `_LOWEST` (the floor), the pin requirements.txt installs,
`_NEWEST_TESTED`, and the newest release below 31 (`_BELOW`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import ci_history
import run_tests
from sqlglot_composer import engine

ROOT = Path(__file__).resolve().parents[2]
DEV_YML = ROOT / ".github" / "workflows" / "dev.yml"
NIGHTLY_YML = ROOT / ".github" / "workflows" / "nightly.yml"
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


# --- Every test runs somewhere (ticket 06) -------------------------------------------------

def dotted(version: tuple[int, ...]) -> str:
    """A version tuple as pip writes it, such as "30.19.0"."""
    return ".".join(str(part) for part in version)


# A workflow's job: its line at two spaces' indent, and every line under it.
JOB = re.compile(r"^  (?P<name>\S[^:\n]*):\n(?P<body>(?:(?:   .*)?\n)*)", re.MULTILINE)
# A matrix's list, such as `shard: [1, 2]`.
MATRIX_LIST = r"^\s+{key}: \[(?P<values>[^\]]*)\]"
# The sqlglot a job installs over requirements-dev.txt's, as pip names it: "30.19.0", "<31", or
# its matrix's.
INSTALLS = re.compile(r'pip install (?:--upgrade )?"sqlglot(?:==)?(?P<version>[^"]+)"')
# The shards a job runs: `--shard ${{ matrix.shard }}/2`.
SHARDS = re.compile(r"--shard \$\{\{ matrix\.shard \}\}/(?P<count>\d+)")


def parsed(version: str) -> tuple[int, ...]:
    """A version pip names, such as "30.19.0", as a tuple to compare."""
    return tuple(int(part) for part in version.split("."))


def without_job(workflow: str, job: str) -> str:
    """`workflow` with its job `job` taken out: the job's line and every line under it."""
    return JOB.sub(lambda found: "" if found["name"] == job else found[0], workflow)


def pinned_sqlglot() -> str:
    """The sqlglot requirements.txt pins, such as "30.34.0"."""
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    pin = re.search(r"^sqlglot==(?P<version>\S+)$", requirements, re.MULTILINE)
    assert pin, "requirements.txt pins no sqlglot"
    return pin["version"]


def supported_ends() -> list[str]:
    """The sqlglot versions the jobs must install, as pip names them: the floor, the pin,
    the newest tested and the newest release below 31."""
    return [dotted(engine._LOWEST), pinned_sqlglot(), dotted(engine._NEWEST_TESTED),
            f"<{engine._BELOW[0]}"]


def matrix_values(job: str, key: str) -> list[str]:
    """The values of `key` in `job`'s matrix, unquoted; none if its matrix has no `key`."""
    found = re.search(MATRIX_LIST.format(key=key), job, re.MULTILINE)
    if not found:
        return []
    return [value.strip().strip("\"'") for value in found["values"].split(",") if value.strip()]


def job_runs(workflow: str) -> set[tuple[str, int, int]]:
    """Each (sqlglot, shard, shards) `workflow`'s jobs run. A job that installs no sqlglot of
    its own runs the pin; a job that runs no shard runs nothing."""
    runs: set[tuple[str, int, int]] = set()
    for found in JOB.finditer(workflow):
        job = found["body"]
        shards = SHARDS.search(job)
        if not shards:
            continue
        assert "exclude:" not in job, f"job {found['name']}: a matrix exclude isn't read here"
        shard_count = int(shards["count"])
        installs = INSTALLS.search(job)
        if not installs:
            versions = [pinned_sqlglot()]
        elif "matrix.sqlglot" in installs["version"]:
            versions = matrix_values(job, "sqlglot")
        else:
            versions = [installs["version"]]
        for version in versions:
            for shard in matrix_values(job, "shard"):
                runs.add((version, int(shard), shard_count))
    return runs


def all_runs(workflows: list[str]) -> set[tuple[str, int, int]]:
    """Each (sqlglot, shard, shards) any of `workflows`' jobs run."""
    return set().union(*(job_runs(workflow) for workflow in workflows))


def unrun_ends(workflows: list[str]) -> list[str]:
    """The supported ends no job of `workflows` installs, in `supported_ends` order."""
    installed = {version for version, _, _ in all_runs(workflows)}
    return [end for end in supported_ends() if end not in installed]


def unrun_files(workflows: list[str]) -> list[str]:
    """The test files no job of `workflows` runs in its shard, sorted."""
    planned = {(shard, shards) for _, shard, shards in all_runs(workflows)}
    ran = set().union(*(run_tests.shard_files(shard, shards) for shard, shards in planned))
    return sorted(set(run_tests.suite_files()) - ran)


def test_a_sqlglot_older_than_the_newest_tested_is_not_the_newest() -> None:
    # The nightly's first run tested 30.23.0, the pin, as the newest.
    assert "30.23.0 is installed, older than 30.34.0" in run_tests.why_not_newest(
        "30.23.0", (30, 34, 0))
    assert run_tests.why_not_newest("30.34.0", (30, 34, 0)) is None
    assert run_tests.why_not_newest("30.41.0", (30, 34, 0)) is None


HAND_MADE = """name: hand-made

jobs:
  versions:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        sqlglot: ["30.19.0", "30.34.0"]
        shard: [1, 2]
    steps:
      - run: pip install -r requirements-dev.txt
      - run: pip install "sqlglot==${{ matrix.sqlglot }}"
      - run: python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0

  newest:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        shard: [2]
    steps:
      - run: pip install -r requirements-dev.txt
      - run: pip install "sqlglot<31"
      - run: python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0
"""

AT_THE_PIN = """name: at-the-pin

jobs:
  pin:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        shard: [1]
    steps:
      - run: pip install -r requirements-dev.txt
      - run: python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0
"""


def test_the_supported_ends_run_from_the_floor_through_the_pin_to_below_31() -> None:
    floor, pin, newest_tested, below = supported_ends()
    assert floor == "30.19.0"
    assert below == "<31"
    assert parsed(floor) <= parsed(pin) <= parsed(newest_tested) < (31,)


def test_a_job_runs_each_sqlglot_and_shard_its_matrix_and_installs_name() -> None:
    assert job_runs(HAND_MADE) == {("30.19.0", 1, 2), ("30.19.0", 2, 2), ("30.34.0", 1, 2),
                                   ("30.34.0", 2, 2), ("<31", 2, 2)}


def test_a_job_that_installs_no_sqlglot_of_its_own_runs_the_pin() -> None:
    assert job_runs(AT_THE_PIN) == {(pinned_sqlglot(), 1, 2)}


def test_push_and_nightly_together_leave_no_test_and_no_supported_end_unrun() -> None:
    workflows = [DEV_YML.read_text(encoding="utf-8"), NIGHTLY_YML.read_text(encoding="utf-8")]
    assert unrun_ends(workflows) == []
    assert unrun_files(workflows) == []


def test_a_nightly_without_its_bottom_job_leaves_the_floor_unrun() -> None:
    nightly = without_job(NIGHTLY_YML.read_text(encoding="utf-8"), "bottom")
    dev = DEV_YML.read_text(encoding="utf-8")
    assert unrun_ends([dev, nightly]) == [dotted(engine._LOWEST)]


def test_a_nightly_without_its_newest_job_leaves_below_31_unrun() -> None:
    nightly = without_job(NIGHTLY_YML.read_text(encoding="utf-8"), "newest")
    dev = DEV_YML.read_text(encoding="utf-8")
    assert unrun_ends([dev, nightly]) == [f"<{engine._BELOW[0]}"]


def test_a_dev_yml_without_the_newest_tested_leaves_it_unrun() -> None:
    newest = dotted(engine._NEWEST_TESTED)
    dev = DEV_YML.read_text(encoding="utf-8").replace(f', "{newest}"]', "]")
    assert unrun_ends([dev, NIGHTLY_YML.read_text(encoding="utf-8")]) == [newest]


def test_a_dev_yml_alone_leaves_the_nightlys_ends_unrun() -> None:
    assert unrun_ends([DEV_YML.read_text(encoding="utf-8")]) == [dotted(engine._LOWEST),
                                                            f"<{engine._BELOW[0]}"]


def test_workflows_that_run_only_shard_1_leave_shard_2s_files_unrun() -> None:
    workflows = [path.read_text(encoding="utf-8").replace("shard: [1, 2]", "shard: [1]")
                 for path in (DEV_YML, NIGHTLY_YML)]
    assert unrun_files(workflows) == sorted(run_tests.shard_files(2, 2))


def test_a_job_planning_three_shards_of_two_leaves_the_third_shards_files_unrun() -> None:
    workflows = [path.read_text(encoding="utf-8").replace("${{ matrix.shard }}/2",
                                                          "${{ matrix.shard }}/3")
                 for path in (DEV_YML, NIGHTLY_YML)]
    assert unrun_files(workflows) == sorted(run_tests.shard_files(3, 3))
