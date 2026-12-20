# The toolbox-9 branch and its CI

Type: task
Status: open
Blocked by: -
Size: S

## Question

Where 9 is built (planning ticket 11 Q2): a long-running branch, so dev can ship 8.x.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- The branch `toolbox-9` cut from dev once 8.13 is merged; `.github/workflows/dev.yml` runs on pushes and PRs to it as to dev; the nightly unchanged.
- `.claude/hooks/drift_gate.py` and the export know it: the export refuses from `toolbox-9`; a push from it gets the drift review as dev's does.
- `docs/agents/` says how an 8.x fix on dev is merged forward into `toolbox-9`.

## Files

- `.github/workflows/dev.yml`, `.claude/hooks/drift_gate.py`, `tools/export_clean.py`, `docs/agents/issue-tracker.md`.

## Comments
