# A table drawn as shapes

Type: task
Status: open
Blocked by: 18
Size: M

## Question

Each table's steps drawn read-only, the builder's shapes.

## Settled

Planning 05, 10 Q2, Q4; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- From its Statement in Python: CTEs, joins and stacks as shapes, with `html_page.py`'s shapes and side panel; an Unchecked statement one shape naming its sources.
- Written to a file the builder opens; each table's lineage page shows it.

## Files

- `sqlglot_composer/lineage/` (the drawing)
- `sqlglot_composer/html_page.py`
- tests

## Comments
- Coordinator, 2026-12-20: `project_9`, `tables_9` and `sqlglot_composer/lineage/` import
  one another as modules (`from . import project_9`, then `project_9.Project`), never by name,
  as wave 5's merge (97530c8f) left them: a name imported from one of them at the top makes an
  import loop. Keep to it in any import you add.
