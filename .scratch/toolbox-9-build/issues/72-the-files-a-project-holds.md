# The files a Project holds, without Jupyter's copies

Type: task
Status: open
Blocked by: nothing
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** This matters more than the proposal says, because it breaks the Upgrade to 9 that
the user is about to run. I put the copies Jupyter keeps in .ipynb_checkpoints/ into the 8.13
intermediate Project and upgraded it. Without them the checklist has 0 marks. With fresh copies
it has 119, all in files Jupyter hides, and the copies under scheduled_runs/ and
building_blocks/ are rewritten. With one stale copy of a Building block, importing a reference
that is gone, the whole Upgrade is refused ('cannot update references.mart_dev__gone'). A
half-typed copy of a block or a run notebook also refuses it. On 9 itself, export() names
'.ipynb_checkpoints/costs_per_job-checkpoint' as a changed Building block, for a CSV that is
only ever added to. Nothing in sqlglot_composer/ or tests/ mentions checkpoints in a Project.
Only the rglob readers fail: glob('*/*.py') never reaches these folders, so those callers can
stay.

**The change.** Tests first, in test_upgrades.py: the 8.13 intermediate Project with a copy of
each notebook, block and reference in .ipynb_checkpoints/ upgrades with the same marks and the
same files as without them. It also upgrades when a block's copy is stale or half-typed, and
when a run notebook's copy is. Every copy stays byte for byte where it was. In
test_lineage_state.py: a block's copy adds no row. Then add one function to project_files.py
that gives the files under a folder, leaving out .ipynb_checkpoints and __pycache__. Use it in
upgrades._searched_files, upgrades._upgraded_building_blocks,
upgrades._list_files_left_in_table_folders, upgrade_runs.rewrite_runs and
lineage_state._block_hashes. Leave project_files._files_and_folders (the rollback must still
copy everything), _take_out and the glob callers alone. saved_tables._check_nothing_imports
takes it in the imports ticket. Do not add table_files() or run_notebooks() now.

**The evidence, as run.** Run on a copy of the intermediate project.
With building_blocks/.ipynb_checkpoints/costs_per_job-checkpoint.py there, job_notes.export()
prints 'Building blocks changed: .ipynb_checkpoints/costs_per_job-checkpoint, which no column's
logic uses yet', and the CSV gets the row ('.ipynb_checkpoints/costs_per_job-checkpoint',
'building_block', 'added').
With a checkpoint of team_days.py that imports job_notes, job_notes.remove() is refused:
'tables/mart_dev/.ipynb_checkpoints/team_days-checkpoint.py imports it.' project.check() lists
neither.
'ipynb_checkpoints' appears nowhere in sqlglot_composer/ or tests/.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/lineage/lineage_state.py:181 (rglob);
  sqlglot_composer/saved_tables.py:1722-1724 (rglob), :1378;
  sqlglot_composer/project_making.py:175-177 (glob); sqlglot_composer/project.py:758
  (_table_files); sqlglot_composer/column_changes.py:777;
  sqlglot_composer/lineage/project_lineage.py:294; sqlglot_composer/upgrades.py:387, :1290;
  sqlglot_composer/upgrade_runs.py:331

## Comments
