# Every test runs somewhere

Type: task
Status: resolved
Blocked by: 04, 05
Size: S

## Question

With shards and a nightly, a test or a supported sqlglot version could quietly run nowhere,
as 30.19.0 has since 7.2 (map Q28).

## Settled

Map Q28. A `tests/repo` test holds that the push and nightly jobs together run every test the
suite collects, and every sqlglot version the Toolbox supports at its ends: `requirements`'s
floor (30.19.0), the pin, `engine.py`'s `_NEWEST_TESTED` and the newest release below 31.

## Done when

- `tests/repo/test_run_tests.py` reads `dev.yml` and `nightly.yml` and the shard plan, and
  fails on a test no job runs, or a supported end no job installs.
- It fails on a hand-made workflow with a configuration taken out.

## Files

- `tests/repo/test_run_tests.py`: widened.

## Comments
- Tests phase: `tests/repo/test_run_tests.py`, 10 new tests, all failing on the missing seam (NameError). Seam, defined in the test module itself (Files is that file alone): `supported_ends() -> [floor, pin, newest tested, "<31"]` from engine.py's `_LOWEST`, requirements.txt's pin, `_NEWEST_TESTED`, `_BELOW`; `job_runs(workflow_text) -> {(sqlglot, shard, shards)}` over every job's matrix, its `pip install "sqlglot..."` and its `--shard ${{ matrix.shard }}/N` (a job installing no sqlglot of its own runs the pin); `unrun(workflow_texts) -> [unrun ends, in supported_ends order] or sorted [unrun test files]` against `run_tests.shard_files`. Hand-made cases: nightly without `bottom` or `newest` (helper `without_job`), dev without 30.34.0, dev alone, shard 1 only, `/3` with shards [1, 2]. Ends must be read from jobs, not text: the header comments name 30.19.0.
- Implement phase: the seam is in `tests/repo/test_run_tests.py` (`supported_ends`, `matrix_values`, `job_runs`, `unrun`), reading each job with regexes, no YAML library (none is pinned). Choices left open: a job with no `--shard ${{ matrix.shard }}/N` runs nothing (the nightly's `fresh`, the `on:` keys); `unrun` reports unrun ends first and the files only once every end is installed; a file counts as run if any job's shard holds it, at any sqlglot, as Settled asks every test run somewhere, not at every end. All 23 tests in the file pass; no workflow change was needed.
- Review fixes: `unrun` split into `unrun_ends` and `unrun_files` (over `all_runs`), so each test calls the one it means and both failures report at once; the pin read once, in `pinned_sqlglot`, used by `supported_ends` and `job_runs`; the tautological ends test replaced by known values (floor `30.19.0`, end `<31`) and the order floor <= pin <= newest tested < 31; `without_job` is `JOB.sub`; named groups, `shard_count`; a job with a matrix `exclude:` fails loudly, as it isn't read. Declined: a job's `if: needs.fresh.outputs.changed == 'true'` is not read as a skip, since the nightly skips only when main hasn't changed since the run that already ran those tests.
- Snapshot: `tests/snapshot/known-30.34.0.txt` written again by the whole-suite run at sqlglot 30.34.0 with `SNAPSHOT_WRITE=1`, every test passing (52 added, 36 removed); the commit message says so.

## Answer

`tests/repo/test_run_tests.py` now reads `dev.yml`, `nightly.yml` and `run_tests.shard_files`
and holds that together they run every test file the suite collects and install every supported
sqlglot end: the floor 30.19.0 (`engine.py`'s `_LOWEST`), the pin, `_NEWEST_TESTED` and the
newest release below 31. Its seam (`supported_ends`, `pinned_sqlglot`, `job_runs`, `all_runs`,
`unrun_ends`, `unrun_files`) reads each job's matrix, its `pip install "sqlglot..."` and its
`--shard N` with regexes, no YAML library; a job with a matrix `exclude:` fails loudly. Hand-made
workflows with a configuration taken out (the nightly's `bottom` or `newest`, dev's 30.34.0, dev
alone, one shard only, a shard missing from `/3`) each fail. No workflow needed changing: every
test and every end already runs somewhere. Both Done when lines hold; the whole suite passed at
the pin and at 30.34.0.
