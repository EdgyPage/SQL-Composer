# Toolbox 9: fewer moving parts, a builder before an LLM, and catch-up runs by default

Status: ready-for-agent

Written 2026-12-19 from the Toolbox 9 planning map (`.scratch/toolbox-9/map.md`), whose
eleven tickets hold every decision below in full; each section points at its ticket. The build
is charted in this folder's `map.md`.

## Problem Statement

The user runs the Toolbox at work: Hive, Jupyter, offline, a scheduler that runs a notebook
each day. In 8.12 a job of five minutes took over five hours: a bug in a part the user never
asked for (`run_values.json`, written by an Unchecked statement, choked on a date), behind
Hive Copilot had written from the user's business logic. The user: "I want less moving pieces
and to revisit assumptions about our design that necessitate so many moving parts and llm
dependence for a user experience."

What the user meets today:

- A Saved table is 2 folders and 4 to 5 files (a Table reference, a Table notebook, its
  `.hql`, its lineage, the Database's generated references file), and a source table is a
  Table reference alone. Why the two are apart is a question the user had to ask.
- Seven Workflows, each a notebook with a names cell, a decisions cell, step cells and
  `do_next()`, which every Upgrade rewrites; four of them are one call each.
- Business logic reaches Hive only through code the user writes or Copilot drafts. Copilot
  drifts and wastes the user's time; there is no way to build logic by looking at rows.
- A Scheduled run runs one day. Seeding a table, or catching up the days a run missed, is
  machinery (a Seed, `START_FROM`, Run values recorded in JSON) rather than a loop the user
  can read. (8.13 brings the loop to today's layout; 9 makes it the default.)
- The Toolbox is one folder of 57 files and about 63,000 lines, `project.py` alone 12,887.

## Solution

Toolbox 9 keeps the SQL engine, which works and which the user's logic stands on, and
rewrites the shell around it with fewer parts.

- **One file per table** (ticket 04): `tables/<database>/<table>.py` holds the table's
  `Table(...)`, its Decisions and, for one of the user's, its logic; its `.hql` beside it. A
  source table's file is its `Table(...)` alone. Other tables import it plainly.
- **No Workflow notebooks** (07): each Workflow is one action, called in a notebook; it writes
  or changes the tables' files and prints what is left for the user, who answers by editing a
  Decision line in the table's file.
- **Three objects** (07): `Table` (a source), `SavedTable(Table)` (one with logic), `Project`;
  the one-time machinery (adding tables, convert, the workbook and builder path, compare) in
  `onboarding/`, with its own notebook beside the daily workbench.
- **The builder** (02, 05, 09, 10): an HTML page, offline from disk, where the user pastes rows
  and draws the logic as shapes joined by lines, each step showing its rows; it saves a Formula
  workbook, which the Toolbox's Excel conversion turns into the table's file and Hive. It opens
  a workbook Copilot drafted, and a Hive conversion drawn read-only: the one door for every
  onboarding.
- **The catch-up loop** (06, 8.13): every Scheduled run is a visible loop from a first day to a
  last, each pass as of its Run day, a failed day skipped and logged in the run's Run log.
- **One Upgrade, `to_9`** (08): from 8.10 on, the steps to 8.13 then `to_9`; the user's logic
  code moves unchanged; Scheduled runs keep running, rewritten only line by line.

## User Stories

### A table, one file

1. As the user, I want each table I write to be one `.py` file, so that I edit one place, not
   a reference, a notebook and their generated files.
2. As the user, I want a source table's file to hold only its description (columns, types,
   Partitions, Key, filters), so that a table I read and don't write has nothing more.
3. As the user, I want tables in a folder per Database, `tables/ops/job_events.py`, so that the
   Project's tables read as the warehouse does and never become one flat heap.
4. As the user, I want to import a table as `from tables.ops.job_events import job_events`, so
   that my editor's go-to-definition and Python's own imports work, with no `exec`.
5. As the user, I want the table's `.hql` beside its `.py`, so that the Hive I hand a colleague
   is next to the code that makes it.
6. As the user, I want a table's name in its folder, not a `<db>__` prefix, so that names read
   as they do in the warehouse.
7. As the user, I want my logic code (`statement`, `FROM`, `SELECT`, `AS`, conditions, joins,
   windows) unchanged from 8.x, so that moving to 9 costs a file move, not a rewrite.
8. As the user, I want a Project action to rewrite only an `UPPER_CASE = ...` Decision line in
   my file, so that every other line stays mine.
9. As the user, I want one workbench notebook in `admin/` where I name any table and see its
   Hive, its rows and its lineage, so that I needn't keep a notebook per table.
10. As the user, I want `SavedTable.hive()`, `.write()`, `.lineage()` on the table I imported,
    so that what I do with a table is on the table.
11. As the user, I want `Table.latest_partition()` and `Table.rows()` on a source table, so that
    looking at what's there is one call.

### The Project and its actions

12. As the user, I want `Project.tables` to list every table by its folders, so that no
    `registry.csv` can fall out of step with what is on disk.
13. As the user, I want `Project.check()` to name what waits on me, such as "`KIND` in
    `tables/mart_dev/team_days.py` waits on you", so that I know the next line to edit.
14. As the user, I want one `add_table(...)` for a source from the warehouse or a table of my
    own from the template, so that references and new tables are one action.
15. As the user, I want each Workflow to be one action I call, not a notebook I fill in, so
    that no Upgrade rewrites a notebook of mine.
16. As the user, I want to promote a table with `team_days.promote()`, its file copied from
    `tables/mart_dev/` to `tables/mart_prod/` with the Database names swapped and the Prod
    settings from `databases.py`, the Building blocks it reads copied too, so that promotion is
    one call.
17. As the user, I want to change a Saved table (a column added, renamed, retyped, a Partition
    added) with `team_days.change(...)`, editing its file and running the ALTER, so that
    change_a_saved_table is one action.
18. As the user, I want `databases.py`, the version file, `removed/`, the lineage state and its
    pages, and `templates/` kept in `admin/`, and `sent.csv` and `admin_log.md` merged into one
    log, so that `admin/` holds only what earns its place.
19. As the user, I want removing a table or a Conversion to archive what it made in
    `admin/removed/`, as 8.11 does, so that nothing is lost.

### Onboarding

20. As the user, I want the one-time machinery in `onboarding/` with its own
    `admin/onboarding.ipynb`, so that the daily workbench stays small.
21. As the user, I want no table file or Scheduled run to import `onboarding`, so that what
    runs each day never carries what ran once.
22. As the user, I want convert to write each table's `.py` and `.hql`, stopping before it
    writes over a file with 8.12's per-file `OVERWRITE`, so that a fresh start of a conversion
    is safe and explicit.
23. As the user, I want a Script tag in someone else's Hive answered as a Decision line in the
    table's file, so that I answer it where the table lives.
24. As the user, I want comparing a converted table with the original to be an optional
    `compare(table)`, filling a tag from its Decision line, so that I compare when I choose.
25. As the user, I want batches, `finished/`, the batch index and `run_values.json` gone, so
    that there is no record of a conversion to keep in step.
26. As the user, I want Hive convert can't read kept as an Unchecked statement in the table's
    file, as 8.12 does, so that nothing I was given is refused outright.
27. As the user, I want to change a converted table by editing its logic code, so that a
    conversion ends in code I own.

### The builder

28. As the user, I want an offline HTML page, opened from disk, where I paste a few rows of each
    source table as CSV, so that I build logic by looking at data, not by typing to an LLM.
29. As the user, I want each column's type read from its rows, so that I see what I'm working
    with.
30. As the user, I want to draw my logic as shapes joined by lines (pick and rename, a new
    column, filter, group and total, join, stack, later pivot), so that I and the people I show
    it to see the data's flow.
31. As the user, I want to click a shape and see the rows as they stand there, so that I check
    each step on real data.
32. As the user, I want a joined or stacked table to come in from the side, so that a second
    source is visible as one.
33. As the user, I want a New column shape to hold any formula the Excel conversion reads, so
    that a function the conversion learns reaches the builder at once.
34. As the user, I want the builder's shapes, colours and side panel to be the lineage pages'
    own, so that a table's steps and its place in the Project read as one picture.
35. As the user, I want the builder to save a Formula workbook the Toolbox converts, so that
    there is one SQL writer and the Hive is the Toolbox's, never the page's.
36. As the user, I want the builder to open a Formula workbook, such as one Copilot drafted,
    and draw it as shapes, so that I check Copilot's work by eye and fix it there.
37. As the user, I want the builder to open a Hive conversion drawn read-only beside its code,
    so that every onboarding starts in one place: drawing, a workbook, or Hive.
38. As the user, I want the builder to reach nothing off my computer, so that it is as offline
    as the Toolbox.
39. As the maintainer, I want the builder's steps and functions written from what the Excel
    conversion reads, so that the builder can't offer what the conversion can't convert.

### Copilot

40. As the user, I want Copilot to draft Formula workbooks and logic code, and no longer teach
    Workflow notebooks, so that what it knows is what 9 has.
41. As the maintainer, I want the Copilot Excel files' function lists written from the
    conversion through a `{functions}` placeholder, so that they and the builder never drift.
42. As the maintainer, I want a test that each function the Copilot files name is one the
    conversion reads, and that each builder step converts to the Hive expected, so that drift
    fails the suite.

### Scheduled runs

43. As the user, I want every Scheduled run to be a loop from a first day to a last, every line
    visible, so that seeding and catching up are the same code I read.
44. As the user, I want each pass to run as of its Run day, so that code written for a daily run
    catches up unchanged.
45. As the user, I want `earliest_partition`, `latest_partition`, `as_day`, `today_in(zone)`,
    `days_between` and `as_of`, so that the days are right whatever the zone or the
    Partition's format.
46. As the user, I want a failed day skipped and the next one run, its error printed and the
    failed days printed as `days = [...]`, so that an upstream table I don't manage can't crash
    my run.
47. As the user, I want each run's Run log beside its notebook and one collated, sorted log in
    `admin/`, so that I can read one run's days or all of them.
48. As the user, I want a Scheduled run to import my tables' files, so that it runs the logic I
    edit.

### Lineage

49. As the user, I want the lineage pages and state on the new layout, so that what 8.8 gave me
    carries on.
50. As the user, I want each table's lineage page to draw its steps (CTEs, joins, stacks) as the
    builder's shapes, read-only, so that someone else's logic reads as a flow too.
51. As the user, I want Hive the Toolbox can't read drawn as one shape naming its source tables,
    so that the flow has no gap.

### The move to 9

52. As the user, I want one Upgrade from 8.10, 8.11, 8.12 or 8.13 to 9, so that I never step
    through versions by hand.
53. As the user, I want `to_9` to move each Table reference and Table notebook's logic into
    `tables/<db>/<t>.py`, carrying the `.hql`, so that my tables arrive whole.
54. As the user, I want what 9 no longer uses (the Table notebooks, the Workflow notebooks,
    `registry.csv`, the per-Database references files) moved to `admin/removed/`, so that
    nothing is deleted.
55. As the user, I want `to_9` to rewrite each `project.load(...)` line in my Scheduled runs
    into an import, leave their Build and Run cells and mark them, moving no file, so that my
    scheduler keeps running them. (ADR 0022 takes its place: the calls work in 9 and the runs
    stay as they are.)
56. As the user, I want the workbench and onboarding notebooks written by `to_9`, so that 9's
    daily tools are there when it finishes.
57. As the user, I want to keep copying the Toolbox in as one folder, so that installing 9 is
    what installing 8 was.
58. As the user, I want a pasted Toolbox folder checked file by file, subfolders included, so
    that a stale file left by a paste over an older version is caught.

### The docs

59. As the user, I want the README tutorial, the how-tos and the gallery written for 9's layout,
    so that I learn 9 from what main ships.
60. As the user, I want the change notes to say what moved where, so that I find my code after
    the Upgrade.

## Implementation Decisions

- **The engine moves, unchanged** (08 Q1): the modules that turn the user's logic into Hive
  (clauses, tables, writing, joins, windows, stacking, lean Hive, calculations and their kin)
  move into a `core/` subfolder with their tests and no change of behaviour. The shell (the
  Project module, the Workflows, the Decisions module, the Upgrades before 8.10) is written
  fresh against new tests and the old one deleted, not adapted, once `to_9` passes.
- **The Toolbox's layout** (07 Q9): one folder still, with subfolders `core/`, `schedule/`,
  `onboarding/`, `lineage/`, and the modules for tables and the Project; the import registry
  holds imports one way and nothing imports `onboarding`. The pasted-folder check and the
  version file's hash list walk every subfolder, each file listed by its relative path.
- **A table's file** (04): a `Table(...)`; Decisions as `UPPER_CASE = ...` lines; for a Saved
  table, its logic functions. Imported as a module; the Project finds tables by walking
  `tables/<db>/`. ADR 0010 (`exec` of a notebook cell) is superseded by a new ADR.
- **The objects** (07 Q7): `Table` describes a source and reads it (`latest_partition()`,
  `rows()`); `SavedTable(Table)` adds logic (`hive()`, `write()`, `lineage()`,
  `change(...)`, `promote()`); `Project` (`tables`, `check()`, `add_table(...)`,
  `new_scheduled_run(...)`, `upgrade()`). No deeper class trees; the rest plain functions.
- **Actions in place of Workflows** (07 Q1 to Q6): each prints what waits on the user, naming
  the file and the Decision line. Convert keeps 8.12's per-file `OVERWRITE` stop. Admin
  statements become actions on the table.
- **The builder** (02, 05, 09, 10): one generated HTML page, offline from disk, no wasm, no
  network; its steps, and the functions its formula field takes, written at generation from
  the Excel conversion's own tables (its aggregates, its Hive twins, its IFS forms,
  comparisons, date letters). It saves and opens a Formula workbook (an `.xlsx`, unzipped in
  the browser with `DecompressionStream`); the Toolbox converts it as 8.9 does (ADR 0016). It
  opens the drawing convert writes for a Hive table, read-only. Hive edited as shapes is ruled
  out for now (10: a Statement-to-workbook writer, estimated 2,000 to 2,700 lines and lossy).
- **The drawing** (05, 10 Q2): the shapes and side panel come from the lineage pages' page
  module; a table's drawing is built in Python from its Statement, its CTEs, joins and stacks
  as shapes, Hive the Toolbox can't read as one shape naming its sources.
- **The Copilot files** (09 Q5): kept, the Formula workbook files (11, 12, 15, 20 to 24), the
  logic code files (03 to 05, 10), the Metric request (19); cut, the Workflow files (13, 14,
  16, 17); rewritten to one file per table and the loop, 01, 02, 06 to 09, 18, 25. A
  `{functions}` placeholder writes the conversion's functions into the Excel files.
- **Scheduled runs** (06, 8.13): the loop section and the day helpers 8.13 ships move into
  `schedule/`; a Scheduled run imports the tables' files. No Upgrade moves, renames or takes
  out a file in `scheduled_runs/<name>/`.
- **`to_9`** (08 Q3, Q4): after the steps to 8.13; moves each table into its file, carries the
  `.hql`, archives what 9 drops, writes the workbench and onboarding notebooks, merges the two
  logs, rewrites each Scheduled run's `project.load(...)` lines into imports and marks its
  Build and Run cells. The steps before 8.10 are deleted.
- **Settled before the build** (the build map's B1 to B7): a table's file is today's Table
  reference, its Decision lines, then today's logic cell, `SavedTable` taking `write`,
  `preview` and `create` by name; `START_FROM` goes, the loop warning on an `append` write;
  `leave_out` and `run_value(function)` stay, `run_values.json` goes; the Seed action and
  `SEED` line go; the Reference sheet, Hivevars, Python steps, Database settings, Building
  blocks, Effective logic, the Lineage state and Admin statements stay; the builder is
  `admin/builder.html` in each Project.
- **Built on a branch** (11 Q2): `toolbox-9`, its CI added to `dev.yml`; dev keeps 8.x, merged
  forward; `toolbox-9` merges into dev once `to_9` and the docs pass. The raise to 9 is the
  user's word, asked when the build reaches it.

## Testing Decisions

- A good test drives the Toolbox the way the user does and checks what the user sees: a
  Project folder on disk, actions called, files and Hive read back, rows from the Example
  database. Never a private function's return.
- **The seams**, highest first:
  1. **A Project on disk**: tests start a Project, call actions (`add_table`, convert,
     `promote`, `change`, `check`), and read the tables' files, their `.hql` and what's
     printed. Today's Project tests are the prior art.
  2. **A Scheduled run's notebook run as a scheduler runs it**, on the Example database,
     reading the Run log (prior art: the Scheduled run tests of 8.6).
  3. **The builder through the conversion**: each step the builder offers saves a workbook the
     Excel conversion turns into the Hive expected; each function the Copilot files name is
     one the conversion reads (09 Q2; prior art: the Formula workbook tests of 8.9). The page
     itself is checked by generating it and reading its embedded step list, and by the offline
     policy.
  4. **The Upgrade on frozen Projects**: `to_9` from the Example projects frozen at 8.10 and
     8.13, and from the in-use 8.10 Project (`tests/in_use/8.10/`), every Scheduled run file
     kept at its path (prior art: `tests/test_upgrades.py`). Its acceptance tests: every
     table's Hive the same byte for byte; every Scheduled run the same rows; every file in 9's
     layout or in `admin/removed/`.
- **The engine's tests move with it**, unchanged; a change to one is a sign the move changed
  behaviour.
- The offline trap, the code audit and the local paths check run over the new layout and the
  builder page as over everything else.

## Out of Scope

- Hive edited as shapes in the builder (10, its own ticket later if the user wants it).
- Upgrades from any version before 8.10 (map Q5).
- Running SQL or Python in the builder page (02: a page from disk runs neither).
- A target table whose Partitions pick a loop's days, gap detection, a log table in the
  warehouse (06).

## Further Notes

- The beginner reader stays a check on wording only, never a reason to add a part (map Q3).
- Terms the glossary gains: Run day and Run log (8.13); 9 retires Table reference, Table
  notebook and Workflow notebook, and adds the builder and the workbench.
- The prototype the builder's design came from is on the branch `prototype/toolbox-9-05`.
