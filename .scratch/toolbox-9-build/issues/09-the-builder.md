# The builder page

Type: task
Status: open
Blocked by: 02
Size: L

## Question

P6 (planning 02, 05, 09, 10; spec stories 28 to 39): the generated offline page.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- One HTML page, generated, offline from disk: paste rows as CSV, types read, shapes joined by lines (pick and rename, a new column, filter, group and total, join, stack), each step's rows, the shapes the lineage pages' own.
- Its steps and formula functions written from the Excel conversion's tables at generation.
- Saves a Formula workbook; opens one (`DecompressionStream`) and draws it; opens a table's drawing read-only (this item once 08 resolves: the ticket starts after 02, it resolves after 08).
- Tests: each step saves a workbook the conversion turns into the Hive expected; each function the Copilot files name is one the conversion reads; the offline policy and code audit pass over the page.
- The prototype on `prototype/toolbox-9-05` read first; nothing copied from it unread.
- ADR 0019 (the builder writes a Formula workbook; the one door, Hive read-only).

## Files

- `tools/builder_page.py` (or the name settled), the page's output under `copilot/` or `docs/main/` as settled, `docs/adr/0019-*`, tests.

## Comments
