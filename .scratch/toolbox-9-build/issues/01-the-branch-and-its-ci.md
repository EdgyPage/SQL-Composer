# The toolbox-9 branch and its CI

Type: task
Status: resolved
Blocked by: -
Size: S

## Question

Where 9 is built: a long-running branch, so dev can ship 8.x.

## Settled

Planning 11 Q2; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The branch `toolbox-9` cut from dev once 8.13 is merged; `.github/workflows/dev.yml` runs on its pushes and PRs as on dev's; the nightly unchanged.
- `.claude/hooks/drift_gate.py` gives a push from `toolbox-9` the drift review dev's gets; `tools/export_clean.py` refuses to export from it.
- `docs/agents/issue-tracker.md` says how an 8.x fix on dev is merged forward into `toolbox-9`.

## Files

- `.github/workflows/dev.yml`
- `.claude/hooks/drift_gate.py`
- `tools/export_clean.py` (the branch refusal)
- `docs/agents/issue-tracker.md`

## Comments
- Coordinator, 2026-12-20: built by hand, on dev, before the branch was cut, so dev's own CI
  and hooks know `toolbox-9` from its first commit.

## Answer

`.github/workflows/dev.yml` runs on pushes and PRs to `dev` and `toolbox-9`; the nightly is
unchanged. The drift gate's `GATED_BRANCHES` holds both, and `drift_list.new_commits` reads a
branch with no upstream against `origin/dev`, so `toolbox-9`'s first push is reviewed for
everything dev hasn't got (two tests in `tests/repo/test_hooks.py`). The export already refused
any branch but dev. `docs/agents/issue-tracker.md` says how an 8.x fix is merged forward.
`toolbox-9` is cut from dev at this commit.
