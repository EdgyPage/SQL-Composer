# CI history

Type: task
Status: open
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
