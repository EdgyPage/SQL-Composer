# Toolbox 9, the build

Label: wayfinder:map

The build of the Toolbox 9 spec, [spec.md](spec.md), charted by the planning map
(`.scratch/toolbox-9/map.md`), whose eleven resolved tickets hold every decision. Built by the
phased build (`.claude/workflows/phased-build.js`), each ticket fresh in its own worktree, on
the branch `toolbox-9` (ticket 01). Waves 1 to 14 went into dev early, on 2026-12-21, and the
build resumed on `toolbox-9` on 2026-12-22, each green wave merged into dev.

## For you, in short

1. **A table is one file**, `tables/<database>/<table>.py`, its `.hql` beside it.
2. **No Workflow notebooks**: each is one action, answered by editing a Decision line.
3. **`Table`, `SavedTable` and `Project`**, and the one-time machinery in `onboarding/`.
4. **The builder**: paste rows, draw the logic as shapes, save a Formula workbook the Toolbox
   converts; it opens Copilot's workbooks and Hive conversions too.
5. **Every Scheduled run a catch-up loop** (8.13's, on 9's layout).
6. **One Upgrade, `to_9`**, from 8.10 on, your logic code and Scheduled runs kept.

## Notes

- Read the spec, then the planning map's ticket each of yours names, before any ticket.
- 8.13 (`.scratch/toolbox-8-13/map.md`) is built and merged into dev first; ticket 01 cuts
  `toolbox-9` from dev after it. Any 8.x fix on dev is merged forward into `toolbox-9`.
- **The old shell stays beside the new one** until ticket 28, so each ticket leaves the whole
  suite green; new modules may carry a working name (`project_9.py`) that 28 renames.
- **The engine is moved, never changed** (ticket 02): a test of it that must change says the
  move changed behaviour; stop and ask.
- The user's logic code (`statement`, `FROM`, `SELECT`, `AS`, conditions, joins, windows) is
  unchanged in 9: a rule of the build (planning 08 Q2).
- No Upgrade step moves, renames or takes out a file in `scheduled_runs/<name>/`.
- The raise to 9 is the user's word, asked in ticket 28 before `version.txt` changes.
- **"Converts nicely"** (the user, 2026-12-19, "all else as you said"): `to_9`'s acceptance
  tests, on the frozen Example projects and on the in-use 8.10 Project
  (`tests/in_use/8.10/`, built by 8.13's ticket 05, shaped like the user's: a handful of
  Scheduled runs, dozens of Tables and references): every table's Hive the same byte for byte
  before and after; every Scheduled run, run as a scheduler runs it on the Example database,
  the same rows; every file the Project held in 9's layout or in `admin/removed/`.
- **Tickets as they fit**, not to a count (the user: "I don't necessarily want to hit a ticket
  [quota], but I want to hammer out any grilling before the build waves start"): the map is
  recut after the last grilling, each ticket one builder's work.
- The seams the spec's Testing Decisions name: a Project on disk; a Scheduled run run as a
  scheduler runs it; the builder through the conversion; the Upgrade on frozen Projects.

## Settled before the build (grilling, 2026-12-19, the user: "all as you said")

- **B1 A table's file**: the description docstring; imports; `SavedTable(...)` (or
  `Table(...)` for a source) as today's Table reference; the Decision lines (`KIND`, `WRITE`,
  ...), the only lines a Project action rewrites; then the logic exactly as today's logic cell.
  No decorator: `SavedTable` takes `write`, `preview` and `create` from the module by name, as
  `project.load` does today.
- **B2 `START_FROM` goes**: a failed day is rerun whole from `days = [...]`; the loop warns
  when it builds an `append` write that a rerun day adds its rows again, and names
  `replace_partition`.
- **B3 `leave_out` stays**, for an upstream table another Scheduled run writes.
- **B4 `run_value(function)` stays**, only `run_values.json` goes; inside the loop it gives the
  Run day; a Script tag answered in a table's file is `PERIOD_END = run_value(period_end)`.
- **B5 The Seed action and the `SEED` line go**, the loop seeding in their place; `to_9` keeps
  each `SEED` line in `admin/removed/`. Rebuilt and History, `WRITE`, the Newest-version write
  and Self-read stay.
- **B6 Kept, behaviour unchanged**: the Reference sheet (one action, from `tables/`), Hivevars
  with defaults, Python steps, the Dev and Prod Database settings, Building blocks in
  `building_blocks/`, Effective logic and the Lineage state, Admin statements behind
  `SavedTable.change(...)`.
- **B7 The builder in each Project**: `admin/builder.html`, written by `project.start()` and
  `to_9` from that Project's Toolbox; main's `docs/` links an example.
- **B8 Database folders** by the real Database: `tables/ops/`, `tables/mart_dev/`,
  `tables/mart_prod/`, `databases.py` saying which is Dev and Prod; the Example projects gain
  a `mart_dev` and a `mart_prod`.
- **B9 The workbench**: connect; `t = project.table("mart_dev.team_days")`; `t.hive()` and
  `t.preview()` rows; `t.lineage()`; `t.export()`, writing the `.hql` and recording the
  Lineage state, explicit as `export_hive()` is today.
- **B10 The onboarding notebook**: a cell each for `add_table(...)`, convert with its
  `OVERWRITE = {}`, a workbook from the builder or Copilot, `compare(table)`, and a link
  opening `admin/builder.html`; each run alone.
- **B11 One log**, `admin/log.csv`: `when`, `kind` (`action` or `sent`), `table`, `what`;
  `to_9` carries `sent.csv`'s and `admin_log.md`'s lines in and keeps both in `admin/removed/`.
- **B12 Promote edits no Scheduled run**: it prints the import line to change in each run that
  imports the Dev file.
- **B13 `project.check()`**: Decision lines waiting on the user, a `.hql` older than its `.py`,
  a file that doesn't import, a stale pasted Toolbox folder; `project.check(query)` also
  compares each source table's columns with the warehouse (today's check_references).

- **B14 Tables managed for the user** (2026-12-20, the user: "I do not want to have to manage
  tables directly unless absolutely necessary. I want tracking and logging built in to table
  management."): every change to a Saved table goes through a Project action that writes
  `admin/log.csv` and the Lineage state itself; a change left half done is the first thing
  `project.check()` names; no action drops a table or a Partition to change its columns, as
  every drop of the user's purges. Ticket 34 is the first to lean on it.

## Tickets

Recut 2026-12-19, as they fit (Notes), 33 in all; 34 added 2026-12-20 at the user's word; 35 to 41 from the review of 2026-12-22.

- [01 The toolbox-9 branch and its CI](issues/01-the-branch-and-its-ci.md)
- [02 The engine into core/](issues/02-the-engine-into-core.md) (after 01)
- [03 A pasted folder checked with its subfolders](issues/03-a-check-that-walks-subfolders.md) (after 02)
- [04 A table's file: Table and SavedTable](issues/04-a-tables-file.md) (after 02)
- [05 What a table does: hive, preview, rows, export](issues/05-a-tables-methods.md) (after 04)
- [06 The Project: its tables and its Decision lines](issues/06-the-project.md) (after 04)
- [07 project.check()](issues/07-the-check.md) (after 06, 05)
- [08 admin/, the workbench and the log](issues/08-admin-and-the-workbench.md) (after 07)
- [09 Scheduled runs on 9's layout](issues/09-scheduled-runs-on-9.md) (after 05, 08)
- [10 add_table](issues/10-add-table.md) (after 08)
- [11 promote](issues/11-promote.md) (after 05, 06)
- [12 change and remove](issues/12-change-and-remove.md) (after 11)
- [13 Convert writes tables' files](issues/13-convert-writes-tables.md) (after 06, 10)
- [14 Convert's Decisions in the table's file](issues/14-convert-decisions.md) (after 13)
- [15 A Formula workbook converted in onboarding/](issues/15-the-workbook-path.md) (after 13)
- [16 compare](issues/16-compare.md) (after 14)
- [17 The onboarding notebook](issues/17-the-onboarding-notebook.md) (after 10, 15, 16)
- [18 Lineage on 9's layout](issues/18-lineage-on-9.md) (after 05, 06)
- [19 A table drawn as shapes](issues/19-a-table-drawn.md) (after 18)
- [20 The builder page](issues/20-the-builder-page.md) (after 02, 04)
- [21 The builder opens workbooks and drawings](issues/21-the-builder-opens.md) (after 19, 20, 08)
- [22 The Reference sheet, Hivevars and Python steps on 9](issues/22-the-rest-kept.md) (after 09)
- [23 to_9: each table into its file](issues/23-to-9-tables.md) (after 07, 08, 09, 12, 17, 21, 22)
- [24 to_9: admin/](issues/24-to-9-admin.md) (after 23)
- [25 to_9: Scheduled runs](issues/25-to-9-scheduled-runs.md) (after 24)
- [26 The Example projects on 9's layout](issues/26-the-example-projects-on-9.md) (after 25)
- [27 to_9 accepted on frozen and in-use Projects](issues/27-to-9-accepted.md) (after 26)
- [28 The old shell deleted, and 9's modules named](issues/28-the-old-shell-gone.md) (after 48)
- [29 The README tutorial and the how-tos](issues/29-the-readme-and-how-tos.md) (after 42 to 45)
- [30 The pages, the change notes and the glossary](issues/30-the-pages-and-notes.md) (after 29, 31)
- [31 The Copilot files for 9](issues/31-the-copilot-files.md) (after 42 to 45)
- [32 The {functions} placeholder and the evaluations](issues/32-copilot-functions-and-evaluations.md) (after 31)
- [34 A column carried down the chain, and backfilled](issues/34-a-column-carried-down-and-backfilled.md) (after 09, 12, 18, 22)
- [53 An INSERT fills its table by place](issues/53-an-insert-fills-by-place.md) (after 50)
- [54 The builder: shapes put in and moved](issues/54-shapes-put-in-and-moved.md) (after 53)
- [55 The builder: fuller filters and groups](issues/55-fuller-filters-and-groups.md) (after 54, and 57's answer)
- [56 The builder: latest row, running total and rank](issues/56-rows-compared-with-their-group.md) (after 55)
- [57 Prototype: live Hive in the browser](issues/57-prototype-live-hive-in-the-browser.md) (the user chooses)
- [58 The builder runs the Toolbox](issues/58-the-builder-runs-the-toolbox.md) (on its own branch; the user chooses when it lands)
- [60 The converter reads the steps, not the page's guesses](issues/60-the-converter-reads-steps-not-guesses.md)
- [61 Two silent faults in a workbook's Hive](issues/61-two-silent-faults-in-formulas.md) (after 60)
- [62 A query's types, after the attack on 60](issues/62-a-querys-types-after-the-attack.md) (after 61)
- [63 What a script does to its table, step by step](issues/63-what-a-script-does-to-its-table.md) (after 53)
- [64 SQL Builder, in a notebook](issues/64-the-builder-in-a-notebook.md) (in place of the page, 54 to 56 and 58)
- [66 Scripts as they are at work](issues/66-scripts-as-they-are-at-work.md) (after 63)
- [67 SQL Builder stands alone: files in, files out](issues/67-sql-builder-stands-alone.md) (after 64)
- [65 SQL Builder, a folder of its own](issues/65-sql-builder-a-folder-of-its-own.md) (after 66, 67)
- [68 A drawing of several named lines](issues/68-a-drawing-of-several-lines.md) (after 67)
- [59 SQL in, shapes out](issues/59-shapes-from-power-query-or-hive.md) (after 65, 68)
- [69 Any workbook: its Hive, and a drawing where one fits](issues/69-any-workbook-its-hive-and-a-drawing-where-one-fits.md) (after 59)
- [70 The Upgrade checks the tables an older convert made](issues/70-the-upgrade-checks-converted-tables.md) (after 66)
- [71 Usability tests for SQL Builder](issues/71-usability-tests-for-sql-builder.md) (after 65)

### The sweep before release (2026-12-25)

The user: "take a sweep of the architeture and look for refactor opportunities", and a messy 8.10
Project upgraded, "one before and after the changes". `main` still holds 8.10, so all of it is 9.0.

- [72 The files a Project holds, without Jupyter's copies](issues/72-the-files-a-project-holds.md)
- [73 A column change reads Building blocks afresh each Run day](issues/73-a-column-change-reads-blocks-afresh.md)
- [74 Quotes and comments in Hive read in one place](issues/74-quotes-and-comments-read-in-one-place.md)
- [75 The type of +, -, * and /, by Hive's own rule](issues/75-the-type-of-a-sum.md)
- [76 Three names read right: a Hive variable's, a workbook header's, a Database's in capitals](issues/76-three-names.md)
- [77 The tables an Unchecked statement names, by sqlglot](issues/77-tables-an-unchecked-statement-names.md) (after 74)
- [78 One reader of what a Project file imports](issues/78-one-reader-of-imports.md) (after 72, 74)
- [79 The columns a SELECT gives, and what * stands for](issues/79-the-columns-a-select-gives.md) (after 74, 76, 77)
- [80 A table file with a byte order mark, read alike everywhere](issues/80-a-byte-order-mark.md) (after 73, 78)
- [81 A reserved name, quoted where a name is written](issues/81-a-reserved-name-quoted-where-it-is-written.md) (after 76, 79)
- [82 The messy Upgrade, before: what a year of hurried use breaks](issues/82-the-messy-upgrade-before.md)
- [84 A Scheduled run made before 9 runs as it was](issues/84-a-run-made-before-9-runs-as-it-was.md) (after 72)
- [85 The Upgrade proves each table gives the Hive it gave](issues/85-each-table-gives-the-hive-it-gave.md) (after 72)
- [86 The Upgrade stops only for what a working table needs](issues/86-the-upgrade-stops-only-for-what-a-table-needs.md) (after 84, 85)
- [87 What the Upgrade says of a converted table, and what its lines do](issues/87-converted-tables-after-the-upgrade.md) (after 74, 75)
- [88 A run made before 9 keeps its order, and a DELETE keeps its place](issues/88-a-run-keeps-its-order.md) (after 77, 84)
- [89 What the Upgrade's proof lets through, and what its words get wrong](issues/89-what-the-proof-lets-through.md) (after 86)
- [90 Values and types a Conversion loses](issues/90-values-and-types-a-conversion-loses.md) (after 87)
- [91 What an upgraded Project still loses in production](issues/91-what-an-upgraded-project-still-loses.md) (after 89)
- [92 After the Upgrade, each action says what is true](issues/92-after-the-upgrade-each-action-says-what-is-true.md) (after 89)
- [93 Where the Upgrade still stops, or its words mislead](issues/93-where-the-upgrade-stops-or-misleads.md) (after 91)
- [94 Hive convert still misreads, and the tables it left in 8.10](issues/94-hive-convert-still-misreads.md) (after 90)
- [83 The messy Upgrade, after: the first round replayed, and a new one](issues/83-the-messy-upgrade-after.md) (last)
- [33 The usability round, and toolbox-9 into dev](issues/33-the-usability-round-and-the-merge.md) (last)
- [42 One import: 9's final names](issues/42-one-import.md) (after 27)
- [43 A Project of 9 that knows itself](issues/43-the-project-knows-itself.md) (after 27)
- [44 A table's file kept true: edits, promotion and the Run day](issues/44-a-tables-file-kept-true.md) (after 27)
- [45 Conversions that take the user's scripts, and say what they did](issues/45-conversions-that-say-what-they-did.md) (after 27)
- [46 The conversion tests ported to 9](issues/46-conversion-tests-ported.md) (after 45)
- [47 The Project, run, lineage and admin tests ported to 9](issues/47-project-run-and-lineage-tests-ported.md) (after 43, 44)
- [48 The dev tools off the old shell](issues/48-tools-off-the-old-shell.md) (after 29, 30, 31, 46, 47)
- [49 One path, and the folders](issues/49-one-path-and-the-folders.md) (after 28)
- [50 9's own words, and the raise](issues/50-nines-own-words-and-the-raise.md) (after 49)
- [51 ORC or PARQUET, by the user's choice](issues/51-orc-or-parquet.md) (after 45)
- [52 Files read as they are, everywhere](issues/52-files-read-as-they-are.md) (after 29, 51)

The waves, each ticket's `Blocked by:` deciding: 01; 02; 03 and 04; 05, 06 and 20; 07, 11
and 18; 08, 12 and 19; 09 and 10; 13, 21 and 22; 14, 15 and 34; 16; 17; 23; 24; 25; 26; 27; 28; 29,
30 and 31; 32; 33.

### Who owns which file

| File | Tickets, in order |
|---|---|
| `.github/workflows/dev.yml`, `.claude/hooks/drift_gate.py` | 01 |
| `sqlglot_composer/core/`, `__init__.py` | 02 |
| `checks.py`; `tools/export_clean.py` | 01 (the branch), then 03 (the hash list) |
| `tools/toolbox_registry.py` | 02, 04, 20, then 17, then 28 |
| The table objects' module | 04, 05, 11, 12, 34 |
| The Project's module | 06, 07, 08, 09 (`new_scheduled_run`), 22 (the Reference sheet), 34 |
| `project_templates.py` | 08, 09 (the Scheduled run template), 17 (the onboarding notebook) |
| `sqlglot_composer/schedule/` | 09, 34 |
| `sqlglot_composer/onboarding/` | 10 (its `__init__.py`, adding), 13, then 14 and 15 (each its own file), 16 |
| `sqlglot_composer/lineage/`, `html_page.py` | 18, 19 |
| The builder's generator | 20, 21 |
| `upgrades.py` | 23, 24, 25 |
| `example_projects/` | 26 |
| `tests/upgrade_from/8.13/` | 27 |
| `version.txt`, the old shell | 28 |
| `worked_examples/`, `docs/clean-branch-readme.md` | 29 |
| `docs/main/`, `CHANGES.md`, `CONTEXT.md` | 30 |
| `tools/copilot_sources/`, `copilot/`, `tools/copilot_files.py` | 31, 32 |

Tickets that share a file wait on each other through `Blocked by:`; a wave's tickets share none.

## Decisions so far

(each ticket's pointer, as it resolves)

- 01: `toolbox-9` cut from dev; CI and the drift gate cover it; the merge-forward rule in `docs/agents/issue-tracker.md`.
- 02: the engine's 19 modules in `sqlglot_composer/core/`, unchanged (e397f7a2).
- 03: the folder check and the export's hash list walk every subfolder (6d9b291a).
- 04: `tables_9.py`'s `SavedTable`, a table one imported file; ADR 0018 (cd200cd3).
- 05: a table's methods, `hive()`, `preview()`, `rows()`, `write()`, `lineage()`, `export()` (f88fae77).
- 06: `project_9.Project`, its tables by Database folder and its Decision lines; `Project.table` imports a table's file, the offline policy entry the user OK'd (85db10c0).
- 20: the builder page, `builder_page.py`, offline, saving a Formula workbook; ADR 0019 (b99b06dc).
- 07: `Project.check(query=None)`, what is left half done first: open Decision lines, a stale `.hql`, a table file that doesn't import, a pasted Toolbox that doesn't match (c721622c).
- 11: `SavedTable.promote()`, the Prod copy with its Building blocks, the Lineage state recorded, each Scheduled run's import line printed and none edited (c7a95fb1).
- 18: the lineage modules in `sqlglot_composer/lineage/`, read from tables' files (7bf0c0ec). With 07 and 11, project_9, tables_9 and the lineage modules import each other as modules (97530c8f): a later ticket imports them the same way.
- 08: `project_9.start()` makes a Project's folders and `admin/` (databases.py, the version file, removed/, lineage/, templates/, log.csv, workbench.ipynb, warehouse.py); `log_action` and `logged_sends` write `admin/log.csv` (6cf8521b).
- 12: `SavedTable.change(execute, ...)`, ADD COLUMNS or CHANGE COLUMN ... CASCADE, ADD PARTITION, or a purging DROP TABLE alone, never a drop to change columns; `SavedTable.remove()` archives to `admin/removed/` (b2c7d1d5).
- 19: a table drawn as shapes from its Statement, `lineage.export_table_drawing`, shown on its lineage page (4e53a3d4).
- Wave 6's merge: preview(), write(), change() and remove() log themselves in `admin/log.csv` (B14); a drawn shape's text field is "code", as only the edition files may write the string "hive".

- 09 added the Scheduled run Template, Run logs and collation in `schedule/` (acd917b7).
  The loop retries whole days, warns on append, honors `leave_out` and logs each send in
  `admin/log.csv`. A scheduler needs write access to that file and its own Run log.
- 10 added `onboarding.add_table` for sources and Saved tables (b9339ac8).
  The conversion can share its overwrite checks, archive and import refresh.

- 13 converts Hive to a Saved table's Python, Hive, original and drawing (5aaa9b05).
  Each file can be kept or replaced. A replacement export uses the Python you keep.
- 21 opens a Formula workbook for editing or a table's drawing beside its code (ea70cbd0).
  `start()` installs the Project's offline builder and restores it if missing.
- 22 added the Reference sheet and Building block actions (014875d0). A Scheduled run
  keeps Hivevar defaults and overrides and runs Python steps. Removing a Building block
  checks its imports and keeps each copy in the archive.

- 14 puts each conversion Decision in the table file (888c4b59). Script tags read
  the Run day's answers. The same column name follows through later queries.
- 15 converts Formula workbooks through the same file and overwrite checks as Hive
  (834d51c1). The builder's saved workbooks and the three Copilot examples work.
- 34 added `Project.change_column` (252a76b8). Inspect the plan, answer Decisions and
  run it for the days to backfill. A stopped change resumes from its saved steps.

- 16 added `onboarding.compare(table, query=query)` (36a1b9ce). It compares Dev rows
  with the original warehouse table or query. The report beside the table keeps
  the results by Partition until the next write.

- 17 added `admin/onboarding.ipynb` (c4e630b6). Each of its four actions runs alone,
  and its builder opens locally. A new Project creates the notebook and a second
  start restores a missing copy without changing an existing one.

- 23 added the table part of `to_9` (aedae978). Upgrade starts at a recorded 8.10.
  It carries the table's logic, the definitions it uses and the original Hive.
  The notebooks and old references, including SEED, stay in the archive.

- 24 added the admin part of `to_9` (bdecc8c2). It archives the old notebooks and
  logs, installs the workbench, onboarding and builder, and carries the history
  of both logs into `admin/log.csv`. The Lineage difference reads both time formats.

- 25 completed `to_9` (d2246444). Project.upgrade() carries 8.10 through 8.13
  forward in one action. Scheduled runs keep their paths, imports replace
  project.load(), and a SELECT in a list keeps its result name. Build and Run
  still work. Project.check() lists the marks left to review. Upgrade records
  Lineage with warehouse sends blocked and restores the Project on failure.

- 35: `project_log.py` holds admin/log.csv and the one reader of the writes that reached a table; promote() logs itself and archives a copy that differs; change() writes the file and the log after each statement that works (43cf5ff8).
- 36: the Upgrade keeps a copy of the Project until it ends and puts it back after a kill, imports every planned table before it records 9.0, and marks what 9 lacks with what takes its place; `tables/__init__.py` (8fb35aa1).
- 37: the builder's script runs in the suite under node; its own values are never taken for Excel's, and names, booleans, IDs and tabs each save the right Hive or are refused (0fa660f1).

- 38: a column change can be given up with `project.cancel_column_change()`, reads an edited file again on resuming, writes no empty day unless it is in `empty_days=`, and refuses to take a column out of an ORC table (ed69d35a).
- 39: the Project lineage page and the Lineage state read each Scheduled run, built as of today with the warehouse refused; each `build_run` reads the table files afresh (6933c36b).
- 40: a stopped onboarding action undoes only its own files, a table with an unanswered Script tag is never sent, and `SavedTable.create(execute)` makes the table and logs it (a95ca809).

- 41: what 9 uses of `project.py`, `workflows.py`, `decisions.py` and `seeding.py` lives in modules of its own, which the old shell imports back until 28; a test holds that nothing 9 keeps imports it (d2f61fbf).

- 26: the Example projects are 9's own, a mart_dev and a mart_prod, with Scheduled runs as loops that write every day they add up; 8.13's are frozen in `tests/upgrade_from/8.13/`, which the old shell's tests and how-tos read until 28 and 29 (09c02932).

- 27: the Example projects at 8.10 and 8.13 and the in-use 8.10 Project upgrade whole to 9: each table's Hive the same byte for byte, each Scheduled run the same rows, each file in 9's layout or in `admin/removed/`. No fault was found (1630883c).

- 42: `from sqlglot_composer import Project, SavedTable, Table` is the one import a user's file holds (b9335c92).
- 43: one finder for both layouts; the import and `check()` say when a Project is behind, and `check()` names blanks, loops and wrong KIND or WRITE values; a bare send is one line of admin/log.csv (db821bdc).
- 44: a table's methods read its file as it is on disk; promotion never points prod at dev; CURRENT_DATE follows the Run day in a Loop; `remove()` refuses while anything imports the table (10cab09f).
- 45: a conversion names what it left out or changed, keeps what the engine refuses as an Unchecked statement, and refuses a Script tag's answer that would match no row (51ab8978).

- 29: the README tutorial and the 35 how-tos written for 9, their code run on its Example projects (7afbade3).
- 31: 22 Copilot files teach 9; 13, 14, 16 and 17 are cut (43f734c8).
- 46 and 47: what the old shell's tests held of 9 stands in 9's own, with journeys that convert, write, compare and promote; promoting again keeps a prod location set by hand (49a96a39, b70559fa, e845b612).

- 30: the overview of 9's ten actions, the gallery, CHANGES.md's 9.0 section and the glossary (d14e832f).
- 32: the Excel Copilot files list the functions the conversion takes from its own tables; the Copilot evaluation's tasks are 9's; its rounds wait for 52 (c60e5336).
- 51: `"stored_as"` in DEV or PROD, ORC or PARQUET, is each new Saved table's format; each table's file says its own (1aa56955).

- 48: no dev tool, page, Copilot file or worked example reads the old shell; every usability scenario asks for what a user does in 9 (1e02d03f).
- 52: whatever 9 does with a table's file, it reads the file as it is on disk; a restart is asked for only when it is needed; `project.export_project_lineage()` and `project.export_lineage_difference()` (837de21f).

- 28: 8.x's shell is deleted; `project.py` and `saved_tables.py` are 9's own, with a module-level `start()` and `upgrade()`; `check()` and the import say when a newer Toolbox last wrote the Project; a script or workbook is found from the Project's top too (dbd625d5, 206d3f90).

- 49: 9's path is the only one; the Hive reader is in `onboarding/`, the workbook modules in `workbooks/`; an upgraded run given a START_FROM is refused before anything is sent (fba0285d).

- 50: 9 names only its own calls, held by `tests/repo/test_calls_named.py`, and is 9.0; the joint review of 28, 49 and 50 is fixed, and what convert does with an INSERT's columns by place is 53's (eb558a5e, 32180d71, 8757550b).

- 57: the Toolbox runs in a page opened from disk, in three browsers, its Hive the same byte for byte; 58 builds it, on its own branch until the user OKs what it needs.

- 53: convert fills a table by position, as Hive does, by one function; its oracle runs script and code apart (7e8f106c, 490bab5f). What a script does to its table in order is 63's.

- 60 to 62: a query's column takes its type and its blanks from the steps that made it; the Workbook check's executor does what Hive 3.1.3 does; 200 random chains run against an evaluator apart (1fe987a9, a5fa0e43, a91544be).

- 63: convert reads what a script does to each table, in order, in `onboarding/script_events.py`, and KIND, WRITE and the refusals come from it; a variable is filled in as Hive does by one function (8a77915b).

- 64: SQL Builder runs in a notebook on the Toolbox's own conversion, and takes the page's place; 57's way was never merged (a0e558aa).

- 66: a newest version by any type keeps its history, a day deleted and added again is one overwrite, and a backup, a rename, a view and a Database by a variable are read as Hive does (15949a09).
- 67: SQL Builder reaches no warehouse; CSVs in from inputs/, SQL that convert takes, text and a workbook out to outputs/, on one screen (08762827).

- 68: a drawing holds several named lines, each a CTE of its name; one may start from, join or stack another.

- 59, 69: SQL pasted or opened is drawn as shapes over several lines, checked against the SQL given, a part no shape says kept as written; any workbook shows its SQL (2240377a, 1bc32fe8).
- 65: SQL Builder is one folder, `sqlglot_composer/sql_builder/`, which imports nothing outside itself and works copied out alone (7fb10668, ebf28294). ADR 0021.
- 70: the Upgrade and `project.check()` name each table an older convert got wrong, from the scripts it kept (8a8821cc).

- 32: at 9.0 the held-out Copilot tasks pass 27 of 29 and the Excel tasks 117 of 124, asked once on what changed.

- 71: SQL Builder has five usability scenarios, B1 to B5, played by the suite on every push, and its saved files and screen say what they are and what comes next (8bae8e20, be822a55, 090d6b1c).

- 33: the usability round of 9.0, ten scenarios with SQL Builder's five: all pass, B4 at its second run, and what it found is fixed (8179ff3a, c0534950). dev holds 9.0; the export to main is the user's.

- 72 to 81, the refactor sweep: each reader of a file, an import, a comment, a type and a name is one function now, and most fixed a fault.
- 82 to 94, the messy Upgrade before and after: 2 rounds of testers and 3 replays. The Upgrade proves each table's Hive the same, an old run keeps 8.10's calls and order (ADR 0022), and convert has Hive's own rules for a decimal's type, a UNION ALL's and a stack's (d3e54cef).

## Resumed (2026-12-22)

The user: "Examine the commits you were not responsible for and assess whether or not you need
to refactor ... do the refactor before getting on with the open map tickets. Implement all the
remaining tickets." The [review](reports/review-of-waves-7-to-14.md) kept the code and opened
35 to 41. Waves: 35, 36 and 37; 38, 39 and 40; 26 and 41; 27; 28; 29, 30 and 31; 32; 33.

**Ticket 28 split (2026-12-23).** An [audit](reports/audit-of-the-old-shell/checked.md) of every old
test before the deletion found faults in 9 no test held, and an
[inventory](reports/audit-of-the-old-shell/inventory.md) that no small green state stood between 28
and 29 to 31. 42 to 50 are the pieces. Waves: 42, 43, 44 and 45; 29, 31, 46 and 47; 30 and 48; 28;
49; 50 and 32; 33.

**The user, 2026-12-23 ("all your picks. make sure we can save as ORC or PARQUET").** Dev is pushed
after the drift review; the raise to 9.0 at ticket 50; a Scheduled run's own lineage page and `.hql`
file go; `seed_copy`, `write_table_reference` and `export_hive` go; the offline and code audit lists
follow a renamed or moved file, allowing nothing new; one usability round after ticket 50. A Saved
table is stored as ORC or PARQUET, by the user's choice, wherever 9 makes, converts, promotes,
upgrades or changes one.

**The user, 2026-12-23, later ("yes").** Dev is pushed whenever a group of tickets passes the whole suite
and its drift review; `main` stays the user's to push. The planning research is in
`.scratch/toolbox-9/research/`.

**F1 closed (the user, 2026-12-23: "I'm not testing any orc at work. can this be panned around?").** 9
never takes a column out of an ORC table and asks nobody to test it: the refusal gives the code that keeps the
column and writes NULL in it. A Parquet table can lose a column. To lose one from an ORC table for good,
make the table again without it, or as PARQUET, where its write can give every row again.

## Hand-off (2026-12-21)

Wave 14 passed at both sqlglots. The user stopped the build here, requested an
early merge to dev and discarded the unfinished wave 15. Tickets 26 to 33 are
open. AGENTS.md has the steps.
The beginner reports and the tickets' Comments keep the choices left for the user.

- 08: what start() and the workbench say about getting a first table into tables/; the name
  of `admin/log.csv` against CONTEXT.md's Admin log and Run log; what WRITE holds for a
  History table in the Saved table template; project_version.txt keeping 8.x's form.
- 12: public builders in `admin.py` for ADD COLUMNS, CHANGE COLUMN and the purging DROP
  TABLE, so `tables_9.py` stops reaching admin's private names (PRIVATE_SEAMS lists ten);
  `lineage_state.py` still asks 8.x's registry whether a gone table was removed, so after
  remove() it prints that the registry doesn't mark it removed.
- 05, 06, 07, 11, 18, 19 and 20: the beginner readers' open stops, in their reports.
- 09 and 10 also record the History table's WRITE question. Ticket 09 provides 9's own
  Scheduled run Template and keeps the engine's older examples untouched.

- The review of 2026-12-22: B21-10, whether an Upgrade rewrites `admin/builder.html`; U11, whether to fold the steps
  to 8.11 to 8.13 into `to_9`.

## Out of scope

- Hive edited as shapes in the builder (planning ticket 10).
- Upgrades from before 8.10.
