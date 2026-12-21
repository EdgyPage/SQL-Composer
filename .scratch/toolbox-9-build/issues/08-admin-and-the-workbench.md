# admin/, the workbench and the log

Type: task
Status: resolved
Blocked by: 07
Size: M

## Question

`project.start()` on 9's layout, and what `admin/` keeps.

## Settled

B9, B11; planning 07 Q5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `project.start()` makes `tables/`, `building_blocks/`, `scheduled_runs/` and `admin/` (`databases.py`, the version file, `removed/`, `lineage/`, `templates/`, `log.csv`, `workbench.ipynb`).
- `admin/workbench.ipynb` as B9; `admin/log.csv` as B11, every action and every Statement sent adding a line.
- The templates a user may edit, in `admin/templates/`, for a Saved table's file and a Scheduled run.

## Files

- `sqlglot_composer/project_templates.py` (9's templates)
- the Project's module (start, the log)
- tests

## Comments
- Coordinator, 2026-12-20: `project_9`, `tables_9` and `sqlglot_composer/lineage/` import
  one another as modules (`from . import project_9`, then `project_9.Project`), never by name,
  as wave 5's merge (97530c8f) left them: a name imported from one of them at the top makes an
  import loop. Keep to it in any import you add.
- Coordinator, 2026-12-20: B14. `admin/log.csv`'s writer is one public function of the
  Project's module, `project_9.log_action(root, action, table, detail)`, which appends one line
  (when, the action, the table, what it did); ticket 12, built beside this one, has its
  change() and remove() call it once both are merged, and the coordinator wires that.
- Tests phase, 2026-12-20: `tests/test_admin_9.py` (25 tests, 23 failing on the missing `project_9.start`), through a Project started on disk with `project_9.start()` in the working folder: the four folders and what `admin/` keeps (`project_version.txt` as the version file), nothing 9 cuts, start run again writing over nothing, `admin/templates/saved_table.py` (B1) and `scheduled_run.py` and no notebook templates, `workbench.ipynb`'s code cells (connect, `.table(`, `.hive()`, `.preview(`, `.lineage()`, `.export()`), `log.csv`'s `when,kind,table,what` with start its first action, `project_9.log_action(root, action, table, detail)`, and a `sent` line for each Statement a SavedTable's `write`/`preview` sends (that seam is `tables_9.py`/`running.py`, outside Files). The new Hive needs the snapshot, written by the whole-suite phase.
- Implement phase, 2026-12-20: `project_9.start()` (makes the four folders, admin/'s `databases.py`, `project_version.txt`, `removed/`, `lineage/`, `templates/`, `log.csv`, `workbench.ipynb`, and `warehouse.py`, which the workbench imports; run again in a Project it adds only what is missing and logs that; refuses a non-Project folder holding any of them, or one inside a Project, known by `admin/log.csv`), `log_action(root, action, table, detail)` (what = "action: detail"), and `logged_sends(table_file, table, send)`, which wraps a query or execute to add a `sent` line (the Hive) per Statement, a no-op outside a started Project. `project_templates.py` gains `SAVED_TABLE_9` (B1), `TEMPLATES_9` (it and 8.x's `SCHEDULED_RUN`) and `WORKBENCH_CELLS`. `project_version.txt` keeps 8.x's form (the bare version on line 1, as `upgrades.project_version` reads it), so the version test now compares that with `TOOLBOX_VERSION`. Left for the coordinator: in `tables_9.py`, `preview` and `write` wrap their `query`/`execute` with `project_9.logged_sends(self._logic.file_path(), self._name, ...)`; until then the two `sent` tests fail. The new report text needs the snapshot (whole-suite phase).
- Fix phase, 2026-12-20: the two `sent` tests and the dead-code test (`logged_sends` unused) need `tables_9.py`, outside Files, to wrap `preview`/`write`'s `query`/`execute` with `project_9.logged_sends(...)`; left for the coordinator. The 21 setup errors are the snapshot, which the whole-suite phase writes.
- Review fixes, 2026-12-20: fixed all six Standards findings: no TypeVar (`logged_sends` takes and gives `Callable[[str], object]`); `start()` lists with `in_words` and "is"/"are" by `singular_or_plural`, and adds `warehouse.py` with an `if`; locals `names_already_in_folder`, `enclosing_project`, and `_enclosing_project_folder` (was `_project_holding`), which `logged_sends` now also uses to find the Project's root in place of `parents[2]`; the workbench's `table.hive();` cell says what the `;` does (hive() prints and returns the text, as its docstring says). Answers to Spec: (1) `logged_sends` unwired stays for the coordinator, as `tables_9.py` is outside Files; the two `sent` tests and the dead-code test fail until then. (2) `what` as "action: detail" is B14's signature, kept. (3) Version test declined: `project_version.txt` keeps 8.x's form (version on line 1, then a note), so comparing the whole file to the bare version would fail; it reads it as `upgrades.project_version` does. (4) `warehouse.py` is the workbench's import; the re-run and inside-a-Project refusals keep "writes over nothing" (Done when) and one log per Project, so kept. (5) `admin/builder.html` (B7) is not in this ticket's Done when; left for its ticket.
- Wording phase, 2026-12-20: beginner reader's report, [reports/08-beginner-reader.md](../reports/08-beginner-reader.md). Fixed its small stops: 1 ("once" dropped from start()'s first line), 4 (`logged_sends` opens with a verb), 5 (`log_action` says `what` is "<action>: <detail>", with an example), 9 ("left in its code"), 10 (the workbench's preview comment names the file's Statement), 11 (the stray comment with no constant), 12 (the inside-a-Project refusal names the Project's full path) and 13 (the workbench's markdown says to fill in and run connect first). Left for the user, as each changes what a line claims: 2 and 3 (how a first table gets into tables/, and what reads admin/templates/), 6 (admin/log.csv against CONTEXT.md's Admin log and Run log), 7 (8.x's scheduled_run template in a 9 Project) and 8 (what WRITE holds for a History table).

## Answer

project_9.start() makes tables/, building_blocks/, scheduled_runs/ and admin/ (databases.py, project_version.txt, removed/, lineage/, templates/ with saved_table.py and scheduled_run.py, log.csv, workbench.ipynb, warehouse.py); run again it adds only what is missing. log_action(root, action, table, detail) adds one line to admin/log.csv for each Project action, and logged_sends(...) a sent line for each Statement preview() and write() send (B11, B14). tests/test_admin_9.py.
