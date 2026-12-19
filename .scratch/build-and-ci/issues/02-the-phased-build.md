# The phased build

Type: task
Status: open
Blocked by: 01
Size: L

## Question

Build each ticket with a fresh builder subagent per phase, so no agent carries the whole build
in its context and the coordinator reads only short JSON notes (map Q6).

## Settled

Map Q6 and Q8. `.claude/workflows/phased-build.js` ports EDA_Helper's script (the map's
Notes) with this repo's phases:

1. **tests**: reads the ticket's Question, Settled and Done when, the map's Notes, and the
   Answer and Comments of each ticket it names; writes the failing tests (the `tdd` skill);
   saves `tests-phase.diff` in the build's scratch folder.
2. **implement**: makes them pass, reading only the `docs/agents/standards.md` sections it
   needs.
3. **nearby tests**: the test files the diff's modules are imported by, plus `tests/repo`;
   fixers get the failures inline and `tests-phase.diff`, so they can't weaken those tests.
4. **review**: `review-standards` and `review-spec` side by side on Sonnet, each under 400
   words, spec given the ticket and `tests-phase.diff`; then one builder fixes each finding
   or answers it under Comments.
5. **reader**: the beginner reader (newest Opus), only when the ticket says `User-facing:
   yes`; its report saved as `<effort>/reports/NN-beginner-reader.md`; a builder fixes small
   wording stops and lists the rest for the user.
6. **whole suite**: at the pin and at 30.34.0 (a `pip install --target` copy on
   `PYTHONPATH`), writing the snapshots with `SNAPSHOT_WRITE=1` when they change.
7. **finish**: commits `feat(<tag>): NN <title> (<effort> ticket NN)` only on a green suite,
   writes the ticket's Answer, and returns `{commit, summary, tests, outsideFiles, forUser[]}`.

At most 3 fix rounds a ticket; `blocked` stops it. A green scope's fingerprint skips it when
its code is unchanged. `from:` resumes at a later phase. Worktrees and their `.venv`s are made
before the script runs; the script never merges or pushes. Each maintainer agent's tokens and
seconds go in the ledger at finish (`tools/eval_runs.py record --pipeline maintainer`).

## Done when

- The script runs a small real ticket end to end (this effort's 04) on the user's go-ahead,
  and its handbacks are the only thing the coordinator reads.
- `tests/repo/test_phased_build.py` holds what a test can: the script names only agent types
  that exist in `.claude/agents/`, each phase's schema, and the 3-round cap.
- The ticket's Answer records the build's tokens and seconds against one of 8.11's worktree
  sessions of like size, from the ledger.

## Files

- `.claude/workflows/phased-build.js`: new.
- `tests/repo/test_phased_build.py`: new.

## Comments
