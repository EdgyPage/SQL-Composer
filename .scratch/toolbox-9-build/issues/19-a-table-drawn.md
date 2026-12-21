# A table drawn as shapes

Type: task
Status: resolved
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
- Tests phase: `tests/test_table_drawing.py` (8 tests, each failing as `export_table_drawing` is missing) pins the seam "a Project on disk" (sources `ops.job_events`, `ops.archived_events`, `ops.jobs`; `mart_dev.team_minutes` a Derived table then a JOIN, `mart_dev.every_event` a UNION_ALL in a Derived table, `mart_dev.hand_written` an Unchecked statement): `sqlglot_composer.lineage.export_table_drawing(root, name)` writes `tables/<db>/<table>.drawing.json`, `{"table", "shapes": [{"id", "kind", "name", "hive", ...}], "arrows": [{"from", "to"}]}`; kinds `table`, `derived`, `join`, `stack`, `output`, `unchecked`, each a key of `html_page.KINDS`; arrows lead each read table through its CTE, join or stack to the output; a CTE's shape carries its own Hive, the output's the INSERT; an Unchecked statement is one shape, its `sources` the tables it reads, no arrows; `t.lineage()`'s page holds the same drawing in `<script type="application/json" id="table-drawing">`. `tables_9.py` is outside Files, so the page gets it through `lineage/graph.py`'s `write_lineage`.
- Implement phase: the drawing is built in `lineage/graph.py` (`table_drawing`, `write_table_drawing`, `table_drawing_html`; no new file, as a new module would need `tools/toolbox_registry.py`'s `LINEAGE_FILES`, outside Files), read from a fresh import by `project_lineage.export_file_drawing` and exposed as `sqlglot_composer.lineage.export_table_drawing`; `html_page.KINDS` gains `join` (lavender) and `stack` (pale coral), and a Python step is drawn as one `python` shape like an Unchecked statement. Choices left open: a join's and a stack's `hive` is the Hive of the step holding it (sqlglot gives no clause's Hive alone); several writes each get an output shape, named the table with a `write` field (`write()[0]` ...); `write_lineage` shows the drawing (an SVG section, each shape's Hive on hover, plus the JSON) only when `made_by` ends in `.lineage()`, so `export_lineage` pages and committed pages are unchanged. The 8 tests pass; their teardown reports new Hive for `tests/snapshot/known.txt`, which the whole-suite phase writes.
- Fix phase: `tests/test_table_drawing.py`'s every_event docstring shortened to fit ruff's 96 columns (E501); no assertion reads it. `test_the_committed_report_is_drawn_from_runs_csv` still fails: `html_page.COLOURS` gains `join` and `stack`, so `ci-history/report.html` must be drawn again with `.venv/Scripts/python tools/ci_history.py report`, an edit outside Files left to the maintainer. The teardown snapshot errors are the ticket's own new Hive, for the whole-suite phase.
- Review fixes: `lineage/graph.py`'s drawing reworked. `_Drawing.add_shape`/`add_arrow`; `_draw_read` calls `_draw_read_name`; `write_field`, `statement`; `TableDrawing`, a NamedTuple, replaces `dict[str, Any]` (shapes `dict[str, str | list[str]]`); `_draw_rows` takes FROM as `statement._reads[0]`, which `statement(...)` holds first, so no empty-string id; a join's `hive` is its own clause (`_joins_hive`, from `statement_tree`), a stack's its `UNION ALL`; write labels come from the caller's names, `write_names` in graph.py one place for project_lineage; layout (`_shape_places`, `_shape_column`, columns now in arrow order) apart from markup. The page takes the drawing through `to_html(..., drawing)`, no `replace` on `</main>`: its shapes are boxes with ids, `data-entry` and Tab, lit by `DRAWING_SCRIPT`'s `addMouseHandlers` and opening `PANEL_SCRIPT`'s side panel, each shape's Hive an entry of a `Part`, `table_drawing_part`, in the panel and the Markdown twin; `TABLE_DRAWING_CSS` names the BASE_CSS classes it leans on.
- Declined: the `made_by.endswith(".lineage()")` gate stays, now named `_is_a_tables_lineage`: `tables_9.py`, outside Files, is the only caller that could say so explicitly (a `drawn=` argument), and `export_lineage` and `export_run_lineage` pages draw Statements of many tables, not one table's page; committed Example pages come from the Project lineage, not a table's `lineage()`.
- Declined: `ci-history/report.html` redrawn and `tests/snapshot/known.txt` are outside Files: the report is the maintainer's (`.venv/Scripts/python tools/ci_history.py report`), the snapshot the whole-suite phase's.
- Declined: `tables_9._write_names` still names writes itself; making it call `graph.write_names` is an edit to `tables_9.py`, outside Files.
- Wording phase: the beginner reader's report is `.scratch/toolbox-9-build/reports/19-beginner-reader.md` (its absolute worktree paths made relative). Fixed: stop 1, "the builder" named as the page admin/builder.html; stop 3, the Saved table "at the end" of the arrows; stop 4, the four calls listed one a line; stop 7, the Stack shape named `UNION ALL`, not `UNION_ALL`; stop 8, a Join's heading its clause alone; stop 9, "On the page, click a shape", as the Markdown twin has nothing to click; stop 11, `export_table_drawing`'s first sentence short. Left for the user: stops 2 (does the builder open the file, and its shapes' kinds), 5 (a Path, not lines), 6 (the output's Hive the whole Statement), 7's Hive the keyword only, and 10 ("output" against "Saved").

## Answer

lineage/graph.py draws a table's steps from its Statement as read-only shapes: its tables, CTEs, joins, stacks and output, arrows between them; an Unchecked statement or a Python step one shape naming its sources. sqlglot_composer.lineage.export_table_drawing(root, name) writes tables/<db>/<table>.drawing.json, and a table's lineage() page shows it with html_page's shapes and side panel (KINDS gains join and stack). tests/test_table_drawing.py.
