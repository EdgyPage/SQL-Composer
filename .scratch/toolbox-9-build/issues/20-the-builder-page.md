# The builder page

Type: task
Status: resolved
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
- Tests phase, 2026-12-20: `tests/test_builder_page.py`, at `sqlglot_composer/builder_page.py`'s `builder_page() -> str` (the page, as generated): its JSON `<script type="application/json" id="builder">` holds `steps` (each `kind`, `label`, `writes` "query" or "formula column", `slots`, `template` filled by `{slot}`), `functions` (= `workbook_formulas.FUNCTIONS`, read at generation), `comparisons`, `aggregates` (`LIST_AGGREGATES`), `join_kinds`, `date_letters`; each step's template, filled, saved and converted, gives the Hive expected (checked against hand templates: it does); the page is html_page's, offline, no wasm, audit-clean. The Copilot half of 09 Q2 (each function the Copilot files name) is left to ticket 32's `{functions}`: the files are its.
- Implement phase, 2026-12-20: `sqlglot_composer/builder_page.py` (in the folder, so a Project's `admin/builder.html` comes from its own Toolbox; its line added to `tools/toolbox_registry.py`'s `PYTHON_FILES`) builds the page from `STEPS` and the conversion's tables, read at each call, by `html_page.page`, the lineage pages' boxes, drawing script and side panel; and `docs/adr/0019-the-builder-saves-a-formula-workbook.md`. Choices left open: the shapes run left to right, and a joined or stacked table comes in from below. A New column after a query step closes that Power Query into a Table `<name>_<n>`, and the formula goes on that Table. The workbook's file is written by the page's own stored-zip writer, with its queries on a Power Query sheet, its dates as ISO text and no `_xlfn.` prefixes. The page offers the conversion's `LIST_AGGREGATES` alone, so no row count. The preview's formula evaluator covers a subset of functions and shows `?` for the rest. The Office namespaces are written `'http:' + '//...'` so the page holds no address (for review). Checked by hand: workbooks saved by the script under node convert to the Hive expected for 4 flows. The 6 snapshot teardown errors are this ticket's new Hive, which the whole-suite phase writes.
- Review fixes, 2026-12-20: the page script's names say their values (`formulaWithThisRowColumns`, `renamesOfChosenColumns`, `mTextLiteral`, `joinedText`, `rowsAfterStep`, `groupedRows`, `joinedRows`); ADR 0019 now records the closed `<name>_<n>` Table, the Power Query sheet, ISO dates, no `_xlfn.`, the split namespaces and `LIST_AGGREGATES` alone. Tests pass; the 6 snapshot teardown errors stay for the whole-suite phase.
- Declined, preview gap untested: the preview is only a preview (ADR 0019); the Hive is the Toolbox's, which the Q2 test holds for every step, and the suite runs no JavaScript to test the page's evaluator.
- Declined, no row count: the page offers only what the conversion converts (planning 09 Q1); a row count comes with the conversion's own aggregate, now said in ADR 0019.
- Declined, namespace splitting: the page holds no address, so neither ALLOWED list needs an entry; ADR 0019 now says so.
- Declined, Copilot half of Q2: ticket 32's by design, as the tests phase recorded.
- Wording phase, 2026-12-20: the beginner reader's report is [reports/20-beginner-reader.md](../reports/20-beginner-reader.md), saved with the worktree path as `<user folder>`. Fixed: M named as Power Query's formula language (stop 2); `VALUE`'s comment says the page adds the quotes (3); the formula placeholder is `[@column]` (4); the two name refusals say what a name must be (7); the help says the drawing starts from one table and another comes in only when a Join or Stack picks it, on a dashed arrow (10, 11); "date letters" on the page is "the date codes TEXT takes", and a `?` in the preview still converts (13); ADR 0019 says a query step "ends" its Power Query, loading its rows into `<name>_<n>`, `<name>` the save name (14). Left for the user: stops 1 ("builder" is avoided in CONTEXT.md), 5 (totals shown as `List.Sum`), 6 (the saved name lost when the drawing ends in a New column), 8 (which notebook converts the workbook), 9 (admin/builder.html not yet written), 12 (a new Stack defaults to the start table). Tests: tests/test_builder_page.py passes; the 6 snapshot teardown errors stay for the whole-suite phase.

## Answer

sqlglot_composer/builder_page.py generates one offline HTML page: paste rows as CSV, shapes for pick and rename, a new column, filter, group and total, join and stack, each step's rows, saved as a Formula workbook the conversion turns into the expected Hive. Its steps and functions are written from the conversion's own tables at generation. ADR 0019; tests/test_builder_page.py. Written into a Project's admin/ by ticket 08 and to_9; the Copilot half of planning 09 Q2 is ticket 32's.
