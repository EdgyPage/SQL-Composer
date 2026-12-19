# Two shards per push job

Type: task
Status: open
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

## Comments
