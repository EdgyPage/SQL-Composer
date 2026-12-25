# SQL Builder stands alone: files in, files out

Type: task
Status: resolved
Blocked by: 64
Size: M

## Question

The user, 2026-12-24: "I want to minimize that as much as possible such that the builder submodule can work independently. This would mean we'd have to get rid of
the connective tissue to the warehouse.py file, something that I'm ok with. I don't necessarily want to let users build and create files on their own or access live
data." Settled with them in three rounds the same day.

## Settled

- **No live data.** `SQLBuilder()` takes no `query`, and nothing in it can reach a warehouse. "Save as a table" goes too, with `rows_read`, and every import of
  `project_*`, `onboarding/`, `core/describe.py`, `core/tables.py` and `lineage/`. The Toolbox's SQL Builder and the one handed out are the same.
- **What it saves is what `convert` takes:** a `.hql` file with one SELECT, a comment line on top that says SQL Builder made it. "Check whatever convert or new_table accept
  and have that be the standard format ... I don't want to develop yet another parsing capability." Tried: `onboarding.convert("team_minutes", file="team_minutes.hql", query=query)`
  makes the table's files from one, with nothing else done to it. There is no file format of a drawing.
- **The buttons:** Save SQL (`.hql`), Save as text (the same SQL, `.txt`), Save as Excel (the drawing and its sample rows, the Formula workbook), and Save all, which writes the
  three. They go in `outputs/`, beside the notebook, made when first needed. A file that is there already is replaced only after a second press that names it; Save all
  asks once for all three. The result says each file's path, and the one line to give the person with the whole Toolbox.
- **Sample rows from files:** an `inputs/` folder beside the notebook, listed with a tick box for each CSV, a box for another folder, a button to read the folder again, and an upload
  button that puts a CSV there. A file's name is its table's: `ops.job_runs.csv` is `ops.job_runs`; `job_runs.csv` asks for its Database, once for all such. A header alone is a table with no
  rows. A file that can't be read is named with why, and the rest load. Large files: the first rows only, said beside the table. Pasting stays.
- Where a table's rows aren't given, its columns and shapes still work and the rows say which CSV would fill them; pasted SQL needs that (59).
- Clicks only: a person writes no code but the first cell.
- **On one screen.** Seen in JupyterLab on 2026-12-24, 64's controls are 2,300 pixels tall, so the picture is out of sight while a step is changed. The picture and Undo stay on top; under them, tabs or
  two columns, whichever holds up in JupyterLab, classic Notebook and a narrow window: Tables, Steps, SQL and rows, Save. The rows of the shape chosen stand beside its questions. The same rows aren't shown twice.
- It says **SQL** to the person, not Hive, but once in the help: "the SQL is Hive's".
- **Someone's later edits never touch your table,** as `convert` keeps its own copy, and converting again asks before it replaces anything. Nothing watches their file.
- **The glossary:** **SQL Builder** is "the controls a person draws one query with in a notebook, over sample rows from files or pasted, and saves as Hive that `convert` takes. It reads
  nothing from a warehouse." **Inputs folder** and **Outputs folder** are its two folders. An ADR says why it saves Hive and not a drawing: one reader does for both
  opening a drawing and drawing someone's SQL, and the Toolbox gains no format.

## Done when

- A test draws from two CSVs, presses Save all, and gives the `.hql` to `convert`, whose table's Hive holds that SELECT; the `.xlsx` opens again as the same drawing.
- A test finds no way from `sql_builder/` to a query, an execute, `warehouse.py` or a Project.
- Bad files, an empty folder, two files for one table, names Hive can't take, and a folder that can't be written are each said plainly.
- A beginner loads two CSVs, draws, and saves all, from the notebook alone (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, `sqlglot_composer/workbooks/builder_answers.py`, `tests/`, `tools/`, docs, `CONTEXT.md`, `docs/adr/`, `CHANGES.md`; what the tools write

## Comments

- Coordinator, 2026-12-24: JupyterLab 4.7.0 is in this worktree's `.venv`, unpinned. `t67/` in the build's scratch folder has the scripts that drove 64 in it headless: see the new screen there, at
  1,360 by 900 and at 1,000 wide, and look at the pictures. `requirements.txt` and the offline policy get nothing new. Reading a CSV is pandas' or the standard library's; an uploaded file is written to
  `inputs/` alone, by its own name, never a path in it.
- **Tests phase, 2026-12-24.** `tests/test_sql_builder_files.py`, new, tests files in and out, what `convert` makes of them, that nothing leads to a warehouse or a Project, the one screen, and the word SQL. The seam is
  `SQLBuilder()` through its controls' own handlers, in the notebook's folder; each control's name is in `tests/builder_notebook.py`'s docstring. `test_sql_builder.py` lost its `query` and "Save as a table" tests and says "The SQL"
  and "Save as Excel"; `test_notes_on_9.py` asks for the glossary's terms. All fail for the missing behaviour; the snapshot errors beside them are new Hive text, for the whole-suite phase.
  - Chosen here, as Settled doesn't say: a tick loads a file at once; the samples go when the first file is loaded with nothing drawn; the second press is a button, "Replace <file names>", which another change takes away; an upload over a
    file in `inputs/` asks the same way; Save SQL with no database typed is refused, as `convert` can't read `<database>`; "Read the folder again" reads a ticked file's rows again.
  - Not in a test: JupyterLab's look and heights, an opened workbook of several results (a `.hql` holds one SELECT), and the ADR.
  - Outside Files, and untrue once this is built: the SQL Builder cells of `sqlglot_composer/project_templates.py`, which offer `SQLBuilder(query=query)` and "Save as a table", and the how-tos in `worked_examples/how_to/` that show either.
- **Implementation phase, 2026-12-24.** Built: `sql_builder/files.py` (CSVs in, files out), `Drawing.load_file`, four tabs under the picture, ADR 0020, the glossary, README, change notes and the Workflows overview; `docs/main/workflows.html`
  and `examples.html` written again by their tools. Seen in JupyterLab at 1,360 by 900 and 1,000 wide: a two-table Join is 800 pixels tall, its questions scrolling in their own column.
  - Chosen here: a file's first 500 rows; a second table of one name in another database is loaded as `jobs_2`; a CSV fills a table of its name that has no rows; "Read the folder again" replaces rows changed by hand, and Undo brings them back; an
    upload whose name Hive can't take is refused before it is written; a drawing of several tables is saved as Excel alone.
  - `picture.py` cuts its text with its own `_cut_short`, as `shortened` is in `lineage/graph.py`, which imports the warehouse's modules.
- **Fix phase, 2026-12-24.** `test_every_path_the_readme_names_is_on_main` knows `inputs/` and `outputs/`, which SQL Builder makes beside the notebook, as it knows `admin/removed/`. The other failures are the snapshot alone: against
  dev's `known.txt` of `b1fc19cd` (ticket 64's, written after this branch started), only SELECTs of `tests/test_sql_builder_files.py` are new, for the whole-suite phase to write.
- **Review fixes phase, 2026-12-24.** Fixed: the names in `controls.py`, `drawing.py`, `files.py` and `builder_answers.py`, `counted` in `sql_to_save`, and plain `if`s in `_show_tables` and `redraw`.
  - Declined: the last shape's rows stay in both Steps and SQL and rows. Settled asks for the rows beside the chosen shape's questions and for a part with the SQL and its rows; only one tab is in sight, so they aren't seen twice.
  - Holds, but outside Files, so left for the maintainer: the SQL Builder cell of `sqlglot_composer/project_templates.py` and how-to 33, both still teaching `SQLBuilder(query=query)`, which raises TypeError, and buttons that are gone.
    After them, their tools write `example_projects/`, `docs/main/example_projects.html` and `docs/main/how_to.html` again.
  - Holds, but outside Files: `picture.py`'s `_cut_short` repeats `shortened`. One function means moving it from `lineage/graph.py` to `core/shared.py`, with the imports in `lineage_difference.py` and `project_lineage.py`, and a row in the standards.
- **Wording phase, 2026-12-24.** The beginner reader's report: [67-beginner-reader.md](../reports/67-beginner-reader.md), as given but for its local path. Fixed: stops 3 to 9, 12 to 14, 16 and 17, and 10 in part (it names the
  button that adds a table). `docs/main/examples.html` written again by its tool.
  - Left for the user: 1 and 2 (outside Files, as above); 10, that a person's only file can't be unticked; 11, a CSV with semicolons, whose separator nothing reads or names; 15, `Project.start`'s "rows you paste", in `project.py` and the how-tos that show it.
- **Second fix phase, 2026-12-24.** Two lines over 96 characters broken, in `controls.py` and `builder_answers.py`, their words unchanged. The rest stay red here, for no fault in the code:
  - Three tests of `tests/test_usability_loop.py` build main from the last commit, whose `controls.py` still imports `onboarding/`, and check it by this ticket's registry. They need the ticket committed: run on main built from the
    worktree's files, all three pass.
  - The snapshot: with the texts of dev's `known.txt` of `b1fc19cd` (ticket 64's) also known, only 23 tests of `tests/test_sql_builder_files.py` show new text. The whole-suite phase writes it.
- **Third fix phase, 2026-12-24.** No code changed: the second fix phase's two causes hold, checked again. The three tests of `tests/test_usability_loop.py` build main from `HEAD`, where `controls.py` still imports
  `onboarding/`; on main built from the worktree's files they pass. No edit turns them green, only a commit of this ticket does, and until then the whole-suite phase can't write the snapshot, as it asks for every other test to pass.
  So: a `wip(` commit, which the finish phase folds back, then the whole suite with `SNAPSHOT_WRITE=1`.
- **Last fixes, 2026-12-24,** as the coordinator decided. Every Done when line holds.
  - Reader's stops 1, 2 and 15: `project_templates.py`'s cells, `Project.start()`'s line, how-tos 01 and 33 and the README say what is true now, and their pages and the Example projects are written again by their tools.
    `test_no_page_teaches_what_sql_builder_no_longer_has` reads every shipped text for the old call and buttons.
  - Stop 10: the only table's file can be unticked. Its columns stay, so the steps do too, with no rows, and SQL Builder says so. With nothing drawn, the next file ticked takes its place.
  - Stop 11: a CSV, or pasted rows, separated by semicolons or tabs is read, by its header line. One that gives a single column says so, with what to separate them by. A decimal comma, `12,5`, is still read as text.
  - `shortened` is in `core/shared.py`, with its row in the standards; `picture.py`'s copy is gone.
  - Outside Files: `lineage/`'s imports, `project.py`, `project_templates.py`, how-tos 01 and 33, `docs/agents/standards.md`.

## Answer

SQLBuilder() reaches no warehouse and no Project, and imports neither. Its sample rows come from the CSVs ticked in inputs/, another folder, an upload or a paste, a file's name being its table's; it saves the SQL as a .hql that convert takes as it is, as text, as a Formula workbook, or all three, in outputs/, asking once before it replaces a file. The picture and Undo stay on top of four tabs. ADR 0020.
- **What SQL Builder says, 2026-12-24.** The user: "make sure there are helpful messages in the builder outputs too". `sql_builder/saved_words.py` writes what a file says of itself: `--` lines on top of
  the `.hql` and `.txt`, and the first sheet, "Read me", of the `.xlsx`: what it gives, in a sentence, one for each line of steps; what it reads, and the CSV each table was tried on; what to check first; what is next.
  - No date or path is in them. `convert` keeps none, Read SQL takes them out and makes them afresh, and the workbook reader passes over the sheet. Opened where its CSVs aren't in, a file is saved
    again with "no rows were given to try it on", as that is so then: its SQL is the same bytes.
  - The sentence names no order of steps, and no Pick, as two drawings can give one SQL.
  - On the screen: rows loaded, CSVs in a folder, steps drawn; and beside a step's rows, a Filter that keeps every row or none, a Join that repeats rows or matches none. What stands on top of the SQL
    is no longer said beside it too. No button's words changed; "Save SQL" is new, at Read SQL.
  - Seen in JupyterLab at 1,360 by 1,400: files ticked, a Join that turned 3 rows into 5, and Save all.
