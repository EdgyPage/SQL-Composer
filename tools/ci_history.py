"""CI's run history: each job of each CI run on dev, kept in `ci-history/runs.csv`, and the page
drawing it, `ci-history/report.html` (Build and CI, ticket 03).

Run from the repo's top, on dev, at each wave's end and before each push:

    .venv/Scripts/python tools/ci_history.py commands    # print the download commands
    .venv/Scripts/python tools/ci_history.py add         # add the new runs, redraw the page
    .venv/Scripts/python tools/ci_history.py report      # redraw the page from runs.csv alone

The nightly run (`.github/workflows/nightly.yml`, ticket 05) runs `floor --shard I` for the
least coverage its shard I may measure: the last figure runs.csv records less `COVERAGE_SLACK`
points, or 0 where it records none, so the first run's figure holds the runs after it. The
floor is never raised by hand.

The repo reaches only this computer (ADR 0004), so this tool never runs `gh` or git: `commands`
prints the commands that do, for the maintainer to run in Git Bash, and they save each finished
run under `.eval-local/ci/` (git-ignored), a folder a run:

- `<run>/run.json`: `gh run view <run> --json databaseId,headSha,createdAt,workflowName,jobs`;
- `<run>/<job>.txt`: each job's log, `gh run view --job <job> --log`;
- `<run>/file_seconds.json`: `tests/file_seconds.json` as the run's commit held it, by
  `git show`, empty where that commit held none.

`add <folder>` reads only those files, and adds each finished run runs.csv doesn't hold yet, a
row for each of its jobs: its run, commit, date, workflow (dev or nightly), configuration (what
the job's name says in brackets, as "sqlglot 30.23.0"), shard, wall minutes, conclusion,
planned minutes, slowest file, tests and coverage. Nothing of the runner or of a person is
kept: `ci-history/` holds GitHub's run ids and times alone, and git tracks it.

- **Planned minutes** are the plan replayed from the run's `file_seconds.json`: each test file
  whole to the shard with the fewest seconds so far, longest file first, over as many shards as
  the run's jobs name, and a shard's seconds shared among a runner's `RUNNER_WORKERS`. Empty
  where the commit held no seconds file, as every commit did before ticket 04.
- **The slowest file** is the one whose `--durations` lines add to the most seconds; empty
  where the log has none.
- **Tests** are what pytest's last summary line counts, and **coverage** the percent of
  pytest-cov's `TOTAL` line; each empty where the log has none.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "ci-history"
RUNS_FILE = HISTORY / "runs.csv"
REPORT_FILE = HISTORY / "report.html"
# Where the commands save what `gh` and git give, under the records that stay on this computer.
DOWNLOADS = ROOT / ".eval-local" / "ci"
# runs.csv's columns, one row per job of each run.
COLUMNS = ("run", "commit", "date", "workflow", "configuration", "shard", "wall_minutes",
           "conclusion", "planned_minutes", "slowest_file", "tests", "coverage")
# How many points a nightly's coverage may fall below the last figure recorded for its shard.
COVERAGE_SLACK = 0.5
# The seconds file the plan is made from, as each commit held it.
SECONDS_FILE = "tests/file_seconds.json"
# The cores of GitHub's ubuntu-latest runner, pytest-xdist's `-n auto` a worker on each.
RUNNER_WORKERS = 4

# A job's name says its configuration in brackets, "sqlglot Composer (sqlglot 30.23.0)", and,
# once the jobs are sharded, its shard after it, "(sqlglot 30.23.0, shard 2)". Older runs named
# other configurations so, "Spark Composer (pyspark 4.0.4)"; a name with none is kept whole.
CONFIGURATION = re.compile(r"\(([^(),]+)(?:, shard \d+)?\)\s*$")
SHARD = re.compile(r", shard (\d+)\)\s*$")
# A `--durations` line of a job's log, after GitHub's timestamp: "12.34s call  tests/x.py::t".
DURATION = re.compile(r"\s(\d+(?:\.\d+)?)s\s+(?:setup|call|teardown)\s+([^\s:]+)::")
# pytest's summary line, "1200 passed, 3 skipped in 412.00s (0:06:52)", and each count in it.
SUMMARY = re.compile(r"\d+ (?:passed|failed)\b.* in \d+(?:\.\d+)?s")
SUMMARY_COUNT = re.compile(r"(\d+) (passed|failed|skipped|xfailed|xpassed|errors?)\b")
# pytest-cov's last line: "TOTAL  5120  210  1830  120  95.12%", the percent last.
COVERAGE = re.compile(r"\bTOTAL\s.*?(\d+(?:\.\d+)?)%")


def download_commands() -> str:
    """The Git Bash commands that save each finished run not saved yet, as the module's
    docstring says, ready to paste from the repo's top: dev.yml's runs on dev, and
    nightly.yml's, whose schedule runs from main (ticket 05) and which runs on dev when asked.
    They are the only part of the history that reaches GitHub, and the maintainer runs them."""
    folder = DOWNLOADS.relative_to(ROOT).as_posix()
    lines = [f'mkdir -p {folder} && cd {folder}',
             'for listed in "-w dev.yml -b dev" "-w nightly.yml"; do',
             '  for run in $(gh run list $listed -s completed -L 1000 \\',
             "                --json databaseId --jq '.[].databaseId' 2>/dev/null); do",
             '    [ -s "$run/run.json" ] && continue',
             '    mkdir -p "$run"',
             '    gh run view "$run" --json databaseId,headSha,createdAt,workflowName,jobs \\',
             '      > "$run/run.part" || continue',
             "    for job in $(gh run view \"$run\" --json jobs --jq '.jobs[].databaseId'); do",
             '      gh run view --job "$job" --log > "$run/$job.txt"',
             '    done',
             "    commit=$(gh run view \"$run\" --json headSha --jq .headSha)",
             f'    git show "$commit:{SECONDS_FILE}" > "$run/file_seconds.json" 2>/dev/null',
             '    mv "$run/run.part" "$run/run.json"',
             '  done',
             'done',
             'cd - > /dev/null']
    return "\n".join(lines)


def wall_minutes(job: dict[str, object]) -> float | None:
    """The minutes `job`, as `gh run view --json jobs` lists it, ran from its start to its end,
    or None where it holds no times."""
    if not job.get("startedAt") or not job.get("completedAt"):
        return None
    started = datetime.fromisoformat(str(job["startedAt"]))
    return (datetime.fromisoformat(str(job["completedAt"])) - started).total_seconds() / 60


def file_seconds_in(log: str) -> dict[str, float]:
    """The seconds each test file's `--durations` lines in `log` add to."""
    seconds: dict[str, float] = defaultdict(float)
    for found in DURATION.finditer(log):
        seconds[found.group(2)] += float(found.group(1))
    return dict(seconds)


def slowest_file_in(log: str) -> str:
    """The test file whose `--durations` lines in `log` add to the most seconds, the first by
    name of any tied; "" where the log has none."""
    seconds = file_seconds_in(log)
    if not seconds:
        return ""
    return min(seconds, key=lambda name: (-seconds[name], name))


def tests_in(log: str) -> int | None:
    """How many tests pytest's last summary line in `log` counts, each outcome added; None
    where the log has none, as a job stopped before its end has."""
    summaries = SUMMARY.findall(log)
    if not summaries:
        return None
    return sum(int(count) for count, _ in SUMMARY_COUNT.findall(summaries[-1]))


def coverage_in(log: str) -> float | None:
    """The percent pytest-cov's last `TOTAL` line in `log` gives, None where it has none."""
    found = COVERAGE.findall(log)
    if not found:
        return None
    return float(found[-1])


def planned_minutes(seconds: dict[str, float], shards: int) -> dict[int, float]:
    """Each shard's planned minutes, by its number from 1: each test file of `seconds` whole to
    the shard with the fewest seconds so far, longest file first and a tie by name, and each
    shard's seconds shared among the runner's `RUNNER_WORKERS`."""
    totals = dict.fromkeys(range(1, shards + 1), 0.0)
    for name in sorted(seconds, key=lambda name: (-seconds[name], name)):
        fewest = min(totals, key=lambda shard: (totals[shard], shard))
        totals[fewest] += seconds[name]
    return {shard: total / RUNNER_WORKERS / 60 for shard, total in totals.items()}


def read_seconds_file(path: Path) -> dict[str, float]:
    """The seconds of each test file a saved `file_seconds.json` holds; none where the file is
    missing or empty, as a commit before ticket 04 left it."""
    if not path.is_file() or not path.read_text(encoding="utf-8").strip():
        return {}
    return {name: float(seconds)
            for name, seconds in json.loads(path.read_text(encoding="utf-8")).items()}


def number_text(value: float | None) -> str:
    """`value` as runs.csv holds a number: one decimal place, "" for none."""
    if value is None:
        return ""
    return f"{value:.1f}"


def count_text(value: int | None) -> str:
    """`value` as runs.csv holds a count, "" for none."""
    if value is None:
        return ""
    return str(value)


def first_match(pattern: re.Pattern[str], text: str) -> str:
    """The first group of `pattern`'s first match in `text`, "" where it has none."""
    found = pattern.search(text)
    if found is None:
        return ""
    return found.group(1)


def shard_of(job: dict[str, object]) -> int:
    """The shard `job`'s name says, 1 for an unsharded job, which ran the whole plan."""
    return int(first_match(SHARD, str(job["name"])) or "1")


def job_row(run: dict[str, object], job: dict[str, object], log: str,
            planned: dict[int, float]) -> dict[str, str]:
    """runs.csv's row of `job` in `run`, read from `run.json` and the job's `log`, `planned`
    each shard's minutes at the run's commit. An unsharded job ran the whole plan, as
    shard 1."""
    name = str(job["name"])
    shard = first_match(SHARD, name)
    return {"run": str(run["databaseId"]), "commit": str(run["headSha"]),
            "date": str(run["createdAt"]), "workflow": str(run["workflowName"]),
            "configuration": first_match(CONFIGURATION, name) or name, "shard": shard,
            "wall_minutes": number_text(wall_minutes(job)),
            "conclusion": str(job.get("conclusion") or job.get("status") or ""),
            "planned_minutes": number_text(planned.get(shard_of(job))),
            "slowest_file": slowest_file_in(log),
            "tests": count_text(tests_in(log)),
            "coverage": number_text(coverage_in(log))}


def is_finished(run: dict[str, object]) -> bool:
    """Whether every job of `run` has finished, so its rows won't change."""
    jobs = run["jobs"]
    assert isinstance(jobs, list)
    return bool(jobs) and all(job.get("status") == "completed" for job in jobs)


def rows_of_run(folder: Path) -> list[dict[str, str]]:
    """runs.csv's rows of the run saved in `folder`, a row a job; none while a job hasn't
    finished."""
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if not is_finished(run):
        return []
    shards = [shard_of(job) for job in run["jobs"]]
    planned = {}
    seconds = read_seconds_file(folder / "file_seconds.json")
    if seconds:
        planned = planned_minutes(seconds, max(shards))
    rows = []
    for job in run["jobs"]:
        log_file = folder / f"{job['databaseId']}.txt"
        log = ""
        if log_file.is_file():
            log = log_file.read_text(encoding="utf-8", errors="replace")
        rows.append(job_row(run, job, log, planned))
    return rows


def is_failure(row: dict[str, str]) -> bool:
    """Whether `row`'s job didn't succeed: it failed, was cancelled or timed out."""
    return row["conclusion"] not in ("success", "skipped")


def read_runs(path: Path = RUNS_FILE) -> list[dict[str, str]]:
    """runs.csv's rows at `path`, none where it isn't."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def row_order(row: dict[str, str]) -> tuple[str, int, str, str, int]:
    """Where `row` goes in runs.csv: by date, run, workflow, configuration and shard."""
    return (row["date"], int(row["run"]), row["workflow"], row["configuration"],
            int(row["shard"] or "0"))


def coverage_floor(rows: list[dict[str, str]], shard: str) -> float | None:
    """The least coverage the nightly's shard `shard` may measure: the newest figure `rows`
    record for it, of a nightly job that passed, less COVERAGE_SLACK; None where none is
    recorded."""
    measured = [row for row in rows
                if row["workflow"] == "nightly" and row["shard"] == shard and row["coverage"]
                and not is_failure(row)]
    if not measured:
        return None
    newest = max(measured, key=lambda row: (row["date"], int(row["run"])))
    return float(newest["coverage"]) - COVERAGE_SLACK


def write_runs(rows: list[dict[str, str]], path: Path = RUNS_FILE) -> None:
    """Write `rows` to runs.csv at `path`, whole, in `row_order`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=row_order))


def add_runs(folder: Path, path: Path = RUNS_FILE) -> int:
    """Add to runs.csv at `path` the rows of each finished run saved in `folder` that it doesn't
    hold yet, and return how many runs were added. A run it holds keeps its rows."""
    rows = read_runs(path)
    runs_held = {row["run"] for row in rows}
    added = 0
    for run_file in sorted(folder.glob("*/run.json")):
        if run_file.parent.name in runs_held:
            continue
        new_rows = rows_of_run(run_file.parent)
        if new_rows:
            rows += new_rows
            added += 1
    write_runs(rows, path)
    return added


# The page's charts: their width and height, and the room left of the axis for its numbers and
# under it for its dates.
CHART_WIDTH = 760
CHART_HEIGHT = 240
LEFT = 44
BOTTOM = 24
TOP = 8
# A chart's series, in turn, drawn in the page module's colour tokens.
SERIES_TOKENS = ("table", "unchecked", "output", "python", "derived", "condition", "ink")
REPORT_CSS = "\n".join([
    ".chart{max-width:760px;margin:8px 0} .chart .grid{stroke:var(--faint-rule)}",
    ".chart text{fill:var(--muted);font-size:11px} .chart .line{fill:none;stroke-width:1.5}",
    *[f".chart .s{at}{{stroke:var(--{token})}} .chart circle.s{at}{{fill:var(--{token})}}"
      f" .sw.s{at}{{background:var(--{token})}}" for at, token in enumerate(SERIES_TOKENS)],
    "td.number{text-align:right}",
])


def series_name(row: dict[str, str]) -> str:
    """The name of `row`'s job across runs: its workflow, configuration and shard."""
    name = f"{row['workflow']}, {row['configuration']}"
    if row["shard"]:
        name += f", shard {row['shard']}"
    return name


def line_chart(series: dict[str, list[tuple[int, float]]], runs: int, top: float,
               dates: tuple[str, str]) -> str:
    """An SVG chart of each of `series`' points, (the run's place among `runs`, its value), a
    line each against a grid of fifths of `top`, with the first and last run's `dates` under
    it, then its legend."""
    right, bottom = CHART_WIDTH - 12, CHART_HEIGHT - BOTTOM
    across = (right - LEFT) / max(runs - 1, 1)
    marks = []
    for grid_line in range(6):
        y = bottom - (bottom - TOP) * grid_line / 5
        marks.append(f'<line class="grid" x1="{LEFT}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>'
                     f'<text x="{LEFT - 4}" y="{y + 4:.1f}" text-anchor="end">'
                     f"{top * grid_line / 5:g}</text>")
    for at, points in enumerate(series.values()):
        kind = f"s{at % len(SERIES_TOKENS)}"
        placed = [(LEFT + across * place, bottom - (bottom - TOP) * value / top)
                  for place, value in points]
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in placed)
        marks.append(f'<polyline class="line {kind}" points="{line}"/>')
        marks += [f'<circle class="{kind}" cx="{x:.1f}" cy="{y:.1f}" r="2.5"/>'
                  for x, y in placed]
    marks.append(f'<text x="{LEFT}" y="{CHART_HEIGHT - 6}">{html.escape(dates[0])}</text>'
                 f'<text x="{right}" y="{CHART_HEIGHT - 6}" text-anchor="end">'
                 f"{html.escape(dates[1])}</text>")
    legend = "".join(f'<span><i class="sw s{at % len(SERIES_TOKENS)}"></i>'
                     f"{html.escape(name)}</span>" for at, name in enumerate(series))
    return (f'<svg class="chart" role="img" viewBox="0 0 {CHART_WIDTH} {CHART_HEIGHT}">'
            f'{"".join(marks)}</svg>\n<div class="key">{legend}</div>')


def runs_in_order(rows: list[dict[str, str]]) -> list[str]:
    """Each run of `rows`, oldest first."""
    firsts: dict[str, dict[str, str]] = {}
    for row in sorted(rows, key=row_order):
        firsts.setdefault(row["run"], row)
    return list(firsts)


def run_day(rows: list[dict[str, str]], run: str) -> str:
    """The day `run` ran, as `rows` record it."""
    return min(row["date"] for row in rows if row["run"] == run)[:10]


def chart_of(rows: list[dict[str, str]], column: str, top: float) -> str:
    """The line chart of `column` in `rows` over the runs that hold it, a series per job, or a
    note where none holds it."""
    recorded = [row for row in rows if row[column]]
    if not recorded:
        return '<p class="muted">No run has recorded it yet.</p>'
    runs = runs_in_order(recorded)
    place = {run: at for at, run in enumerate(runs)}
    series: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for row in sorted(recorded, key=row_order):
        series[series_name(row)].append((place[row["run"]], float(row[column])))
    dates = (run_day(recorded, runs[0]), run_day(recorded, runs[-1]))
    return line_chart(dict(sorted(series.items())), len(runs), top, dates)


def table_html(header: list[str], body: list[list[str]], numbers: set[int]) -> str:
    """An HTML table of `header` and `body`'s rows, each text escaped, the columns at `numbers`
    set right."""
    head = "".join(f"<th>{html.escape(cell)}</th>" for cell in header)
    lines = []
    for cells in body:
        tds = []
        for at, cell in enumerate(cells):
            if at in numbers:
                tds.append(f'<td class="number">{html.escape(cell)}</td>')
            else:
                tds.append(f"<td>{html.escape(cell)}</td>")
        lines.append(f"<tr>{''.join(tds)}</tr>")
    return f"<table><tr>{head}</tr>\n" + "\n".join(lines) + "</table>"


def plan_table(rows: list[dict[str, str]]) -> str:
    """Each job with planned minutes, newest first: planned, actual, and actual less planned."""
    planned = [row for row in sorted(rows, key=row_order, reverse=True)
               if row["planned_minutes"] and row["wall_minutes"]]
    if not planned:
        return ('<p class="muted">No run has planned minutes yet: a plan needs '
                f"{SECONDS_FILE}, from ticket 04.</p>")
    body = [[row["run"], row["date"][:10], series_name(row), row["planned_minutes"],
             row["wall_minutes"],
             f"{float(row['wall_minutes']) - float(row['planned_minutes']):+.1f}"]
            for row in planned]
    return table_html(["Run", "Day", "Job", "Planned", "Actual", "Actual less planned"], body,
                 {3, 4, 5})


def slowest_files_table(rows: list[dict[str, str]]) -> str:
    """Each file that was a job's slowest, with how many jobs it was and the newest day."""
    counts = Counter(row["slowest_file"] for row in rows if row["slowest_file"])
    if not counts:
        return ('<p class="muted">No job has recorded its slowest file yet: it needs the '
                "suite's --durations lines, from ticket 04.</p>")
    newest: dict[str, str] = {}
    for row in rows:
        if row["slowest_file"]:
            newest[row["slowest_file"]] = max(newest.get(row["slowest_file"], ""),
                                              row["date"][:10])
    body = [[name, str(count), newest[name]]
            for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    return table_html(["Slowest file", "Jobs", "Newest"], body, {1})


def failed_table(rows: list[dict[str, str]]) -> str:
    """Each job that didn't succeed, newest first."""
    failed = [row for row in sorted(rows, key=row_order, reverse=True)
              if is_failure(row)]
    if not failed:
        return '<p class="muted">Every job succeeded.</p>'
    body = [[row["run"], row["date"][:16].replace("T", " "), row["commit"][:8],
             series_name(row), row["conclusion"]] for row in failed]
    return table_html(["Run", "When (UTC)", "Commit", "Job", "Conclusion"], body, set())


def report_page(rows: list[dict[str, str]]) -> str:
    """report.html, drawn from runs.csv's `rows` alone."""
    # Imported here, not at the top: the push gate, .claude/hooks/drift_gate.py, reads runs.csv
    # with this file under a Python that may lack the Toolbox's libraries.
    sys.path.insert(0, str(ROOT))
    from sqlglot_composer.sql_builder import html_page
    walls = [float(row["wall_minutes"]) for row in rows if row["wall_minutes"]]
    # The minutes chart's top: the next 5 minutes past the longest job.
    chart_top = 5 * (int(max(walls, default=0) / 5) + 1)
    runs = runs_in_order(rows)
    failed_runs = {row["run"] for row in rows if is_failure(row)}
    sections = [
        ("Wall minutes per job", "Each job's minutes from its start to its end, run by run.",
         chart_of(rows, "wall_minutes", chart_top)),
        ("Plan against actual", "The minutes the plan at the run's commit gave each shard, "
         "beside the minutes it took.", plan_table(rows)),
        ("The slowest files", "The test file whose tests took a job longest, counted by job.",
         slowest_files_table(rows)),
        ("Coverage", "The line and branch coverage each run measured, in percent.",
         chart_of(rows, "coverage", 100)),
        ("Failed runs", f"{len(failed_runs)} of {len(runs)} runs had a job that didn't "
         "succeed.", failed_table(rows)),
    ]
    parts = [f"<h2>{html.escape(title)}</h2>\n<p>{html.escape(says)}</p>\n{shown}"
             for title, says, shown in sections]
    body = ("<header><h1>CI's run history</h1>"
            f'<p class="muted">{len(runs)} runs of CI on dev, {len(rows)} jobs, from '
            "ci-history/runs.csv, written by tools/ci_history.py report.</p></header>\n"
            "<main>\n" + "\n".join(parts) + "\n</main>")
    return html_page.page("CI's run history", body, [REPORT_CSS], [])


def write_report(path: Path = REPORT_FILE, runs_file: Path = RUNS_FILE) -> None:
    """Draw report.html at `path` from runs.csv at `runs_file`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report_page(read_runs(runs_file)), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("commands", help="print the commands that save each run's files")
    add = actions.add_parser("add", help="add the saved runs runs.csv doesn't hold yet")
    add.add_argument("folder", nargs="?", type=Path, default=DOWNLOADS)
    actions.add_parser("report", help="draw report.html from runs.csv")
    floor = actions.add_parser("floor", help="print the least coverage a nightly shard may "
                               "measure, 0 where none is recorded")
    floor.add_argument("--shard", required=True)
    arguments = parser.parse_args(argv)
    if arguments.action == "commands":
        print(download_commands())
        return 0
    if arguments.action == "floor":
        least = coverage_floor(read_runs(), arguments.shard)
        print(number_text(least) if least is not None else "0")
        return 0
    if arguments.action == "add":
        added = add_runs(arguments.folder)
        print(f"Added {added} run(s) to {RUNS_FILE.relative_to(ROOT).as_posix()}.")
    write_report()
    print(f"Wrote {REPORT_FILE.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
