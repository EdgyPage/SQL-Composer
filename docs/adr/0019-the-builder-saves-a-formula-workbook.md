# The builder saves a Formula workbook, and the Toolbox writes its Hive

Status: accepted 2026-12-20, built by Toolbox 9 (toolbox-9-build ticket 20); planning tickets
02, 05 and 09 of `.scratch/toolbox-9/map.md`. Amended 2026-12-24 (toolbox-9-build tickets 57 and
58): the page runs the Toolbox itself, so it shows the Hive, and works out neither the Hive nor
the rows in JavaScript. "Amended: the Toolbox runs in the page", below, says what changed; where
the text before it differs, it holds. Amended again 2026-12-24 (ticket 64): the page is gone, and
SQL Builder, in a notebook, does its work. "Amended again: SQL Builder, in a notebook", at the
end, holds over all before it; the text above it says why the page was built as it was. Amended by ADR 0020 (ticket 67): SQL
Builder reaches no warehouse and no Project, and saves its Hive as a file too.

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
  functions its formula field takes, and the comparisons, totals, join kinds and date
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
  function takes an `_xlfn.` prefix. The group step offers the conversion's
  `LIST_AGGREGATES` and, since ticket 55, a count of rows and of a column's different values.
  `List.Count([c])`, which the conversion refuses, isn't offered.
  New columns alone stand on the pasted Table: a query that loads that Table whole follows
  them, to name the result as the user typed (ticket 58). It adds nothing to the Hive.
- **Drawn as the lineage pages are.** The page comes from `html_page.page`, with the lineage
  pages' tokens, box kinds, drawing script and side panel (planning 05), so a table's steps in
  the builder and its place in the Project's lineage read as one picture.

## Amended: the Toolbox runs in the page

The page's preview was a second copy of the conversion's rules, in JavaScript, and it had
drifted: `.scratch/toolbox-9-build/reports/60-one-copy.md` found 172 of 1,295 cases where the two
differed, some of which changed the Hive saved. Ticket 57 showed that Python built for a page,
Pyodide, runs the Toolbox from pages on disk in Edge, Chrome and Firefox. So one copy is left:

- **One call.** The page hands `workbooks/builder_answers.py`'s `answer` the workbook it would
  save, and shows what comes back: after each shape and for each table, the columns and types,
  the rows, the Hive, and what is refused. The rows are the Hive's own, run on the pasted rows
  by the executor the Workbook check uses; one it can't work out shows `?`, with why. Opening a
  workbook goes through the Toolbox's readers too. The JavaScript draws, reads the cells of
  pasted text, keeps the columns each shape can choose from, and writes the workbook.
- **Files beside the page.** `admin/builder_files/` holds plain scripts the page loads after it is
  drawn. `Project.start()` and `Project.upgrade()` write `toolbox.js` and `sqlglot.js`, the text
  of the very files they run from, and `project.check()` says when either differs from what is
  installed. Pyodide's files are in no commit: `tools/builder_files.py` adds them from a folder
  it is given, with their license. Without them the page draws and saves, and says which files
  are missing.
- **Held to this computer by the browser.** The page's own security policy lets it load the
  scripts beside it and what they make, and reach no address.
- **It stores nothing.** No rows, no drawing, and no compiled form of the Toolbox: what isn't
  saved as a workbook goes when the page is closed. Keeping Python's compiled form in the
  browser's store was built and taken out: it saved a second or two of about 5, and a browser
  gives every page on disk one store, so another page could have changed what this one ran.
- **Shapes put in and moved** (ticket 54). A shape can go in at each arrow, and move up or
  down. The page changes no other shape's answers: one whose column is gone is marked, and says
  which shape had it. What an opened workbook says of a query, its name and what it reads,
  stays at its place in the line, not with a shape, so a move back gives the same workbook. New
  columns a later query skips are drawn below the line; the one line stays, so a move that would
  put them on it is refused, with why. Undo holds a copy of each table and shape in the page
  alone, and puts back the very same objects, as an opened workbook knows its own by them.
- **Fuller filters and groups** (ticket 55). A Filter holds conditions, all or any of them, with
  one level of groups inside, joined the other way: `a and (b or c)`. Each compares a column
  with a value or another column, or asks whether it is blank. A Group holds any number of
  totals, and no key gives one row. The page writes them as M and works none of them out, so
  what a blank does in a comparison is the conversion's alone. A workbook that nests deeper is
  not drawn. A drawing of one comparison or one total is written as it was before.
- **A row and its group** (ticket 56). Keep the first rows of each group numbers each group's
  sorted rows in M (`Table.AddIndexColumn`), filters the number, and takes it out of the rows
  unless the user names it. Compare with its group writes a running total, a rank or the group's
  total as the `-IFS` formula the conversion reads, on the Table it stands on, and a row number
  as M: so one shape may be a formula column or a step of a query. Where rows tie, so that Hive
  may choose, the Toolbox says so, never the page's script. A workbook with the same steps
  written apart, as Copilot file 12 has them, opens as the same shape, with a Pick after it
  where the workbook lists its columns otherwise. The previous row's value isn't offered: the
  conversion refuses each form tried.
- **Ready to run.** Each table's real database and name are typed on the page, checked as names
  and written in by the Toolbox. A copy says on top, in a comment, what to put right first.
- **Held by tests.** `tests/test_builder_page.py` fails when the script holds a function, a total
  or a join of the conversion's again; `tests/test_builder_in_browsers.py` holds the Hive and the
  rows a real browser gives to this Python's, byte for byte.

It costs about 5 seconds to start Python each time the page is opened, during which the page can be drawn on, about a
tenth of a second for most changes, and 12 MB of files in a Project.

## Considered options

- **The page writes Hive in JavaScript** (planning 02's (b)): the Hive would show at once, but
  it would be a second Hive writer of 1,500 to 3,000 lines, with every rule changed twice.
  That is the most drift, and the drift the Copilot files' two paths already cost (ADR 0016).
- **The page runs inside Jupyter** (planning 02's (c)): it needs ipywidgets or anywidget, not
  in `requirements.txt`, and a front-end package a user's work may block.
- **The page saves its own recipe (JSON)**: it is one more format for the Toolbox to read,
  with nothing gained over the Formula workbook the conversion reads already.

## Consequences

- The Hive is seen in the page as it is drawn, and is the one the conversion writes. Without
  Pyodide's files it is seen after converting the workbook, as before the amendment.
- Each Project holds the page as `admin/builder.html`. Reading a workbook back into shapes,
  and showing a Hive conversion as a read-only drawing, come in later tickets.

## Amended again: SQL Builder, in a notebook

A page has to run Python in the browser, with 12 MB of files beside it that `Project.start()`
couldn't write, or hold a second converter in JavaScript, which had drifted from the first. The
user, 2026-12-24: "I want to replicate the functionality of the builder to work in a notebook.
This solves the drift issue because it would have access to the code directly. And it would not
violate our offline policy." Everyone it is for can open the managed workspace, so the notebook
takes the page's place, planning 02's (c), and the page, its files and its tools are gone.

- **`SQLBuilder()` in a cell**, from `sqlglot_composer/sql_builder/`. `drawing.py` holds the
  drawing and what may follow what, and knows no controls; `controls.py` draws them, in Python,
  with `ipywidgets`. There is no script of ours, and the steps are drawn by the lineage pages'
  boxes, in HTML with no script in it.
- **One converter.** It still saves a Formula workbook, and still makes the one call,
  `builder_answers.answer`, for the Hive, the rows and what is refused. What the page's script
  worked out a second time, which columns follow a shape and which a formula reads, it asks the
  conversion's own code. A refusal carries its reason and the slip it most often is as fields,
  so no words of it are matched.
- **`ipywidgets` is optional.** The Toolbox imports without it, and `requirements.txt` doesn't
  ask for it. Without it, or where a notebook shows no controls, one line says what to ask the
  workspace's owner for.
- **It reaches the warehouse only through the user's `query`**, only when a button is pressed,
  and only to read: a DESCRIBE, or a SELECT with a LIMIT.
- **No URI in the code.** An Excel file's parts name their formats by URIs, which nothing
  fetches, and the offline policy lets no Toolbox file hold one. `sql_builder/empty.xlsx`, a
  workbook of one empty Table, holds them, as every workbook does and as the policy reads a
  workbook knowing, and `workbook_file.py` takes them from it. Nothing is added to the policy's
  or the audit's lists.
- **The browser's clipboard is a script's to reach**, so the Hive is copied from a text box.
- **Held by tests.** `tests/test_sql_builder.py` draws each drawing through the controls' own
  handlers and holds the Hive to the conversion's, byte for byte.

## Amended again: several lines

A drawing was one line of shapes, so Hive that makes two results and joins them couldn't be drawn.
It was settled with the user, 2026-12-24: "yes, simply" (toolbox-9-build
ticket 68).

- **A drawing holds one or more lines, each named.** A line starts from a table or from another
  line, and a Join or a Stack takes either. Lines that would read each other in a circle are
  refused by name. The last is saved, unless another is chosen.
- **A line is a query of its name, and another line reads the Table it fills,** as one Power Query
  read another's Table before. So the conversion writes each line as a CTE, by its own rules,
  and nothing here writes a CTE. A line's New columns stand on a Table no other line reads: where
  another reads the same one, a query of the line's own loads it first.
- **Two lines of text on the Power Query sheet say which queries end a line, and which line is
  saved,** as nothing else in a workbook tells a line that starts another from one line of two
  queries. A drawing of one line has neither, and saves the bytes it did before. A workbook made
  elsewhere has neither: a query goes on with the line of the one it starts from, unless
  something else reads that one too.
- **The conversion is asked for one line at a time,** with the lines it reads, so a line still
  unfinished stops only those that read it.
- **The Excel file converts to each line no other line reads,** as any workbook does, not to the
  line saved alone. Where that differs, the note after a save names the tables it makes, and says
  that the `.hql` file is the way to a line another reads.
