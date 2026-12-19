# The maintainers' docs

Type: task
Status: open
Blocked by: 01, 02, 03, 04, 05, 06
Size: S

## Question

`CLAUDE.md` says tickets are built as worktree sessions, CI is two whole-suite jobs, and
nothing records CI. Each is untrue once this effort lands.

## Settled

Map Q6, Q8, Q9 and Q28.

## Done when

- `CLAUDE.md`'s Checks section names the shards, the nightly from main, `ci-history` and the
  coverage floor, and its Maintainer agents section names the builder and the phased build,
  run on the user's go-ahead, with merges on the user's word per wave.
- `CLAUDE.md` points at this map, as it does each effort's.
- `.claude/hooks/drift-reviewer.md` knows `ci-history/` and `nightly.yml` are dev's own and
  never drift, and `docs/agents/standards.md` says nothing these tickets made untrue.

## Files

- `CLAUDE.md`, `.claude/hooks/drift-reviewer.md`, `docs/agents/standards.md`.

## Comments
