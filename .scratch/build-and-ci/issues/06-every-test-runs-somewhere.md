# Every test runs somewhere

Type: task
Status: open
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
