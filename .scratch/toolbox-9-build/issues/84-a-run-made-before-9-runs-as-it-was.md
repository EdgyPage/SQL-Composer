# A Scheduled run made before 9 runs as it was

Type: task
Status: resolved
Blocked by: 72
Size: L

## Question

The first messy round (ticket 82) broke Scheduled runs in 17 ways, and nearly all come of one
thing: the Upgrade rewrites the code inside them. A run written in a way it does not foresee is
passed over, rewritten wrongly, or stops the Upgrade.

## Settled

By the coordinator, 2026-12-25.

- **9 keeps the calls an 8.10 run makes, and the Upgrade leaves the run's code alone.**
  `project.load(name)`, `project.build_run(...)`, `project.run_tables(...)`,
  `project.database_settings(...)` and whatever else 8.10's how-tos, Template and README teach a
  run, a helper beside it or a script to call, work in 9 from `from sqlglot_composer import
  project`, as 8.10 gave them: found from the folder the run is in, walking up, not two folders
  up. One new module holds them, small, each a few lines over what 9 has already.
- `load` reads the table's file afresh at each call, as 8.10 did, and gives its functions by
  name, with the result names a run needs, and `write_days` and the rest 8.10's object had. It
  goes through `Project.table`'s own import, so the offline policy's list needs no new entry.
- This takes the place of story 55 of the spec and of the rewriting of `project.load(...)` into
  imports, and touches ADR 0018's last point: write ADR 0022 for it, short. New code is still
  taught 9's way, an import from `tables/`: these calls are named in no Template and no how-to
  but the Upgrade's, and `tests/repo/test_calls_named.py` knows them as what they are.
- **The one line of a run the Upgrade still changes is an import from `references/`,** as that
  folder goes. A cell that cannot be read (Jupyter's own syntax, half a Template, another
  encoding) is left as it is, with a box, and never stops the Upgrade; so is a line whose text
  names `references/`, an old Table folder or an archived file. The `# UPGRADE` marks for Build
  and Run go: that switch is a choice, one line of the notes.
- Names 9 took out of `sqlglot_composer` that 8.10's docs taught in a run or a script
  (`export_hive`, `seed_copy`, `write_table_reference`, a module such as
  `sqlglot_composer.refusals`): keep the ones a few lines can keep, and give a box naming the
  file and line for each other.
- A table folder the registry did not list was read by runs and never written: after the Upgrade
  no run may write it unasked. Keep what 8.10 did, with a box that says so.
- A run without `admin/log.csv`, or with no right to write there, still sends: it warns once.
  `admin/project_version.txt` marks a Project too.
- An Admin statement a run gave in 8.10 (`drop_partitions` before a write) is sent in its place
  in the order, as 8.10 did.

## What was found

Each run by a tester on a messy Project made with 8.10 itself, and run again by a second who tried to refute it, but where it says otherwise.

- **A run that writes a table and then loads one reading its newest Partition now reports the
  day before.** Exit 0 and no box in the checklist. SHOW PARTITIONS is sent before daily_orders
  is written, so latest_report holds 2026-12-23: [1, 63] and [3, 81] in place of [1, 21], [2,
  32] and [3, 83]. The Upgrade put `import tables.mart_dev.latest_report as ...` above `def
  run_all():`. It does say the table "wasn't checked, since importing it uses the warehouse ...
  It may well work". The same two loads in two cells come through right. *Where:*
  sqlglot_composer/upgrade_runs.py:262-272 (`rewrite` puts the import above the whole top-level
  statement holding the load). *The fix:* Give 9's Project a load(name) that reads the table's
  file afresh at each call and gives with_result_names(module), and have the Upgrade leave the
  .load(...) calls as they are. I tried this on a scratch copy
  (repro/20_a_load_on_project_tried.py). This run, the catch-up loop, the try/except, %time,
  self.project.load and the f-string each gave the same Hive and rows as 8.10.
- **A hand-written catch-up loop writes the same day every time round.** Exit 0 and no box. The
  run prints "wrote 2026-12-20", "wrote 2026-12-21" and "wrote 2026-12-22", but sends the INSERT
  for 2026-12-24 three times. The three days asked for are never written. The table is imported
  once, above the loop, before RUN_DAY is set. The same loop around `project.build_run` is
  right, as build_run reads the files again. *Where:* sqlglot_composer/upgrade_runs.py:248-273
  (one import per table, where 8.10's load ran the logic at each call); only build_run reads
  tables again, scheduled_runs.py:571. *The fix:* The same Project.load, read afresh at each
  call. If the import stays, at least mark a load inside a loop or a function.
- **A run that only read an unregistered table now overwrites it, and the tables above it.** The
  same run sends 5: SET, INSERT OVERWRITE mart_dev.daily_orders, INSERT OVERWRITE
  mart_dev.shop_totals_bob, and then the SELECT. The rows Bob's own job had saved, [1, 1000] and
  [2, 2000], become [1, 21], [2, 32] and [3, 83]. Exit 0. The checklist lists the folder only as
  an added file. CHANGES.md says of the registry that "the files in tables/ are the list", not
  that runs will write them. *Where:* sqlglot_composer/upgrades.py:1311 (`_tables_for_9` takes
  every Table folder and never reads admin/registry.csv); scheduled_runs.py:813 (build_run
  writes every table with logic). *The fix:* In the step to 9, read the registry before it is
  archived. For each Table folder it doesn't list, add a For you to do box naming the table and
  the runs that read it, and say it will now be written unless it is in leave_out=. Safer: add
  it to leave_out= in those runs.
- **project.load goes unseen when the notebook doesn't import project itself, and the run dies
  unmarked.** All six stop with AttributeError: 'Project' object has no attribute 'load'. The
  shared setup's import is rewritten to Project("../.."), but the .load calls stay. The
  checklist has no box and `project.check()` names no run. *Where:*
  sqlglot_composer/upgrade_runs.py:285-288 (a file without the words sqlglot_composer,
  references or json is skipped), 203-246 (only names imported in the same file count as the
  Project), 302-324 (nothing marks a .load left over); upgrades.py:595-601 blanks a %time line.
  *The fix:* Project.load, as in the first finding, makes these run as they are. Without it,
  mark every .load("<db>.<table>") left in scheduled_runs/ that names one of the Project's
  tables, %time and %run lines included.
- **A run whose sys.path line or try is inside the statement that loads stops at its first
  line.** The first two stop with ModuleNotFoundError: No module named 'sqlglot_composer', as
  `from sqlglot_composer import with_result_names` and `import tables...` now stand above def
  main() or try:. The third stops with No module named 'geo_lib_we_dropped', outside its try,
  and mart_dev.shop_totals is never written. The first body as job.py run by %run job.py sends
  nothing and still exits 0. No box for any of them. *Where:*
  sqlglot_composer/upgrade_runs.py:262-272 (`rewritten_loads` in upgrade_tables.py already puts
  the import inside the function; the runs' own rewrite doesn't). *The fix:* Project.load
  removes the import. Otherwise put it directly above the innermost statement holding the load,
  inside its function or try, as `rewritten_loads` does for functions.
- **With no write access, no Scheduled run sends anything, not even one that only reads.** Both
  stop before the first send: PermissionError: [Errno 13] Permission denied:
  '...\\admin\\log.csv'. Leaving admin/log.csv out doesn't help: build_run then says it "was run
  outside a Scheduled run", which isn't the trouble. How-to 31 says, in "Schedule it", that the
  account needs to write in admin/. It also says that a run made before 8.13 "runs as before".
  The update notes, the how-to on upgrading and the checklist say nothing of it. *Where:*
  sqlglot_composer/project_log.py:109-122 and 186-191 (`LoggedSend` writes the log line before
  each send, unguarded). *The fix:* In a Scheduled run, when the log can't be written, warn once
  and send anyway, as the failed-send line there already does. Say in the update notes that runs
  now write admin/log.csv.
- **A run or a table's write() with an Admin statement is refused whole, and its box says to
  keep the cells.** ValueError: project.build_run(statements) found
  admin.drop_partitions(mart_dev.daily_orders, ...), an Admin statement. Nothing is sent, so a
  run asking only for mart_dev.shop_totals fails as well. The only boxes say "Keep Build and Run
  without a Days cell". The refusal shows up once, under Done for you, as "Not recorded, its
  rows from before kept: shops: ...". The fix it gives is to make the change by hand in the
  workbench, which no scheduler does each morning. *Where:*
  sqlglot_composer/scheduled_runs.py:607-623 (`_check_no_admin_statements`);
  upgrade_runs.py:302-324 marks only the loop. *The fix:* Send drop_partitions in a run, as 8.10
  did. If the refusal stays, put a box on each run and each write() that gives an Admin
  statement, with a way that works unattended: `run_execute(admin.drop_partitions(...),
  execute)` in a cell of its own still ran in 9.0.
- **The Project becomes two folders up from wherever the kernel is, so runs started from the
  repo's root point outside it.** The first stops: "project.build_run(statements) was run
  outside a Scheduled run: neither your notebook's folder nor the folder you're working in is a
  Scheduled run's folder", though it is in one. The second exits 0 and says "Wrote
  admin/lineage/...: 0 tables and 0 Scheduled runs". The page was written in an admin/ folder it
  made two folders above the repo. The Project got none. *Where:*
  sqlglot_composer/upgrade_runs.py:116-122 (Project("../..") written into every run);
  project.py:181-182 resolves it at once and never checks that it is a Project. *The fix:* Have
  the Upgrade write a call that finds the Project by walking up from the working folder, as 8.10
  did and as `enclosing_project_folder` does. Have Project's actions refuse a folder that isn't
  a Project.
- **Paths a run holds as text into references/ and tables/<db>__<table>/ break with no mark.**
  All five stop, with FileNotFoundError, ModuleNotFoundError (No module named 'references', No
  module named 'raw__orders') or OSError. The checklist has no box for any of them. CHANGES.md's
  table says where each kind of file went, but the same section says "your scheduler keeps
  running them". *Where:* sqlglot_composer/upgrade_runs.py:302-324 (marks only Project calls,
  json.dumps and the loop); upgrades.py:1394 passes scheduled_runs/ over in the search that
  marks references. *The fix:* Mark each line in scheduled_runs/ whose text, magics included,
  names references/ or references., an old Table folder, or a file the step archives, with the
  new path.
- **A one-line import of project stops the whole Upgrade with an error that names no file.** The
  Upgrade ends in a Python traceback: File "<unknown>", line 2, IndentationError: unexpected
  indent. Neither the notebook nor its cell is named, so the user can't tell which run to
  change. The Project stays at 8.10. *Where:* sqlglot_composer/upgrade_runs.py:165 (joins the
  new lines with a newline and the import's column as indent, even in the middle of a line);
  raised at :310. *The fix:* When the import shares its line with other statements, join the new
  statements with "; ". Have `rewrite_runs` name the file and cell in any error it raises.
- **Jupyter syntax in any cell of a run stops the whole Upgrade.** The Upgrade stops at each:
  "cannot update scheduled_runs/listing/listing.ipynb, cell 2. Python stopped at line 1. invalid
  syntax." Its fix, "Check the named file and its imports", doesn't say that shell or help
  syntax is the trouble. No table and no other run moves to 9.0 until it is edited. *Where:*
  sqlglot_composer/upgrades.py:595-601 (`without_magics` blanks only lines that start with % or
  !); upgrade_runs.py:297. *The fix:* In without_magics, write `pass` at a magic line's indent
  in place of a blank line, and read x = !cmd, x = %magic and name? as Jupyter does. A cell that
  still can't be read should get a box, not stop the Upgrade.
- **A new Scheduled run nobody filled in stops the whole Upgrade.** "project.upgrade() cannot
  update scheduled_runs/monthly/monthly.ipynb, cell 4. Python stopped at line 13. invalid
  syntax." The line is the 8.10 Template's own "<RESULT_NAME>":
  project.load("<SAVED_TABLE>").<LOGIC_FUNCTION>. *Where:* sqlglot_composer/upgrade_runs.py:297
  (every cell must parse). *The fix:* Leave a run whose cell doesn't parse as it is, with a box
  saying it was half filled in and wasn't carried over. It didn't run before, so nothing is
  lost.
- **Saved outputs of past runs are rewritten and get boxes, and one naming a table since removed
  stops the Upgrade.** With 48 saved outputs, 96 of the 98 boxes under For you to do are on
  them, and each record is rewritten to code it never ran. An output or checkpoint naming a
  table taken out with 8.10's own remove_table and remove_reference stops everything: "No Table
  reference names mart_dev.void_log", with the fix "Look in references/ for the Table
  reference", which isn't there. *Where:* sqlglot_composer/upgrade_runs.py:331
  (folder.rglob("*") takes every notebook). *The fix:* Pass over .ipynb_checkpoints and any
  notebook with a cell tagged injected-parameters, which papermill puts in its outputs only. For
  a run of the user's own that loads a missing table, leave a box in place of the stop.
- **A table name in a variable, a loop or an f-string stops the Upgrade, and the fix it gives
  sends the prod run to dev.** "The call needs a fixed table name ... Give the table name in
  quotes, as in project.load("mart.team_days")." Done as told, the Upgrade finishes with no
  mark, and the run the scheduler starts with DB = mart_prod writes 3 rows to
  mart_dev.daily_orders and none to mart_prod. Each such call stops the Upgrade separately.
  *Where:* sqlglot_composer/upgrade_runs.py:40-48 (`_loaded_table`; its fix text is _LOAD_FIX,
  just above). *The fix:* With Project.load no fixed name is needed: the f-string run gave the
  same Hive and rows in my trial. Otherwise have the message show a dict of the loads, such as
  {"mart_dev": project.load("mart_dev.x"), "mart_prod": project.load("mart_prod.x")}[DB].
- **Following the "project has two meanings" fix gives a run that stops at .load, unmarked.**
  The Upgrade stops: "project has two meanings ... or rename the local value." With the
  parameter renamed proj, the Upgrade finishes and leaves no box. The run then dies:
  AttributeError: 'Project' object has no attribute 'load'. *Where:*
  sqlglot_composer/upgrade_runs.py:109-113 (the fix's words); 203-246 doesn't follow the Project
  into a parameter. *The fix:* Project.load makes both versions run, and the two-meanings check
  can go. Otherwise mark any .load(...) left on a name the Upgrade doesn't know.
- **A helper .py in another encoding stops the Upgrade with an error that names no file.**
  UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 28. job.py appears
  nowhere in what it prints. *Where:* sqlglot_composer/upgrade_runs.py:293. *The fix:* Read and
  write the file with the encoding tokenize.detect_encoding gives. If it still can't be read,
  name the file in the refusal.
- **A name 9.0 took out, or a helper named tables.py, stops a run at its import, unmarked.**
  ImportError: cannot import name 'seed_copy' from 'sqlglot_composer', and ImportError: cannot
  import name 'DAY' from 'tables' (...\\tables\\__init__.py), as 9's tables/ package now comes
  first on the path. The only boxes say "Keep Build and Run". CHANGES.md lists seed_copy as
  gone; nothing mentions a helper named tables.py. export_hive and write_table_reference are
  gone from the public names too, and importing export_hive failed the same way. *Where:*
  sqlglot_composer/upgrade_runs.py:167-179 (keeps every other name of the import unchecked) and
  302-324; project.py's TABLES_PACKAGE makes tables/ a package. *The fix:* Mark each name
  imported from sqlglot_composer that public.py no longer has, with what replaces it. Mark a
  tables.py in a run's folder, or an import from tables that isn't one of the Project's
  Databases.
- **Switching a run to the loop as its box says can move the day it writes back by one.** With
  the Template's Setup imports, Days and Loop cells copied in as the checklist says, the 02:00
  UTC run writes 2026-12-23 and exits 0. The Days cell sets last_day =
  today_in("America/Chicago"). At 12:00 UTC it is the same as before. The Template's text says
  to put in your own time zone, but neither the box nor the checklist says the day can change.
  Keeping Build and Run is right. *Where:* sqlglot_composer/upgrades.py:312 (the checklist's
  words on switching); schedule/template.py:124. *The fix:* Add to the checklist's line: if your
  tables use today(), write last_day = today() in the Days cell to keep the days you had.
- **If admin/log.csv isn't in the scheduler's copy, every Scheduled run stops, and the message
  doesn't name the file.** The Upgrade works, and the run works in the user's own folder. After
  a commit and a fresh clone, the run ends with exit 1, 0 writes sent:
  "project.build_run(statements) was run outside a Scheduled run: neither your notebook's folder
  nor the folder you're working in is a Scheduled run's folder of a Project", and the fix given
  is "Make one with project.new_scheduled_run("weekly")". 9.0 knows a Project by admin/log.csv,
  which I found nowhere in the Upgrade's notes. *Where:* sqlglot_composer/project_log.py,
  enclosing_project_folder (only LOG marks a Project of 9); message at
  sqlglot_composer/schedule/logs.py:50.. *The fix:* In schedule/logs.scheduled_run_notebook,
  also accept admin/project_version.txt as the mark of a Project, and start admin/log.csv with
  its heading when it is missing. Accepting the version file alone only moves the stop:
  LoggedSend refuses at the first send without the log. At the least, name admin/log.csv in the
  refusal, and add one line to upgrade_9.0.md and CHANGES.md: commit admin/log.csv, which takes
  registry.csv's place.
- **A Scheduled run whose converted script reads ${hivevar:run_dt} stops after the Upgrade, and
  the fix it prints pins the day.** 9.0 stops at the Build cell and sends nothing: "ValueError:
  The Hive of mart_dev.day_load_team_x can't be sent to the warehouse .. Nothing sets
  ${hivevar:run_dt}, so Hive would read it as text .. Opt-out: none". table.write(execute) stops
  the same way. The Upgrade's For you to do doesn't name it, and says Build and Run can stay as
  they are. Only project.check() and one sentence in CHANGES.md mention it. The printed fix, SET
  hivevar:run_dt=... in session_settings(), makes the run pass, but is sent after the run's own
  SET: the run for 2026-09-23 wrote 2026-09-24, with no word. A run that names the table itself
  still works, as it calls the file's write() directly. *Where:*
  sqlglot_composer/saved_tables.py:1953 (_checked_write, for a run) and :595 (_send_writes),
  through check_hivevars_set at :1935. *The fix:* Smallest: let build_run(hivevars={"run_dt":
  RUN_DATE}) count for a raw ${hivevar:run_dt} too, sending its SET just before the write, and
  have the refusal print that line in place of a SET in session_settings(). Also list each
  upgraded table with an unset variable under For you to do, with that line. Tracking SETs sent
  through execute isn't needed.
- **papermill's saved output notebooks are rewritten and each adds two boxes to tick.** All 30
  are rewritten in place. The report says "9.0: 64 marks to review", and 60 of them are for
  output notebooks. In a separate run with 365 of them the checklist had 734 boxes,
  project.check() gave 734 lines, and the Upgrade took 62 s. The 4 marks that matter are lost
  among them. The daily run still works. *Where:* sqlglot_composer/upgrade_runs.py,
  rewrite_runs: every .ipynb and .py under scheduled_runs/ by rglob.. *The fix:* In
  rewrite_runs, pass over a notebook with a cell tagged injected-parameters, unless it is the
  run's own, scheduled_runs/<name>/<name>.ipynb, and count those left in one line. The finder's
  fix lacks that exception: papermill daily.ipynb daily.ipynb saves in place and puts the tag in
  the run itself, which would then keep its project.load lines and stop. With the exception,
  both cases passed when I tried it.
- A Scheduled run or a script of the user's that imports a name or module 9.0 dropped gets no
  mark, no box and no line, and stops at its import. 8.10's how-to teaches export_hive(<a
  Statement>) in "the notebook or script that calls it". With `from sqlglot_composer import
  Statement, export_hive, project, statement` in the run's setup cell, 8.10 ended with exit 0;
  the Upgrade ended with exit 0 and its usual 4 marks, none for this; the daily run then stopped
  at code cell 2 with 0 writes. `from sqlglot_composer.refusals import GuardRefused` does the
  same. project.check() says nothing of it, and nightly.py with the same import isn't marked for
  it either. Severity: does-not-run. Fix: in upgrade_runs._mark_run_code and
  upgrade_tables.marks_for_9, mark each import from sqlglot_composer of a name or module this
  Toolbox doesn't have, with its replacement from CHANGES.md. Repros: <scratch> and <scratch>
  (its second case calls export_hive in the run)
- project.build_run(..., hivevars={"run_dt": RUN_DATE}) is refused for a table holding a raw
  ${hivevar:run_dt}, with the same 'Nothing sets ${hivevar:run_dt}' as without it. The message
  never says that hivevars= was given but counts only for a value written with hivevar(...).

## The second tester's words

All 17 are real. Where a fix here differs from the first tester's above, build this one; the
Settled section stands over both, on `load`, on `drop_partitions`, and on a log that can't be written.

- **A run that writes a table and then loads one reading its newest Partition now reports the
  day before** (wrong-rows). A load read afresh where it is called, as for the catch-up loop. I
  re-ran the finder's trial of Project.load(name): same Hive and rows here. It puts a public
  name back and changes user story 55 (each load line becomes an import), so ask the user first.
  Putting the import directly above the innermost statement would fix this one but not the loop.
  At the least, leave a box on any load inside a def, loop, with or try, saying to write
  `project.table("mart_dev.latest_report").write(execute)`: I ran that in 9.0 and it gave 8.10's
  rows.
- **A hand-written catch-up loop writes the same day every time round** (wrong-rows). The best
  is a load that rereads the file at each call (Project.load, on the user's word): same Hive and
  rows in the trial. Without it, box every load inside a loop or function and give the 9.0 line
  that works today, `project.table("mart_dev.env_orders").write(execute)`: in this loop it wrote
  the right three days.
- **A run that only read an unregistered table now overwrites it, and the tables above it**
  (wrong-rows). Before admin/registry.csv is archived, read it, and for each Table folder with
  logic it doesn't list add one box: the table was never registered, 9.0 will write it in any
  run that reads it, and `leave_out=["mart_dev.shop_totals_bob"]` in build_run keeps it
  read-only. Don't put leave_out= in for the user: build_run refuses a name it wouldn't have
  added, so a wrong guess would stop the run.
- **project.load goes unseen when the notebook doesn't import project itself, and the run dies
  unmarked** (does-not-run). Project.load makes all of these run; the trial covered the class
  and %time. Without it: after the rewrite, box each call left in scheduled_runs/ named .load
  whose argument is one of the Project's tables or a variable, reading %time lines too, with
  `project.table(name).write(execute)` as the step.
- **A run whose sys.path line or try is inside the statement that loads stops at its first
  line** (does-not-run). With Project.load there is no import to place. Otherwise put the two
  import lines directly above the innermost statement holding the call, inside its def or try,
  as `rewritten_loads` in upgrade_tables.py does for a function.
- **With no write access, no Scheduled run sends anything, not even one that only reads**
  (minor). Don't warn and send anyway: that goes against the log rule. In LoggedSend, turn an
  OSError from the first log line into the refusal already written there, which says to give the
  account permission to append. Add one line to the update notes: a run now writes
  admin/log.csv, so its account must be able to write in admin/.
- **A run or a table's write() with an Admin statement is refused whole, and its box says to
  keep the cells** (does-not-run). Ask the user to let admin.drop_partitions through build_run:
  it changes no column and no Lineage, which is the refusal's stated reason, and admin/log.csv
  records the send anyway. Either way, correct the refusal's fix and box each run or write()
  that gives an Admin statement with the step that works unattended,
  `run_execute(admin.drop_partitions(...), execute)` in a cell of its own after Run. I ran that
  through the Upgrade: same Hive and rows.
- **The Project becomes two folders up from wherever the kernel is, so runs started from the
  repo's root point outside it** (minor). Two small ones. Work out the depth from the notebook's
  own path in the Project when writing the line (".." for a flat one, "../../.." for a deeper
  one). Have Project's file-writing actions refuse a folder with neither admin/log.csv nor
  admin/registry.csv. Finding the Project by walking up from the working folder would cover the
  root case too.
- **Paths a run holds as text into references/ and tables/<db>__<table>/ break with no mark**
  (minor). One plain text search over code cells and .py files, scheduled_runs/ and magics
  included, for references/, references. in quotes, and tables/<db>__<table> of the Project's
  own tables, each boxed with the new path from the plan the step already holds.
- **A one-line import of project stops the whole Upgrade with an error that names no file**
  (upgrade-stops). In `_rewrite_imports`, join the new lines with "; " when anything but spaces
  stands before the import on its line. Have `rewrite_runs` name the file and cell for any error
  met while reading a run.
- **Jupyter syntax in any cell of a run stops the whole Upgrade** (upgrade-stops). Don't stop:
  when a cell can't be read, leave it as it is and box it ('the Upgrade couldn't read this cell;
  if it calls project.load, change that by hand'). That one change covers this, the untouched
  new run and the line that starts with %. Reading x = !cmd and name? can come later. If a magic
  line becomes `pass`, do it only where a statement could start.
- **A new Scheduled run nobody filled in stops the whole Upgrade** (upgrade-stops). The same as
  for Jupyter syntax: a cell that can't be read gets a box and the Upgrade goes on. Where the
  cell still holds the Template's <...>, say that the run was never filled in and can be deleted
  or made again with project.new_scheduled_run.
- **Saved outputs of past runs are rewritten and get boxes, and one naming a table since removed
  stops the Upgrade** (upgrade-stops). The proposed test is wrong in two ways. papermill adds an
  injected-parameters cell only when parameters are passed, so a daily run with none isn't
  recognised. A user who has papermill write over its input has that cell in the live notebook,
  which would then never be upgraded. Pass over .ipynb_checkpoints, and any notebook other than
  <run>/<run>.ipynb whose notebook metadata has a papermill entry or that has an
  injected-parameters cell. For any other notebook naming a table the Project no longer has,
  leave a box in place of the stop.
- **A table name in a variable, a loop or an f-string stops the Upgrade, and the fix it gives
  sends the prod run to dev** (upgrade-stops). With Project.load the stop goes. Without it,
  change only the fix's words: in place of `run_execute(project.load(name).write(), execute)`,
  write `project.table(name).write(execute)`, which takes any name. I put that line in the 8.10
  run, upgraded, and passed DB = mart_prod: the Upgrade passed it, and 3 rows went to mart_prod
  and none to dev. It needs no dict of loads.
- **Following the "project has two meanings" fix gives a run that stops at .load, unmarked**
  (misleading). Project.load makes both versions run. Otherwise the leftover-.load box proposed
  for the unseen loads covers it; add to this refusal that inside the function the line becomes
  `proj.table(name).write(execute)`, which gave 8.10's rows when I ran it.
- **A helper .py in another encoding stops the Upgrade with an error that names no file**
  (upgrade-stops). The smallest right one is a refusal that names the file and says to save it
  as UTF-8 and take out its coding line. Reading with tokenize.detect_encoding isn't enough by
  itself: Upgrade.rewrite always writes UTF-8, so the file would then be UTF-8 under a cp1252
  coding line and its accents would come out wrong. It must be written back in the encoding it
  was read in.
- **A name 9.0 took out, or a helper named tables.py, stops a run at its import, unmarked**
  (minor). When rewriting `from sqlglot_composer import ...`, box each name public.py no longer
  has, with the replacement from the CHANGES table; the search outside scheduled_runs/ misses
  these too. For the helper, one box on `from tables import X` or `import tables` in a run whose
  folder holds tables.py: rename the helper.
- **Switching a run to the loop as its box says can move the day it writes back by one**
  (minor). The one sentence proposed, in the checklist's line on switching: if your tables use
  today(), write last_day = today() in the Days cell to keep the days you had. I ran it at 02:00
  UTC: same Hive and rows as 8.10, and the Template's Setup already imports today.

Found while refuting, and part of this ticket:

- Plain Python stops the whole Upgrade when a line starts with %, as when a value is filled in
  on the next line: `print("writing %s"` then ` % day)`. `without_magics`
  (sqlglot_composer/upgrades.py:595-601) blanks any line whose first character is % or !, taking
  the closing bracket with it, so the Upgrade says "Python stopped at line 2. '(' was never
  closed." about code that is right and ran in 8.10. It does this to helper .py files too, which
  have no magics, and to a cell with `left = (17` then ` % 5)`. Severity: upgrade-stops, and
  more likely than x = !cmd, as many people and formatters break lines this way. Fix: never
  blank lines in a .py file; in a cell, try the text as plain Python first and blank magic lines
  only if that fails, or only where a statement can start. A table's own logic cell with such a
  line upgrades fine.
- A Project whose .gitignore holds *.csv with !admin/registry.csv let through ran from a fresh
  clone in 8.10 (exit 0, 3 Statements, with no admin/sent.csv in the clone). After the Upgrade a
  Project is known by admin/log.csv, which that .gitignore drops, and registry.csv is archived,
  so no CSV is committed. Every build_run in the scheduler's clone then stops with "was run
  outside a Scheduled run", which isn't the trouble. On the user's own computer it works, so
  they find out from the scheduler. The update notes don't say that admin/log.csv must be
  committed. Severity: does-not-run. Fix: say it in the update notes and the checklist, box it
  when the Project's .gitignore would drop admin/log.csv, and have scheduled_run_notebook
  (sqlglot_composer/schedule/logs.py:32-58) say that admin/log.csv is missing when the folder is
  otherwise a Scheduled run's.
- build_run's refusal of an Admin statement gives a step that can't be done for
  admin.drop_partitions: it names the Saved table's .change(), whose changes are add_columns,
  rename, retype, add_partitions and drop_table (sqlglot_composer/saved_tables.py:729-734; the
  refusal is scheduled_runs.py:607-623). The same write() that build_run refuses is sent whole,
  its DROP PARTITION included, by project.table("mart_dev.daily_orders").write(execute). This
  holds for a run newly written in 9.0 as well as an upgraded one. Severity: misleading.
- The Upgrade writes Project("../..") into every notebook under scheduled_runs/, whatever its
  depth. For a hand-written run at scheduled_runs/flat.ipynb or
  scheduled_runs/team/deep/deep.ipynb, started from its own folder, that isn't the Project. Its
  loads still work, but project.export_project_lineage() says it wrote a page of 0 tables, into
  scheduled_runs/admin/ for the deeper one and into an admin/ outside the Project for the flat
  one, where 8.10 wrote the page for 8 tables in the Project. Exit 0 and no box. Severity:
  minor; the cause is that of the 'two folders up' finding, but with no unusual working folder.

## Done when

- Every run in the first round's folder for Scheduled runs gives, after the Upgrade, the Hive
  and the rows 8.10 gave, from a copy, started as its scheduler starts it.
- No file under `scheduled_runs/` changes but for an import from `references/`.
- `CHANGES.md`, how-to 28 and the README say it in a few words: your Scheduled runs run as they
  are; commit `admin/log.csv`.

## Files

- a new module for the older calls; `project.py`, `public.py`, `scheduled_runs.py`, `project_log.py`, `schedule/logs.py`, `upgrade_runs.py`, `saved_tables.py` (the Hivevar check)
- `upgrades.py`: the registry read in `_tables_for_9`, the checklist lines on runs
- `docs/adr/0022-*.md`, `tools/toolbox_registry.py`

## Comments

- 2026-12-25, built on `claude/t9-84-runs`. All 17 faults, and those found while refuting, were
  borne out and replayed. 73 of the 82 tests in `tests/test_older_runs.py` were seen to fail on the
  code before; the other 9 hold what was right already.
- **The design is the Settled one.** `sqlglot_composer/older_calls.py` holds the calls and
  `project.py` gives them. `load` goes through `Project.table`, so neither policy list has a new
  entry. Each function it gives reads the files again too, as a table may load another inside
  `write()`. ADR 0022 says why.
- **The Upgrade replaces one import at a time**, on its own line, and never follows a name through the
  cells. `from references import ops` becomes `ops = _project.database_tables("ops")`, whose tables
  are read when asked for, so a shared setup file, `getattr(ops, name)` and a table that can't be
  imported work as they did. Whatever goes wrong in reading a run is a box, never a stop.
- **Where this differs from the text above:**
  - A raw `${hivevar:run_dt}` in a run made before 9 is warned of, not refused, as the run's own cell
    may send its SET. The run then gives 8.10's Hive with nothing to change. In a new run it is still
    refused, and `hivevars={"run_dt": ...}` now fills it, which the refusal says.
  - `drop_partitions` and the other Admin statements go through in every run, but a new run still
    refuses `add_columns`, `change_column` and `drop_table`, which `.change()` makes and records. A
    run made before 9 sends those too.
  - A table the registry didn't list is kept read only by a line at the end of its file,
    `WRITTEN_BY_RUNS = False`, so a clone keeps it too.
  - A log that can't be written stops no send anywhere, not only in a run.
- **Found on the way, and fixed.** A Building block's `project.load(...)` was made an import too, so a
  run calling it for each day wrote one day each time: it stays now. `admin/run_tables.ipynb`, which
  8.10's how-to has a scheduler run, was archived: it stays where it calls `run_tables(execute=...)`.
  An import of a Saved table's reference now runs its logic: a box says so where that asks the
  warehouse above `connect(...)`, or where the logic couldn't be imported before.
- **Left to a box, so these runs still stop until it is done:** a path or a module name held as text
  (finding 9), a helper named `tables.py`, `import references.x` with no `as`, and
  `project.export_run_hive`. `START_FROM` given a table is refused, as before this ticket.
- **For the user to confirm:** `export_hive`, `seed_copy` and `write_table_reference` went on the
  user's word of 2026-12-23, which `tests/repo/test_toolbox_checks.py` held. By this ticket they can
  be imported again, by name alone and outside the public names: the first works on a Statement, the
  other two refuse when called. `with_result_names`, which only the Upgrade wrote, left the public names.
- Outside Files: `upgrade_tables.py` (a block's loads stay, no mark on a call 9 keeps) and one line of
  `upgrade_driver.py`, both ticket 85's; `core/refusals.py`, `core/run_values.py`, `table_logic.py`,
  the tests of the old rewriting and the pins in `tests/repo`; the README's name count; `docs/main` by its tools.
- **Joined with ticket 85 (2026-12-25).** Where a run star-imports the Toolbox below its own import
  of a name 9's star gives too, such as `days_between`, the Upgrade adds that import again under the
  star, in place of a box. That line and an import from `references/` are all it changes in a run.
- `tests/snapshot` lacks the new texts until it is written at the end. No code review or beginner
  reader has run: a builder can't start one.
