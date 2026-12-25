# The files a Project holds, without Jupyter's copies

Type: task
Status: resolved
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

- 2026-12-25, built. `project_files.files_under(folder, pattern)` gives the files under a folder without
  `.ipynb_checkpoints/` and `__pycache__/`, and the five readers named under The change use it. The rollback, `_take_out` and
  the glob callers are as they were. No public name and no docstring a page shows changed.
- Each fault was seen first as a failing test: the marks and rewritten copies, a stale copy of a block, a half-typed copy of a
  block, of a run's notebook and of a run's helper, and a block's copy in the Lineage state. One near relation is fixed by the
  same change and has its test: `project.check()` listed an UPGRADE mark still in Jupyter's copy after you deleted it from the
  notebook.
- Not borne out as written: a half-typed copy refuses the Upgrade only when it reads the Project's tables or names the
  Toolbox (for a run, `json` too). One that names neither was passed over already.
- What stays: an old Table folder, or `admin/templates/`, that holds copies is not empty, so the Upgrade leaves the folder
  there, and the checklist no longer names the copies in it. A Lineage state that already has a row for a copy gets one more
  row at the next recording, `removed`, and that recording's printed line names the copy one last time.
- Left for the imports ticket, as settled: `saved_tables._check_nothing_imports`, which still refuses `remove()` over a copy.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the Upgrade's report with 1 mark, from
  `test_upgrade_to_9_leaves_jupyters_copies_alone_and_marks_none`. Five more, in `tests/test_project_check.py` and
  `tests/test_to_9_accepted.py`, came before this ticket.
- `CHANGES.md`'s lines are in the reply, not written, as other tickets are built beside this one.
