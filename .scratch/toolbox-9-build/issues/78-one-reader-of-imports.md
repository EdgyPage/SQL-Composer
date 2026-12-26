# One reader of what a Project file imports

Type: task
Status: resolved
Blocked by: 72, 74
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed on a copy of the intermediate Project. remove_block moved a block away
while another block imported it with `from .first_block`, and then two tables no longer
imported. promote said 'No Scheduled run imports tables/mart_dev/job_notes.py.' while remove()
refused because one does, so that run would go on writing the dev table. Both need less usual
import forms, and check() shows the first, so this comes after the silent faults. No new module
is needed: project_files.py can hold the readers without a cycle.

**The change.** Tests first: remove_block refused over a relative import; promote naming a run
that writes `from tables.mart_dev import job_notes`; the Lineage state naming a block reached by
a relative import; remove() not refused over a copy in .ipynb_checkpoints/. Then move
modules_imported, saved_tables._modules_imported_in and blocks_read to project_files.py,
blocks_read with a choice to include the prod copies, and add files_importing(root, module),
which uses the first ticket's file list. remove_block, remove() and promote find files with
files_importing. promote keeps its regex only to quote the line to change, and names the
notebook when it can't quote one. effective_logic's blocks_of reads blocks_read with the prod
copies. Delete project_making._importers and _imports_block, and
effective_logic._blocks_of_a_file. Keep effective_logic._blocks_among, which the 8.x path still
uses. Leave column_changes._run_names_column, which searches text on purpose.

**The evidence, as run.** Run on a copy of example_projects/intermediate.
(1) building_blocks/second_block.py has `from .first_block import DAY`, and job_day_costs
imports second_block. saved_tables.blocks_read lists first_block.
effective_logic._blocks_of_a_file gives ('costs_per_job', 'days_rewritten', 'second_block').
project.remove_block('first_block') answered 'Moved building_blocks/first_block.py to
admin/removed/...', and then check() said job_day_costs.py and team_days.py don't import: No
module named 'building_blocks.first_block'.
(2) A Scheduled run holds `from tables.mart_dev import job_notes`. promote's
_scheduled_runs_to_change says 'No Scheduled run imports tables/mart_dev/job_notes.py.' remove()
on the same table is refused: 'scheduled_runs/mine/mine.ipynb imports it.'

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/project.py:1559 (modules_imported), :1224 (_tables_imported);
  sqlglot_composer/saved_tables.py:1246 (blocks_read), :1371 (_scheduled_runs_to_change), :1718
  (_check_nothing_imports), :1738 (_modules_imported_in); sqlglot_composer/project_making.py:170
  (_importers), :191 (_imports_block); sqlglot_composer/lineage/effective_logic.py:541
  (_blocks_among), :552 (_blocks_of_a_file); sqlglot_composer/column_changes.py:744
  (_run_names_column)

## Comments

- For each phase (coordinator, 2026-12-25): the claims were run before tickets 84 to 88, so check each
  first; line numbers have moved. `project_files.files_under` (ticket 72) and `python_text`, which reads
  a file in its own encoding (ticket 86), are there to use. `saved_tables._modules_imported_in` reads
  with utf-8-sig, so after an Upgrade with a cp1252 Building block `remove()` stops with a bare
  UnicodeDecodeError: the moved reader uses `python_text`, with a test. An upgraded Scheduled run may
  call `project.load("mart.x")` in place of an import (ADR 0022): `promote()` and `remove()` name such a
  run too, by the table's name in quotes. Files also: `sqlglot_composer/older_calls.py` if it needs it.
- **Tests (2026-12-25).** Every claim still holds, run first. The seam is a small Project on disk, then what `remove_block()`, `remove()`, `promote()`, `check()` and the Lineage state's rows say and leave. 23 fail on the code before, each for the missing behaviour: `test_project.py` (`..._another_block_imports_with_dots`, from a folder inside building_blocks/ too, and `test_remove_block_reads_another_block_in_the_encoding_it_names`), `test_change_and_remove.py` (Jupyter's copies, a cp1252 block that does and doesn't import the table, `project.load` by name, an import over two lines beside a `%magic`), `test_promote.py` (`from tables.mart_dev import job_days`, `project.load` by name), `test_lineage_on_9.py` (`..._imports_with_a_dot`, dev and prod) and `test_project_check.py` (`check()` also stopped at a cp1252 block a table imports). Three pass now and must stay so: a longer name isn't the table's, and `remove_block()` and `promote()` find `from x import (` over two lines in a cell with a `%magic`, by their text search, which `_modules_imported_in`'s line by line reading misses. Not pinned, as Settled doesn't ask: `project._tables_imported` sees only `from tables.<db>.<t> import`, so `check()` names no loop of two files that import each other as `from tables.mart_dev import b`; and none of the three actions reads a helper .py beside a run's notebook. `promote()` of a table with a cp1252 block is ticket 80's.
- **Implement (2026-12-25).** `project_files.py` holds the one reader: `modules_imported`, `blocks_read(root, file, with_prod_copies=)`, `files_importing(root, module)`, and `runs_loading(root, table)` for a table's name in quotes in a Scheduled run's notebook, whatever its capitals and not after a `#`. `PROD_BLOCKS_PACKAGE` moved there too, as `blocks_read` needs it and `project_making.py` imports that file. Code Python can't read whole has each import read alone, over several lines too, and a `<NAME>` in it read as a name: over every .py file and notebook of the repo it finds all that the line by line reading found. Choices left open: `promote()` changes a `project.load` line as it does an import, and where no line holds the whole name it gives the import to write; `remove()` says "loads it by name" for such a run, so its "Why it matters" is reworded; a notebook deeper in `scheduled_runs/<name>/` counts too, as `files_under` gives it. `older_calls.py` needed nothing. Outside Files: `project_files.py`, as Settled says, and this ticket's line in `CHANGES.md`. For the whole-suite phase: `tests/snapshot/known.txt` needs the new texts, some of them from tickets before this one.
- **Review fixes (2026-12-25).** Fixed: `promote()` lists each line to change, then reads the notebook as if those lines were changed; where it would still import the dev file, as with `from tables.mart_dev import job_days` in another cell, it gives the import to write as well (three tests failed first, and one holds that it says no more when every import is listed). `in_quotes` is now `quoted_name_pattern`; `_modules_imported_unfinished` is folded into `modules_in_code`, the reader of code Python may not read whole; `_check_nothing_imports` writes its two reasons plainly.
- Declined: one reader for `column_changes._run_names_column`. Settled says to leave it, as it searches text on purpose; `project_files.py`'s first lines no longer say "the one reader", and name it.
- Declined: one reader for `effective_logic._blocks_among` and `_building_blocks_imported`. Settled says to keep `_blocks_among` for the 8.x path, where `_building_blocks_imported` is its one caller; they read only a logic cell that already loaded, so no unfinished code reaches them. The same lines name that path.

## Answer

`project_files.py` now holds the one reader of what a Project's file imports: `modules_imported`,
`modules_in_code` for code Python can't read whole, `blocks_read`, with the prod copies or without, and
`files_importing`. `remove_block()`, `remove()`, `promote()`, `check()` and the Lineage state all use it, so
they see an import written with a dot, over several lines, or as `from tables.mart_dev import job_notes`.
They pass over Jupyter's copies, and all but `promote()`, which is ticket 80's, read a Building block in the
encoding it names. `runs_loading` finds a Scheduled run that calls `project.load("mart_dev.job_notes")`, as one
made before 9 may, and `remove()` and `promote()` name it. `promote()` shows each line to change, and gives the
import to write where changing those lines wouldn't be enough. `_importers`, `_imports_block`,
`_modules_imported_in` and `_blocks_of_a_file` are gone. `_blocks_among` and `_run_names_column` stay, as
Settled says.

Done when:

- **Each fault has a test that failed first and passes now:** holds, in `tests/test_project.py`,
  `test_change_and_remove.py`, `test_promote.py`, `test_lineage_on_9.py` and `test_project_check.py`.
- **Every table file, notebook and Scheduled run works as before; no public name changes:** waits on the
  whole suite, which runs once, after this wave is merged. `public.py` is unchanged, and in the tests near the
  change nothing fails but the snapshot's check.
- **`CHANGES.md` says what a user would notice:** holds.

Waiting, beside that:

- The whole-suite run writes `tests/snapshot/known.txt`: until then 24 tests of those five files and
  `test_change_column.py` end in "doesn't know". Some of those texts are this ticket's, as `remove()`'s "Why it
  matters" is reworded; others came with tickets before it.
- The newest sqlglot, 30.34.0, hasn't run these tests: only the pin, 30.23.0, has.
- No beginner reader has read the reworded refusal of `remove()`, or what `promote()` now says of a run.

Left as it was, as Settled doesn't ask for it: `remove_block()`, `remove()` and `promote()` don't read a helper
.py beside a Scheduled run's notebook, and `check()` names no loop of two tables' files that import each other
as `from tables.mart_dev import b`.
