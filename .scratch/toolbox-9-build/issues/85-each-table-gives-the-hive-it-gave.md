# The Upgrade proves each table gives the Hive it gave

Type: task
Status: resolved
Blocked by: 72
Size: L

## Question

The first messy round (ticket 82) found tables that the Upgrade finishes and that then write
other rows, or stop the next morning, with nothing said. Each has its own cause; one check would
have caught them all.

## Settled

By the coordinator, 2026-12-25.

- **The net.** The Upgrade builds each Saved table's create(), session settings and every
  write() twice: as 8.10 held it, its Table references and its logic cell each in its own
  namespace, and from the new file, as a new process would see it. Hive that differs, or that
  built and no longer does, stops the Upgrade, names the table and shows the first line that
  differs, and everything is put back. Values that move of themselves are held still (stand-ins
  for Run values, one day for today()); a table whose two old builds differ is said not to be
  compared.
- A name 9 took out of the Toolbox never counts as broken before the Upgrade.
- **Then each cause,** so the net seldom has to stop anyone: the order of imports and constants,
  star imports, the setup cell, SEED, line ends. The verifier's fix is the one to build where it
  differs from the finder's: several were tried on copies.
- The two frozen 8.10 Example projects come out as they do now, but for blank lines.

## What was found

Each run by a tester on a messy Project made with 8.10 itself, and run again by a second who tried to refute it, but where it says otherwise.

- **An import that stands below a constant of the same name is moved above it, so the old
  constant wins and other rows are written.** The Upgrade succeeds with only the two usual Build
  and Run marks. tables/mart/job_day.py has the import at the top and FIRST_DAY = "2026-09-20"
  below it, so write() sends job_events.dt >= '2026-09-20' and the rows differ. project.check()
  says nothing. The same happens in a Table reference: OPEN went from '2026-09-23' to
  '2026-09-01'. *Where:* sqlglot_composer/upgrade_tables.py:615 (_imports_first moves every
  top-level import above every other statement). *The fix:* As proposed. I tried it on a copy:
  hoist only the imports that open the reference and those that open the # logic cell, plus any
  from __future__, and leave the rest where they stand. Both cases then give the same Hive and
  rows. The frozen 8.10 Example projects come out the same but for one blank line. The logic's
  opening imports must still go above the Table line: a star import left below it would replace
  a table named as a Toolbox function. This fix does nothing for the next three findings. I also
  tried the net over the 12 Saved tables of the frozen 8.10 starter and intermediate Projects:
  every write() had the same Hive before and after, so no false alarm. The net should: - compare
  create() and session_settings() as well as write(); - pass over a table whose 'before' build
  uses the closed warehouse, or gives different Hive when built twice; - give the 'before' build
  a stand-in project.load.
- **A value from a trial cell above # logic is copied into the table's file and replaces the one
  the logic star-imports.** The Upgrade succeeds. The file holds from building_blocks.dates
  import * and, below it, FIRST_DAY = "2026-09-24" # trying one day, so write() sends dt >=
  '2026-09-24' and the rows differ. check() says nothing. With the same trial cell below #
  logic, the Upgrade stops: "The logic uses FIRST_DAY. Give FIRST_DAY its final value in one
  definition before the # logic cell." *Where:* sqlglot_composer/upgrade_tables.py:259
  (_needed_helpers counts a name a star import gives as undefined, so it looks for it in the
  other cells). *The fix:* As proposed: a name a star import gives is not a needed helper. The
  surest source is the namespace _tables_broken_before_9 already makes by running the logic cell
  alone. Any name in it was given in 8.10, so it is never looked for in other cells. That also
  covers a block that star-imports another block, which reading the text would miss.
- **A constant or Alias in a table's own reference replaces the same name the logic
  star-imports.** The two are now one file, and the reference's line runs after the star import:
  write() sends dt >= '2026-01-01', with nothing said by the Upgrade or check(). With the Alias
  named sum_of, the daily run stops, 0 sent: "TypeError: 'Column' object is not callable".
  *Where:* sqlglot_composer/upgrade_tables.py:705 (_check_one_meaning leaves out "*"). *The
  fix:* As proposed, in _check_one_meaning, whose message already gives a step that works. Limit
  it to names the logic reads. The Toolbox's star import gives 128 names, so an Alias that
  shares one the logic never uses must not stop the Upgrade. Table imported from
  sqlglot_composer in both files must count as one meaning.
- **9.0's from sqlglot_composer import * gives new names, such as days_between and run_log, that
  replace the user's own imported above it.** 9.0's own days_between includes the last day and
  wins: dt IN ('2026-09-22', '2026-09-23', '2026-09-24'). Other rows are written, and neither
  the Upgrade nor check() says so. A source table ops.run_log imported above the star stops the
  daily run, 0 sent: "AttributeError: 'function' object has no attribute 'job_id'". The new
  names are Project, SavedTable, SQLBuilder, as_day, as_of, check_columns, days_between,
  earliest_partition, run_log, script_tag_answers, script_tag_function, today_in and
  with_result_names. *Where:* sqlglot_composer/public.py:199 and :274 (new names in the star
  import), with no check for them in sqlglot_composer/upgrade_tables.py. *The fix:* Don't move
  the star import up: names the 8.10 star already gave, such as today, would then lose to the
  user's import where before they won. Leave it where it is, and just below it import again only
  the clashing name, such as from building_blocks.dates import days_between. Do it wherever the
  star import is used: tables, Building blocks and Scheduled runs.
- **A Building block of shared imports loses from references import mart, ops, so each table
  that star-imports it fails the next morning.** The Upgrade removes the line from common.py and
  succeeds: "9.0: 2 marks to review", both the optional Build and Run ones. The daily run exits
  1 with 0 sent: "NameError: name 'mart' is not defined". In upgrade_9.0.md the only sign is
  under Done for you: "Not recorded, its rows from before kept: mart.job_day: name 'mart' is not
  defined". project.check() does name it. *Where:* sqlglot_composer/upgrade_tables.py:500
  (rewrite_reference_imports, through _rewrite_database_import at 409, drops a Database import
  whose uses are in other files) and sqlglot_composer/upgrade_driver.py:257 (the check after
  only imports each file and never builds write()). *The fix:* Refuse, naming the block and each
  file that uses the name through it. Give this step: write from references import mart, ops in
  those logic cells. I tried it: the Upgrade then finishes with the same Hive and rows. Give the
  same step in the loop refusal when the import is a block's top-level one. And a table whose
  write() built before and no longer does must stop the Upgrade.
- **A sys.path line above an import ends up below it, and the Upgrade's own check passes because
  its process already holds that module.** The Upgrade succeeds with nothing said. In the new
  file the import stands above the sys.path line. The daily run, in a process of its own, exits
  1 with 0 sent: "ModuleNotFoundError: No module named 'minutes'". Every table that reads this
  one fails too. check() names it, if run in a fresh kernel. *Where:*
  sqlglot_composer/upgrade_tables.py:615 (_imports_first) and
  sqlglot_composer/upgrade_driver.py:211 (_tables_broken_before_9 runs the old logic in the same
  process, leaving its sys.path entries and imported modules for the check at 257). *The fix:*
  The import-order fix cures the logic case; I tried it, same Hive and rows. It doesn't cure the
  reference case. For that, the check must see what a new process sees. After
  _tables_broken_before_9, put sys.path back and drop from sys.modules only the modules it
  loaded from the Project or from folders it added to sys.path. Don't restore all of
  sys.modules, as some compiled libraries can't be loaded twice. The Upgrade then refuses and
  names the file, as it already does for a reference that opens a file by its __file__ path.
- **Logic that reads the SEED of its own reference loses it.** The Upgrade deletes the SEED line
  and leaves its use. The daily run exits 1 with 0 sent: "NameError: name 'SEED' is not
  defined". The checklist has it only as "Not recorded" under Done for you; check() names it.
  *Where:* sqlglot_composer/upgrade_tables.py:602 (_table_edits). *The fix:* Keep the SEED line
  as a plain constant when anything else in the merged file reads it; nothing in 9.0 gives that
  name a meaning. That alone doesn't mend a table with the old seed(): take out that function
  with its imports too, as 9 has no Seed. The original stays in admin/removed/.
- **The setup cell's conn = my_api.connect() is copied into a table's file, so a connection
  opens at each import, even during the Upgrade.** tables/mart/job_day.py holds import my_api
  and conn = my_api.connect() at its top. project.upgrade(), which "sends nothing to the
  warehouse", called it 6 times, the daily run twice and project.check() once. The rows are the
  same, but a connect() that asks for a password would wait in an unattended run. *Where:*
  sqlglot_composer/upgrade_tables.py:259 (_needed_helpers copies an assignment that is a call,
  from the setup cell too). *The fix:* Copy only imports from the setup cell, the one that calls
  connect(...). Leave the name undefined, as 8.10's load did, and mark the function that uses
  it. Don't stop copying every assignment whose value calls something: that would drop a helper
  such as FIRST_DAY = today() kept in another cell above the logic, which the Upgrade copies
  today.
- **The Upgrade says a table "didn't work before the Upgrade either" when it did, and goes on.**
  "mart.team_day didn't work before the Upgrade either, so it is yours to fix.
  tables/mart/team_day.py: AttributeError: module 'sqlglot_composer.project' has no attribute
  'load'". The Upgrade finishes and the daily run exits 1 with 0 sent. The line is marked, but
  the mark's example is the table's own file: `import tables.mart.team_day as team_day`.
  *Where:* sqlglot_composer/upgrade_driver.py:211 (_tables_broken_before_9 runs 8.10's logic on
  9.0's Toolbox, which has no project.load) and :291 (the message). *The fix:* As proposed: give
  the 'before' run a stand-in project.load. When it fails because sqlglot_composer lacks a name
  or module, treat that as the Upgrade's doing and refuse, naming the line and what to write.
  Following load = project.load in table files is a nicety, not needed.
- **CRLF inside a logic cell, or a pasted line separator in a helper cell, stops the Upgrade
  with a syntax error in code that is right.** CRLF: "tables/mart/job_day.py: SyntaxError:
  invalid syntax (job_day.py, line 34)", in a file the Upgrade has taken out again, and with
  nothing wrong to find in the notebook. U+2028: a bare "IndentationError: expected an indented
  block after function definition on line 2", naming no file. CRLF without a backslash gets
  through, with blank lines added inside Hive in triple quotes. *Where:*
  sqlglot_composer/upgrades.py:150 (Upgrade.add writes in text mode, so \r\n becomes \r\r\n on
  Windows) and sqlglot_composer/upgrade_tables.py:236 (_other_definitions uses str.splitlines,
  which also splits at U+2028). *The fix:* Do the CRLF half: turn \r\n into \n as notebook_logic
  reads each cell. Leave U+2028, unless _other_definitions is being edited anyway, where
  splitting on \n is a one-word change.
- **A table 9.0 itself breaks is reported as "didn't work before the Upgrade either", the
  Upgrade finishes, and the next Scheduled run stops.** project.upgrade() ends with exit 0 and
  prints: "mart_dev.team_day didn't work before the Upgrade either, so it is yours to fix.
  tables/mart_dev/team_day.py: ImportError: cannot import name 'export_hive' from
  'sqlglot_composer'". It worked that morning. For you to do doesn't list it. The daily
  Scheduled run then stops at code cell 3 with that ImportError, 0 writes sent. When another
  table imports the broken one's reference, the Upgrade does refuse, rightly; a table nothing
  else reads gets through. *Where:* sqlglot_composer/upgrade_driver.py:211
  (_tables_broken_before_9) runs the old logic with the 9.0 Toolbox already in place, so
  whatever 9.0 dropped counts as broken before; _broken_table_lines_or_refuse then lets it
  through.. *The fix:* In upgrade_driver._tables_broken_before_9, don't add a table whose error
  is an ImportError with (error.name or "").split(".")[0] == "sqlglot_composer". I tried this in
  a copy: the pasted case is then refused with the existing "worked before can't be imported"
  message, and the Project is put back. The helper-import fix under missed is needed too, or
  that refusal sends the user to a line in the setup cell that 8.10 wrote.
- **A Building block that imports the team's own function from warehouse.py is reported as
  broken before the Upgrade.** The Upgrade prints, and writes under Done for you:
  "mart_dev.daily_job_runs didn't work before the Upgrade either, so it is yours to fix.
  building_blocks/run_days.py: ImportError: cannot import name 'log_rows' from 'warehouse'
  (unknown location)", and the same for team_day. Both worked before, and the daily run works
  after with the same writes. The user is sent to mend code that is right, and those tables
  weren't checked. *Where:* sqlglot_composer/running.py:877 (_UPGRADE_WAREHOUSE): the stand-in
  module has only connect, query and execute.. *The fix:* Give running._UPGRADE_WAREHOUSE each
  other top-level name of the Project's warehouse.py, read from its text: _refuse_upgrade_send
  for a function, the value itself for a plain constant. I tried a module __getattr__ that gives
  _refuse_upgrade_send for any name: the refusal above went away, and a block that calls
  settings() as it is imported got the existing "wasn't checked, since importing it uses the
  warehouse" line.
- Does not run: a table that 8.4 to 8.9's convert made from a script that reads its own table
  can't be imported in 9.0. Its logic holds `from sqlglot_composer import UncheckedStatement,
  seed_copy`, SEED imported from its own reference, and a seed(). 8.10 kept these (README: "each
  seed() and SEED is kept"), but 9.0 has no seed_copy. If no other table reads it, the Upgrade
  finishes, says it "didn't work before the Upgrade either", and the daily run exits 1 with 0
  sent. If another table reads it, the whole Upgrade stops with a bare ImportError and no step.
  Taking out seed(), its import and SEED first makes both the Upgrade and the run pass. Fix: the
  Upgrade takes that function and its imports out itself, keeping the original in
  admin/removed/. I added the text by hand, as 8.9's converting.py (with_seed) writes it; I
  didn't carry a real 8.9 Project through.
- Wrong rows: `from references.mart__job_day import *` in another table's logic becomes `from
  tables.mart.job_day import *`, which now also gives that table's constants and functions. In
  8.10 the reference gave only the table, its Aliases, KIND and WRITE. Two cases ran. In
  team_day, FIRST_DAY star-imported from a shared block above that line changed from
  '2026-09-23' to job_day's '2026-09-20': other rows were written and nothing was said.
  owner_now, which has no session_settings(), took job_day's and now sends two SET lines more.
  Fix: write out the names the reference defines, without KIND, WRITE and SEED, as
  reference_tree already does for a Database's star import.
- Does not run: a dict of the user's own named TAGS in the logic, such as TAGS = {"owner": None,
  "tier": "gold"}, is taken for Script tags. The Upgrade succeeds, writes OWNER = None as a
  Decision, and the daily run exits 1 with 0 sent: "can't be sent to the warehouse ... for the
  Script tag <PARM=\"owner\"/>". A list named TAGS stops the Upgrade with "Write TAGS as a
  dictionary with a line for each Script tag". 8.10 ran both. The first finder's log
  tags_dict.log shows it, but it wasn't reported. Fix: in _table_edits, treat only the
  reference's TAGS as Script tags, as 8.x wrote them there.
- Does not run: a logic cell that imports from one of 8.10's own modules, such as `from
  sqlglot_composer.conditions import at_least`, as an editor's auto-import may write, breaks,
  because those modules moved in 9.0. The Upgrade finishes and says the table "didn't work
  before the Upgrade either"; the daily run exits 1 with 0 sent. 8.10's docs never taught this
  form, so it is less likely than the others. Fix: rewrite an import from an 8.x module to `from
  sqlglot_composer import ...` where 9.0 still gives the name, and refuse by name otherwise.
- The Upgrade itself writes 8.10's dropped export_hive into a table's file. If any function in
  the # logic cell uses a name from the setup cell 8.10 wrote, such as `def look():
  show_hive([create(), write()])`, _needed_helpers copies that cell's whole import line, `from
  sqlglot_composer import export_hive, export_lineage, project, run_query, show_hive`, into
  tables/<db>/<table>.py. On 8.10 the notebook and the daily run ended with exit 0. The Upgrade
  ends with exit 0, says the table "didn't work before the Upgrade either", and the daily run
  then stops with ImportError. Severity: does-not-run. Fix, tried and working: in
  upgrade_tables._other_definitions, make one definition per imported name, so only show_hive is
  carried.
- A clean Upgrade from 8.10, with no mess at all, prints a RunValueWarning for each Run value
  that reads the warehouse, such as latest_partition(ops.job_runs.dt, query): "run_day() raised
  ValueError ... Usual fix: Fix building_blocks.run_days.run_day, or what it reads". The
  function is right, and the daily run works after. The same text says the Upgrade uses a
  stand-in without calling lookup(), yet it was called. I didn't trace which step calls it; the
  8.11 to 8.13 steps' Lineage state recording is the likely place. Severity: misleading. Fix:
  build those Statements within stand_ins(), as check() does in 9.

## Done when

- Every script of the first round's folder for tables passes from a clean copy: the same Hive
  and rows, or a refusal that names the table and the step, and the step works.
- A test puts a fault of a kind nobody listed into the merge (a constant dropped, two lines
  swapped) and the net stops the Upgrade.

## Files

- `upgrade_tables.py`, `upgrade_driver.py`, `running.py`

## Comments

### Built (2026-12-25)

**The net** is `upgrade_proof.py`, a new file, called by `upgrade_driver.py`. Before any step runs,
each table's Table reference and logic cell run as 8.x ran them, and once the new files are written
each is imported, one table at a time, as a new process would find it: Python's path, the working
folder, the environment, the Load limit and the modules loaded from the Project all start afresh. The
Hive of `create()`, `session_settings()` and `write()` must be the same.

Where it does more than Settled asks, or otherwise:

- **It compares the value of each name too**, those the logic reads and those another file may import.
  A `totals()` a Scheduled run sends, or a Run value's function, is never called by an Upgrade, so its
  Hive alone would not show a constant that changed.
- **The old files run with 8.x's names**: its star import without the names since added, a stand-in for
  each name 9 took out, `project.load`, and the files 9 moved. Otherwise both builds would be wrong
  alike.
- **A value that moves** is told apart only once something differs: the files are put back, the old ones
  are built again, and what they give otherwise by themselves is left out and said. Two builds in a row
  at the start would give the same time in seconds, and stop a good Project each time.
- **Building blocks are compared too.** One that no longer imports stops the Upgrade where other code
  names it, and is a line in the checklist where none does.

The causes, where the answer differs from the ticket's:

- **A block that hands on `from references import mart, ops`** is not refused: each table that reads
  one through it gets the import itself, and the net proves it. With a common block that would have
  been every logic cell to edit by hand. A Scheduled run that reads one so is refused with the line to
  write, as 84 leaves a run's code alone.
- **TAGS in the logic** is Script tags where a `script_tag(TAGS[...])` or `tag_text(...)` reads it:
  8.4 and later wrote it there, as the in-use Project shows, not in the reference alone.
- **The setup cell** still gives its functions and its values written out, which open nothing.
- **A name 9 took out** leaves the import, and only a function that calls it is marked.
- Imports sharing a line, and a reference's `from .ops__jobs import jobs`, no longer stop the Upgrade.

Replayed: the first round's scripts for tables, on a copy of this branch. Each gives the same Hive and
rows, or a refusal whose step was then followed and gives them, but for the shapes ticket 86 has:
leftover and unfilled files, other encodings, two Tables in a file, `sc.Table`, a constants module in
`references/`, an Alias in a Database's file. The frozen Example projects come out the same but for
blank lines and one line in the checklist.

What stays: a table that asks the warehouse as it is imported can't be compared, and is said so. A
table named as a Toolbox function, such as `mart.rank`, whose star import stands below other code, is
stopped by the net.

**Joined with ticket 84 (2026-12-25).** `project.load`, `project.table_reference`, `export_hive`
and the files 9 moved work in 9 again, so what stood in for them is gone, with the mending of their
imports. The proof runs the new files on the real calls. For the old files only 8.x's star import
and the two calls that read 8.x's layout, `load` and `table_reference`, are stood in. A load under
another name is no longer refused, in a table or a Building block. A Scheduled run keeps the line
that imports a name of the user's again under the star; a name the run makes itself gets a box, as
no import gives it back. A saved output of papermill's is never read for what a run needs.

Outside Files: `upgrades.py` (the plan, the marks and the runs' star import), `table_logic.py`
(`load` takes the Project's folder), `tools/toolbox_registry.py` (the new file's name), the README and
how-to 28 (a paragraph each), and `docs/main/how_to.html`, written again by its tool. The snapshot isn't
written: new messages show at teardown.
