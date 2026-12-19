# CI history

Type: task
Status: resolved
Blocked by: -
Size: M

## Question

Nothing records CI today: a slow test, a growing job or a failing nightly would go unseen
(map Q9). And the offline policy lets the repo reach only this computer, so a tool that runs
`gh` itself is network code, which needs an `ALLOWED` entry and the user's OK.

**Ask the user before building**: recommended, the tool prints the `gh` commands (`gh run list
-b dev --json ...`, `gh run view <id> --json jobs`, `gh run view <id> --log` for the
`--durations` lines) for the maintainer to run, saving their output in `.eval-local/ci/`, and
reads only those files; no `ALLOWED` entry. The other way is an `ALLOWED` entry for
`tools/ci_history.py` calling `gh`.

## Settled

Map Q9 and Q28. `ci-history/runs.csv`, one row per job of each run: `run, commit, date,
workflow (dev or nightly), configuration (the sqlglot version), shard, wall_minutes,
conclusion, planned_minutes, slowest_file, tests, coverage`. `ci-history/` is tracked: it
holds no local path and no record of a person, only GitHub's run ids and times; the local
paths check reads it.

## Done when

- `tools/ci_history.py add <folder>` adds each run in the saved files not yet in `runs.csv`;
  `planned_minutes` is replayed from `tests/file_seconds.json` as it was at the run's commit
  once ticket 04 lands (empty before).
- `ci-history/report.html`, written by `tools/ci_history.py report`: wall minutes per job over
  time, plan against actual, the slowest files, coverage over time, and each failed run.
- Every dev run since the first is in `runs.csv`.
- `tests/repo/test_ci_history.py`, from saved `gh` output in `tests/fixtures/`.

## Files

- `tools/ci_history.py`: new.
- `ci-history/runs.csv`, `ci-history/report.html`: new.
- `tests/repo/test_ci_history.py`, `tests/fixtures/ci_history/`: new.
- `tools/offline_policy.py`: only if the user chooses the `ALLOWED` entry.

## Comments

## Answer

Built 2026-12-19, on dev at af760bad, beside ticket 01.

- **The question, settled the recommended way** (the coordinating session, on the user's
  word): `tools/ci_history.py` never runs `gh` or git and reaches nothing. `commands` prints
  the Git Bash loop the maintainer runs, which saves each finished run in
  `.eval-local/ci/<run>/`: `run.json` (`gh run view <run> --json
  databaseId,headSha,createdAt,workflowName,jobs`), a log per job, `<job>.txt` (`gh run view
  --job <job> --log`; the per-job log, not the run's, so each job's tests, coverage and
  slowest file are its own; `.txt` because `.gitignore` drops `*.log`), and
  `file_seconds.json` (`git show <commit>:tests/file_seconds.json`, empty before ticket 04).
  `run.json` is written last, so a half-saved run is fetched again. No `ALLOWED` or `AUDITED`
  entry; `tools/offline_policy.py` is unchanged, and a test reads the tool with the policy.
- **`add [folder]`** (default `.eval-local/ci`) adds each run `runs.csv` doesn't hold, a row a
  job in the ticket's 12 columns, and redraws the page; a run whose jobs haven't all finished
  waits for a later `add`, and a run held keeps its rows. `configuration` is what the job's
  name says in brackets, less its shard ("sqlglot 30.23.0"); older runs' "pyspark 4.0.4" and
  "sqlglot 25.24.2" are kept as they were named. `tests` is pytest's last summary line, each
  outcome added; `coverage` pytest-cov's `TOTAL` percent; `slowest_file` the file whose
  `--durations` lines add to most. The last two are empty for every run so far: no run
  printed them yet.
- **`report`** draws `ci-history/report.html` from `runs.csv` alone, with the page module:
  wall minutes per job over time (a line a workflow, configuration and shard), plan against
  actual, the slowest files, coverage over time, and each failed job. A test holds the
  committed page to what `report` draws.
- **`ci-history/runs.csv`** holds all 132 of dev's runs, 317 jobs, from 36207606254
  (2026-09-26) to 50451579780 (2026-12-19). Eleven early jobs' logs had expired on GitHub;
  their `tests` are empty.
- **For ticket 04**: `planned_minutes` replays a plan ticket 04 hasn't made yet: each file
  whole to the shard with the fewest seconds, longest first, over the shards the run's jobs
  name, shared among `RUNNER_WORKERS = 4`, reading `file_seconds.json` as `{file: seconds}`.
  04 owns the plan: it should check this matches `run_tests.py`'s, and then have one of the
  two import the other's (One way per job). It should also add `--durations` to the suite's
  run so `slowest_file` fills.
- **For ticket 05**: `workflow` is GitHub's workflow name, as `run.json` holds it; name
  `nightly.yml`'s workflow `nightly` so the column reads dev or nightly. Its runs are listed
  with `-w nightly.yml` and no branch. `commit` is the run's head commit, main's for a nightly
  run; if 05 wants dev's commit there, it should print it in the log for this tool to read.

### Review (code-review, 2026-12-19)

- **Spec**: no gaps. Its notes on the workflow name and the plan's guess are the hand-overs
  above.
- **Standards**: fixed the names (`run_day`, `chart_top`, `table_html`, `recorded`,
  `runs_held`, `grid_line`), the conditional inside `table_html`'s comprehension, the failure
  test done twice (`is_failure`), the shard read twice (`shard_of`), the count written as
  `count_text`, and the chart's constants on a line each. Answered, not changed: a row type
  for runs.csv's rows (a dict per row, as `csv.DictReader` gives, is what the other tools
  use), splitting the drawing into a module of its own (one tool, one page), and series
  colours borrowed from the box kinds' tokens. `html_page.py` is outside this ticket's
  files; a ticket could add series tokens to `COLOURS`. None is the loops' red.
