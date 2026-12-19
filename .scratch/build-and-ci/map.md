# Build and CI: tickets built phase by phase, and CI tracked, sharded and widened

Label: wayfinder:map

The user (2026-12-18): "examine the agents and ci setup of the wayfinder eda folder from the
other sessions. I want to replicate the build pattern that minimizes the context bloat in
building the tickets. I also want the same rigourous approach to tracking CI to minimize CI
wall times without comprisiming coverage and in fact enhancing it."

This effort is dev-only and has no version: it changes how this repo builds and tests, nothing
main ships but `nightly.yml` (ticket 05). It is built before Toolbox 8.12
(`.scratch/toolbox-8-12/map.md`), so 8.12's tickets are the first built the new way.

## For you, in short

1. **A ticket is built by phases, each a fresh builder.** A Workflow script runs, for each
   ticket, a builder subagent per phase (tests, implement, nearby tests, review, reader, whole
   suite, finish), each reading only the parts of the ticket it needs and handing back a short
   JSON note. The coordinator never reads a transcript. You give the go-ahead for each build.
2. **CI is tracked.** Each run's jobs, with their wall minutes, planned minutes and slowest
   file, go in `ci-history/runs.csv`, at each wave's end and before each push.
3. **Pushes are faster, and more is tested.** Each push job splits in two shards balanced by
   measured file seconds; a nightly run, from main checking out dev, adds sqlglot 30.19.0 (the
   range's bottom, untested since 7.2), the newest sqlglot release, and a coverage figure that
   may not fall.

## Notes

### Where this comes from (2026-12-18)

EDA_Helper (`<user folder>/Code and Repos/EDA_Helper`, the "wayfinder eda folder") builds and
tests this way; its files are the pattern, not code to copy whole:

- `.claude/workflows/phased-build.js`: one Workflow script. `args` carry the base commit, the
  Python, the scratch folder, the tickets (`{n, file, worktree, full, userFacing, from}`).
  Tickets run through `pipeline()` side by side, in stages from the map's `Blocked by:`. Each
  phase is an `agent()` of `agentType: 'builder'` with a JSON `schema`: a suite run gives
  `{passed, summary, failures[{test, error <= 6 lines}]}`, a phase `{summary <= 120 words,
  outsideFiles[], blocked?}`, the finish `{commit, summary, tests, outsideFiles, forUser[]}`.
  At most 3 fix rounds; a fixer reporting `blocked` stops the ticket. A green suite records a
  fingerprint (sha1 of `git diff <tip>` without `.scratch`), and a scope whose code is
  unchanged is skipped. `from:` resumes a stopped build at a later phase. It never merges.
- `.claude/agents/builder.md`: "You start fresh... Do your phase and stop; the next phase is
  another agent's." Narrow reading: `grep -n` first, then Read with offset and limit; test
  output to a file, read only the failures; only the tests touched, by node id; never poll.
  Edits only the ticket's `## Files`, plus a short list of routine outside edits, each a line
  under `## Comments`; anything else is left undone and listed in `outsideFiles`.
- Its CI: `tools/run_tests.py` plans shards (each test file whole to one shard, balanced by
  `tests/file_seconds.json`, which `run_tests.py measure <log>` rewrites from `--durations=0`);
  `dev.yml` runs 16 sharded jobs; `nightly.yml`, on main, checks out dev and runs what the push
  leaves out, skipped when dev is over a day old; `tools/ci_history.py` writes
  `ci-history/runs.csv` (`run, commit, date, configuration, shard, wall_minutes, conclusion,
  planned_minutes, slowest_file, walk_wait`); `tests/repo/test_run_tests.py` holds that push,
  nightly and on-request runs together cover every test. It has no coverage measure.

What doesn't carry over: its walk model and walk cache, its four configurations, its
Python 3.12 job, the builder's EDA-specific routine edits, and its persona reviewers.

### This repo today (dev at f911b63e)

- Tickets are built as one worktree Claude session each, which reads the whole map and ticket
  and keeps all it read to the end; I merge each wave into dev on the user's word.
- `.github/workflows/dev.yml`: two jobs on Python 3.13, the whole suite on xdist in each, at
  sqlglot's pin (30.23.0) and at 30.34.0. Each takes 7 to 9 minutes. Nothing records them.
  sqlglot 30.19.0, the bottom of the supported range, has run nowhere since 7.2.
- Its header says "`main` has no CI: a workflow file there would sit outside its allowlist":
  ticket 05 adds `nightly.yml` to the export's allowlist, as the user settled (Q28).
- The offline policy (ADR 0004): the repo reaches only this computer. A tool calling `gh`
  would be network code; ticket 03 reads files `gh` wrote instead (see its Question).

## Settled (grilling, 2026-12-18)

The user took every recommendation: "Q1, Q6 to Q13 all as you said", "Both as you said".

- **Q1** Two efforts: this one, dev-only with no version, built first; then Toolbox 8.12.
- **Q6** Port `phased-build.js` with this repo's phases: tests, implement, nearby tests,
  review-standards and review-spec side by side on Sonnet, the beginner reader only when a
  ticket is user-facing, the whole suite at the pin and at 30.34.0, finish. Each ticket keeps
  its own worktree with its own `.venv` (never a link). Each build needs the user's go-ahead,
  as a Workflow spawns many agents.
- **Q7** Tickets gain `## Files` and `## Comments`; maps gain "Who owns which file". Tickets
  side by side never share a file; an edit outside `## Files` is left undone and reported.
- **Q8** Merging stays by hand, on the user's word per wave; the script hands back each
  ticket's commit and its `forUser` decisions.
- **Q9** `ci-history/runs.csv` and `tools/ci_history.py`, recorded at each wave's end and
  before each push.
- **Q10** Each push job in 2 shards by file seconds, aiming at 5 minutes or less; the range's
  bottom and the newest release added; `pytest-cov` line and branch coverage, recorded, failing
  on a fall of more than 0.5 points from the last recorded figure (Q25).
- **Q21** The user: "eda helper worked around this by using its main file to checkout dev":
  the nightly is `nightly.yml` on main, checking out dev.
- **Q25** The first run with `pytest-cov` records the figure; it is never raised by hand.
- **Q28** Push: the pin and 30.34.0, two shards each. Nightly, from main checking out dev:
  30.19.0, the newest sqlglot release and the coverage, skipped when dev is a day unchanged.
  A nightly failure goes in `ci-history`, and the drift gate names it as an open item at the
  next push. A `tests/repo` test holds that push and nightly together run every test and every
  supported sqlglot version.

## Tickets

Written 2026-12-19.

- [01 Tickets read by section](issues/01-tickets-read-by-section.md)
- [02 The phased build](issues/02-the-phased-build.md)
- [03 CI history](issues/03-ci-history.md)
- [04 Two shards per push job](issues/04-two-shards-per-push-job.md)
- [05 The nightly run, from main](issues/05-the-nightly-run.md)
- [06 Every test runs somewhere](issues/06-every-test-runs-somewhere.md)
- [07 The maintainers' docs](issues/07-the-maintainers-docs.md)

01 and 03 block nothing of each other; 02 waits on 01; 04 on 03; 05 on 03 and 04; 06 on 04
and 05; 07 on all. 01 to 03 are built the old way, one worktree session each; 04 on are built
by 02's script, its first test.

### Who owns which file

| File | Ticket |
|---|---|
| `docs/agents/issue-tracker.md`, `.claude/agents/builder.md` | 01 |
| `.claude/workflows/phased-build.js`, `tests/repo/test_phased_build.py` | 02 |
| `tools/ci_history.py`, `ci-history/`, `tests/repo/test_ci_history.py` | 03 |
| `tools/run_tests.py`, `tests/file_seconds.json`, `.github/workflows/dev.yml`, `pyproject.toml` | 04 |
| `.github/workflows/nightly.yml`, `tools/export_clean.py`, `.claude/hooks/drift_gate.py`, `requirements-dev.txt` | 05 |
| `tests/repo/test_run_tests.py` | 06 |
| `CLAUDE.md`, `docs/agents/standards.md`, `.claude/hooks/drift-reviewer.md` | 07 |

## Decisions so far

(each ticket's pointer, as it resolves)

- 01: tickets have `## Files` and `## Comments`, and `.claude/agents/builder.md` is this
  repo's builder ([01](issues/01-tickets-read-by-section.md), 0be9cb00).
- 03: `tools/ci_history.py` reads saved `gh` output and never runs `gh`, so no offline entry;
  `ci-history/runs.csv` holds dev's runs since the first ([03](issues/03-ci-history.md),
  486e541c). Hand-overs: 04 matches its plan to the replayed planned minutes and adds
  `--durations`; 05 names its workflow `nightly`.
- 02: `.claude/workflows/phased-build.js` builds a wave by phases ([02](issues/02-the-phased-build.md),
  87cbe309); first run on 04, 424k subagent tokens.
- 04: `tools/run_tests.py` plans two shards by file seconds, seeded until 05's first runs are
  measured ([04](issues/04-two-shards-per-push-job.md), 13434f41).
- 05: `nightly.yml` runs from main at 03:00 and checks out dev: the floor, `sqlglot<31` and
  coverage, two shards each; the coverage floor is per shard, from passing jobs; `drift_gate`
  refuses a push while the newest nightly failed ([05](issues/05-the-nightly-run.md), 6e75a7d3).
- 06: `tests/repo/test_run_tests.py` fails on a test file or a supported sqlglot end no job
  runs; no workflow needed changing ([06](issues/06-every-test-runs-somewhere.md), e208c668).
- 07: `CLAUDE.md` and the drift reviewer name the builder, the shards, the nightly and
  `ci-history/` ([07](issues/07-the-maintainers-docs.md)).

## Out of scope

- Python versions other than 3.13.
- A cache of expensive test fixtures across CI runs (EDA's walks): this suite has none.
- Mutation testing.
- Any change to what main ships, but `nightly.yml`.
