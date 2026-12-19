# The phased build

Type: task
Status: resolved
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

- Built in one worktree session (2026-12-19), the old way, as the map says of 01 to 03; the
  branch was fast-forwarded to dev first, for 01's builder and 03.
- Code review (both axes on Sonnet), answered:
  - Spec: a green run of only the failed tests counted as the whole scope's pass. Fixed: once
    they pass, the whole scope runs again, and only a whole run counts.
  - Spec: "a 40-minute timeout" is past Bash's 10-minute foreground limit. Fixed: the runner
    uses the longest timeout and, if the tool moves the run to the background, waits for its
    notice without checking on it (builder.md forbids only the checking).
  - Spec: a scope green only through the failed tests never got a fingerprint. Fixed by the
    first: the whole scope's own green run writes it.
  - Spec: the nearby grep, by a module's file name, can reach wide for a short name such as
    `engine`. Kept: wider is safe, and tests/repo is always in; ticket 04's `run_tests.py`
    may later give a closer selection.
  - Spec: the handback adds `fixRounds`, `blocked`, `snapshotWritten` and `maintainerRuns`.
    Kept: the coordinator needs them, and the ledger lines come from `maintainerRuns`.
  - Spec: finish sets `Status: resolved` only when every Done when line holds, and writes the
    Answer. Kept: it is the tracker's resolve (docs/agents/issue-tracker.md), but the map's
    Decisions so far is left to the coordinator, since tickets side by side would share it.
  - Spec: the Co-Authored-By line names Opus 5.5. Kept: it is the line this repo's commits
    carry; a builder inherits the session's model.
  - Standards: `runs` renamed `runsPhase`, `sqlglot` (holding 'pin' or 'newest') `sqlglotAt`,
    `green` `greenFile` and `suitePassed`; the whole phase's chained ternary is now ifs.
  - Standards: scope strings tested in several functions (Repeated Switches, Data Clumps). Kept:
    four scopes, each test plain where it is used; a map would be machinery to study first.
  - Standards: the tests read the script's text, so an agent() call's options stay on one line.
    Kept: no test may run the script, which spawns agents; the one-line rule is what lets a
    test see every call, and a test failing on a rewrite says so.
- Checked without spawning an agent: the script ran under node with stub agent(), pipeline()
  and parallel() through a clean build, a blocked fixer, three failed fix rounds, and one fix
  that turns the pin green, which runs the whole pin again and then the newest. Its nearby
  line ran for real on this worktree (tests/repo and test_ci_history, passing; a second run
  skipped by fingerprint), and its newest line installed sqlglot 30.34.0 into a scratch folder.

## Answer

`.claude/workflows/phased-build.js` builds each ticket of a wave by seven phases, each a fresh
subagent handing back JSON: tests (`builder`, saving `tests-phase.diff`), implement, nearby
tests (the test files importing a changed module, the changed test files and tests/repo),
review (`review-standards` and `review-spec` on Sonnet side by side, then a builder fixer),
reader (`beginner-reader` on Opus, only with `userFacing`, its report saved under
`reports/`), whole suite at the pin and at engine.py's `_NEWEST_TESTED` (a `pip install
--target` copy on `PYTHONPATH`; a snapshot-only failure rerun with `SNAPSHOT_WRITE=1`), and
finish (commit on green only). Suite runners run on Sonnet at low effort. At most 3 fix rounds a
ticket; a blocked fixer stops it; a scope green at the same fingerprint is skipped; `from:`
resumes. It never merges or pushes. `args`: `{tip, scratch, effort, tag, tickets: [{n, file,
worktree, userFacing, from}]}`.

The script sees no agent's tokens or seconds, so each ticket's handback carries
`maintainerRuns`: the `tools/eval_runs.py record` line of each reviewer and reader run, with
`<commit>`, `<tokens>` and `<seconds>` for the coordinator to fill from the run's per-agent
figures.

`tests/repo/test_phased_build.py` holds that every agent type named has a file in
`.claude/agents/`, each call hands back a named schema with its required fields, the seven
phases in order, the 3-round cap and the blocked stop, the maintainer agents' models and ledger
names, the whole suite at both sqlglots, and no merge or push.

What remains, so the ticket stays claimed: the first Done when line, running the script on
ticket 04 on the user's go-ahead, which the coordinating session does after this merges; and
the third, the build's tokens and seconds against one of 8.11's worktree sessions of like size,
which that run gives.

### The first run (2026-12-19)

Run on ticket 04 (run wf_20f8b567-9e0, then wf_e5ad4743-d39 resumed at `whole`): 14 agents,
424,000 subagent tokens, about 58 minutes, committed as 13434f41. The first run blocked, as
designed, on a test outside the ticket's Files (`test_ci_runs_the_tests`, which named the old
CI step); the coordinator changed it, added it to Files and resumed. The coordinator read only
the two handbacks. Against 8.11: its worktree sessions weren't recorded in the ledger, so there
is no like-for-like figure; from here each build's reviewer runs are, from the agents' own
transcripts. Lesson for tickets: name in Files the tests that hold the files a ticket changes.
