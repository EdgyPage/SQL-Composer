# The builder page

Type: task
Status: open
Blocked by: 02, 04
Size: L

## Question

The generated offline page, drawing logic from pasted rows.

## Settled

Planning 02, 05, 09; spec stories 28 to 39, 41, 42; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- One generated HTML page, offline from disk: paste rows as CSV, types read, shapes joined by lines (pick and rename, a new column, filter, group and total, join, stack), each step's rows; it saves a Formula workbook.
- Its steps and formula functions written from the Excel conversion's tables at generation; the two tests of planning 09 Q2.
- The prototype on `prototype/toolbox-9-05` read first.
- The offline policy and code audit pass over the page; ADR 0019.

## Files

- `tools/ or sqlglot_composer/` (the generator, as settled)
- `docs/adr/0019-*`
- `tools/toolbox_registry.py`: the generator's line, if it is in `sqlglot_composer/`.
- tests

## Comments
- Coordinator, 2026-12-20: `tools/toolbox_registry.py` takes the generator's line here and
  06's beside it; the coordinator merges the two.
