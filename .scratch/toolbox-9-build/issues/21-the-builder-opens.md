# The builder opens workbooks and drawings

Type: task
Status: resolved
Blocked by: 19, 20, 08
Size: M

## Question

The one door.

## Settled

B7; planning 09 Q4, 10 Q1; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The page opens a Formula workbook (`DecompressionStream`) and draws it; opens a table's drawing read-only beside its code.
- `admin/builder.html` written by `project.start()` from the Project's Toolbox (B7).

## Files

- the builder's generator
- tests

## Comments

- Coordinator: Files also include sqlglot_composer/project_9.py to install the page on start and, if needed, sqlglot_composer/html_page.py and tools/toolbox_registry.py for the shared drawing and generator. The prerequisites (08, 19 and 20) have landed. Build from the current toolbox-9 tip and integrate in wave 8.
- Tests (21). Six of the seven new cases failed before implementation. `test_admin_9.py`
  found no `admin/builder.html` on first start or repair. Keeping an existing copy passed.
  Generate it from the Project's Toolbox on demand and log the path when adding it.
  `test_builder_page.py` found no file picker for `.xlsx` and no `DecompressionStream`.
  The example saved from New column uses raw Deflate for its worksheet. `test_table_drawing.py`
  found no picker accepting the exported `team_minutes.drawing.json` and no read-only notice.
  The proposed page offers the workbook and drawing extensions (`.json` also works for the
  drawing), explains that the drawing is read-only and shows its code in the side panel.
  As in ticket 20 these checks read generated HTML. The coordinator checks opening, drawing
  and editing in a browser separately.
- Implementation (21). `start()` installs `admin/builder.html` from this Toolbox when
  missing. The generator includes `builder_open.py` for the offline zip, Excel Tables,
  formula columns, Power Query sheet and read-only drawing. It reads the M steps from
  the same templates that save them. Saving writes a new workbook with the Tables used
  by one flow. The page explains when it cannot draw a workbook, including a Total Row,
  typed-over values, multiple flows, built-in connections and PivotTables.
- The coordinator opened all six test workbooks in Chrome, saved, reopened and checked
  the converted Hive. Join → Filter → New column → Group also kept its Hive and the
  preview showed 9, 9, 5, 5 and 2 rows. XLOOKUP kept a Parameters value of 0.5. A
  nonempty Keys Table and a corrupt file left the previous work intact. Five read-only
  shapes opened beside their code. Back restored the editable flow.
- The repair test passed its assertions. Its new report about adding admin/builder.html
  needs the snapshot write in the whole-suite phase.
- Coordinator included the same line wrap in `tests/repo/test_pointers.py` as wave 7.
  This worktree started before the fix for the long AGENTS.md description landed.
- Standards review (21). The coordinator included `sqlglot_composer/lineage/graph.py`.
  Its `columnNumbers` moved to `html_page.COLUMN_NUMBERS_SCRIPT` and still appears in
  the same place in lineage pages. The builder also checks for a loop in a drawing.
- Standards review (21). `sourceTable` reads the original Excel values or the edited CSV
  for both the type display and the rows used by the steps.
- Standards review (21). `takeExcelTable` removes a Table's cells from the sheet.
  `readOnlyDrawing` names the drawing open beside its code.
- Standards review (21). The page describes starting from one Table, where formulas can
  go and how each query reads the previous query or the Table it fills.
- Spec review (21). Saving after Filter → New column → reopen → Filter keeps query names
  where available and gives each intermediate Table a name distinct from the final one.
- Spec review (21). Formula references now include a whole Table, so a VLOOKUP reading
  `jobs` saves it alongside `job_runs`.
- Spec review (21). All three shipped Copilot workbooks now open, save and reopen.
  Example 01 keeps Keys, Parameters and the hours typed in for run 103. Changing the
  source rows or removing the formula column is refused. Overrides on rows a query
  loads are refused on opening because edits to the query can move those rows.
  Example 02 keeps the Total Row and refuses a change that would lose its columns.
  Example 03 reads a Pick without renames. Group reads the query before its Table's
  hours formula. The drawing separates those two results and saving keeps both.
- Repeat the browser check with `.venv/Scripts/python -B -m tests.builder_browser`.
  Open the printed HTML file in Chrome and save the resulting DOM as
  `.venv/browser-test/result.html` (headless Chrome with `--virtual-time-budget=5000`
  and `--dump-dom` also works). Then run `.venv/Scripts/python -B -m tests.builder_browser
  .venv/browser-test/result.html`. Before the fixes the page refused all three examples
  and duplicated a Table name. After the fixes Chrome and the Toolbox confirmed the
  same Hive for every final and the expected Hive after editing each example.
  Targeted builder, drawing, HTML, standards, offline policy and code audit tests passed,
  as did Ruff.
- [Beginner read (21)](../reports/21-beginner-reader.md). Stops 1 to 5. The start report
  and page explain that the builder works without a warehouse connection. The page lists
  the workbooks it can draw, explains when a query skips Table formulas, and shows how
  to export and find a Saved table's drawing. Saving makes a new workbook, leaving out
  formatting, notes and unused sheets.
- Stop 6. Chrome reproduced the change from text to numbers or booleans when editing
  another cell. The page now keeps the original Excel value where the same row and
  column still show the same text. Chrome passed the new save and reopen check for
  `001` and `true` after editing minutes, and all earlier workbook checks.
- Stops 7 and 8. The page explains that saving values typed over formulas requires
  leaving every source cell of that Table unchanged. The Keys message lists the columns.
- The focused builder, drawing, offline policy and code audit tests and Ruff passed.
  All three start tests passed their assertions. The new start and repair reports still
  need the snapshot write in the whole-suite phase.
- Regenerated `docs/main/examples.html` with `tools/example_gallery.py` for the new `start()` instructions on opening the builder offline.
- The whole suite passed on sqlglot 30.23.0 with `SNAPSHOT_WRITE=1`, updating `tests/snapshot/known.txt`.
- The whole suite passed on sqlglot 30.34.0 with `SNAPSHOT_WRITE=1`, updating `tests/snapshot/known-30.34.0.txt`.

## Answer

project.start() writes admin/builder.html from the Project's Toolbox when the page
is missing. It leaves an existing page in place. The page works offline without a
warehouse connection.

The browser uses DecompressionStream to open a Formula workbook and draws one set
of steps from Excel Tables, formulas and the Power Query sheet. Saving builds a new
workbook with the Tables those steps use. For PivotTables or built-in connections,
convert the original workbook with the Toolbox.

Open a Saved table's .drawing.json to see its read-only drawing beside the selected
shape's code. Back to my work returns to the editable steps.

The whole suite passed with SNAPSHOT_WRITE=1 on sqlglot 30.23.0 and 30.34.0.
Both snapshots now include the start and repair reports.
