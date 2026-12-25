# The Upgrade stops only for what a working table needs

Type: task
Status: resolved
Blocked by: 84, 85
Size: L

## Question

The first messy round (ticket 82) stopped the Upgrade a dozen ways over files nothing uses: an
old notebook, a half-filled Template, a script in another encoding, a log with a conflict in it.
A year of hurried use leaves such files everywhere, and until each is found the Project is stuck
between two versions.

## Settled

By the coordinator, 2026-12-25.

- **The rule.** A file that a working table or a Scheduled run needs and that cannot be carried
  stops the Upgrade. Any other is left where it is, or archived where its folder goes, with a
  box that names it and says why. Nothing is deleted.
- **One refusal names them all.** Where it must stop, it lists every such file at once, each
  with its step, not one at each try.
- A table whose name Python cannot import (`raw.global`, `ops.2024_runs`): nothing reads it,
  archive it with a box; something reads it, refuse with the step (a view with another name).
  `add_table`'s and `convert`'s refusals give the same step.
- What 8.10 knew and 9 keeps elsewhere is carried: a prod copy's other name, a hand-edited prod
  copy, each converted table's original script and compare report beside its file. A `.hql` or
  `.hivevars` that moved is in one box, old path and new.
- Folders that are not the Project's own code are passed over: those whose name starts with a
  dot, one holding `pyvenv.cfg`, one holding a Toolbox's `version.txt`.

## What was found

Each run by a tester on a messy Project made with 8.10 itself, and run again by a second who tried to refute it, but where it says otherwise.

- **A source table named with a leading digit or a Python keyword, which 8.10's add_references
  accepts, stops the whole Upgrade with no way on.** "project.upgrade() cannot update
  ops__2024_runs.py. Python cannot import ops.2024_runs as a table." The fix it gives, "Check
  the named file and its imports", can't help, since the name is the warehouse's. 9.0's
  onboarding.add_table refuses both names too, so 9.0 has no file for such a table. *Where:*
  sqlglot_composer/upgrade_tables.py:126 (_checked_table_name). *The fix:* The smallest right
  fix is the refusal's words. Say that 9 has no file for a table with such a name, and to move
  its Table(...) line into a Building block and import it from there, or to delete the reference
  if nothing reads it. List every such table at once. Have onboarding.add_table's refusal say
  the same. Carrying t_ names through 9 touches add_table, Project.table, check() and lineage,
  and can wait.
- **One unused leftover file stops the whole Upgrade, even a table or block 8.10's own new_table
  or new_block made and nobody filled in.** Each stops the Upgrade, one per try. For example:
  "cannot update mart__later.ipynb. Python stopped at line 9. invalid syntax."; "cannot update
  mart__job_day_old.ipynb. Its Table reference is missing."; and for the Explorer copy, "Use two
  underscores in place of the dot", which is the wrong advice. The fix is always "Check the
  named file and its imports". Until the user works it out, 8.10's Toolbox is gone and the
  Scheduled runs fail. Taking the leftover files out lets the Upgrade finish; I didn't rerun the
  second # logic cell case. *Where:* sqlglot_composer/upgrade_tables.py:152 (reference_names),
  :293 (notebook_logic) and :765 (block_text), with sqlglot_composer/upgrades.py:1290 (rglob
  takes in .ipynb_checkpoints). *The fix:* When nothing imports the file, leave it where it is
  and list it under For you to do. Toolbox 9 reads nothing in references/ or the old Table
  folders, and _list_files_left_in_table_folders already lists such files. That is less than
  moving work the user may want into admin/removed/. An unfilled block stays in place with a
  line. Take the first # logic cell, as 8.10 did, and say so. Where it must stop, list every
  such file at once and say to move it out of the folder.
- **One file not saved in UTF-8, even a dead script, stops the Upgrade with a bare
  UnicodeDecodeError that doesn't name it.** "UnicodeDecodeError: 'utf-8' codec can't decode
  byte 0xe9 in position 4: invalid continuation byte", with no file name, reason or fix. The
  user can't tell which of their files it is. *Where:* sqlglot_composer/upgrades.py:191
  (Upgrade.mark), :1292 (_upgraded_building_blocks), and sqlglot_composer/upgrade_tables.py:157
  for a reference. *The fix:* As proposed: read with tokenize.open in Upgrade.mark,
  _upgraded_building_blocks and reference_names. Upgrade.mark, and the rewrite of a block, must
  write the file back in the encoding they read, or a cp1252 coding line would then stand over
  UTF-8 text. A script nothing imports that can't be read goes on the checklist. A block or
  reference that can't be read is refused by name.
- **A prod name given with promote(rename=...) is forgotten, so the next promote() makes a new
  table while the prod run keeps the old logic; the warning on hand-edited prod copies goes
  too.** After the Upgrade check() says nothing of the hand-edited prod copy. table.promote() on
  mart.team_day writes a new tables/gold/team_day.py; the prod run still writes gold.team_daily
  with the old logic, and nothing says the two are the same table. promote() on mart.job_day
  then replaces the hand-edited copy, saying only that it "differed from the new copy". The
  checklist says just "archived admin/workflows/promote/promoted.json, which this version no
  longer has". *Where:* sqlglot_composer/upgrade_admin.py:32 (promoted.json retired without
  being read) and sqlglot_composer/saved_tables.py:662 (promote always uses the dev table's
  name). *The fix:* In the Upgrade, read promoted.json before archiving it. For each prod copy
  under another name, add one item under For you to do: name both tables, and say to rename the
  dev table to the prod copy's short name before promoting again. For each copy edited since its
  promote, add a line there too, or write its hash to admin/log.csv, where 9.0's own check
  already looks. Changing promote() itself isn't needed for 9.0.
- **A scheduler that runs a table's .hql by its path finds nothing after the Upgrade, and
  nothing tells the user to change the path.** "FileNotFoundError: [Errno 2] No such file or
  directory: 'tables\\mart__job_day\\mart__job_day.hql'". The file is now
  tables/mart/job_day.hql. The move is in the change notes' table and under Done for you, but
  For you to do has no item, and the how-to's only words on schedulers are that files under
  scheduled_runs/ never move, "upgrade as any other". *Where:* sqlglot_composer/upgrades.py:1332
  (_tables_for_9 moves each .hql and .hivevars) and the how-to "Upgrade your Project". *The
  fix:* As proposed, and it is small: when any .hql or .hivevars moves, one item under For you
  to do with each old and new path, and one sentence beside the scheduler line in CHANGES.md,
  the README and how-to 28. Don't leave a copy at the old path, as it would go stale unseen.
- **Reference files in shapes 8.10 ran stop the Upgrade with a message that doesn't say what to
  do.** Each stops: "The table's name and the file's name differ" (without saying there are two
  Tables); "The file needs one Table(...) assignment"; "cannot update references.common. No
  Table reference names common.FIRST_DAY"; "cannot update references.ops. No Table reference
  names ops.finished". All end "Check the named file and its imports". *Where:*
  sqlglot_composer/upgrade_tables.py:113 (_checked_table_name), _reference_name just below it,
  and _from_reference. *The fix:* As proposed: accept sc.Table(...), and give the step in the
  other three messages. For the shared constants: move the file to building_blocks/ and change
  its import.
- **A copied table file in 9's tables/ makes project.tables fail for the whole Project.** With
  tables/mart/job_day_old.py copied from job_day.py, project.tables, which the how-to uses to
  confirm the Upgrade, raises "AttributeError: module 'tables.mart.job_day_old' has no attribute
  'job_day_old'". check() says the same with "Fix the file", never that it is a copy of job_day.
  The daily run is unaffected. *Where:* sqlglot_composer/project.py:252 (Project.table), called
  for each file by Project.tables. *The fix:* Have project.tables leave out a file whose Table
  has another name, as the other calls do. Have check() say which table the file really holds
  and to move or rename it. It can wait until after 9.0.
- **onboarding.compare refuses the tables converted on 8.10, though CHANGES.md gives it as
  compare_batch's replacement.** onboarding.compare(project.table("mart_dev.fails_reports"),
  query=query): "mart_dev.fails_reports has no fails_reports.original.hql beside
  fails_reports.py. ... Restore fails_reports.original.hql or convert the original again." No
  such file ever existed: the Upgrade put the original in
  admin/removed/<time>-upgrade_9.0/tables/mart_dev__fails_reports/conversion/statement.hql and
  names no link between the two. A conversion written but not yet compared on 8.10 met the same
  refusal. With statement.hql copied to that name by hand, the compare passed. *Where:*
  sqlglot_composer/upgrades.py:1311 (_tables_for_9) carries only .hql and .hivevars;
  upgrade_admin.table_outputs retires conversion/statement.hql. The refusal is in
  onboarding/comparison.py, compare.. *The fix:* In _tables_for_9, carry
  conversion/statement.hql to tables/<db>/<table>.original.hql and compare.md to
  <table>.compare.md. Two cautions. A script converted with database="ops" keeps bare names in
  statement.hql (I checked: FROM job_runs), so the copy needs 9's first-line Database comment
  (ORIGINAL_DATABASE) from the batch's record, or compare reads default.job_runs. Carry
  compare.md as well, or promote will say no compare has checked the table.
- **A table, Building block or Scheduled run made from a Template and never filled in stops the
  whole Upgrade, one file at a time.** "project.upgrade() cannot update mart_dev__someday.ipynb.
  Python stopped at line 9. invalid syntax. ... Usual fix: Check the named file and its imports,
  then run the Upgrade again." Once that is deleted it stops at building_blocks/spare.py, then
  at scheduled_runs/adhoc/adhoc.ipynb, cell 4. It never says the file still holds a <...> nobody
  filled in, or that it can be removed. Until all are gone the Project stays on 8.10's layout
  under 9.0's Toolbox, and every Scheduled run fails. The files are put back each time. *Where:*
  sqlglot_composer/upgrade_tables.py, _upgrade_tree, called by notebook_logic, block_text and
  upgrade_runs._run_code: any SyntaxError refuses the whole Upgrade.. *The fix:* When a file
  doesn't parse and still holds a Template's <...>, go on. Table: make the new file from its
  Table reference alone, which does parse, keep the notebook in admin/removed/, and add a box.
  Block or Scheduled run: leave the file as it is and add a box. If that is too much for this
  release, collect every such file into one refusal that says to fill it in or delete it.
- **A file nothing uses any more stops the whole Upgrade.** Each refuses with exit 1: "cannot
  update building_blocks/old_costs.py. There is no Table reference for finance.costs."; "cannot
  update scheduled_runs/daily_2025/daily_2025.ipynb, cell 4, line 14. No Table reference names
  mart_dev.old_fails."; "cannot update ops__jobs_old.py. The table's name and the file's name
  differ."; and "cannot update references.constants. No Table reference names
  constants.DAYS_BACK." The last names a module, not building_blocks/run_days.py, the file that
  imports it. *Where:* sqlglot_composer/upgrades.py:1282 (_upgraded_building_blocks) reads every
  block, used or not; upgrade_runs._loaded_table; upgrade_tables._checked_table_name;
  upgrade_tables._from_reference passes node.module as the file's name.. *The fix:* First, in
  upgrade_tables._from_reference, keep an import as written when its module in references/ is
  neither a Table reference nor a Database module. I tried this: the Upgrade finishes,
  references/constants.py stays, and the daily run ends with exit 0. Then put an UPGRADE mark on
  a load or import whose table has no Table reference and go on, in a run or a block. A table
  that needs such a block was broken on 8.10 as well, and _broken_table_lines_or_refuse already
  covers it.
- **A Git conflict left in a file 9.0 only archives stops the Upgrade with a raw JSONDecodeError
  that names no file.** project.upgrade() ends with exit 1 and "json.decoder.JSONDecodeError:
  Expecting property name enclosed in double quotes: line 2 column 2 (char 3)", or "Expecting
  value: line 1 column 1 (char 0)". Neither says which file to mend. Everything is put back.
  *Where:* sqlglot_composer/upgrade_notebooks.py:379 (given_inputs, json.loads) and
  sqlglot_composer/upgrade_files.py:48 (promoted_record, json.loads).. *The fix:* In
  upgrades._workflow_notebook_now, return None when read_cells_if_readable(path) gives None, as
  it does for a notebook that isn't there: the 9 step then archives the file unread. In
  upgrade_files.promoted_record, turn a JSON error into a refusal that names
  admin/workflows/promote/promoted.json.
- **admin/sent.csv saved once from Excel stops the Upgrade.** "project.upgrade() could not read
  admin/sent.csv. ... The time '12/25/2026 1:50' needs a local day and time, like 2026-09-25
  08:00:00. ... If it is a Toolbox log, compare it with a backup and repair it." That is every
  row, by hand. A note of the user's in admin_log.md ("## Note from Dana"), a blank line in
  sent.csv and a merge conflict in it stop it too. With sent.csv moved out of the Project the
  Upgrade finishes and the daily run works, but the message offers that only for "an unrelated
  file". *Where:* sqlglot_composer/upgrade_admin.py:94 (_check_log_time) and :104
  (_read_csv_log): one row it can't read refuses the Upgrade.. *The fix:* None needed. Optional
  wording: say that a log you can't mend can be moved out of the Project, and that 9 then
  doesn't know those earlier writes.
- **The Upgrade writes marks into installed libraries, the old Toolbox kept beside the new one,
  and scripts that don't use the Toolbox.** The 8.13 step edits
  .venv/Lib/site-packages/prompt_toolkit/key_binding/bindings/named_commands.py and vi.py, three
  files of sqlglot_composer_810/ and push_files.py. In each it puts "# UPGRADE 8.13: 8.13
  refuses overwrite=True ... write OVERWRITE = {"all_files": "overwrite"} in its place".
  Followed, that changes code of other libraries. The README says only convert's overwrite= is
  marked. With the Toolbox's whole .venv inside the Project the Upgrade took 150 s, where a
  small one takes 12 to 15 s. The marks are comments, so nothing broke by itself. *Where:*
  sqlglot_composer/upgrades.py:64 (NOT_SEARCHED), :385 (_searched_files) and :1244
  (_passes_overwrite_true matches any call's overwrite=True).. *The fix:* In the function ticket
  72 adds, also pass over folders whose name starts with a dot, any folder holding pyvenv.cfg,
  and any folder holding a Toolbox's version.txt. In _passes_overwrite_true, match the keyword
  only in a call to convert, not in any call.
- **The 8.13 mark tells the user to write overwrite={"all_files": "overwrite"}, which 9.0
  refuses.** The Upgrade to 9.0 leaves "# UPGRADE 8.13: 8.13 refuses overwrite=True ... write
  ... overwrite={"all_files": "overwrite"} in a call, which writes over every file as True did".
  On 9.0, onboarding.convert(..., overwrite={"all_files": "overwrite"}) says: "convert("raj",
  ...) can't use the answer 'overwrite' for 'all_files'. ... Only an existing file this call
  would write takes an answer". *Where:* sqlglot_composer/upgrades.py:1184 (OVERWRITE_FOR_TRUE)
  and the mark built from it; sqlglot_composer/onboarding/files.py, files_to_write.. *The fix:*
  When the Upgrade goes on to 9 (upgrade.target is 9.0 or later), skip _mark_overwrite_true: the
  9.0 mark already covers a project.convert call. That also removes most of the marks in other
  people's code in the finding above.
- **The Upgrade's archive makes paths about 42 characters longer, so Git for Windows can't add
  or check out a deep Project.** The longest path is 276:
  admin/removed/<time>-upgrade_9.0/tables/mart_dev__daily_job_runs/lineage/<time>-mart_dev__daily_job_runs.html.
  git add -A ends with exit 128: "Filename too long ... fatal: adding files failed", so the
  Upgrade can't be committed. With it committed by core.longpaths=true, a plain git clone at a
  similar depth gave "Clone succeeded, but checkout failed". Not run: Windows with long paths
  off, where Python would likely stop part way too. *Where:*
  sqlglot_composer/upgrade_driver.py:107, the archive's name put before each file's old path..
  *The fix:* None. At most, one line in how-to 28 about git config core.longpaths true.
- **The notes don't say how to go back, and git restore alone leaves a Project that won't run on
  8.10 or upgrade again.** After git restore . the daily run stops: 9.0's files are still in
  sqlglot_composer, and the import names them. With 8.10's folder deleted and copied in, the
  daily run works. Upgrading again then refuses: "project.upgrade() found
  tables/mart/daily_job_runs.py already there", naming one of the 9 left-over table files. After
  git clean -fd the leftover Toolbox folders still stopped 8.10, though a fresh 9.0 upgrade then
  worked. *Where:* README's Update section and how-to 28, step 1;
  sqlglot_composer/upgrades.py:1269 (_check_upgrade_destination) names one path at a time.. *The
  fix:* None needed. A short "To go back" note in how-to 28 would be kind: restore the commit,
  run git clean -fd (after looking at what it lists), delete sqlglot_composer and copy 8.10's
  in.
- **After a kill, putting the Project back takes far longer as the log grows, with nothing
  printed.** Killed as the version was being recorded, the next project.upgrade() took 71.5 s
  for the same log, silent throughout. With 5,000 sends it took 15 s. The time grows with the
  square of the log, so a log of 100,000 would take many minutes (worked out, not run), and a
  user who thinks it hung will kill it again. *Where:* sqlglot_composer/upgrade_admin.py:219
  (log_with_sends_since): each new row is looked for through every known row.. *The fix:* In
  upgrade_admin.log_with_sends_since, group the known rows' what by (when, kind, table) in a
  dictionary and test startswith within a group only.
- 9.0's onboarding.convert refuses every script that reads a table named like a Python word or
  starting with a digit (raw.global, raw.2026_targets). Its fix, 'Start each part with a letter
  or underscore and avoid reserved names', can't be followed for someone else's table, and it
  has no opt-out. A view with another name should be the way, and no message says it.

## Left by the builders of 84, 85 and 87, and part of this ticket

- `Project.check()`'s docstring, after 87: a table made again with other columns stays listed until
  admin/log.csv holds its drop and then a write; DESCRIBE is asked for an original's types too; and each
  converted table's own columns are compared with its file.
- `upgrade_driver.older_conversion_lines` returns early in a Project no Toolbox before 9 made, so a
  converted table's DESCRIBE is never compared there: let it through when `query` is given.
- An old Table folder that holds only `.ipynb_checkpoints` is left behind and looks empty in Jupyter:
  move it to admin/removed/ with the rest of the table's folder.
- The Upgrade still stops, by 85's replay, on: a second `# logic` cell, a cp1252 file, two Tables in one
  file, `sc.Table(...)`, a module of constants in references/, an Alias in a Database's file, and
  `project.tables` on a copied table file. Each is named in What was found, above.

## Done when

- Every script of the first round's folder for the process passes from a clean copy.
- A Project holding one of each leftover upgrades at the first try, with a box for each.
- How-to 28 has a step To go back, and says what to commit.

## Files

- `upgrade_driver.py`, `upgrade_runs.py`, `upgrade_proof.py` where the rule needs it, `upgrades.py`, `upgrade_admin.py`, `upgrade_files.py`, `upgrade_notebooks.py`, `upgrade_tables.py`, `project_files.py`
- `project.py` (tables, check), `onboarding/adding.py`, `onboarding/conversion.py` (the refusal), `worked_examples/how_to/28_*.py`
- Added by the coordinator, 2026-12-25: `lineage/effective_logic.py`, `_blocks_of_a_file` alone, for the edit the fix phase tried

## Comments
- For each phase (coordinator, 2026-12-25): the findings were run before 84 and 85, so check each
  first; one that no longer holds gets a line here. The testers' own scripts are in the main checkout's
  `.eval-local/messy-upgrade/round-1/` (`b/`, `d/` and `v/tables`, `v/process`), and `rest.txt` and
  `round1.json` there hold each finding whole. The Toolbox 8.10 they start from is `git archive main`.
  A test in the repo makes its own small Project, as `tests/test_upgrades.py` does.
- The user upgrades a messy Project in production and can't test there. Of two answers, take the one
  that leaves their files and rows as they were and says so.
- **Tests (2026-12-25).** 63 tests fail on the code before. The seam is a small Project in 8.10's layout on disk, upgraded with `Project.upgrade()`, then read by its files, its boxes, its tables' Hive and
  `Project.check()`. Most are in the new `tests/test_upgrade_stops_only_for_what_is_needed.py`: each leftover alone and all at once, edited logs, encodings, reference shapes, the one refusal, what 8.10 knew,
  other code's folders and the `overwrite=` marks. The rest: `test_add_table.py`, `test_convert.py` (the view; DESCRIBE in a Project 9 made), `test_project_check.py` (a copied table file), `test_docs_on_9.py`
  (how-to 28), `test_upgrade_checks_itself.py` (a kill with 10,000 sends). Three older tests changed, as the rule does: a damaged log no longer stops the Upgrade, a file left in an old Table folder gets a box, and
  Jupyter's copies may go with their folder. Where two answers were open, the tests take the one that goes on: a second Table in a reference and a constants module are carried, each with a box; a name of the user's
  in a Database's file that a table reads is refused, naming building_blocks/. No longer borne out: a Scheduled run nobody filled in, and Jupyter's hidden copies, stop nothing now. The check() docstring has no test.
- **Implementation (2026-12-25).** The step to 9 now plans before it writes: `upgrade_tables.read_references` sorts references/ and the Table notebooks, `upgrades._Planning` holds what is left and what stops, and `refuse_to_carry` names every stop at once. A file stops the Upgrade only where a table that worked in 8.x, by `upgrade_proof.was_broken`, or a Scheduled run reaches it by its imports or by `project.load`. Choices the ticket left open: a file nothing needs stays where it is, unmarked; only a source Python can't import goes to admin/removed/. A table whose logic 8.x couldn't run keeps its columns alone in its new file; one never filled in, columns and all, stays whole. A log's rows that can be read are carried, and one box names the rest. A prod copy gets a `promote:` line in admin/log.csv with its hash, so `check()` still names a hand edit. The view to make is named t_<table>, as 8.10 named the variable. The 8.13 `overwrite=` mark is skipped on the way to 9. Nine more older tests changed, as the rule does, for the review to look at: three on a Building block nothing used now have a table that needs it; the `overwrite=` mark is 9's; the moved `.hql` box and the `promote:` line are counted apart; and three in `test_older_conversions*.py` answer for the `.original.hql` the Upgrade now carries. docs/main/how_to.html and examples.html were written again by their tools, as routine. **Not passing:** `test_a_building_block_in_another_encoding_keeps_it`. The Lineage state reads each block as UTF-8, in `lineage/effective_logic.py`, `_blocks_of_a_file`, outside Files: with `project_files.python_text(path)` in place of its `read_text` it passes (tried, then put back). `saved_tables._modules_imported_in` reads one the same way. The testers' scripts of process and of `b/` that leave a file nothing uses, compare, promote or run a `.hql` were run on this code: each upgrades at the first try, but the same block and an Alias in a Database's file, refused as settled.
- **Fix after the suite (2026-12-25).** `upgrade_tables.reference_names`, which nothing used, is out. Three older tests changed, as the rule does: `test_to_9_accepted.py` holds each converted table's `.original.hql` and `.compare.md`, byte for byte but for the Database line the Upgrade adds; `test_older_runs.py`'s run that loads a table since removed stays as it is and now has a box; `test_one_import.py` counts the moved `.hql` box apart. The code audit's 92 findings were `__pycache__` folders an earlier replay left in this worktree, deleted.
  **Still failing, and right:** `test_a_building_block_in_another_encoding_keeps_it`. It needs one edit outside Files: in `sqlglot_composer/lineage/effective_logic.py`, `_blocks_of_a_file`, read each file with `project_files.python_text(...)` in place of `.read_text(encoding="utf-8-sig")`. Tried in memory, the test then passes. Without it the Upgrade of such a Project stops with a UnicodeDecodeError that names no file.
- Coordinator, 2026-12-25: the edit of `lineage/effective_logic.py` is agreed, and that file is in Files now. Apply it as tried.
- **Review fixes (2026-12-25).** Standards: all six findings fixed. Names, verbs, plain loops, `project.table_file_path` in place of the paths written out, `project_files.table_name_of_stem` beside `table_stem`, and how-to 28's way back as if/then bullets, under a heading with no number, as `test_how_tos.py` has it for what isn't a step in order; docs/main/how_to.html written again by its tool.
  Spec 1, fixed: a table with a notebook of its own stops the Upgrade by itself only where 8.x's `project.load` could read its logic, which `upgrade_proof.given_before` now tries; a blank or half-filled one is left with a box. A Saved table whose name Python can't import goes to admin/removed/ with its whole Table folder and a box where nothing reads it, as settled, even one that worked: its rows stay, and the box says nothing writes it now. It is refused where a table or a Scheduled run that works reads it, or where a scheduled `run_tables(execute=...)` writes every table, as that would end its writes without a word. The step renames it there, and is a view where its logic never worked: a view of a table nothing writes would keep old rows.
  Spec 2, in part: the box no longer says nothing reads such a table where a script of yours does; it names the script. Declined: refusing for a script or notebook. The rule stops only for a working table or a Scheduled run, every import from references/ in a script stops in 9 and is marked, this one with its step, and the Upgrade can't tell a script in use from the old notebook this ticket is about.
  Spec 3, right, and not done: `saved_tables.py` is not in Files. In a Project upgraded with a cp1252 Building block, `promote()` and `remove()` stop with a UnicodeDecodeError. `_modules_imported_in` needs `python_text(path)` in place of `path.read_text(encoding="utf-8-sig")`: tried in memory, `remove()` then works, and `promote()` stops at the next, `_prod_copy_text`'s `file.read_bytes().decode("utf-8")`. That one also has to leave out the block's encoding comment, as `upgrade_tables.reference_text` does, since the prod copy is written in UTF-8.
  Seven new tests in `test_upgrade_stops_only_for_what_is_needed.py`, and one more leftover; CHANGES.md says what becomes of such a table of yours.
