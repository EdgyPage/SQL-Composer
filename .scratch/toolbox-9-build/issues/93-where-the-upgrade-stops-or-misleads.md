# Where the Upgrade still stops, or its words mislead

Type: task
Status: resolved
Blocked by: 91
Size: L

## Question

From the second messy Upgrade round (ticket 83, 2026-12-25), on the code tickets 72 to 89 left:
where the Upgrade stops for nothing, and what it tells a user to do that is wrong.

## Settled

By the coordinator, 2026-12-25.

- A Database's folder and every import of it are in small letters, whatever the reference typed,
  as add_table and convert do; the name inside Table(...) stays as it was. If that turns out to
  reach too far, a clear stop that names both spellings and each place to change is enough.
- The checklist's switch to the loop is one line that points to how-to 31, "A run made before
  8.13"; the traps go in that how-to.
- One guard refuses a folder that is no Project's, in the words check() has, for each action
  that writes a file.
- The user, 2026-12-25: "assume my half finished, nonfunctional work can be safely deleted or moved. I
  don't have any unrunable work at the moment." So a table, Building block or Table reference that
  didn't work in 8.x, and that nothing working reads, is moved to admin/removed/ and never stops the
  Upgrade: nothing is deleted. The converted table whose create() and write() never worked, below, is
  moved so, by the smallest change; its longer fix isn't needed. Build nothing else for half-finished
  work. Files in `scheduled_runs/` still never move, and a cell the Upgrade can't read isn't taken for
  one that doesn't work.

## What was found

In the order to build them. Each was run by a tester and again by one who tried to refute it.

- **Switching a run to the loop as the 9.0 checklist words it drops the run's run_values= and
  leave_out=.** Confirmed. Left as it was, the run on 9.0 wrote late orders for 2026-12-24 and
  left mart_dev.order_days alone. Switched word for word as admin/upgrade_9.0.md says, it wrote
  those of 2026-12-26, also wrote mart_dev.order_days, and ended with 'No Run day failed'. The
  switch is optional, and the Template's text does describe leave_out=, but the checklist never
  says to keep your own build_run line. How-to 31 does, and the checklist doesn't point there.
  Both side traps are real too. In daily_prod, whose own function is called first_day, the Days
  cell overwrote it, so the Run day failed while the notebook ended as a success. With
  project.load(...) at the top of the scheduled cell, a table whose file works out its day at
  the top level wrote 24 to 26 December on each of the three Run days, with no warning. A table
  that works out its days inside write() moved correctly. *Where:*
  sqlglot_composer/upgrades.py:2054 (the text of _say_what_runs_do). How-to 31 has it right:
  'its project.build_run(...) line as the Build cell had it'. *The fix:* In the third line of
  about_runs in _say_what_runs_do (upgrades.py), add: 'In the Loop, keep your own
  project.build_run(...) line, with its run_values= and leave_out=', and point to how-to 31's 'A
  run made before 8.13'. Add today_in to the import it gives. Put the two traps in that how-to
  section, not in the checklist: rename a function of yours called first_day, last_day or days,
  and call project.load inside statements().
- **The checklist's step for switching a run to the loop doesn't work as written: it stops at
  today_in, and once past that the run ignores the scheduler's RUN_DATE and exits 0 on a failed
  night.** Reproduced from my own copy against new2, all three points. (1) Followed word for
  word, the run ends with exit 1, NameError: name 'today_in' is not defined, and sends nothing.
  The way round it, last_day = today(), is offered only 'if your tables use today()'. (2) Once
  past that, RUN_DATE=2026-09-23 is ignored: exit 0, and dt = '2026-09-24' is written. 8.10, and
  the run as the Upgrade leaves it, both write 2026-09-23. (3) On a night Hive refuses the
  write, the switched run ends with exit 0, where 8.10 and the unswitched run end with exit 1.
  It is worse than reported: the Template's leave_out=[] also replaces the user's own list. My
  run with leave_out=["mart_dev.daily_job_runs"] sent 1 INSERT on 8.10 and as upgraded. After
  the switch it sent 2, overwriting the table it was told to leave alone, exit 0. A later cell
  that reads results["teams"] stops with KeyError after the writes. It isn't t *Where:*
  sqlglot_composer/upgrades.py:2054-2058 (the checklist's words on switching). *The fix:* Take
  the finder's second choice and shorten the item (sqlglot_composer/upgrades.py:2054-2058) to:
  'Keep Build and Run as they are. To add the loop, which can fill in days a run missed, follow
  how-to 31, "A run made before 8.13": your own project.build_run(...) line goes inside the
  loop, and a failed day no longer fails the notebook, so read run_log.csv.' I ran how-to 31's
  recipe, with the run's own build_run line kept, on the same Project. RUN_DATE gave 2026-09-23
  and leave_out= was kept, as in 8.10. Only adding today_in to the import line would be worse
  than now: it takes away the loud stop and leaves the quiet one.
- Switching a run to the loop as the checklist says also drops the user's own leave_out= list,
  so a table the run was told to leave alone is overwritten with exit 0: 2 INSERTs in place of
  1. It is part of the first finding, and it is the part that can destroy saved rows.
- **The checklist's switch to the loop, 'which can fill in days a run missed', writes the same
  day on every Run day when a table uses datetime.date.today(), and logs each day ok.**
  Reproduced: three Run days, six writes, all dt='2026-12-24', then 'No Run day failed: 3 Run
  days ran.' and three ok lines in run_log.csv. I read the whole output and there is no warning.
  With the Toolbox's today() in the same Building block the loop wrote 12-23, 12-24 and 12-25,
  so the table's code is the whole cause. The how-tos say to build on today(), always meaning
  the Toolbox's, and neither they, CHANGES.md nor the Copilot files mention
  datetime.date.today(). The checklist's 'If your tables use today()' reads as if it covers it.
  The switch is optional and by hand, and until it is made the run does as 8.10 did. So nothing
  breaks by upgrading, but the advice as written silently leaves the missed days unwritten.
  *Where:* sqlglot_composer/upgrades.py:2054-2058 (the checklist's words) and how-to 31's 'A run
  made before 8.13'. as_of (core/conditions.py:121) moves only the Toolbox's today().. *The
  fix:* Words first. In the checklist line and in how-to 31's 'A run made before 8.13', add:
  'The loop moves only the Toolbox's today(). A table or Building block that calls
  datetime.date.today() or datetime.now() writes the same day on every Run day: change it to
  today() from sqlglot_composer first.' Have the Upgrade name the files that call either, which
  a plain read of each table's file and building_blocks/ finds. The loop's warning on identical
  Hive isn't needed for this.
- **One source whose Database was typed in capitals (OPS.job_events beside ops's other tables)
  stops the whole Upgrade on Windows, and the message names neither the cause nor a step that
  helps.** Reproduced from a clean copy. 8.10's daily run exits 0 with 15 sent. The Upgrade then
  stops with "No module named 'tables.ops'" and "KeyError: 'tables.ops.job_owners'", and the
  Project stays at 8.10. Its step, "Change the code the error names", points at imports that are
  right. The checklist and CHANGES.md say nothing of it; CHANGES.md line 434 on capitals is
  about database_settings only. It is not the tester's mistake or the stand-in warehouse, and I
  found worse forms: (1) A capital-letter reference that nothing reads stops it too. With
  OPS.job_runs, unread, the message is only "tables/OPS/job_runs.py: KeyError:
  'tables.OPS.job_runs'". (2) No hand edit is needed. With DEV = "MART_DEV" in
  admin/databases.py, 8.10's own convert of a script that also reads mart_dev.lookup writes
  references/MART_DEV__kinds_team_x.py beside references/mart_dev__lookup.py. create() and
  write() work in 8.10, a *Where:* sqlglot_composer/upgrades.py:1523 (_tables_for_9 takes each
  table's path as its reference spells it, through project.table_file_path, project.py:1069),
  with no check for two Databases that differ only in case. *The fix:* Put every table's file
  and import under its Database in small letters always, not only where two spellings differ.
  That is the rule project.in_small_letters already states and add_table and convert already
  follow. Leave the name inside Table(...) as the user spelled it, so the Hive stays the same.
  Places to change: - project.table_file_path lower-cases the Database. - One helper gives the
  module name wherever the Upgrade writes or looks up `tables.{name}`: the import writers in
  upgrade_tables.py (_table_import, the Database-module imports, the module import, the load
  rewrites, the printed hints, _current_comments, table_text's module name) and in
  upgrade_runs.py (_names_given_by_star, _module_import, _from_module, _moved_file_in). -
  upgrade_proof.py: _needs_the_logic_of, _given_by_new_file and _module_in_both. - upgrades.py:
  _files_of_a_loop. Tried in a copy of 9.0: the finder's repro upgrades with no hand edit, 15
  sent, same Hive, same rows. The DEV = MART_DEV case upgrades too, and 9.0's next convert there
  works. The finder's 'use one spelling where two differ' would leave a Project spelled only in
  capitals broken for its next convert (see missed). If this is too much for now, refuse before
  writing: name both references and give the respelling step.
- **One Database typed in two cases, OPS.Job_Owners and ops.job_events, stops the Upgrade on
  Windows with a message that never says why.** Reproduced: 8.10's nightly exit 0, 3 sends; the
  Upgrade exits 1 with ModuleNotFoundError 'tables.OPS' and KeyError 'tables.OPS.Job_Owners',
  and 'Change the code the error names', though that code is right. I followed the message and
  changed the import alone: it stopped again, on the KeyError. Renaming the reference file and
  using one case in the imports and admin/registry.csv lets it through, and nothing says so.
  Limits: 8.10's convert puts names in small letters, so only a name typed by hand into
  add_references makes this, and a Database typed only in capitals upgrades fine and sends the
  same Hive. The Project is put back and keeps running on 8.10. But the user can't get past it
  from the words given. *Where:* sqlglot_composer/upgrades.py:1881 (_check_paths_for_9) doesn't
  look for two target folders that differ only in case. The stop comes later, at
  upgrade_driver.py:332-360.. *The fix:* In upgrades._check_paths_for_9, group the target
  Database folders by their name in small letters. When two differ only in case, stop before
  anything is written, naming both spellings, each references/ file to rename and the two other
  places to change, the imports and admin/registry.csv. A clear stop is enough. Folding both
  into one spelling automatically would also have to rewrite each import in the logic, blocks
  and runs.
- A Project whose DEV Database is spelled only in capitals upgrades without a word, but its next
  conversion in 9.0 is half broken on Windows. Seen: DEV = "MART_DEV" in admin/databases.py, two
  scripts converted and written in 8.10, then upgraded to tables/MART_DEV/.
  onboarding.convert("kinds3", ...) then says "Wrote tables/mart_dev/kinds3_team_x.py", but the
  file lands in tables/MART_DEV/. `from tables.mart_dev.kinds3_team_x import kinds3_team_x`, the
  path it just gave, fails with "ModuleNotFoundError: No module named 'tables.mart_dev'", though
  project.tables lists the table. A further convert that reads mart_dev.kinds_team_x stops with
  the same bare ModuleNotFoundError, no refusal and no step; it left no new file behind. 8.10
  did not convert such a reader either, but it said why: "Skipped ... it reads
  mart_dev.kinds_team_x, which has no Table reference". Severity medium: the daily runs carried
  over are unaffected. The small-letters fix given for the first finding cures it, as tried in a
  copy of 9.0.
- **The box for a file kept beside an old Table notebook says "move the file wherever you like"
  when the table's new file still reads it.** Reproduced. Both runs work right after the
  Upgrade. Doing what the box says stops both, with ModuleNotFoundError and FileNotFoundError.
  The table's new file names the old folder in plain text ('tables.sales_dev__mod_days.helpers',
  "sales_dev__region_map"), so the Upgrade could have seen it. The failure is loud, and running
  each run once by hand would show it, but the checklist's own step causes it. *Where:*
  sqlglot_composer/upgrades.py:1979 (_list_files_left_in_table_folders never looks for who reads
  the file). *The fix:* In _list_files_left_in_table_folders, search the new table files,
  Building blocks, runs and scripts for the old folder's name. If one has it, write
  'tables/sales_dev/mod_days.py reads tables/sales_dev__mod_days/: leave this file there, or
  change that line too'. Otherwise keep the words as they are.
- **A references/__init__.py of the team's own stops the Upgrade with a wrong reason and a step
  that would break the code.** Reproduced. The stop calls orders a Database and says to write
  orders.jobs, which can't work, as orders is a table. 'Check the named file and its imports'
  names nothing to write, and references/__init__.py isn't named. 8.10's own code expects that
  file and passes over it. Milder than claimed in one way: with two such tables, both were named
  in the first try. With each import changed by hand to references.raw__orders the Upgrade went
  through and both runs wrote. I didn't see it stop at references/__init__.py itself. The
  Project is put back, so no rows are at risk. *Where:*
  sqlglot_composer/upgrade_tables.py:974-985 (_check_database_reads takes any name imported from
  references for a Database). *The fix:* Where the name imported from references isn't a
  Database module, look it up in references/__init__.py and give the line to write: from
  references.raw__orders import orders, paid_only. If it isn't there either, say that
  references/ has no such Database, not that a table name is missing.
- **Import loops are named one at a time, though the change notes say the Upgrade names every
  such file at once.** Reproduced, and each step works: with both loops mended as told, the
  Upgrade passed and both runs wrote. So the only fault is an extra try for each loop, against
  CHANGES.md's 'it names every such file at once'. The likelier case is worse than the one
  reported. 8.10's new_run_value(latest_partition=...) for three tables whose logic uses
  run_values.py makes three loops through the one block, and took four tries. *Where:*
  sqlglot_composer/upgrade_tables.py:1868-1896 (loop_of_imports returns the first path) and
  upgrades.py:1768-1771. *The fix:* Not only loops that share no file: that would still name the
  run_values.py ones one at a time. Have loop_of_imports go on to the next table in place of
  returning at the first, give one path for each table in a loop, drop paths with the same set
  of files, and add one stop for each.
- Several of 8.10's own run values in the one building_blocks/run_values.py, each the latest
  Partition of a table whose logic uses run_values, stop the Upgrade once for each table: three
  tables took four tries. The fix proposed under finding 7, loops that share no file, wouldn't
  help here.
- **A converted table whose create() and write() never worked in 8.10, and that nothing reads,
  still stops the whole Upgrade over a name with two meanings.** Reproduced from a clean copy.
  8.10's own convert, with rename={"team_x.orders": "orders"} and a script reading sales.orders
  under its own name, writes `orders = sales.orders` over the import of the table's own
  `orders`. create() and write() are both refused in 8.10, and 8.10's check says "Passed over,
  as its logic doesn't load". No table or run needs the file, yet the Upgrade stops for it.
  Ticket 86's rule says such a file gets a box. Two things keep it small: - The refusal names
  the file and its step works. Followed to the letter, the Upgrade finishes. Followed as a
  person would, with only the source's name changed to `source`, it finishes and the table then
  creates and writes its 6 rows in 9.0. - It is narrow. Without rename= the table is
  mart_dev.orders_team_x and upgrades fine. With another alias in the script (`FROM sales.orders
  o`) it works in 8.10 and upgrades fine. No rows change *Where:*
  sqlglot_composer/upgrade_driver.py:147 (never_worked counts only tables whose files don't
  load, not one whose create() and write() both stopped), read at
  sqlglot_composer/upgrades.py:1670; raised at sqlglot_composer/upgrade_tables.py:1748. *The
  fix:* The proposed fix is not enough alone. I put it in a copy of 9.0, with never_worked also
  counting a table whose create() and write() both stopped. The Upgrade then stopped later, in
  its proof, with a worse message: "in mart_dev.orders, orders was `the table sales.orders` and
  is now `the table mart_dev.orders`". It needs a second part in
  upgrade_driver._check_the_tables: don't compare a table whose logic was left this way, as
  already happens when its old files didn't load. With both parts the Upgrade finished. The
  notebook stayed with a box that names it and gives the step, and tables/mart_dev/orders.py
  held the columns alone. One guard: `before` is built by 9's Toolbox, so a create() and write()
  that 9 alone refuses would look as if they never worked. Leave the table only where no
  Scheduled run and no working table names it, and keep the stop otherwise.
- **"didn't work before the Upgrade either, so it is yours to fix" is said of a table that works
  in every run.** Reproduced: the line is printed and stands in the checklist, and the table's
  run exits 0 with 2 sent in both versions. The logic uses Path.cwd().parents[1], the idiom
  8.10's own Template has in its setup cell, so a user may well copy it. It really does fail
  from the Project's top folder in 8.10 too, so only the claim is too wide. No rows change. The
  table's Hive also goes uncompared, and the line doesn't say so. *Where:*
  sqlglot_composer/upgrade_driver.py:329. *The fix:* Words only, in
  upgrade_driver._line_of_a_stop: '<table> couldn't be imported from the Project's folder,
  before the Upgrade or after, so its Hive wasn't compared. If its runs worked, they may still:
  run one once. <problem>'. A second try from another folder isn't needed.
- The update notes' own cell, project = Project(".") then project.upgrade(), run in a notebook
  in admin/, refuses with 'admin/project_version.txt gives no Toolbox version ... Restore the
  version file from a backup of this Project', though the file is there and right. Only the
  folder is wrong. Nothing is changed, and Project("..") from the same place upgraded the
  Project. The notes do say 'in a new notebook in the Project's folder', but the refusal sends
  the user after a backup they don't need. Severity: minor, misleading. Fix: in
  _version_of_or_refuse (sqlglot_composer/upgrade_driver.py), when the folder has no admin/
  folder, say it isn't a Project's folder and name Project("..").
- **project.check() says "Nothing to do: 0 tables checked" of an 8.10 Project whose version file
  is missing or mistyped.** Reproduced for four states of the file: missing, empty, 'v8.10', and
  a Git conflict (<<<<<<< HEAD on line 1). 9.0's check() finds no version to report in any of
  them, and says 'Nothing to do: 0 tables checked.' (in my missing-file case, only an old #
  UPGRADE 8.6 mark that my own test had left). The import is silent too. 8.10 did better on the
  same input. Missing or empty, it warned at every import and in check(). Mistyped or in
  conflict, its check() said the file 'isn't a Toolbox version: project.upgrade() refuses it'.
  Round one ruled this no fault because project.upgrade() does refuse and names the file. I
  disagree, narrowly: how-to 28's step 3 has the user run project.check() to learn whether an
  Upgrade is needed, so there the answer is untrue and could end the job. The daily run then
  stops loudly (exit 1, nothing sent), blaming a missing tables/mart_dev/team_day.py. It stays
  minor. No *Where:* sqlglot_composer/project.py:643 (check counts no table and says nothing is
  to do); sqlglot_composer/upgrade_driver.py:409 (the refusal's words). *The fix:* One place:
  other_version_line in sqlglot_composer/upgrade_driver.py. When the version can't be told and
  admin/registry.csv is there, return a line saying that an 8.x Toolbox wrote this Project, that
  admin/project_version.txt gives no version, and that project.upgrade() needs it. check()
  already prints whatever that function gives. Don't add 'write 8.10 if that was the Toolbox you
  last used' to the refusal: how-to 28 says a guessed version could make the Upgrade skip a
  step. Use 8.10's own words there: put back the version that last ran project.start() or
  project.upgrade(), which the last project.upgrade() entry in admin/admin_log.md names.
- One wrong-folder call quietly stops a scheduled notebook. After the Upgrade,
  admin/run_tables.ipynb stays for the scheduler (its box says it works as before) and sent 5
  INSERTs, as on 8.10. I then ran Project(".").collate_run_logs() once from a notebook in
  admin/. It said 'Wrote admin/run_log.csv: 0 lines, from 0 Scheduled runs; 0 failed.' and made
  admin/admin/log.csv. From then on admin/ itself counts as a Project (holds_a_project in
  sqlglot_composer/project_log.py needs only admin/log.csv), so 8.10's `from sqlglot_composer
  import project` in admin/ finds that one. The next run of run_tables.ipynb printed 'No table
  to write.', sent 0 INSERTs and ended with exit 0. project.check() on the real Project said
  'Nothing to do'. Deleting admin/admin/ put it right. Daily runs in scheduled_runs/ were not
  touched, and the shipped admin/run_logs.ipynb is fine, as it opens Project(".."). It takes a
  slip by the user, but then no table is written and nothing says so. Severity: does-not-run,
  unlikely. Fix: the guard of the third finding on collate_run_logs, and have
  run_tables(execute=...) refuse when it finds no table at all.
- **A Project opened from the wrong folder still writes a lineage page of 0 tables and says it
  worked.** Reproduced: Project(".").export_project_lineage() from admin/ ends with exit 0, says
  '0 tables and 0 Scheduled runs', and makes admin/admin/lineage/. 8.10's own code run from
  admin/ still gives the right page on 9.0, so nothing the user has today breaks. This needs new
  code with the wrong path, and the line itself says 0 tables. On its own it is close to no
  fault. I keep it as real, minor, because the cause has a worse case that I ran (see missed):
  from the same place, collate_run_logs() makes the scheduler's admin/run_tables.ipynb send
  nothing the next morning, with exit 0. The slip is easy to make, as the update notes show only
  Project(".") and most of the user's notebooks are in admin/. *Where:*
  sqlglot_composer/project.py:507-516 (export_project_lineage writes without looking for
  tables/, where check() looks at project.py:605). *The fix:* As proposed: one guard with the
  words check() already uses (project.py:605), called by export_project_lineage,
  collate_run_logs, refresh_reference_sheet and export_lineage_difference. The last two do stop
  today, but with a raw FileNotFoundError and a refusal about a missing Lineage state. Don't use
  the tables/ test for upgrade(): an 8.10 Project with no Saved table, cloned from Git, can have
  no tables/ folder, and it upgrades fine today (I ran it). There, test for admin/ instead.
- **Beside PyTables, whose module is also named tables, an upgraded run can import the wrong
  one.** Reproduced with the stub: a run with sys.path.append(<Project>) that imports a table's
  file stops at "No module named 'tables.mart_dev'", and a run with insert(0, ...) that opens
  pd.HDFStore stops at "Can't determine version for tables". Both were exit 0 in 8.10, whose
  tables/ had no __init__.py and so never hid the library. Nothing in the how-tos, CHANGES.md or
  the checklist mentions it, and the Upgrade's box covers only an explicit `import tables`. It
  is rare: 8.10's Templates write sys.path.insert(0, ...), which is safe. An appended path works
  too when the run goes through project.load or build_run (same 4 sends). It needs PyTables
  installed, plus either a hand-written append with a direct table import or .h5 files. It is
  loud, and running the run once by hand shows it. *Where:* 9 adds tables/__init__.py
  (sqlglot_composer/project.py:132), so the Project's folder takes the name whenever it comes
  first on the path. sqlglot_composer/upgrade_runs.py:422 (_reads_a_module_named_tables) looks
  only for an explicit import.. *The fix:* Words, and one small widening. In CHANGES.md and the
  checklist's Scheduled runs part: 'The Project's folder now takes the module name tables. If
  PyTables is installed, as with Anaconda, put the Project first with sys.path.insert(0, ...),
  and save .h5 files in a script that doesn't have the Project on its path.' Have
  upgrade_runs._what_9_lacks also box a call to HDFStore, read_hdf or to_hdf, beside the `import
  tables` it already finds.
- **Left by 91.** `project.load("mart.reader")` above `connect(...)`, where mart.reader reads a table
  that asks the warehouse as it is imported: 8.10 sent its write, and 9 stops with "No connection" and
  no box. `upgrade_runs._why_what_it_reads_may_stop` gives the box for the import: give it for the
  load too.
- **Left by 92.** How-to 28 names `convert` alone where `onboarding.convert(...)` is the call, and
  `tests/test_how_tos.py` fails on it.

## Done when

- Each has a test that failed first, on a small Project in 8.10's layout, or on a clone of an
  upgraded one.
- Each step a box or a refusal gives has a test that does it as printed.
- A run that works with no box today gets none it doesn't need: read each box you add against
  the Example projects and the tests' Projects.
- The change notes, the checklist and the how-tos say the same.

## Files

- `sqlglot_composer/upgrades.py`, `upgrade_tables.py`, `upgrade_runs.py`, `upgrade_driver.py`, `upgrade_proof.py`, `project_log.py`, `project_files.py`
- `sqlglot_composer/project.py`: `table_file_path` and the guard of a wrong folder alone, as ticket 92 owns the rest; `lineage/` where the guard is called
- `CHANGES.md`, `docs/clean-branch-readme.md`, `worked_examples/how_to/28_*.py`, `31_*.py`
- Added by the coordinator, 2026-12-26: `sqlglot_composer/scheduled_runs.py` (`_logic_for_run`) and
  `sqlglot_composer/table_files.py`, each for the one compare of names the tests phase found

## Comments

- 2026-12-26, tests phase. 64 tests fail, each because the behaviour is missing. What each does after its first failing line was tried apart from it, but for the converted table's. The seam is `Project.upgrade()` on small Projects in 8.10's layout, their runs run as a scheduler
  runs them, then `Project.check()` and the Project actions: `tests/test_older_runs.py` (20, the sections marked "ticket 93": the load above `connect(...)`, the loop and how-to 31, a day the loop can't move, a table that works only from its run's folder,
  PyTables, capitals, a Project opened in `admin/`), `tests/test_upgrade_stops_only_for_what_is_needed.py` (20: capitals, `references/__init__.py`, loops, the converted table, a file kept in an old folder), `tests/test_upgrade_checks_itself.py` (5: no version, the
  wrong folder), `tests/test_project.py` (12: the guard of each action that writes a file) and `tests/test_docs_on_9.py` (7: the words).
  - 14 more pass now and hold what must stay, such as the stop for a converted table that a run or a working table reads, or whose `write()` only asks the closed warehouse; how-to 31's recipe on a run with its own `leave_out=` and `RUN_DATE`; and a Project with
    no `tables/` folder. `test_the_checklist_says_how_the_runs_run` lost its line on `last_day = today()`, which goes to how-to 31.
  - **Found, and outside Files: a folder in small letters reaches two more places.** With the folder `tables/mart/` and `Table("MART.counts")`, `_logic_for_run` in `scheduled_runs.py` finds no such table, so `build_run` leaves out its write and says nothing, and
    `table_files.py` (its `table_name_from_file` compare) leaves it out of the Reference sheet. Comparing both in small letters mended them, in a trial since taken out. `_module_in_both` in `upgrade_proof.py` needs it too. Two tests hold it:
    `test_a_run_of_a_table_whose_database_is_in_capitals_sends_what_it_sent[build_run]` and `test_a_table_named_in_capitals_is_one_of_the_projects_tables_as_any_other`. If that is too far, Settled's clear stop takes the place of all the capitals tests.
  - Read of Settled, for the user's half-finished work: only the converted table is pinned to go to `admin/removed/`. The other leftovers may stay where they are, as the tests of ticket 86 have it.
  - "Left by 92" is mended already: how-to 28 has no `convert` in backticks, and `tests/test_how_tos.py` passes. `run_tables` stops where it finds no table since ticket 91.
- Coordinator, 2026-12-26: both edits are agreed: each compares names in small letters, and those files are in Files now.
- 2026-12-26, implement phase. Built all of it, and every test of the tests phase passes. The two edits the coordinator added to Files are the one compare of names in each: `_logic_for_run` (`scheduled_runs.py`) and `read_reference` (`table_files.py`).
  - Choices the ticket left open. A table that can't be carried goes to `admin/removed/` where 9 finds that `create()` and `write()` both stopped in 8.x too, converted or not. A run that calls `run_tables(execute=...)` doesn't keep it, as 8.10 built every write before it sent one. Its box gives the `convert` call on
    its script or, with no script, how to make its file by hand. A load above `connect(...)` gets a box only where the notebook itself calls `connect(...)` below it, and never in a function. `project.table_reference(...)` gets the box its import gets. A star import of `references/__init__.py` is refused with the lines to write too.
  - Beyond the finds: on a disk that tells capitals apart, `OPS__jobs.py` beside `ops__jobs.py` stops the Upgrade, as both would be one file. A line that names a file kept in an old Table folder no longer gets the box "is tables/... in 9", which went against the kept file's own box.
  - Six tests added, for the steps of the boxes above; the one of two files that differ in capitals is skipped on Windows, and was run here in a folder that tells capitals apart.
  - Outside Files, routine: `docs/main/how_to.html`, by its tool; and `tests/test_upgrades.py`'s pin of `admin/templates/scheduled_run.py` in the checklist, now "how-to 31". The snapshots wait for the whole-suite phase.
- 2026-12-26, review fixes phase. All five Standards findings hold and are fixed; the Spec review had none. Each compare of a table's name in `table_files.py`, `upgrade_runs.py` and `upgrade_proof.py` now calls `project.in_small_letters`. `kept` is `files_left`, `_table_loaded` is `_table_file_called_for` (and, to match, `_name_loaded` is `_table_name_called_for`), and `_stop_of_the_init_file` holds `defined_there`, `move_step`, `steps_before_9` and `steps_in_9`. How-to 28's PyTables bullet gives its two actions, then why.
  - Outside Files, routine: `docs/main/how_to.html`, written again by its tool.

## Answer

The Upgrade stops only where something needs the file, and each box, refusal and how-to step above says what works.

1. **A Database's folder and every import of it are in small letters.** `OPS.jobs` is `tables/ops/jobs.py`, and `Table("OPS.jobs", ...)` keeps its spelling, so the Hive is the same. A Dev Database typed in capitals takes the next `convert` too.
   Two files for one table, `OPS__jobs.py` and `ops__jobs.py`, stop the Upgrade, with what to do.
2. **The loop.** The checklist's step is one line that points to how-to 31, "A run made before 8.13". The how-to has the traps: your own `run_values=` and `leave_out=`, a function called `first_day`, a `project.load` above `statements()`, a day the
   scheduler passes in, and `datetime.date.today()`. The checklist names each table's file and Building block that asks Python for the day.
3. **A table that can't be carried, and whose `create()` and `write()` never worked,** goes to `admin/removed/` with a box that says how to have it in 9, where nothing that works reads it. Otherwise it still stops the Upgrade.
4. **Refusals.** A name from your own `references/__init__.py` is refused with the import to write. Every loop of imports is named in one try.
5. **Boxes.** A file kept in an old Table folder names what still reads it. `project.load` above `connect(...)` gets the box its import gets. A run that keeps an `.h5` file gets one, as PyTables' module is named `tables` too. A table that works only
   from its run's folder is no longer called broken.
6. **The wrong folder.** Each Project action that writes a file refuses a folder with no `tables/`, and `project.upgrade()` one with no `admin/`. Both name `Project("..")`. `project.check()` says so where an 8.x Project's version file gives no version.

Nothing was added to `ALLOWED` or `AUDITED`. The two things ticket 91 and ticket 92 left are done: the load in 5, and how-to 28's `convert`, which was mended before this ticket's first phase.

Done when, each on sqlglot 30.23.0:

- **A test that failed first for each:** holds, in `tests/test_older_runs.py`, `tests/test_upgrade_stops_only_for_what_is_needed.py`, `tests/test_upgrade_checks_itself.py`, `tests/test_project.py` and `tests/test_docs_on_9.py`.
- **Each step a box or a refusal gives, done as printed in a test:** holds. The test of two files that differ only in capitals is skipped on Windows; CI's Linux jobs run it.
- **No box for a run that works with none:** holds. `tests/test_to_9_accepted.py` reads the frozen Example projects for it, and the tests above their own Projects.
- **The change notes, the checklist and the how-tos say the same:** holds.

The ticket stays open for these:

- **The whole suite hasn't run,** at the pin or at the newest sqlglot. It runs once, after this wave is merged, and writes `tests/snapshot/known.txt` and `known-30.34.0.txt`. The finish ran, at the pin, the five files above with `test_upgrades.py`,
  `test_to_9_accepted.py` and `test_how_tos.py`; `tests/repo`; and the lineage, Scheduled run, table file, Example project and two other `test_upgrade_*` files. No test fails, and 520 end in the snapshot's "doesn't know" alone.
- **No beginner reader has run,** though the checklist has new boxes, several refusals have new words, and how-tos 28 and 31 have new steps.
