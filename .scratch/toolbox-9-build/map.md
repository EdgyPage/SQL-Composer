# Toolbox 9, the build

Label: wayfinder:map

The build of the Toolbox 9 spec, [spec.md](spec.md), charted by the planning map
(`.scratch/toolbox-9/map.md`), whose eleven resolved tickets hold every decision. Built by the
phased build (`.claude/workflows/phased-build.js`), each ticket fresh in its own worktree, on
the branch `toolbox-9` (ticket 01), never on dev until ticket 13.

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
- **The old shell stays beside the new one** until ticket 10, so each ticket leaves the whole
  suite green; new modules may carry a working name (`project_9.py`) that 10 renames.
- **The engine is moved, never changed** (ticket 02): a test of it that must change says the
  move changed behaviour; stop and ask.
- The user's logic code (`statement`, `FROM`, `SELECT`, `AS`, conditions, joins, windows) is
  unchanged in 9: a rule of the build (planning 08 Q2).
- No Upgrade step moves, renames or takes out a file in `scheduled_runs/<name>/`.
- The raise to 9 is the user's word, asked in ticket 10 before `version.txt` changes.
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

## Tickets

- [01 The toolbox-9 branch and its CI](issues/01-the-branch-and-its-ci.md)
- [02 The engine into core/, and a check that walks subfolders](issues/02-the-engine-into-core.md)
- [03 One file per table, and Table and SavedTable](issues/03-one-file-per-table.md)
- [04 The Project, its check, and the workbench](issues/04-the-project-and-the-workbench.md)
- [05 Scheduled runs on the new layout](issues/05-scheduled-runs-on-the-new-layout.md)
- [06 Adding, promoting and changing a table](issues/06-adding-promoting-and-changing.md)
- [07 Convert, the workbook path and compare, in onboarding/](issues/07-convert-in-onboarding.md)
- [08 Lineage on the new layout, and each table drawn](issues/08-lineage-and-the-drawing.md)
- [09 The builder page](issues/09-the-builder.md)
- [10 to_9, and the old shell deleted](issues/10-to-9-and-the-old-shell-gone.md)
- [11 The README tutorial, how-tos and gallery](issues/11-the-docs.md)
- [12 The Copilot files for 9](issues/12-the-copilot-files.md)
- [13 The usability round, and toolbox-9 into dev](issues/13-the-usability-round-and-the-merge.md)

The waves: 01; 02; 03 and 09 (09 starts after 02); 04; 05, 06, 07 and 08; 10 (after 09
resolves, which waits on 08 for its drawings); 11 and 12; 13.

### Who owns which file

| File | Ticket |
|---|---|
| `.github/workflows/dev.yml`, `.claude/hooks/drift_gate.py`, `tools/export_clean.py` (the branch) | 01 |
| `sqlglot_composer/core/`, `checks.py`, `tools/toolbox_registry.py`; `tools/export_clean.py` (the hash list) | 02 |
| The table objects' module, `docs/adr/0018-*` | 03, then 06 (`promote`, `change`) |
| The Project's new module, `project_templates.py` | 04, then 05 (the Scheduled run template) |
| `sqlglot_composer/schedule/` | 05 |
| `sqlglot_composer/onboarding/` adding | 06 |
| `sqlglot_composer/onboarding/` convert, workbook, compare; `converting.py` and the workbook modules | 07 |
| `sqlglot_composer/lineage/`, `html_page.py` | 08 |
| The builder's generator and page, `docs/adr/0019-*` | 09 |
| `upgrades.py`, `version.txt`, `tests/upgrade_from/8.13/`, `example_projects/`, the old shell | 10 |
| `worked_examples/`, `docs/`, `CHANGES.md`, `CONTEXT.md` | 11 |
| `tools/copilot_sources/`, `tools/copilot_files.py`, `copilot/` | 12 |

05, 06, 07 and 08 run side by side: 06 and 07 each own their part of `onboarding/`, and
`onboarding/__init__.py` goes to 06, which 07 waits on if both need it.

## Decisions so far

(each ticket's pointer, as it resolves)

## Out of scope

- Hive edited as shapes in the builder (planning ticket 10).
- Upgrades from before 8.10.
