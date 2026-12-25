# One reader of what a Project file imports

Type: task
Status: open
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
