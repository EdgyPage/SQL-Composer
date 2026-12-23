# The {functions} placeholder and the evaluations

Type: task
Status: open
Blocked by: 31
Size: M

## Question

The Copilot Excel files written from the conversion, and measured.

## Settled

Planning 09 Q1, Q2; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A `{functions}` placeholder in files 11, 12, 15, 20 to 24, from the conversion's tables; the Copilot, Excel and Metric request evaluations run on what changed (`docs/copilot-eval.md`), records in `.eval-local/`.

## Files

- `tools/copilot_files.py`
- `tools/copilot_sources/` (the placeholder)
- the evaluations' tasks

## Comments

- Coordinator, 2026-12-23, from 31. In the building phases: the `{functions}` placeholder, and the
  evaluations moved to 9. The tasks of the cut files 13, 14, 16 and 17 go; each action they asked
  for that 9 has (convert, compare, promote, a changed column, a Run value) is a task of the file that teaches it now
  (06, 07, 08, 18, 25), one of them held out for each file, and every task's reference, checks and stand-in Project
  are 9's, importing nothing ticket 28 deletes. "Off the Workflow" (A12), its grader and
  `docs/copilot-eval.md` change together. No builder runs an evaluation: the session does, by the
  numbered steps of `docs/copilot-eval.md`, on what changed, once the building phases are green.
