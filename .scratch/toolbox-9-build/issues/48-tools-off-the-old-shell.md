# The dev tools off the old shell

Type: task
Status: open
Blocked by: 29, 30, 31, 46, 47
Size: M
User-facing: no

## Question

What in `tools/` still imports what 28 deletes.

## Settled

Step 28e of the [inventory](../reports/audit-of-the-old-shell/inventory.md).

## Done when

- No file in `tools/`, `worked_examples/`, `docs/`, `copilot/` or `.claude/` imports or teaches a module 28
  deletes; a test holds it. The usability scenarios, their Projects and the journeys are 9's.
- `tools/in_use_project.py` is cut to what its test calls.

## Files

- `tools/`
- `tests/`

## Comments

- Coordinator, 2026-12-23. Already done elsewhere: `tools/workflow_graph.py` and `docs/workflows.md` are gone (30), the
  how-to page (29), the Copilot evaluation's tasks and scorer (32), and the scenarios' `reads.json` names main's
  files (1884e4c8). The usability scenarios still ask for 8.x's Workflows and start from 8.13's frozen Project: rewrite each
  dev scenario, W1 to W14 and E1 to E4, and the held-out H1 and H2, for what a user does in 9, a table stored as Parquet
  (ticket 51) and a changed column among them; drop one whose job 9 no longer has, and say which.
  No scenario is run here. `docs/usability-loop.md` says what is true of them.
