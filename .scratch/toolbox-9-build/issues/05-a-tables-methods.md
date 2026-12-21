# What a table does: hive, preview, rows, export

Type: task
Status: resolved
Blocked by: 04
Size: M

## Question

The calls on a table the workbench and the rest of 9 use.

## Settled

B9; spec stories 10, 11; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `Table.latest_partition()`, `Table.rows()`; `SavedTable.hive()`, `.preview()`, `.write()`, `.lineage()`, `.export()` (the `.hql` beside the `.py`, and the Lineage state recorded, as `export_hive()` does today).
- Each the same Hive and rows as 8.12's call it replaces, on the Example database.

## Files

- the table objects' module
- tests

## Comments
- Coordinator, 2026-12-20, from 04's beginner reader (`reports/04-beginner-reader.md`): stop 7,
  a column named `logic` clashes with `SavedTable.logic`: settle it here, a column reached as
  `t.c.<name>` or the method renamed, whichever keeps a table's columns reached as today; stop
  6, say `SavedTable(...)` belongs in the table's own file only as far as the code holds it.
  Stops 2 and 13 (what `WRITE` means; who puts the Project on Python's path) are 06's and 08's.
- Tests phase: `tests/test_table_methods.py` (14 tests) pins the seam "a Project on disk": it writes `tables/ops/*.py` (importing `Table` from `sqlglot_composer.tables_9`, so the core Table stays unchanged) and `tables/mart_dev/job_days.py`, imports them plainly, and compares each call on the Example database with the 8.12 call it replaces: `latest_partition(query)` with `latest_partition(col, query)`; `rows(query)` with `run_query` of every column in the newest Partition (all rows when unpartitioned); `hive()` with the notebook's `show_hive([create(), *write()])`; `preview(query)` with `run_query(preview(), query)`; `write(execute)` with `run_execute` of each write, the dynamic-partition SETs first; `lineage()` into `tables/mart_dev/lineage/`; `export()` writing `job_days.hql` beside the `.py` with export_hive's steps and recording `admin/lineage/lineage_state.csv`, nothing new when unchanged. Settled for stop 7: a column named as a call (`logic`, `rows`) is still `t.<name>`, a Column; the call is then reached through the class, `SavedTable.hive(t)`. The 6 snapshot errors on the tests' new Hive are the whole-suite phase's.
- Implement phase: `sqlglot_composer/tables_9.py` now has its own `Table` (a subclass of the core Table reference, which stays unchanged) with `latest_partition(query)` and `rows(query)`, and `SavedTable(Table)` with `hive()`, `preview(query)`, `write(execute)`, `lineage()` and `export()`, each built on the 8.12 function it replaces (`show_hive`, `run_query`, `run_execute`, `write_lineage`, and export_hive's `_steps_sent`/`hive_file_header`/`write_hivevars_file`). Stop 7: `Table.__getattribute__` gives a column before any public attribute of the same name, so `t.logic`/`t.rows` stay Columns and `SavedTable.hive(t)` reaches the call; `logic` is now a property over `_logic`. Choices left open: `rows` reads the newest Partition of the first partition column; `write` sends "dynamic_partitions" once before the writes and passes over a Python step, as run_tables does; `export()` prints its lines and returns None; the Lineage state is recorded from the table files of `tables/<db>/` already imported (the offline policy refuses `importlib.import_module`), each one not imported listed as not recorded, its rows kept, until ticket 18 moves the state onto `tables/`. Fixed one test expectation: `rows` is a Hive word, so its text is ``job_logic.`rows` ``. The 11 snapshot teardown errors on the new Hive are the whole-suite phase's.
- Fix phase: `tests/repo/test_dead_code.py`'s PRIVATE_SEAMS now lists the 9 private names `tables_9` reaches (running's export_hive pieces; effective_logic's column work for the Lineage state, until ticket 18), each with its reason. The 11 `tests/test_table_methods.py` errors are snapshot teardown errors on the ticket's new Hive, the whole-suite phase's to write.
- Review fixes: fixed `Logic.write`'s hint (Statement, Unchecked statement or Python step, or a list of them) and `_function`'s (`Callable[[], Any]`, whatever the file gives); `export()`'s locals named `hivevar_values`, `steps_in_words`, `hivevars_note`, `what_was_written`; `hive()` builds its steps once, one show_hive call, its docstring saying it prints and returns the same text; a column called as the call it hides (`t.rows(query)`) is now refused with a TypeError naming the fix, `SavedTable.rows(t, ...)` (new test; its message is one more snapshot error, the whole-suite phase's). Answered:
  - Declined, one way per job for export()/export_hive() and `_write_names`: the shared function belongs in `running.py`, outside this ticket's Files; left for the maintainer (or ticket 18/28, where export_hive goes).
  - Declined, `_tables_logic` duplicating effective_logic's builder: a public builder taking the tables belongs in `effective_logic.py`, outside Files; ticket 18 moves the Lineage state onto tables/ whole.
  - Declined, refusing a column named like a call at construction: the coordinator's stop-7 direction keeps a table's columns reached as today, and the tests phase pinned `t.rows`/`t.logic` as Columns; the call through the class stays, now with a clear refusal when the column is called.
  - Spec, `job_logic.`rows``: the code does backtick it (ROWS is a Hive word, as sqlglot quotes it); the test now pins what the Hive really is, and the tests phase's text was the slip.
  - Spec, the Lineage state from imported files only: kept, since the offline policy refuses `importlib.import_module`; each unimported file is listed as not recorded with its rows kept, until ticket 18.
  - Spec, `write()` sending "dynamic_partitions" and passing over Python steps, `rows`/`latest_partition` on the first partition column: kept as run_tables and latest_partition(col, query) do; the tests pin each against the 8.12 call.
- Wording phase: the beginner reader's report is [reports/05-beginner-reader.md](../reports/05-beginner-reader.md), saved with the worktree path as `<user folder>`. Fixed: the module docstring says "methods", which Table to import, and drops the maintainer words (stops 1, 2); Table's help names sqlglot_composer's Table, says what "newest Partition" covers for two partition columns, and the call-through-class rule for Table and SavedTable alike (3, 4, 5 in part); the TypeError's first line reworded (6, test updated); `show_hive([create(), *write()])` (7); hive() says its headings, the SET lines per step against write(execute)'s one, and `;` to show it once (8, 9, 10); lineage() without export_lineage (11); export() names `admin/lineage/lineage_state.csv`, glosses Hivevar, and says to import each table file first, and the not-recorded line says how to fix it (12, 13, 15); the Python-step line (14); write(execute) against logic.write() (16); create optional (17); "that other file's create, preview and write" (18). Left for the user: stop 5's column named `logic`, which leaves the table's logic unreachable (`SavedTable.logic(t)` fails: a property).

## Answer

tables_9.py gains a Table with latest_partition(query) and rows(query), and SavedTable with hive(), preview(query), write(execute), lineage() and export(), each built on the 8.12 function it replaces. A column named like a call (logic, rows) stays a Column; the call is reached through the class, SavedTable.hive(t), and calling the column says so. 15 tests in tests/test_table_methods.py. Private seams into running.py and effective_logic.py, listed in PRIVATE_SEAMS, until tickets 18 and 28.
