# SQL Builder, in a notebook

Type: task
Status: resolved
Blocked by: nothing
Size: L

## Question

The user, 2026-12-24: "I want to replicate the functionality of the builder to work in a notebook. This solves the drift issue because it would have access
to the code directly. And it would not violate our offline policy." Everyone it is for can open the managed workspace, so it takes the page's place.

## Settled

- **Called SQL Builder.** `from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, or `SQLBuilder(query=query)`.
- **Made of the notebook's own controls** (`ipywidgets`), in Python, calling the Toolbox directly. No page, no JavaScript of ours, no Pyodide: one converter, and
  no new entry in `ALLOWED` or `AUDITED`.
- **It does what the page of 54 to 56 and 58 does** (branch `claude/t9-58-builder`, which this branch starts from): tables, pasted; the six shapes, "Keep the
  first rows of each group" and "Compare with its group"; put in anywhere, moved, taken out, Undo and Redo; filters with and/or and one group inside; several
  totals; each step's rows and Hive; each table's real database and name; the Hive to copy, whole or with LIMIT 100; a workbook opened and saved. The steps
  are drawn as a picture above the controls, by `html_page`'s drawing, with no script in it.
- **With `query`,** and only when the user presses a button: a table's columns and a few rows are read in place of pasting, and the result is run and shown,
  with a LIMIT. It reads only: a SELECT, `DESCRIBE` and `SHOW`. In a Project, "Save as a table" writes the Saved table's file by `convert_workbook`'s way.
- **One module holds a drawing's state** and what may follow what, and knows no controls; another draws the controls from it. Tests drive the first, and the
  controls' own handlers.
- **`ipywidgets` is optional:** the Toolbox imports without it, `requirements.txt` doesn't ask for it, `requirements-dev.txt` pins it. Missing, or its buttons not
  shown: one line says so and what to ask the workspace's owner for.
- **The page goes:** `builder_page.py`, `builder_open.py`, `admin/builder.html`, `builder_files/`, `tools/builder_files.py`, the `.drawing.json` files only it
  read, and their tests. `start()` writes none of it, and `upgrade()` moves an old one to `admin/removed/`. `builder_answers.py` keeps what the notebook calls.
  ADR 0019 says why it went: a page needs Python in the browser or a second converter.
- The reviews of 54 to 58 (`findings.json`, in the build's scratch folder for this ticket) are met here where they touch what stays: a tie is said beside the Hive and in a
  comment on top of what is copied; text needs no quotes and quotes typed are said; each unfinished condition is named by its place; no "file 11" in a message;
  a Filter after a Group with no keys gives a sub-query, not a HAVING with no GROUP BY; the prose of a refusal isn't matched by regexes.

## Done when

- Each drawing of the page's tests, drawn through the controls' handlers, gives the Hive `convert_workbook` gives, byte for byte, and its rows.
- The offline policy, the code audit and the export pass with no new entry.
- Seen in a real JupyterLab, driven in a headless browser on this computer: add a table, filter, join, latest row, copy.
- A beginner draws the latest run of each job from the notebook alone (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, new, for its two modules; 65 brings the rest of the folder in
- `sqlglot_composer/`, `tests/` but `tests/snapshot/`, `tools/`, `requirements-dev.txt`, `worked_examples/`, `docs/`, `CHANGES.md`, `CONTEXT.md`, `AGENTS.md`; what the
  tools write; not `sqlglot_composer/onboarding/` beyond a call to it, which 63 is changing

## Comments

- **Tests phase, 2026-12-24.** `tests/test_sql_builder.py` takes the page's tests over, and `tests/builder_notebook.py`, whose docstring is the seam, sets and presses the controls: `SQLBuilder(query=None)` with its
  `drawing`, `whole`, `picture`, `tables`, `panel`, `hive`, `note` and `redraw()`, from `sql_builder/controls.py`; and `Drawing` in `sql_builder/drawing.py`. Each control is found by its description or tooltip, named there.
  - Chosen here, as Settled doesn't say: the Hive is copied from a text box, as no script of ours can reach the clipboard; Save writes `<name>.xlsx` in the notebook's folder and never over a file it didn't write;
    "Save as a table" shows where the notebook runs in a Project, as `convert_workbook` finds one; `start()`'s last line and the onboarding notebook name `SQLBuilder()`.
  - Gone with the page: `test_builder_files.py`, `test_builder_in_browsers.py`, `builder_browser.py` and the tests of its script, its files and its opening of a `.drawing.json`. A table's drawing is now read from its lineage page.
  - Changed to 64's words in other tests: start, check, upgrade, convert, the example projects, the export, the docs, `PUBLIC_NAMES`. `tests/workers.py` lost the browser line.
  - Not in a test: JupyterLab in a headless browser, which no test may start, and the beginner reader. `ALLOWED`'s two entries for `tests/builder_browser.py` go with it.
- **Implementation, 2026-12-24.** Built `sqlglot_composer/sql_builder/`, taken the page out, and rewritten the docs; the page's tests pass through the controls, but for the ones that wait on `onboarding/`, below.
  - More files than two, so each reads alone: `drawing.py` (the state) and `controls.py` (the controls) stand on `steps.py`, `pasted.py`, `workbook_file.py` and `picture.py`.
  - An Excel file's parts need the format's URIs, which the policy lets no Toolbox file hold, split or whole. `sql_builder/empty.xlsx`, written by the new `tools/sql_builder_workbook.py`, holds them, and `workbook_file.py` reads them there. No new entry in either list. For the reviewer to judge.
  - Chosen here: a field's change counts when it is left, not at each key; Undo and Redo stay on, and say when there is nothing to do; Copilot-file names left the conversion's own refusals ("isn't a form the Toolbox converts"), so `convert_workbook`'s Notes read so too, and `Refused` and `Note` carry the slip as a field; "Save as a table" converts a temporary copy, so a drawing not saved apart can't be opened again.
  - The registry lets `controls.py` alone import `ipywidgets` and call `onboarding/`. The filter after a Group with no key changed Copilot file 12's Q2 too.
  - **Waits on 63, which has `onboarding/`:** `convert` still writes `.drawing.json`, in `onboarding/conversion.py`'s `_ConversionTable.save`. So `lineage.export_table_drawing`, `graph.write_table_drawing` and `.drawing.json` in `TABLE_FILE_ENDS` stay, the docs call it "its steps as data", and 10 tests that say it is gone fail: 6 in `test_convert.py`, 3 in `test_convert_workbook.py`, 1 in `test_example_projects.py`.
  - Tests put right: "Take condition 2 out" was the group's own, 1.1; the export reads `empty.xlsx` as bytes; `test_table_drawing.py` opens a table by `Project(root).table`, as the policy refused its import by name; the public names are 128.
  - Seen in JupyterLab 4.7 in headless Chrome, by a script outside the repo: filter, join, latest row, the tie, its second order, and the Hive in its box. Adding a table and the copy itself weren't driven. JupyterLab is in `.venv` and isn't pinned.
  - Written again by their tools, outside Files: `copilot/` and `example_projects/`. The snapshots wait for the whole suite.
- **Fix, 2026-12-24.** `SQLBuilder` prints one steady line where no notebook shows it, in place of an address that changed at each run, and its docstring has its `>>>` example, so the gallery counts it. Written again by their tools: the Example gallery and the Example projects page.
  - Still failing, for one cause: `onboarding/conversion.py`'s `_ConversionTable` writes and lists `.drawing.json`, and Files keeps `onboarding/` out. 10 tests: 6 in `test_convert.py`, 3 in `test_convert_workbook.py`, 1 in `test_example_projects.py`. 63 is in `toolbox-9` (be84e5fd), not in this branch.
  - The snapshot doesn't know `start()`'s new last line, which names `SQLBuilder()`: the whole-suite phase writes it.
- **Review fixes, 2026-12-24.** Every Standards finding is fixed: `split_table_name` in `_read_table`; the legend's CSS is `html_page.LEGEND_CSS`, which `BASE_CSS` and `scoped_style` share; the names; and the plain expressions.
  - The line in a saved workbook is now "Rows worked out by SQL Builder, not by Excel (keep this line): ", `formulas.WORKED_OUT_LABEL`. A workbook saved by an unreleased 9 has the old line, which the check no longer knows: save it again. No released version wrote one.
  - Tests changed to match: that constant's name in `test_one_copy.py`, "SQL Builder" in the check's line in `test_sql_builder.py`, and a docstring in `test_workflows_page.py`.
  - Spec, JupyterLab: now driven too, in headless Chrome: Add a table, its rows and its name; and Ctrl+A, Ctrl+C in The Hive, whose copy event held the whole Hive. The script stops that event, so the clipboard itself wasn't written.
  - Spec, `.drawing.json`: not fixed here. Files keeps `onboarding/` out, and 63 (be84e5fd), which changes it, isn't merged into this branch. The writer, `lineage/`'s and `TABLE_FILE_ENDS`'s part and the docs' two lines go together once it is.
  - Spec, the beginner reader: not fixed here, as a builder can't spawn agents; its own phase runs it.
- **Wording, 2026-12-24.** [The beginner reader's report](../reports/64-beginner-reader.md): 19 stops, saved as it was given but for the worktree's path, which git may not hold.
  - Fixed: 1 to 5, 7 to 13, 16 and 17. The how-to's shapes are a list of their own, as its page nests none; the README and how-to say to save a checked workbook under a name of its own; the Join's questions stand alone; a join kind's or a total's plain words come before Power Query's name; and "Its database, if another" and "Its name there, if another" name the last two fields, in the tests' helper too.
  - `start()`'s line now sends the user to the cell in `admin/onboarding.ipynb`, so its snapshot is still to be written.
  - In words only: 18, whose help now covers a table's own name after WITH, and 19, which the how-to now explains.
  - Left: 6, as `.drawing.json` goes once 63 is merged; "in result" in 16. For the user, as each changes what SQL Builder does: the tick order shown (10), a new Stack on its own table (14), good news in the style of a refusal (15), and a CTE named as its table (18).
  - Written again by their tools: `example_projects/`, `copilot/`, and the four pages.
- **After 63 is merged, 2026-12-24.** The `.drawing.json` writer is gone from `convert`, and with it `lineage.export_table_drawing`, `graph.write_table_drawing`, its end in `TABLE_FILE_ENDS` and the docs' lines. The 10 tests that waited on it pass.
  - As Settled gives, `project.upgrade()` moves an old `.drawing.json` to `admin/removed/` with the page, and says so, where no page is left too (`builder_page_files`, and two tests in `test_upgrades.py`).
  - The user's answers to the reader's questions: a Join's key columns are pairs, one on each line, moved up, added and taken out, and its box in the picture names them in order (10); a new Join or Stack has no table, says "no table chosen yet", and a Join asks for columns only once it has one (14); and what a button did starts "Done." on a green edge, a refusal "Not done." on an orange one (15). A CTE's name (18) is ticket 68's.
  - Written again by their tools: `example_projects/`, the how-to, Example projects and Workflows pages. The gallery, `copilot/`, `empty.xlsx` and the corpus didn't change.
  - Outside Files: `CLAUDE.md`'s list of the admin folder still names `builder.html`, left for the user. The snapshots wait for the whole suite.
  - Two tests of `tests/sqlglot_checks/test_sqlglot_escaping_toolbox.py` failed on this branch since 58, on `builder_answers.py`: its result's `"hive"` is now `"hive_text"`, in its tests too, and the blank `<job_runs>` is made before it is given to sqlglot. `test_convert_scripts.py`'s test of an OVERWRITE half answered counted on the fourth file: it leaves the `.original.hql` unanswered now.

## Answer

SQLBuilder() draws a query as steps with the notebook's own controls, in Python, on the Toolbox's own conversion, so there is one converter and nothing for the offline policy to except. It has the shapes put in, moved and undone, fuller filters and groups, the first rows of each group and a comparison with it, and matches in a Join kept as pairs in order. The page, admin/builder.html, its script and the .drawing.json files are gone; an Upgrade moves an old one to admin/removed/. ipywidgets is optional. Seen in JupyterLab 4.7. Ticket 67 takes its query and Save as a table away.
