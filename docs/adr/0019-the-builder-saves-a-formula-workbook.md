# The builder saves a Formula workbook, and the Toolbox writes its Hive

Status: accepted 2026-12-20, built by Toolbox 9 (toolbox-9-build ticket 20); planning tickets
02, 05 and 09 of `.scratch/toolbox-9/map.md`

Toolbox 9 adds the builder, the path a user takes in place of an LLM: one HTML page, opened from
disk, where they paste a few rows of each source table as CSV and draw their logic as shapes
joined by lines (pick and rename, a new column, filter, group and total, join, stack). Clicking
a shape shows the rows as they stand there. Planning 02 weighed three designs: the page writes
a recipe the Toolbox turns into Hive; the page writes Hive itself in JavaScript; or the page
runs inside Jupyter and asks the kernel.

The page writes Hive nowhere. It saves a Formula workbook, an `.xlsx` of Excel Tables, formula
columns and Power Queries, and the Toolbox's Excel conversion turns that into Hive as it turns
any Formula workbook (ADR 0016). sqlglot stays the one Hive writer, and the builder and the
Copilot files end in the same workbook, read by the same code.

- **Written from the conversion.** `sqlglot_composer/builder_page.py` generates the page. Each
  step it offers is a row of its `STEPS`, holding the template the page fills to write the
  step into the workbook: an M step of a Power Query or a formula column's formula. The
  functions its formula field takes, and the comparisons, aggregates, join kinds and date
  letters its fields offer, are read from `workbook_formulas.py` and `workbook_power_query.py`
  when the page is generated. So the page can't offer what the conversion can't convert, and
  a function the conversion learns reaches the page the next time it is generated (planning
  09 Q1).
- **Held by a test.** `tests/test_builder_page.py` fills each step's template as the page
  does, saves the workbook and converts it, and fails unless it gives the Hive expected
  (planning 09 Q2). A new step lands in the conversion first, then as a row of `STEPS`.
- **Offline from disk.** A page opened from disk can't load a file beside it, so the page
  holds everything: no wasm, no library, no request. Its script reads the CSV, works out each
  column's type and previews each step on the rows. It also writes the workbook's file itself,
  a zip of its parts stored as they are. The offline policy and the code audit read the page
  as they read the repo. The preview is the page's own and only a preview: a formula it can't
  work out shows `?`. The Hive is the Toolbox's. The page holds no address: the Office
  namespaces its file needs are written `'http:' + '//...'`, so no entry is added to the
  policy's or the audit's lists.
- **Written as the conversion reads it.** A New column after a query step ends that Power
  Query, loading its rows into a Table `<name>_<n>`, `<name>` being the name the page saves
  under, and the formula goes on that Table, as a formula column stands on a Table. Queries go on a Power Query sheet, dates are written as ISO text, and no
  function takes an `_xlfn.` prefix. The group step offers the conversion's `LIST_AGGREGATES`
  alone, so a row count waits until the conversion converts one.
- **Drawn as the lineage pages are.** The page comes from `html_page.page`, with the lineage
  pages' tokens, box kinds, drawing script and side panel (planning 05), so a table's steps in
  the builder and its place in the Project's lineage read as one picture.

## Considered options

- **The page writes Hive in JavaScript** (planning 02's (b)): the Hive would show at once, but
  it would be a second Hive writer of 1,500 to 3,000 lines, with every rule changed twice.
  That is the most drift, and the drift the Copilot files' two paths already cost (ADR 0016).
- **The page runs inside Jupyter** (planning 02's (c)): it needs ipywidgets or anywidget, not
  in `requirements.txt`, and a front-end package a user's work may block.
- **The page saves its own recipe (JSON)**: it is one more format for the Toolbox to read,
  with nothing gained over the Formula workbook the conversion reads already.

## Consequences

- The Hive is seen after a Python step, when the user converts the workbook, never in the
  page.
- Each Project holds the page as `admin/builder.html`. Reading a workbook back into shapes,
  and showing a Hive conversion as a read-only drawing, come in later tickets.
