# The nightly run, from main

Type: task
Status: open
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

## Comments
