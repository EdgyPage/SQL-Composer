"""The suite in shards, one to each of CI's push jobs (Build and CI, ticket 04).

Run from the repo's top:

    .venv/Scripts/python tools/run_tests.py plan              # each shard's files, minutes
    .venv/Scripts/python tools/run_tests.py measure <logs>    # rewrite file_seconds.json
    python tools/run_tests.py push --shard 1/2 --durations=0  # what a push job runs
    python tools/run_tests.py newest                          # is this sqlglot the newest?

- **The plan.** Each test file under `tests/` goes whole to one shard, and the files that
  `tests/workers.py`'s `GROUPS` keeps on one worker go to one shard together. The longest file
  (or files kept together) goes first, a tie by name, to the shard with the fewest seconds so
  far, a tie to the lowest shard: the plan `tools/ci_history.py` replays as planned minutes.
  The seconds are `tests/file_seconds.json`'s; a file it doesn't hold yet counts the median of
  those it does.
- **Measure.** `measure <log> [<log> ...]` rewrites `tests/file_seconds.json` from CI jobs' logs
  of runs with `--durations=0`, each file's setup, call and teardown seconds added. Give it the
  logs of one configuration's shards, which together hold every file.
- **Push.** `push --shard I/N` runs pytest, in this process, on shard I's files of N, on
  `ci_history.RUNNER_WORKERS` workers, with any further options passed on: no option that
  leaves a test out. The shards of a configuration together run every test the suite runs.
- **Newest.** `newest`, which the nightly's job on the newest sqlglot runs first, prints the
  sqlglot installed, and fails where it is older than engine.py's `_NEWEST_TESTED`: pip kept
  the pin once, and the job tested that.

Locally, `.venv/Scripts/python -m pytest` runs the whole suite as before.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path[:0] = [str(ROOT / "tools"), str(TESTS), str(ROOT)]

import ci_history  # noqa: E402
import workers  # noqa: E402

SECONDS_FILE = ROOT / ci_history.SECONDS_FILE
SHARDS = 2


def suite_files() -> list[str]:
    """Every test file the whole suite runs, relative to the repo, by name."""
    return sorted(path.relative_to(ROOT).as_posix() for path in TESTS.rglob("test_*.py"))


def read_seconds() -> dict[str, float]:
    """The seconds of each test file `tests/file_seconds.json` holds."""
    return ci_history.read_seconds_file(SECONDS_FILE)


def kept_together() -> list[set[str]]:
    """The files of each group `tests/workers.py`'s `GROUPS` runs on one worker."""
    files_of_group: dict[str, set[str]] = {}
    for fixture, group in workers.GROUPS.items():
        files_of_group.setdefault(group, set()).add(fixture.split("::")[0])
    return list(files_of_group.values())


def estimated_seconds(names: list[str], seconds: dict[str, float]) -> float:
    """The seconds `names` take together, each as `seconds` holds it, or else the median of
    those it holds (1 where it holds none)."""
    guess = statistics.median(seconds.values()) if seconds else 1.0
    return sum(seconds.get(name, guess) for name in names)


def plan_shards(files: list[str], seconds: dict[str, float], shards: int,
                together: list[set[str]] | None = None) -> dict[int, list[str]]:
    """Each shard's files of `files`, by its number from 1: each file whole to one shard, the
    files of each set in `together` to one shard (two sets sharing a file are one), longest
    first and a tie by name, to the shard with the fewest seconds so far. A file `seconds`
    doesn't hold counts their median."""
    merged: list[set[str]] = []
    for kept in together or []:
        unit = {name for name in kept if name in files}
        for other in [other for other in merged if other & unit]:
            merged.remove(other)
            unit |= other
        if unit:
            merged.append(unit)
    placed = set().union(*merged)
    units = [sorted(unit) for unit in merged]
    units.extend([name] for name in files if name not in placed)
    unit_seconds = {unit[0]: estimated_seconds(unit, seconds) for unit in units}
    plan: dict[int, list[str]] = {shard: [] for shard in range(1, shards + 1)}
    totals = dict.fromkeys(plan, 0.0)
    for unit in sorted(units, key=lambda unit: (-unit_seconds[unit[0]], unit[0])):
        fewest = min(totals, key=lambda shard: (totals[shard], shard))
        totals[fewest] += unit_seconds[unit[0]]
        plan[fewest].extend(unit)
    return {shard: sorted(names) for shard, names in plan.items()}


def suite_plan(shards: int) -> dict[int, list[str]]:
    """The plan of the whole suite over `shards`, as the push jobs run it."""
    return plan_shards(suite_files(), read_seconds(), shards, kept_together())


def shard_files(shard: int, shards: int) -> list[str]:
    """The test files shard `shard` of `shards` runs."""
    return suite_plan(shards)[shard]


def push_args(shard: int, shards: int, pytest_options: list[str] | None = None) -> list[str]:
    """pytest's arguments for shard `shard` of `shards`: its files, the runner's workers, and
    `pytest_options`, the options the job passes on."""
    return [*shard_files(shard, shards), "-n", str(ci_history.RUNNER_WORKERS),
            *(pytest_options or [])]


def measure(logs: list[Path], seconds_file: Path = SECONDS_FILE) -> None:
    """Rewrite `seconds_file` with each test file's seconds in `logs`, each a `--durations=0`
    log."""
    text = "\n".join(path.read_text(encoding="utf-8") for path in logs)
    measured = ci_history.file_seconds_in(text)
    seconds = {name: round(measured[name], 2) for name in sorted(measured)}
    seconds_file.write_text(json.dumps(seconds, indent=1) + "\n", encoding="utf-8")


def plan_text(shards: int) -> str:
    """Each shard's estimated minutes on a runner's workers, then its files."""
    seconds = read_seconds()
    lines = []
    for shard, names in suite_plan(shards).items():
        minutes = estimated_seconds(names, seconds) / ci_history.RUNNER_WORKERS / 60
        lines.append(f"Shard {shard}: {len(names)} files, {minutes:.1f} minutes")
        lines.extend(f"  {name}" for name in names)
    return "\n".join(lines)


def shard_and_count(text: str) -> tuple[int, int]:
    """The shard and the count of shards "I/N" names."""
    shard, shards = (int(part) for part in text.split("/"))
    if not 1 <= shard <= shards:
        raise argparse.ArgumentTypeError(f"{text} names no shard: write I/N, I from 1 to N")
    return shard, shards


def why_not_newest(installed: str, newest_tested: tuple[int, ...]) -> str | None:
    """Why `installed`, a sqlglot such as "30.41.0", isn't the newest release, as far as
    `newest_tested`, the newest the Toolbox was tested on, shows; None where it may be."""
    if tuple(int(part) for part in installed.split(".")[:3]) >= newest_tested:
        return None
    return (f"sqlglot {installed} is installed, older than "
            f"{'.'.join(str(part) for part in newest_tested)}, which push runs test: this job "
            "tests the newest release, so pip has to upgrade it.")


def main(argv: list[str] | None = None) -> int:
    """Run the action `argv` names, `plan`, `measure`, `push` or `newest`, and return its exit
    code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    actions = parser.add_subparsers(dest="action", required=True)
    plan_parser = actions.add_parser(
        "plan", help="print each shard's files and estimated minutes")
    plan_parser.add_argument("--shards", type=int, default=SHARDS)
    measure_parser = actions.add_parser("measure",
                                        help="rewrite tests/file_seconds.json from logs")
    measure_parser.add_argument("logs", type=Path, nargs="+")
    actions.add_parser("newest", help="fail unless the newest sqlglot is installed")
    push_parser = actions.add_parser("push", help="run one shard's files")
    push_parser.add_argument("--shard", type=shard_and_count, required=True)
    # `push` passes on any pytest option, such as --durations=0, which argparse can't list:
    # it keeps what it doesn't know, and only `push` may have any.
    arguments, pytest_options = parser.parse_known_args(argv)
    if pytest_options and arguments.action != "push":
        parser.error(f"unrecognized arguments: {' '.join(pytest_options)}")
    if arguments.action == "plan":
        print(plan_text(arguments.shards))
        return 0
    if arguments.action == "measure":
        measure(arguments.logs)
        print(f"Wrote {ci_history.SECONDS_FILE}.")
        return 0
    if arguments.action == "newest":
        from sqlglot_composer.sql_builder.core import engine

        installed = importlib.metadata.version("sqlglot")
        print(f"sqlglot {installed}")
        why = why_not_newest(installed, engine._NEWEST_TESTED)
        if why:
            print(why, file=sys.stderr)
        return int(why is not None)
    shard, shards = arguments.shard
    return int(pytest.main(push_args(shard, shards, pytest_options)))


if __name__ == "__main__":
    raise SystemExit(main())
