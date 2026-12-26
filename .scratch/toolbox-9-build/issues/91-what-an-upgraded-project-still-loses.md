# What an upgraded Project still loses in production

Type: task
Status: resolved
Blocked by: 82, 89
Size: L

## Question

From the second messy Upgrade round (ticket 83, 2026-12-25), on the code tickets 72 to 89 left:
what a run, a scheduler or a script still sends otherwise, or not at all.

## Settled

By the coordinator, 2026-12-25.

- What sends nothing, or something else, with nothing said comes first.
- One box covers one thing: a run or script that finds tables by the layout of `tables/` (a
  pattern, a listing, a `<db>__` prefix) gets one box that says 9's layout and that
  `<table>.original.hql` is someone else's script.
- One box lists every Table notebook that held a cell of its owner's that sends something, a
  Python step's too, with what to run in its place.
- Nothing is added to ALLOWED or AUDITED. The export carries the `.gitignore` in
  `sqlglot_composer/`.

## What was found

In the order to build them. Each was run by a tester and again by one who tried to refute it.

- **A .gitignore line such as *.xlsx or lineage/ keeps part of the 9.0 Toolbox out of the
  commit, and every scheduled run stops at its first import.** Reproduced from a clean copy with
  *.xlsx: 8.10's clone exit 0, 4 sends; 9.0's clone exit 1, 0 sends, ImportError
  'sql_builder/empty.xlsx is missing'. After the commit git status lists nothing,
  project.check() names only two open Decisions, and there is no box. In my own test lineage/,
  *.md, and schedule/ with core also stop the import. 8.10's folder holds only .py files and
  version.txt, so such lines never mattered there. The words .gitignore and 'ignored' appear
  nowhere in 9.0's how-tos or CHANGES.md. How-to 28 step 8's test, 'Done when git status lists
  nothing', passes on a broken commit. The fix the error gives, copying the folder in again,
  changes nothing. *.xlsx is a common line in a data team's repo. Running each run by hand on
  the user's own computer won't show it, as their copy is whole. It is loud, but it stops every
  run at once. *Where:* sqlglot_composer/sql_builder/checks.py:130-132 stops for any missing
  file, empty.xlsx, README.md and LICENSE included; the message is at :192. Nothing in the
  Upgrade or how-to 28 step 8 looks at .gitignore, and its test, 'git status lists nothing',
  can't show . *The fix:* Smallest fix, tested: ship a .gitignore inside sqlglot_composer/
  holding two lines, `!*` then `__pycache__/`. Git reads it after the Project's own, so each
  file comes back. With *.xlsx, lineage/, *.md and all of them together, a plain `git add -A`
  and a fresh clone then imported 9.0, no .pyc was committed, and the import check didn't mind
  the hidden file. The export must carry it. Also add to the missing-file message: 'If this is a
  clone, a line of your .gitignore may leave it out: git add -f <file>'. This is simpler than
  having the Upgrade read .gitignore files. Loosening the check to .py files alone would not
  cure lineage/.
- **A day set in a Building block (or in the logic's own constant) after project.load no longer
  reaches write(), so a catch-up writes yesterday each time.** Reproduced in the harness, and
  again in a fresh Python with nothing patched: 8.10's Hive names 2026-12-08 and then
  2026-12-09, while 9.0's names yesterday both times, with no word. The table holds 1 day in
  place of 3. In 8.10's code, run_logic drops the Project's modules before the load and leaves
  the new ones imported, so setting the block after load is the only order that works there. A
  user with a day in a block would end up with it. ADR 0022 and ticket 84 promise load 'as 8.10
  gave it'. The part that sets logic.write.__globals__['DAY'] is far-fetched, and I wouldn't
  build for it. *Where:* sqlglot_composer/older_calls.py:101 (_reading_files_afresh wraps each
  function and reads the blocks again at each call) and project.py:964-968 (files_read_afresh
  takes what load imported out of sys.modules). *The fix:* In older_calls.load, keep what the
  load imported in sys.modules once files_read_afresh ends, and hand back
  marking_what_it_gives(key, value) without _reading_files_afresh. I tried it on a scratch copy:
  the loop wrote its three days and the build_run case its day. A whole morning of the Project's
  15 runs gave the same exit codes, the same 70 Statements in the same order and the same rows
  as 9.0 now. It doesn't mend the __globals__ case, which can be left.
- **A pattern such as tables/*/*.hql now also finds each converted table's *.original.hql, so a
  run or cron job that sends every table's .hql runs other teams' scripts into their own
  tables.** Reproduced from a clean copy. 8.10 sent the 2 dev exports only. 9.0 exited 0 and
  also sent INSERT OVERWRITE fin_rpt.money_moves (twice, from sales/ and sales_dev/) and INSERT
  INTO fin_rpt.order_audit, so finance's table held 20 rows for the day, 10 different. The
  finder's run uses the narrower tables/*/*fin_rpt*.hql, so I also ran the plain tables/*/*.hql.
  In 8.10 it wrote sales_dev tables alone. (It stopped partway on a stale export, a fault of
  this Project.) In 9.0 its first four sends were mkt.channel_days, fin_rpt.money_moves,
  fin_rpt.money_report and support.ticket_sla, all other teams' tables. In 8.10 the script sat
  one level deeper, in conversion/statement.hql, where this pattern never reached it. CHANGES.md
  never names .original.hql, and its scheduler line and the .hql box speak only of paths that
  changed. This pattern hasn't changed and still matches. The user doesn't hear of it *Where:*
  sqlglot_composer/upgrade_admin.py:97 (carries conversion/statement.hql to <table>.original.hql
  beside the .hql); project_files.py:151. *The fix:* Don't rename the file: .original.hql is 9's
  own layout, read by compare, convert and check, and shown 81 times in the how-tos. Give a box
  in upgrade_runs._Boxes._moved_file_in to any text that names the tables folder (tables alone
  or as a path part) or a '<db>__' prefix of one of the Project's Databases. It should say that
  9's layout is tables/<db>/<table>.py, and that <table>.original.hql beside it is someone
  else's script, which writes their table, so a pattern must leave it out. I tried this on a
  scratch copy: it boxed this run, the glob runs of finding 2 and one harmless line of
  hql_sender. Add the same sentence to the .hql box (_say_what_moved) and to CHANGES.md's
  scheduler line, for a cron job outside the Project.
- **A run that finds its tables by their folder names (glob "sales__*", or os.listdir on
  tables/) writes nothing in 9 and exits 0, with no box.** Reproduced. 8.10 sent 10 and 2
  Statements. 9.0 sent 0 and 0, both exit 0, and 8 tables stayed a day behind, with no box for
  either run. The checklist says 'They run as they are.' I saw the same silence for
  glob('sales_dev__order*/*.hql') in a run, and for a script at the Project's top. The rule that
  each run is run once by hand doesn't catch it, as the run ends green with only 'No table to
  write.' *Where:* sqlglot_composer/upgrade_runs.py:302 (_moved_file_in looks for whole table
  names and for references/, never the tables folder or a <db>__ pattern); older_calls.py
  run_tables, "No table to write.". *The fix:* The one box of finding 1 covers it. Give the step
  too: [f"sales.{p.stem}" for p in (root / "tables/sales").glob("*.py")]. I ran that in the
  upgraded run and it wrote the same 6 tables. Don't have run_tables refuse an empty tables=:
  8.10 took tables=[] with exit 0 and carried on, so a run that has nothing to write some days
  would stop.
- A script of the Project's outside scheduled_runs/ (a cron .py at its top, or in scripts/) that
  names a file 9 moved or took out gets no box and no mark, though the same line in a Scheduled
  run does. I ran three. All exit 0 in 8.10 and exit 1 in 9.0 with FileNotFoundError: one sends
  tables/sales_dev__store_ranks/sales_dev__store_ranks.hql by path, one reads
  references/reference_sheet.csv, and one loops over admin/registry.csv. CHANGES.md says that
  outside scheduled_runs/ 'the line is marked too', and the .hql box speaks of 'a script outside
  the Project', so the user would think these were looked at. A fourth, at the Project's top,
  that globs tables/sales_dev__order_notes* wrote its table in 8.10, and in 9.0 exits 0 having
  sent nothing. Cause: upgrades._mark_code_for_8 uses upgrade_tables.marks_for_9, which reads
  imports and calls but no text, while upgrade_runs._Boxes._moved_file_in reads the text of runs
  alone. Fix: put the texts of those files through _moved_file_in too.
- **A notebook the scheduler runs, admin/run_tables.ipynb with a loop of its own or a Table
  notebook that sends its write(), goes to admin/removed/ with no box.** Reproduced: both
  notebooks exit 0 with 4 sends in 8.10, and FileNotFoundError with 0 sends after the Upgrade.
  For you to do lists only 2 Decisions. The one trace is a line among about 35 'archived ...,
  which this version no longer has' lines. CHANGES.md says admin/run_tables.ipynb stays if it
  holds project.run_tables(execute=execute), and says nothing for one that writes another way. A
  stronger case than the finder's: 8.10's own how-to has a Python step's Table notebook save its
  rows with the team's own call in cell 3, and says to run that notebook 'on each day its rows
  should change'. I built one. The Upgrade archives it with no box, tables/mart_dev/run_speed.py
  holds no save, and nothing writes that table any more. The check_references part is weaker:
  the how-to says to check on a schedule, not that a scheduler runs the notebook, and it writes
  no rows. *Where:* sqlglot_composer/upgrades.py:2020 (_writes_the_tables) knows only a
  run_tables call with a literal execute= keyword, and :2063-2072 (_files_to_retire) asks it of
  admin/run_tables.ipynb alone. :1984-1991 (_say_what_moved) lists only .hql and .hivevars
  paths.. *The fix:* In upgrades._writes_the_tables, count run_execute(...) and execute(...) as
  well as run_tables(...), and keep admin/run_tables.ipynb when it has one. For a Table
  notebook, compare its code cells with the Template's. Where a cell other than # logic calls
  execute or run_execute, or isn't one the Template wrote, add a box naming the notebook, its
  archived path and the cell: 'this cell of yours isn't in 9; if you or a scheduler run it, put
  it in a Scheduled run, or use project.table(...).write(execute)'.
- **A Table notebook the scheduler runs by its path, with its owner's cell that sends write(),
  is archived with no box.** Reproduced: exit 0 with 2 sent in 8.10, no such file in 9.0. The
  only trace is one 'archived ...' line under Done for you. A cell calling
  project.run_tables(tables=[...], execute=execute) in a Table notebook gets no box either.
  CHANGES.md and the how-to name schedulers only for Scheduled runs and a table's .hql, and the
  file table says only that the notebook's other cells are now the workbench. It fails loudly,
  but the table isn't written that morning. A cell under the last one that sends write() is what
  a hurried owner adds, as 8.10's Template has preview and no write cell. *Where:*
  sqlglot_composer/upgrades.py:2069-2072 (_files_to_retire asks _writes_the_tables of RUN_TABLES
  alone). *The fix:* One box, not one a notebook, listing each Table notebook with a cell of its
  owner's that sends write() or calls run_tables(execute=...). Leave out those that only send
  create(), or dozens will be named. Say that a scheduler running one of these by its path finds
  nothing there, and give what to run in its place:
  project.table("sales_dev.customer_latest").write(execute), which I ran in 9.0 and which sent
  the write, or a Scheduled run. Name Table notebooks in CHANGES.md's scheduler line too.
- A Python step's Table notebook, filled in as 8.10's own how-to shows, loses the cell that
  saves its rows, with no box (does-not-run). 8.10's how-to puts 'pull the rows, change them in
  pandas, and save them with your own call' in cell 3 and says to run that notebook 'on each day
  its rows should change'. After the Upgrade the notebook is in admin/removed/,
  tables/mart_dev/run_speed.py holds only create, rows, preview and write (the declaration), and
  For you to do doesn't mention it. A scheduler or person running the old path finds no file,
  and in 9 write(execute) passes over a Python step, as 9.0's how-to says.
- **A job that only reads a table now runs that table's logic too, so it needs that logic's
  libraries, environment and rights to the warehouse.** Reproduced:
  project.load('mart_dev.job_marks').write() goes from 3 sends to ModuleNotFoundError, a run
  that only counts job_days' rows goes from exit 0 to exit 1, and the restricted account fails
  on SHOW PARTITIONS ops.job_events. No box, and the checklist says the runs 'run as they are'.
  As the finder tells it, it is narrow: it needs a separate container or account per job, and
  build_run failed on that input in 8.10 too. But the same cause has a far more ordinary form,
  which I ran. job_days asks the warehouse at the top of its logic. A run imports its reader,
  job_marks, among its imports above connect(...). 8.10: exit 0, 1 send. 9.0: exit 1, 'No
  connection: call connect(...) first', 0 sends, no box. The run beside it that imports job_days
  itself in the same place does get the box 'Move this line below the line that calls
  connect(...)'. So the Upgrade knows this fault and misses it one t *Where:* The Upgrade puts a
  table's columns and its logic in one file, and readers import that file.
  sqlglot_composer/upgrade_runs.py:362-381 (_why_it_may_stop) boxes only a run's own direct
  import of a table that asks the warehouse or was already broken, not project.l. *The fix:* In
  upgrade_runs._why_it_may_stop, follow the tables a table's file imports, at any depth, when
  asking _asks_the_warehouse and moved.broken, so a run importing job_marks gets the box
  job_days' own import gets, naming job_days. For libraries and rights, one sentence in
  CHANGES.md and in the checklist's Scheduled runs part is enough: 'A run that imports a table
  now runs the top of that table's file, and of each table it reads, so it needs the libraries,
  settings and rights those lines use.' A box for each third-party import is more than this
  needs.
- A run that imports, above connect(...), a table that only READS a table asking the warehouse
  at its top now stops, with no box (does-not-run). Ran it: job_days has LATEST =
  latest_partition(job_events.dt, query=query) at the top of its logic; job_marks reads
  job_days; the run has `from references.mart_dev__job_marks import job_marks` among its
  imports, then connect(conn). 8.10: exit 0, 1 send. 9.0: exit 1, 0 sends, 'No connection: call
  connect(...) first'. The same run importing job_days directly does get a box, 'Move this line
  below the line that calls connect(...)'. Cause: upgrade_runs._why_it_may_stop looks only at
  the file the run imports, not at the tables that file imports.
- **9.0's folder in a Project not upgraded yet: the scheduler's run_tables writes nothing and
  ends as a success.** Reproduced: admin/run_tables.ipynb and a cron script calling
  project.run_tables(execute=execute) go from exit 0 with 4 sends to exit 0 with 0 sends, 'No
  table to write.' In the same state build_run, load and run_tables(tables=[...]) all stop with
  exit 1, so this one call is the exception. The documented order avoids it: CHANGES.md and
  how-to 28 say to pause the scheduler before deleting the old folder and to start it only once
  the upgraded Project is committed. The import also warns, naming project.upgrade(). So it is
  unlikely. But the warning says runs 'may fail', and this one reports success with nothing
  written, which a scheduler can't see. A Project whose Upgrade stopped, with the new folder
  already committed, is in this state. *Where:* sqlglot_composer/older_calls.py:56-62
  (_project_here) accepts a Project that still has admin/registry.csv. _logics_to_write (:204)
  then finds no tables/<db>/*.py, and run_tables returns 'No table to write.' at :189.. *The
  fix:* In older_calls._project_here, refuse when the Project's version is before 9, in the
  words project.check() already prints (last written by Toolbox 8.10, run project.upgrade()).
  That also mends the misleading refusal the other calls give there. Also have
  run_tables(execute=...) refuse when it finds no table to write.
- In a Project with 9.0's folder but not yet upgraded, project.load, project.build_run and
  run_tables(tables=[...]) refuse with the wrong reason (misleading): 'The Project has no table
  mart_dev.job_days: there is no tables/mart_dev/job_days.py. Usual fix: Check the name, or add
  the table's file'. The name is right and adding the file by hand is the wrong step. Only the
  import's separate warning names project.upgrade(). A refusal in older_calls._project_here for
  a Project before 9 mends this and finding 2 together.

## Done when

- Each has a test that failed first, on a small Project in 8.10's layout, or on a clone of an
  upgraded one.
- Each step a box or a refusal gives has a test that does it as printed.
- A run that works with no box today gets none it doesn't need: read each box you add against
  the Example projects and the tests' Projects.
- The change notes, the checklist and the how-tos say the same.

## Files

- `sqlglot_composer/upgrades.py`, `upgrade_tables.py`, `upgrade_runs.py`, `older_calls.py`, `project_log.py`
- `sqlglot_composer/.gitignore` (new), `sqlglot_composer/checks.py`, `tools/export_clean.py`, `tools/toolbox_registry.py`
- `CHANGES.md`, `worked_examples/how_to/28_*.py`: the words on schedulers
- Added by the coordinator, 2026-12-25: `sqlglot_composer/sql_builder/checks.py`, where the check of the
  folder's files and its message are (`sqlglot_composer/checks.py` doesn't exist)

## Comments

- 2026-12-25, tests phase. 53 tests fail, each on its own assertion for the missing behaviour (nearly every test of `tests/test_older_runs.py` ends in a snapshot error too, as before this ticket). In `tests/test_older_runs.py` (41, the sections marked "ticket 91"), small Projects in 8.10's layout, upgraded with
  `Project.upgrade()`, their runs run as a scheduler runs them; in `tests/repo/test_export_clean.py` (4), a fresh clone of a repository that holds the exported folder; `tests/test_import_self_check.py` (1), the import's own message;
  and `tests/test_docs_on_9.py` (7), the words. Each step a box or refusal gives is done as printed: the list of `tables/<db>/*.py`, `project.table(...).write(execute)`, a Python step's cell in a Scheduled run, the
  import moved below `connect(...)`, `project.upgrade()`, `git add -f`. The parts after each test's first failing line were tried apart from it and work.
  - Eleven new tests pass now and hold what must stay: no box for a word, SQL or a docstring; no mark in a table's file for `location="/data/mart__daily"` or an answer `"tables"`; no box for a reader of a table that asks the
    warehouse only inside `write()`; `project.check()` before the Upgrade; a copy of the folder without its hidden file. `tests/test_to_9_accepted.py` holds that no run or Table notebook of the frozen Projects gets a box.
  - The day set in a block, the runs that find tables by `mart__*`, and `run_tables(tables=[])` were run on 8.10's own code (`c40a01e6`): it sent what the tests ask for.
  - Changed: `test_the_export_ships_what_dev_committed_not_ignored_leftovers` leaves its file in `copilot/`, as the `!*` of the folder's own `.gitignore` ends dev's `*.log` in the Toolbox's folder.
  - For the builder: the file to change is `sqlglot_composer/sql_builder/checks.py`; there is no `sqlglot_composer/checks.py`. It passes over hidden names in the folder, so a `.gitignore` listed in version.txt counts as missing.
    `upgrade.asks_on_import` names the tables that did ask as they were imported; following each import of `warehouse` would box runs that need none.
  - **Found, and worse than the ticket says:** in a Project not upgraded yet, a `build_run` whose query reads a table by its Table reference doesn't stop. It sends the query without the table's own write. A test holds it.
  - **Not settled, so in no test:** `project.load("mart.reader")` above `connect(...)`, where mart.reader reads a table that asks the warehouse as it is imported. 8.10 sent its write; 9 stops with "No connection", with no box.
- Coordinator, 2026-12-25: `sqlglot_composer/sql_builder/checks.py` is in Files now.
- 2026-12-25, implement phase. Every test of the tests phase passes, but for snapshot errors, which the whole-suite phase writes. Built as Settled says, with these choices the ticket left open:
  - **Box and mark on the layout:** one a file, at the first line that names `tables` alone, a pattern in it, or a `<db>__` prefix; none on a line that already has a moved file's box, for a URL, or for the key `"tables"`, as in `{"tables": [...]}`. A
    table's own file is never read for it. In a script it is a mark, and in a `%%` cell of another language a box, as a `#` line there may be no comment.
  - **Table notebooks:** a cell counts when it calls `run_execute` or `execute` on anything but `create()`, or `run_tables(execute=...)`; for a Python step, when it gives the changed rows to a call of the user's own. The box also gives the import the cell needs in a Scheduled run.
  - **Reads that ask:** the box follows Building blocks as well as tables, so an import of a block that reads such a table gets it too.
  - **Before the Upgrade:** `build_run` refuses too, not only the calls that go through `_project_here`; `project.check()` doesn't. An Upgrade at work still runs the new files, as the registry is gone by then.
  - **`.gitignore`:** `sql_builder/checks.py` passes over it, listed or not. It has a comment above its two lines.
  - `load` keeps in place a Building block that calls it at its own top, whose import stops with a KeyError otherwise: an existing test holds it.
  - Three tests added to `tests/test_older_runs.py`: a block that reads a table that asks, a block's day at each load, and a notebook's cell run below what its box says it needs. The test of the run_tables refusal now checks `git add -f tables` too.
  - `test_every_name_a_how_to_uses_exists` failed on how-to 28 before this phase, on `convert` in backticks. The backticks are gone.
  - **Left as it was, for the coordinator:** `project.load("mart.reader")` above `connect(...)`, where mart.reader reads a table that asks as it is imported, still stops with no box. `_why_what_it_reads_may_stop` could take it in a few lines.
  - Outside Files: `docs/main/how_to.html`, written again by `tools/how_to_page.py`. The import check is `sqlglot_composer/sql_builder/checks.py`, which Files gives as `sqlglot_composer/checks.py`.
- 2026-12-25, review fixes. Every finding of the two reviews is fixed but for these:
  - **Declined, `moved.broken` isn't followed through what a file imports:** no run can be left with such an import. Where a table or a Building block that worked reads a table that was broken before, the Upgrade stops, names the
    broken file and leaves the Project as it was. Tried through a table, a block, two blocks and a file of the user's in `references/`; a new test holds the first two, and the docstring of `_why_what_it_reads_may_stop` says it.
  - **Left, as it is outside Files:** `_file_of` in `lineage/lineage_state.py`, a second way to a table's path. `upgrade_runs.py` now uses `project.table_file_path`.
  - **`table.write(execute)` is offered only where every sending cell of the notebook gives that table's `write()` alone**, or `run_tables` of that table alone. Any other cell gets the Scheduled run, where the tests run each as its box says.
  - **Found on the way, and built:** a cell that sets one of the logic's values, such as `DAY = "2026-09-20"` above `run_execute(write(), execute)`, wrote the logic's own day once it was moved to a Scheduled run as the box said. The
    box now gives `import tables.mart.daily as logic` and `logic.DAY = ...` for it.
  - Outside Files: `docs/main/how_to.html`, written again by `tools/how_to_page.py`.
- 2026-12-25, finish. The two reviews' findings are answered above: all fixed but one declined and one left as it is outside Files.
  - **One failure found and mended here:** `tests/repo/test_calls_named.py` refused how-to 28's `project.run_tables(execute=execute)`, words the review fixes had added, as no how-to may show a call 9 keeps only for older runs. The how-to now says "a run
    that writes every table stops where it finds no table to write". This ticket's own test in `tests/test_docs_on_9.py` asks both pages for the words after "stops" alone; `CHANGES.md` still names the call.
  - Outside Files: `docs/main/how_to.html`, written again by `tools/how_to_page.py`.

## Answer

An upgraded Project's runs, scripts and schedulers send what they sent in 8.10, or stop, or have a box that says what to change.

1. **The Toolbox's folder in a commit.** `sqlglot_composer/.gitignore` brings back each file a line of the user's own leaves out, and the export carries it. The import's message for a missing file gives `git add -f` with the file's path.
2. **A day set after `project.load`** in a Building block, or in the logic, reaches `write()` again, so a catch-up writes each of its days.
3. **Finding tables by the old layout.** A run or script that names `tables/` alone, a pattern in it or a `<db>__` prefix gets one box a file, or one mark in a script. It gives 9's layout and the line that lists the tables, and says to leave
   `<table>.original.hql` out. The box of moved `.hql` files says that last part too.
4. **Scripts outside `scheduled_runs/`** that name a file 9 moved or took out are marked, as a run's lines are.
5. **Table notebooks.** One box lists each that had a cell of its owner's that sends or saves something, a Python step's too, with what to run in its place. `admin/run_tables.ipynb` stays where it sends with `run_execute` or `execute`.
6. **An import above `connect(...)`** gets its box where the table or Building block only reads, at any depth, a table that asks the warehouse as it is imported.
7. **Before the Upgrade,** `project.load`, `build_run`, `run_tables` and the other calls a run makes stop and name `project.upgrade()`. `project.check()` still works there. `run_tables(execute=...)` stops where it finds no table, and `tables=[]`
   still goes on.

Nothing was added to `ALLOWED` or `AUDITED`.

Done when, each on sqlglot 30.23.0:

- **A test that failed first for each:** holds, in `tests/test_older_runs.py`, `tests/repo/test_export_clean.py`, `tests/test_import_self_check.py` and `tests/test_docs_on_9.py`.
- **Each step a box or a refusal gives, done as printed in a test:** holds.
- **No box for a run that works with none:** holds. `tests/test_to_9_accepted.py` reads the frozen Example projects for it, and `tests/test_older_runs.py` its own Projects.
- **The change notes, the checklist and the how-tos say the same:** holds.

The ticket stays open for these:

- **The whole suite hasn't run,** at the pin or at the newest sqlglot. It runs once, after this wave is merged, and writes `tests/snapshot/known.txt` and `known-30.34.0.txt`. The finish ran `tests/repo`, the tests that read the how-tos, and
  each `test_upgrade*`, `test_older*` and `test_to_9*` file at the pin: no test fails, and 596 end in the snapshot's "doesn't know" alone.
- **One run still stops with no box:** `project.load("mart.reader")` above `connect(...)`, where mart.reader reads a table that asks the warehouse as it is imported. 8.10 sent its write; 9 stops with "No connection". No finding named it, so it
  was left. `_why_what_it_reads_may_stop` in `upgrade_runs.py` could take it in a few lines.
- **No beginner reader has run,** though the checklist has new boxes, two refusals and the import's message have new words, and how-to 28 has new steps.
