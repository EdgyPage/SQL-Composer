# The Copilot files for 9

Type: task
Status: open
Blocked by: 42, 43, 44, 45
Size: M

## Question

Cut, rewritten and kept.

## Settled

Planning 09 Q5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Files 13, 14, 16, 17 cut; 01, 02, 06 to 09, 18, 25 rewritten; 03 to 05, 10, 11, 12, 15, 19 to 24 kept; each at most 9,000 characters; `copilot/` and `all_in_one` written again.

## Files

- `tools/copilot_sources/`
- `copilot/`

## Comments

- Coordinator, 2026-12-23. The old shell is still there while this is written, and its `project`
  module with it: teach 9's one import (ticket 42), `from sqlglot_composer import Project, SavedTable,
  Table`, and nothing of 8.x. What this ticket's own files no longer need of the old shell goes with it.
- File 22 uses `project.write_decisions`, `batch_tables` and `new_run_value`, which 9 lacks: rewrite it too.
