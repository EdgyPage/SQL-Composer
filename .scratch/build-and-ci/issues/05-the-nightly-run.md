# The nightly run, from main

Type: task
Status: resolved
Blocked by: 03, 04
Size: M

## Question

GitHub runs a schedule only from the default branch, main, which holds no tests. The user:
"eda helper worked around this by using its main file to checkout dev" (map Q21).

## Settled

Map Q21, Q25 and Q28.

- `.github/workflows/nightly.yml` is written to main by `tools/export_clean.py`, which adds it
  to the Clean tree's allowlist; `dev.yml`'s header ("`main` has no CI") changes to say so.
  It runs once a night, checks out dev, and is skipped when dev's last commit is over a day
  old. It may only read the repo; each action pinned by commit, as `dev.yml`'s are.
- Its jobs, each in the two shards of ticket 04: sqlglot 30.19.0, the range's bottom; the
  newest sqlglot release, `pip install "sqlglot<31"`; and coverage, `pytest-cov` line and
  branch at the pin, its figure in the job's summary and log.
- Coverage: the first run's figure is recorded in `ci-history`; a later run more than 0.5
  points below the last recorded figure fails. The figure is never raised by hand.
- A failed nightly: `tools/ci_history.py add` records it, and `drift_gate.py` refuses the next
  push of dev while the newest nightly in `ci-history` failed and no later one passed, naming
  it, as an open drift item does.
- `pytest-cov` goes in `requirements-dev.txt` only; the test that holds `requirements.txt` to
  dev's pins and to `tools/toolbox_registry.py`'s libraries learns that it's dev's alone.

## Done when

- The export writes `nightly.yml` to main and the Clean tree passes its offline and local
  paths reads; main is still never pushed by the export.
- Once the user pushes main, a nightly runs on dev, and `ci-history` records its three
  configurations and the coverage figure.
- The gate refuses a push after a recorded failed nightly, with the run named.

## Files

- `.github/workflows/nightly.yml`: new, on dev; the export copies it.
- `tools/export_clean.py`: the allowlist.
- `.github/workflows/dev.yml`: the header comment.
- `.claude/hooks/drift_gate.py`: the failed nightly.
- `requirements-dev.txt`, and the requirements test.
- The tests that hold these files, changed only as far as the ticket needs:
  `tests/repo/test_toolbox_checks.py` (dev.yml and the requirements), `tests/repo/test_export_clean.py`
  (the Clean tree's allowlist), `tests/repo/test_hooks.py` (the drift gate),
  `tests/repo/test_code_audit.py` and `tests/repo/test_local_paths.py` only if they name workflow files.
- `tools/ci_history.py`: only if `nightly`'s jobs need reading differently (ticket 03's hand-over:
  name the workflow `nightly`).

## Comments
- Tests phase: `tests/repo/test_toolbox_checks.py` `test_the_nightly_*` (nightly.yml's text: named nightly, schedule alone, checks out dev, read-only and pinned, skip job via needs/if, 30.19.0 and "sqlglot<31" in shards 1 and 2, --cov/--cov-branch to $GITHUB_STEP_SUMMARY, --cov-fail-under from `tools/ci_history.py floor`), `test_no_recorded_coverage_gives_no_floor` and `test_the_floor_is_*` (seam `ci_history.coverage_floor(rows, shard)`: newest nightly coverage figure for the shard less 0.5, None if none), `test_requirements_dev_alone_pins_pytest_cov`, `test_dev_yml_says_main_runs_the_nightly`; `tests/repo/test_export_clean.py` (NIGHTLY in the allowlist and the Clean tree, word for word); `tests/repo/test_hooks.py` failed-nightly tests (seam `drift_gate.refusal(commits, items, nightly=<run>)` and the hook reading `ci-history/runs.csv`: newest nightly run failed in any job, no later pass).
- Implement phase: `nightly.yml` (cron 03:00; a `fresh` job reads dev's last commit's age and the `bottom`, `newest` and `coverage` jobs, two shards each, run only if under a day; coverage of `sqlglot_composer/` with `--cov-report=` then `coverage report --precision=1` to the log and as markdown to `$GITHUB_STEP_SUMMARY`, so `ci_history` reads a tenth of a point); `export_clean.ROOT_FILES` gains `NIGHTLY` (copied word for word, parent made; `committed_files` asks `git ls-tree` per file; the test's `dev_copy` makes the parent); `ci_history.coverage_floor` (newest passing nightly figure for the shard, less `COVERAGE_SLACK` 0.5) and `ci_history.py floor --shard I` (0 where none); `drift_gate.failed_nightly` (a run with every job skipped neither passes nor fails), `refusal(..., nightly=)`; `pytest-cov==7.0.0` in requirements-dev.txt, pinned offline without installing it in `.venv`, so check the version before the first nightly. Choices left open: the way out of a failed nightly is the user's `DRIFT_REVIEW=skip` push of the fix, as the nightly tests dev only as pushed; a failed coverage job's figure doesn't lower the floor.
- Review fixes: `drift_gate` now imports `ci_history.is_failure` and `read_runs` (its own `NOT_FAILED` and reader gone), so one rule says a job failed; `ci_history` imports `html_page` inside `report_page`, as the hook runs under a bare `python` that may lack sqlglot. `failed_nightly` is `newest_failed_nightly_run`, its skipped-run test named `ran_tests`. `export_clean.ROOT_FILES` is `AS_DEV_HOLDS` (with `check_as_dev_holds`, `copy_as_dev_holds`), and `committed_files` asks git once for all of them. The nightly tests read jobs with a plain line splitter, `_nightly_jobs`, not lookahead regexes; test_export_clean's `NIGHTLY` is `export_clean.NIGHTLY`.
- Declined: nightly.yml's three jobs repeat their checkout and setup blocks; plain repetition in workflow YAML, as the reviewer noted.
- Declined: the coverage floor per shard, from passing jobs only. Each shard runs a fixed half of the suite (the plan), so one figure for the whole would need both shards' raw data combined, and a failed job's figure is from a partial run. Left for the user to confirm.
- Answered: `run_tests.py push` passes `--cov*` through to pytest (`parse_known_args`). `ci_history add` stays the maintainer's local step (no network, ADR 0004). The way out of a failed nightly (the user's `DRIFT_REVIEW=skip` push of the fix) is for the user to confirm. `test_requirements_dev_alone_pins_pytest_cov` and the existing pins test hold requirements.txt to dev's pins.
- Fix phase: the three `tests/test_usability_loop.py` `@mains_tree` failures build main from HEAD, which lacks the uncommitted `nightly.yml`; no code change. A dangling commit of the working tree (no ref moved) builds main with `nightly.yml` in it, so they pass once the ticket commits.

## Answer

Built 2026-12-19 by the phased build (run wf_867182e7-b18, three fix rounds), committed by the
coordinator as the whole suite needed it committed (three tests build main from HEAD; the
script now commits wip before its whole-suite phase). The whole suite passes at the pin and at
30.34.0.

- `.github/workflows/nightly.yml`: at 03:00, checks out dev, skipped when dev's last commit is
  over a day old; three jobs, each in two shards: sqlglot 30.19.0, the newest below 31, and
  coverage (`pytest-cov` line and branch, at the pin). The export copies it to main word for
  word (`AS_DEV_HOLDS`); `dev.yml`'s header says so.
- `tools/ci_history.py`: `coverage_floor` and `floor --shard`, the last recorded figure less
  0.5, per shard, from passing jobs only, so a failed job never lowers it.
- `.claude/hooks/drift_gate.py` refuses a push of dev while the newest nightly in `ci-history`
  failed and no later one passed, naming the run. The way out is the fix pushed, then the next
  nightly; a push that is itself the fix goes with `DRIFT_REVIEW=skip` on the user's word.
- `pytest-cov==7.0.0` in `requirements-dev.txt` only (installed and imported in a fresh
  `.venv`); the requirements test knows it's dev's alone.

Waiting on the user: the nightly runs once main is pushed after an export holding
`nightly.yml`; its runs go in `ci-history` with `tools/ci_history.py add`, and ticket 04's
`tests/file_seconds.json` is measured from those logs.
