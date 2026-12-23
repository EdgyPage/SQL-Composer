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
