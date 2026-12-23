# Onboarding that keeps its word, and a table created

Type: task
Status: resolved
Blocked by: 35
Size: L
User-facing: yes

## Question

Refusals that lose nothing, a write that never sends an unanswered tag, and the first CREATE as a Project action.

## Settled

The findings ONB-1 to ONB-5, ONB-8, ONB-9, H8 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- A table with a Script tag still unanswered is refused by `create`, `write()` and a Scheduled run, naming its line; `hive()`, `preview()` and `export()` still show it (ONB-1).
- A refused `add_table`, `convert`, `convert_workbook` or `compare` puts back only the files it wrote. `admin/log.csv` keeps each line of what was sent and gains one saying the action failed; nothing in `scheduled_runs/` is touched (ONB-2).
- `check()` names a workbook Decision whose value isn't what was converted, with the call that converts it again (ONB-3).
- Names are read without case, as Hive reads them: `OPS.Job_Events` and `ops.job_events` are one file (ONB-4).
- Converting again archives the old `.compare.md` and `.hivevars` with the rest, from one list of a table's files that `remove()` shares (ONB-5). `convert` writes the `.hivevars` that `export()` would (ONB-8). A file with a byte-order mark converts through `files=` (ONB-9).
- `SavedTable.create(execute)` sends the table's own `create()`: refused when it isn't external or isn't a Dev or Prod table, logged as a send and an action, the Lineage state recorded (B14). The workbench shows it; the onboarding notebook says when to use it and stays free of warehouse writes (H8).

## Files

- `onboarding/`
- `tables_9.py`, `project_9.py` (`check`), `project.py` (`scripts_given`), `project_files.py`
- `project_templates.py`
- their tests

## Comments

- Tests (40). Through a Project on disk, its public calls and what reaches execute: tests/test_convert_9.py (unanswered tags in write(), create() and a Scheduled run, ONB-1; refused add_table and convert, ONB-2; capitals, ONB-4; the archive, .hivevars and byte-order mark, ONB-5, 8, 9), tests/test_convert_workbook_9.py (refusal, ONB-2; check() on a changed NAME, SOURCE_1 and PIVOT_FILTER_1, ONB-3; capitals in sources=), tests/test_compare_9.py (a compare stopped halfway, ONB-2), tests/test_change_and_remove_9.py (create(), B14), tests/test_admin_9.py and tests/test_onboarding_notebook_9.py (the notebooks, H8). Two old tests in test_convert_9.py now leave admin/log.csv out of "unchanged", as a refused action gains a line there: "<action>: ... failed ...", kind `action`; a stop before the action starts (an OVERWRITE answer, a workbook that can't convert) still leaves the log alone. For the implementation: a Scheduled run takes `slow.logic.write()` itself or, for a table it reads, writes_of(table, table._logic), so a guard in tables_9's Logic reaches both without editing scheduled_runs.py, while hive(), preview() and export() must still show the tag. create_table() is always external, so the refusal is for a create() giving hand-written Hive. The new Hive waits for the snapshot, for the whole-suite phase.
- Implementation (40). onboarding/files.py's `put_back_if_stopped` notes each file as the action writes or moves it, undoes only those, and logs "<action>: failed with ..."; success lines are logged once all is done, and a workbook's say `convert_workbook`. The tag guard is `Logic.check_tags_answered`: `create()`, every write a table sends (a column change's too) and, inside `project.build_run`, `logic.write()` and `logic.create()`. Choices: calling `logic.write()` yourself outside a run still gives the tag, and open REVIEWED or COLUMN_n_TYPE lines don't stop a write (ONB-1's Verifier leaves that to the maintainer). Each workbook Decision line now ends with its own `convert_workbook(...)` call, which `check()` repeats with the value written; two changed at once give two calls. `.compare.md` is archived with a replaced .py or .original.hql, `.hivevars` with a replaced .hql, from `project_files.TABLE_FILE_ENDS`. DEV's and PROD's names are read in small letters; `convert_workbook`'s `rename=` still refuses capitals. Tests changed: the byte-order-mark test names its table `slow`, as one script takes convert's name; `test_a_tag_used_both_bare_and_quoted` leaves the log out of "unchanged", as its DESCRIBE was sent; `test_add_table_9.py` drops KIND, WRITE and SELECT as table names, which small letters no longer let clash.
- Fix (40). No code or test changed. The code audit failed only on `sqlglot_composer/**/__pycache__`, left by a Python run outside pytest; the folders are deleted and it passes. Set `PYTHONDONTWRITEBYTECODE=1` for any such run. Every other failure listed is the snapshot alone: the builder, lineage and promote texts, and those of a stopped `change()`, are tickets 35 to 37's, which toolbox-9's later snapshot (9b3ffdbc) knows and this branch's base does not; the rest are this ticket's own texts. The whole-suite phase writes them.
- Review fixes (40). `check()` now gives one `convert_workbook(...)` call holding every changed Decision of a workbook, whichever of its files they are in (it no longer gives two calls); where the new choice makes another table name (NAME, or "tables"), it says to `remove()` the old table instead of overwriting. `in_small_letters` is now in project_9.py, for every caller. `put_back_if_stopped` is renamed `put_back_written_files`. Tests: the call run as printed, for two changed Decisions and for a NAME.
- Declined (40): one roll-back for all Project actions. `put_back_if_refused` puts the whole Project back, so it would undo a file saved meanwhile (ONB-2), and its other callers in project.py and upgrades.py don't write through one object that could note each file. The docstring now says how they differ.
- Declined (40): the row in standards.md for reading a name whatever its capitals, and `in_small_letters` in core/shared.py; both are outside Files. The same goes for a dictionary in `shared.python_literal`: project_9.py's `_answers_literal` writes each text with `python_literal` instead of json.dumps.
- Beginner reader (40): [its report](../reports/40-beginner-reader.md), verbatim but for the local folder on its second line. Fixed: 1, 2 (setting `table`, and the cell that imports `execute`), 3, 4, 5 (the two creates, "external"), 7, 8 (what can't be sent; only the restart once answered), 9, 10 (`overwrite=OVERWRITE`), 12, 15, 16 and 17. Left for the user, as each changes a claim or what is printed: `DEV` in 2, the Hive and printout in 5's docstring, 6, the reason in 8, which files to overwrite in 10, 11, 13 (its call can't start `onboarding.`, as test_convert_workbook_9.py keeps that word out of a table's file), and 14.
- Fix (40, second). `run_the_call_in` in test_convert_workbook_9.py reads the call `check()` shows with `ast` and calls `convert_workbook` itself, with the same arguments, in place of `eval`, which the offline policy refuses. Routine edit outside Files: docs/main/examples.html, written again by tools/example_gallery.py for `check`'s docstring. The other failures listed are the snapshot alone, for the whole-suite phase to write.

## Answer

Built as the ticket says; every Done when line holds, each with its tests.

- **Unanswered Script tags (ONB-1).** `create(execute)`, `write(execute)` and a Scheduled run refuse a table whose file still leaves a tag as None, naming the line, and send nothing. `hive()`, `preview()` and `export()` still show the tag.
- **Refusals that lose nothing (ONB-2).** A stopped `add_table`, `convert`, `convert_workbook` or `compare` undoes only the files it wrote or moved. `admin/log.csv` keeps what was sent and gains a line saying the action failed. `scheduled_runs/` isn't touched.
- **Workbook Decisions (ONB-3).** `check()` names a Decision whose value isn't what was converted, with one `convert_workbook(...)` call holding every change to that workbook.
- **Names (ONB-4).** Read without case, and saved in small letters.
- **Files of a table (ONB-5, 8, 9).** `project_files.TABLE_FILE_ENDS` is the one list `convert` and `remove()` share, so the old `.compare.md` and `.hivevars` are archived. `convert` writes the `.hivevars` that `export()` would, and `files=` reads past a byte-order mark.
- **Creating the table (B14, H8).** `SavedTable.create(execute)` sends the file's `create()`, for an external table of the Dev or Prod Database only, logs the send and the action, and records the Lineage state. The workbench has a cell for it; the onboarding notebook says when to use it, and no cell of its own writes to the warehouse.

The whole suite passed at sqlglot's pin and at 30.34.0. Both snapshots were written again with `SNAPSHOT_WRITE=1`; as this branch's base is older than 9b3ffdbc, they also hold texts of tickets 35 to 37 and need writing again after the merge into toolbox-9. CI runs once dev is pushed.

Waiting on the user, none of it a Done when line: the beginner reader's stops left open in the Comments (`DEV` in 2, the Hive and printout in 5, 6, the reason in 8, which files to overwrite in 10, 11, 13 and 14).
