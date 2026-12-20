# to_9: Scheduled runs

Type: task
Status: open
Blocked by: 24
Size: M

## Question

The third part, under the rule for `scheduled_runs/`.

## Settled

Planning 08 Q4; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Each `project.load(...)` line rewritten into an import from the table's file; the Build and Run cells left and marked (the loop can replace them); nothing in `scheduled_runs/<name>/` moved, renamed or taken out; the `json.dumps` workaround marked as 8.12 marks it.

## Files

- `sqlglot_composer/upgrades.py` (to_9, Scheduled runs)
- tests/test_upgrades.py

## Comments
