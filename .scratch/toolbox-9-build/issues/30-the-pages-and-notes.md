# The pages, the change notes and the glossary

Type: task
Status: open
Blocked by: 29, 31
Size: M

## Question

The rest of what main ships.

## Settled

Spec stories 59, 60; Further Notes; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The Workflows overview as the actions, the gallery and the Example projects page; `CHANGES.md` 9.0 saying what moved where; `CONTEXT.md` (Table reference, Table notebook and Workflow notebook retired; the builder, the workbench and onboarding added).

## Files

- docs/main/ and its generators
- `CHANGES.md`
- `CONTEXT.md`

## Comments

- Coordinator, 2026-12-23. The old shell is still there while this is written, and its `project`
  module with it: teach 9's one import (ticket 42), `from sqlglot_composer import Project, SavedTable,
  Table`, and nothing of 8.x. What this ticket's own files no longer need of the old shell goes with it.
