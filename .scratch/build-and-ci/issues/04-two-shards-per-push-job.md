# Two shards per push job

Type: task
Status: resolved
Blocked by: 03
Size: M

## Question

Each push runs the whole suite twice, 7 to 9 minutes a job (map Q10). Split each job in two,
balanced by measured seconds, aiming at 5 minutes or less, running every test as before.

## Settled

Map Q10 and Q28. `tools/run_tests.py` plans the shards: each test file whole to one shard;
the files `tests/workers.py`'s `GROUPS` keeps on one worker stay on one shard; balanced by
`tests/file_seconds.json`, which `run_tests.py measure <log>` rewrites from a `--durations=0`
log. `dev.yml`'s matrix is the two sqlglot versions times shards 1 and 2; each job runs
`python tools/run_tests.py push --shard I/2 --durations=0`. Locally, `.venv/Scripts/python -m
pytest` is unchanged.

## Done when

- `run_tests.py plan` prints each shard's files and estimated minutes; the two shards'
  estimates are within 20% of each other.
- The two shards of a configuration together run exactly the tests the whole suite runs
  (`tests/repo` holds it, ticket 06 widens it), and each job's wall time is in `ci-history`.
- `tests/file_seconds.json` is measured from a real CI run's log.

## Files

- `tools/run_tests.py`: new.
- `tests/file_seconds.json`: new.
- `.github/workflows/dev.yml`: the shard matrix; its header comment says so.
- `pyproject.toml`: only if `run_tests.py` needs an option there.
- `tests/repo/test_run_tests.py`: new, the shards' union.
- `tests/repo/test_toolbox_checks.py`: `test_ci_runs_the_tests` names the shard command
  (added by the coordinator after the first run blocked on it).

## Comments

- Tests phase: `tests/repo/test_run_tests.py`, 12 tests, all failing (no `tools/run_tests.py`; `dev.yml` unsharded). Seam: `run_tests.plan_shards(files, seconds, shards, together=None) -> {shard: [file]}`, `measure(log, seconds_file)`, `read_seconds()`, `shard_files(shard, shards)`, `push_args(shard, shards)` (pytest's args, no narrowing option), `main(["plan"])` printing "Shard N: ... M minutes" and each file; plan matches `ci_history.planned_minutes`; `dev.yml` text (matrix `shard: [1, 2]`, the push command, a job name `ci_history.shard_of` reads, header). The offline hook refuses `subprocess` in a new file, so `push` should run pytest in-process (`pytest.main`), and the union is checked against `tests/**/test_*.py`, which today equals what pytest collects.
- Implement phase: `tools/run_tests.py` (`plan`, `measure <log> [<log> ...]`, one configuration's shard logs together, `push --shard I/N`, pytest in-process with `-n 4`, `ci_history.RUNNER_WORKERS`, since `-n auto` gives a run of named files no workers); GROUPS' files kept together, overlapping sets merged (two fixtures of one file in two groups would have placed it twice); an unmeasured file counts the median. `dev.yml`: matrix `shard: [1, 2]`, jobs named "(sqlglot X, shard I)", header says so. Fixed the tests phase's together-test, which asked c and d apart when balance puts them together, and added one for overlapping groups. `tests/file_seconds.json` is a seed, not measured: no CI log yet holds `--durations` lines, so each file gets the last run's 7.3 wall minutes times 4 workers spread evenly (10.07 s); Done when's third item waits for the first sharded run's logs, then `run_tests.py measure`.
- Fix phase: blocked. `tests/repo/test_toolbox_checks.py::test_ci_runs_the_tests` still asks the job's last step be `python -m pytest`; Settled makes it `python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0`, so only that test changes (outside Files): it should assert the shard command.
- Review fixes: fixed the parsers' names (`plan_parser`, `measure_parser`, `push_parser`), `more` (now `pytest_options`; `measure(logs, seconds_file)` takes the whole list), `main`'s docstring and a comment on why `parse_known_args` (`argparse.REMAINDER` would refuse `--durations=0` before it, as an unknown option), and the test's copy of `suite_files` (it calls `run_tests.suite_files()`).
- Declined, `test_ci_runs_the_tests`: still blocked; it is in `tests/repo/test_toolbox_checks.py`, outside Files, and should assert the shard command in place of `python -m pytest`.
- Declined, `file_seconds.json` measured and each job's wall time in `ci-history`: neither can be met until the first sharded CI run's logs exist; the ticket stays open until `run_tests.py measure` runs on them and `ci-history` holds the jobs.
- Answered, the changed together-test: the tests phase's assertion was wrong under the greedy plan (Implement comment); kept.
- Answered, behaviour the spec doesn't name (`plan --shards`, several logs to `measure`, the median guess, `-n 4`): each serves Settled (one configuration's logs are two shards'; `-n auto` gives named files no workers); `measure <log>` still works.

- Coordinator, 2026-12-19: the first phased build blocked on `test_ci_runs_the_tests`, outside
  Files; the coordinator changed it and added it to Files. Decided: the ticket closes on the
  seeded `tests/file_seconds.json`; ticket 05's first sharded runs give the logs, and
  `run_tests.py measure` runs on them then (ticket 06 checks it). The choices the spec doesn't
  name (`plan --shards`, `measure` taking several logs, an unmeasured file at the median,
  `push` in-process with `-n 4`) are accepted.

## Answer

Built `tools/run_tests.py`: `plan [--shards N]` prints each shard's files and estimated
minutes (today 87 files and 3.7 minutes each, within 20%), each test file whole to one shard,
`GROUPS`' files kept together (overlapping sets merged), an unmeasured file at the median;
`measure <log> [<log> ...]` rewrites `tests/file_seconds.json` from `--durations=0` logs;
`push --shard I/N` runs that shard's files in-process with `-n 4`. `dev.yml`'s matrix is the
two sqlglot versions times shards 1 and 2, each job named "(sqlglot X, shard I)", its header
saying so. `tests/repo/test_run_tests.py` holds the plan, the shards' union equal to the
suite's files, `measure`, and `dev.yml`'s text; `test_ci_runs_the_tests` names the shard
command. Local `pytest` is unchanged. The whole suite passed at the pin and at the newest
sqlglot tested.

Waiting, closed by the coordinator's decision (2026-12-19), on ticket 05's first sharded CI
runs:
- each job's wall time in `ci-history`: needs those runs to exist;
- `tests/file_seconds.json` measured from a real CI log: it is a seed (10.07 s a file) until
  `run_tests.py measure` runs on those runs' logs; ticket 06 checks it.
