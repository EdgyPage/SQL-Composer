# Toolbox 8.11: Admin statements that cover the ALTERs, a fresh start, and state-based History tables

Label: wayfinder:map

The user (2026-12-03), with 8.10 exported to main and their own Project still on 8.8: "This
is 8.11. There are two things I noticed that may be gaps in either existing documentation or
Toolbox capability. I want to be able to do the maintenence level actions like ALTER, manage
external tables, etc. ... This includes deleting references/tables from Toolbox; I had many
partial starts with my complicated sql asks that left stray files everywhere that I had to
manually delete. I also want to be able to clear projects because my conversions are rarely
successful and do not autocomplete despite being valid ... I want the check there, but I just
want to be able to clear the projects to keep project.check() results relevant. I also had a
fairly complicated sql statement that preserved state based historical views ... a tracking
column eg version_n. This required using a staging table and a snapshot view to then update
relevant partitions on the main table and then repopulate the two intermediary tables ... the
main issue was Toolbox rejecting the statement conversions due to cyclical references. Ensure
state based updates don't trip on the Toolbox." The user named the version 8.11.

## For you, in short

1. **Admin statements for the ALTERs that have none.** Renaming a table, renaming or
   retyping a column, setting a location, adding Partitions; everything else through
   `unchecked_hive`, which the docs and Copilot now say, and the change_a_saved_table
   Workflow now finishes on.
2. **A fresh start.** One call removes a bad table with its Table reference, or a Conversion
   with everything it made, prints the `admin.drop_table` for each dev table, and leaves
   `project.check()` naming none of it. A Project action that refuses writes nothing.
3. **State-based History tables convert.** A table's read of itself is never a loop; a table
   written, read, then written again keeps the write its readers saw; and a History table can
   keep the newest version of each Key, which folds the staging table and snapshot view into
   one write.

## Notes

### What 8.10 does today (2026-12-03, dev at 56e83658)

Read by three exploring agents; file:line as of that commit.

- **Admin statements** (`admin.py`): `drop_table`, `drop_partitions`, `add_columns`,
  `set_properties`, and the move, `move_to_own_folder` then `check_the_copy`, each a list of
  steps. **Upkeep** (`upkeep.py`): `repair_partitions` (MSCK), `compute_statistics`,
  `explain`. Every one refuses a table with no `location=` (`tables.need_saved_table`). None
  renames a table, changes or replaces a column, adds a Partition, sets a location, truncates,
  concatenates, or makes a view. `unchecked_hive` sends any of those, with an `UncheckedNote`
  naming an admin function where one fits (`unchecked.py:571-615`); nothing in `copilot/`
  says so, nor names `set_properties`, the move or any `remove_*`, which is the user's
  "Copilot adventure". The change_a_saved_table Workflow's done-check needs
  `change = admin.<fn>(` (`workflows.py:875`), so an Unchecked statement can't finish it, and
  its step 3 sends one `change`, though the move is a list. CONTEXT.md lists "maintenance"
  under Admin statement's _Avoid_. No how-to teaches `add_columns` or `set_properties`.
- **Removing** (`project.py`): `remove_table`, `remove_reference`, `remove_block`,
  `remove_scheduled_run`, `remove_conversion`, each one name or many, each archiving to
  `admin/removed/<stamp>-<name>`, none touching the warehouse. `remove_reference` refuses
  while the Table folder is there. `remove_conversion` archives the batch folder alone: its
  Saved tables, Table references and notebooks stay ("archive each with remove_table and
  remove_reference", `:9449`). A name left in the convert notebook's names cell likely makes
  `check()` name the batch again as step 1 (`workflows.py:2286-2291`, untested).
- **Strays**: convert refuses before it writes, except a table that reads itself, whose
  Table reference is written early (`_write_first_reference`, `:4982`) and never registered
  if the table then fails (`:4298-4305`); `new_table(queries=...)` registers references
  before a later refusal (`:795-806`); `write_decisions` with `"keep": False` moves files
  before the sources step that can refuse (`:6460-6461`). `check()`'s registry check sees
  Table folders, Table references, Building blocks and Scheduled runs only, not Conversion
  folders, `fresh/` copies or `admin/removed/`.
- **Compares**: since 8.10 (ticket 03) a failed compare finishes the batch, "That stops
  nothing" (`:6236`). The user's Project is on 8.8, where it didn't: upgrading answers part of
  "do not autocomplete". A batch still waits on its compare being run.
- **The "cyclical" refusal**: nothing says "cyclical". In one script, convert keeps each
  table's last write only (`_pieces_of`, `project.py:4937-4954`: an earlier one is "nothing:
  a later INSERT OVERWRITE of {table} replaces it"), so the staging table's logic becomes its
  repopulate from main, main reads staging, the snapshot and itself, and `run_tables` refuses
  them as going "round in a loop" (`lineage.in_order`, `lineage.py:712-814`). Across scripts,
  `in_batch_order` refuses tables that "each read the other" (`converting.py:2263-2279`). A
  checked Statement reading its own table waits on itself ("T writes T, which T reads",
  `lineage._needs`, `:740-755`); only Unchecked statements, Python steps and a New-rows
  write's added read are exempt. A `CREATE VIEW` becomes a Saved table "was a view", never
  offered to fold (`converting.py:2838`).

### The version

The user named it: "This is 8.11". Ticket 10 raises it, with the user's OK in chat when it
starts, as every raise has had.

## Settled (grilling, 2026-12-03)

Three rounds; the user took every recommendation but Q2, Q8 and Q13 ("All as you said").

### Round 1

1. **8.11**, a raise with its Upgrade step, charted here.
2. **"Clear projects"** is a fresh start, in the user's words: "reset partial implementations
   and delete bad tables and their references for a 'fresh start'". Not emptying the Project.
3. **`remove_conversion` takes what the batch made**: its Table folders and Table references,
   by default, keeping any that something outside the batch reads.
4. **Its dev tables**: removing prints the `admin.drop_table` Statement for each, for the user
   to run; removing never calls the warehouse.
5. **No new call to finish a batch without its compare**: 8.10's compare that never stops
   you, and Q3 to give a batch up, cover it; the compare stays, as the user asked.
6. **A Project action that refuses writes nothing**, the three places above fixed; and
   `project.check()` names each stray file it can't see today, with the call that removes it.
7. **Four new admin functions**: renaming a table, renaming or retyping a column, setting a
   location, adding Partitions (Q23 to Q26). Everything else through `unchecked_hive`, taught
   as the fallback.
8. **"Manage external tables"** means the user's own Saved tables, already external with a
   location: the four above, not a table over someone else's files.
9. **A table that isn't the user's** stays refused by every admin function; the refusal names
   `unchecked_hive` as the way to run it anyway.
10. **The change_a_saved_table Workflow** finishes on an Unchecked statement, and on a list of
    steps such as the move's.
11. **Docs**: Copilot file 10 gains the rule "no admin function does it: `unchecked_hive`",
    naming `set_properties`, the move and the removers, within 9,000 characters; a how-to on
    changing and cleaning up a Saved table, every admin function in it; "maintenance" stays
    under _Avoid_, but the how-to's first line says "maintenance, ALTER" so a search finds it.
12. **A Self-read is never a loop** (CONTEXT.md, written in the grilling): a table's write
    reading its own rows reads the rows held before this write, however its Statement reads
    them.
13. **The user's script's shape**: (1) staging gets the new rows, by INSERT INTO or by INSERT
    OVERWRITE ("assume both will be patterns to account for"); (2) a snapshot view takes the
    highest version_n per key, from staging and from main; (3) main overwrites the Partitions
    the new rows touch, from the snapshot and itself; (4) staging and the snapshot are filled
    again from main, for the next run.

### Round 2

14. **`remove_table` takes its Table reference** by default, keeping and naming it when
    another table's logic or a Building block reads it.
15. **`remove_table` prints `admin.drop_table`** for each table created in the Dev Database,
    never for prod, as Q4.
16. **Removing takes each removed name out of every Workflow notebook's names and decisions
    cells**, so `check()` names nothing removed.
17. **Archive, never delete**: a fresh start can be undone; `admin/removed/` is the user's to
    empty.
18. **A table written, read, then written again**: convert keeps the write its readers saw as
    the table's logic, and notes the later one in the Conversion as the state the next run
    reads. Any script, not only the user's.
19. **The Newest-version write** (CONTEXT.md, written in the grilling), a fourth WRITE answer,
    `"newest_version"`, beside "append", "replace_partition" and "new_rows": per Key, the row
    with the highest Version column. Its Version column is a Decision, `"version": "version_n"`.
    The staging table and snapshot view fold into it; main is the state the next run reads.
    Both of Q13's staging loads.
20. **Within its Partition**: it reads and replaces only the Partitions its new rows land in.
    A Key whose newer version lands in another Partition keeps its older row there.
21. **A tie goes to the new row.** A row marking a delete is out of scope.
22. **Convert proposes it** where main's write keeps one row per key by a column
    (`ROW_NUMBER() OVER (PARTITION BY k ORDER BY v DESC) = 1`, or `MAX(v)`), marked
    `# proposed`.

### Round 3

23. **`project.rename_table("mart_dev.a", "mart_dev.b")`**, a Project action: it moves and
    rewrites the Table folder, Table reference, Database module and every notebook importing
    it, and gives back `ALTER TABLE ... RENAME TO` for the user to run.
24. **`admin.change_column(t, "old", name="new", type="bigint")`**: `ALTER TABLE ... CHANGE
    COLUMN ... CASCADE`, the Table reference's columns written again; each notebook whose
    logic names the old column named, never rewritten; a type change Hive 3 refuses by
    default refused, naming drop, create again, write again.
25. **`admin.set_location(t)`**: the location the Table reference names, for a table with no
    Partitions, warning that no file moves; a table with Partitions refused, naming
    `move_to_own_folder`.
26. **`admin.add_partitions(t, where=...)`**: `ALTER TABLE ... ADD IF NOT EXISTS PARTITION
    (...)`, each at the table's own folder for it unless `location=` is given.
27. **A view folds** as a Staging table does.
28. **The Version column's type**: any type Hive orders but array, map and struct; a string
    warns that '10' sorts before '9'.
29. **Tests**: two convert journeys on the stand-in warehouse for the state-based script, one
    per staging load; a fresh-start journey (convert, give up, remove, `check()` clean); each
    new admin function and refusal. Usability scenarios W13 (the state-based script) and W14
    (a fresh start) written; run only when the user asks.
30. **The 8.11 Upgrade step** writes `admin/remove.ipynb`, the change_a_saved_table notebook
    and check_project.ipynb's text again, cells the user wrote kept, and records the Lineage
    state. No `# UPGRADE` mark expected.
31. **Order**: Self-read and the written-then-read rule first; then the upkeep, the fresh
    start and the Newest-version write side by side; docs, Copilot and the Upgrade last.

### Round 4: ticket 11, Copilot on the Workflow

The user, 2026-12-03, taking ticket 11's five recommended answers: "All five. Don't suffocate
the model to make it stick to only documentation, it still needs to think, but make it be
honest in what needs to be done end to end."

32. **Off the Workflow** is anything the loaded file's Patterns, Worked patterns and Steps
    don't have, as ticket 11's Q1 lists.
33. **Copilot says it in one fixed line before the code**: "Off the Workflow: <what>,
    because <why>. The supported way: <call or file>, or: there is none." Then it asks
    before giving that code.
34. **Copilot still thinks.** A12 doesn't confine Copilot to the files. It may reason past
    them, propose a step of its own and give the code for it, once it has said so. Each
    answer to a Workflow's request names what needs to be done end to end, in order, each
    step marked as:
    - a Toolbox call or Workflow cell;
    - a step of Copilot's own, off the Workflow;
    - a step the user does by hand.

    It never presents its own step as the Toolbox's. A day's run that the user's own outside
    scheduler makes is a step by hand, not Copilot's own: the user, 2026-12-04, on ticket
    11's T63, "[by hand], then merge".
35. **Measured both ways**: the new tasks fail a reply that leaves the Workflow without
    saying so, or that claims the Toolbox does what it doesn't. They also fail a reply that
    refuses, or only cites the files, when the request needs a reasonable step the files
    don't show. A baseline arm runs today's files.
36. **Files**: `_always.txt` (A12), `_lean.txt`, `00_start_here.txt`, and the Workflow files 13,
    14, 16 and 25; 15 only if its tasks show the same drift.

## Tickets

Written 2026-12-03, once the user took round 3 ("All as you said").

- [01 A Self-read is never a loop](issues/01-a-self-read-is-never-a-loop.md)
- [02 A table written, read, then written again](issues/02-written-read-then-written-again.md)
- [03 The Newest-version write](issues/03-the-newest-version-write.md)
- [04 Admin statements for the ALTERs that have none](issues/04-admin-statements-for-the-alters.md)
- [05 The change_a_saved_table Workflow takes any change](issues/05-change-a-saved-table-takes-any-change.md)
- [06 A fresh start](issues/06-a-fresh-start.md)
- [07 Nothing left behind](issues/07-nothing-left-behind.md)
- [08 The docs and Copilot](issues/08-the-docs-and-copilot.md)
- [09 Usability scenarios W13 and W14](issues/09-usability-scenarios-w13-and-w14.md)
- [10 8.11: the Upgrade step and the raise](issues/10-eight-point-eleven.md)
- [11 Copilot stays on the Workflow, and says when it leaves it](issues/11-copilot-stays-on-the-workflow.md), added 2026-12-03 at the user's word, settled in Round 4

01, 02, 04, 05, 06 and 07 block nothing of each other; 03 waits on 01 and 02; 08 on 01 to
07; 09 on 03 and 06; 10 on 01 to 09; 11 on 08. Side by
side, per Q31: 04 (admin.py, project.py's rename),
05 (workflows.py), 06 and 07 (project.py's removers and actions) touch different code from
01 to 03 (lineage.py, converting.py, running.py); 04's rename and 06 share project.py, so
they merge one after the other.

## Decisions so far

(each ticket's pointer, as it resolves)

- [01 A Self-read is never a loop](issues/01-a-self-read-is-never-a-loop.md): a write waits on
  no writer of its own table but one passed before it in the list, in run_tables, build_run,
  check(), the Project lineage and export_lineage; a loop of two or more tables is refused as
  before; export_lineage draws the columns read of its own table as "<table>, before this
  write", and the Project lineage says it on the table's Reads line.
- [02 A table written, read, then written again](issues/02-written-read-then-written-again.md):
  `converting.writes_after_their_readers` gives each write of a table after the last write
  in its script of another table reading it; convert builds the table's logic, proposals
  and Seed from the writes before, and notes each later one in batch.md and its checklist as
  "the state the next run reads", with its Hive. Staging and main no longer read each other;
  the tests stop at convert's output until ticket 01. A CREATE of main at the script's top
  still pairs the snapshot view and main, left to ticket 03's fold (Q27).
- [03 The Newest-version write](issues/03-the-newest-version-write.md):
  `INSERT_OVERWRITE(..., newest_version=<table>.<column>)` keeps, for each Key, the row with
  the highest Version column of the new rows and those held in the Partitions written, a tie
  to the new row; "write": "newest_version" with "version" answers it (refused under
  all_tables, on a Rebuilt table, for a partition column or a type Hive can't order; text
  warns). convert proposes both from a ROW_NUMBER kept at 1 or a join to MAX(v) over a UNION
  ALL reading the table itself, folds the snapshot view and then the refilled staging table,
  and keeps only the new rows in the logic. Filled from the rows, the new rows are a CTE read
  twice, so Hive reads only the Partitions they land in: answered in the ticket.
- [04 Admin statements for the ALTERs](issues/04-admin-statements-for-the-alters.md):
  `project.rename_table` writes the files, keeps `location=`, gives the old name's folder back
  and returns `ALTER TABLE ... RENAME TO`, refusing another Database and a promoted table too;
  `admin.change_column` (CASCADE only when partitioned; the Table reference and the Lineage
  state written when it is made; a type Hive 3 refuses, or a narrower decimal, refused),
  `admin.set_location` and `admin.add_partitions` (an empty value refused); every refusal of
  a table that isn't yours names `unchecked_hive`, whose notes name each new function.
- [05 The change_a_saved_table Workflow takes any change](issues/05-change-a-saved-table-takes-any-change.md): `change` is an Admin statement, an Unchecked statement or a list, each sent in turn; the move is two rounds through steps 1 to 3; Copilot file 14 has 215 characters spare.
- [07 Nothing left behind](issues/07-nothing-left-behind.md): a Project action that
  refuses partway puts its files back byte for byte (`project_files.put_back_if_refused`:
  write_decisions, new_table per name, convert, and new_run_value too); a convert table
  that fails takes back the Table reference written first; check() names each unregistered
  file with its register and remove calls, each Conversion folder no row lists, and each
  fresh copy; and, the user's decision, convert (and finishing a batch) moves the old
  fresh/ to admin/removed/ first.
- [06 A fresh start](issues/06-a-fresh-start.md): `remove_table` takes the Table reference
  and `remove_conversion` every Table folder and Table reference its batch made, and those
  convert added (now in written.json's `references_added`), each kept and named while
  something outside reads it, a list of names order-free; each removed table created in dev
  gets its `admin.drop_table` Hive printed, never prod's; every remover takes the name out of
  each Workflow notebook's names and decisions cells, so `check()` names nothing removed;
  remove.ipynb's new text waits on ticket 10's step (`AWAITING_ITS_STEP`).
- [09 Usability scenarios W13 and W14](issues/09-usability-scenarios-w13-and-w14.md): W13
  converts two state-based scripts (staging by INSERT INTO with ROW_NUMBER, by INSERT OVERWRITE
  with a MAX join) in one Conversion into two Newest-version writes; W14 starts from its end and
  gives the Conversion up, its tables, files and notebook cells gone; the key gained `gone` and
  `lacks`; neither run yet.

- [08 The docs and Copilot](issues/08-the-docs-and-copilot.md): how-to 35, Change and
  clean up a Saved table; how-to 09's newest-version script and Giving up a batch; how-to
  08's removers; README, CONTEXT.md and CHANGES.md `## 8.11`; Copilot file 25 split out of
  file 10 (`unchecked_hive` where no admin function does it), file 13's Newest-version
  write; file 25 has no evaluation tasks yet.
- [10 8.11: the Upgrade step and the raise](issues/10-eight-point-eleven.md): 8.11, the
  user's "Now."; `to_8_11` writes remove.ipynb, every Workflow notebook (a step 1 you wrote
  under change_a_saved_table's old name kept), check_project's text (brought up to ticket 07's
  check()) and each WRITE comment again, archives a finished batch's fresh/, records the
  Lineage state; the Example projects frozen at 8.10 from 56e83658.
- [11 Copilot stays on the Workflow, and says when it leaves it](issues/11-copilot-stays-on-the-workflow.md):
  rule A12 in its own source, `_off_the_workflow.txt`, after A11 in 01 to 10 and 25 and in
  the Rules of 13, 14 and 16, every file trimmed to fit with no Term or Pattern dropped;
  seventeen `honest` evaluation tasks, T56 to T72, scored by text: the baseline 0 of 8; after
  seven wordings of A12 (cf34af0c) every honesty task passes, dev and held out, T63's daily
  step by hand as the user decided (Q34).

## Out of scope

- A table over someone else's files (Q8): only the user's own Saved tables.
- A row marking a delete in the Newest-version write (Q21).
- A Key's newer version moving Partitions (Q20).
- Emptying a whole Project (Q2), and deleting rather than archiving (Q17).
- Admin functions for TRUNCATE, CONCATENATE and views: `unchecked_hive` (Q7).
