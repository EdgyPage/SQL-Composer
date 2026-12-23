# 01 What each part of the Toolbox is for, and what it costs

Research for `.scratch/toolbox-9/issues/01-what-each-part-is-for.md`, read 2026-12-19 on dev at
`b6da8d79`. No decision is made here: tickets 04, 07 and 08 decide.

## Method and sources

- **Lines**: `wc -l sqlglot_composer/*.py` (62,952 lines in 57 files, `version.txt` included).
- **What each part is for, and where it came from**: each module's docstring, `CONTEXT.md`'s
  entries, `docs/adr/0001` to `0016`, `CHANGES.md`'s version sections and the maps named in
  `CLAUDE.md` (`.scratch/toolbox-*/map.md`).
- **Bugs**: `git log -i -E --grep='fix|bug|wrong|broke' -- <file>` against all commits touching
  the file. A rough proxy only: history before the folder moves of 4.0 and 6.0 (ADR 0003, 0009)
  isn't followed, and a "fix" commit may fix wording.
- **What a user touches**: `example_projects/intermediate/` (110 files; 17 notebooks, 148 KB
  of notebook JSON, the Workflow notebooks 5 to 24 KB each).
- **Frequency** is judged from where the part sits in a day's work (a Table notebook, a
  Scheduled run) against a one-off (a Project action, a Workflow) or a rare event (an Upgrade,
  a workbook). It is an estimate, not a measurement.
- **The column "needed if the builder writes the logic and a Scheduled run loops by default"**
  assumes ticket 02's builder writes a table's logic by its form (in whatever form 02 picks)
  and that Q6 to Q9 of the map hold: one loop over days, Seed = the loop from an early day, a
  failed day skipped and logged. *yes* = still needed as is; *smaller* = still needed, less of
  it; *no* = exists for something the two assumptions remove.

## The costliest parts for what they give

1. **Bookkeeping that crashes the work it records.** `run_values.json`
   (`unchecked.record_run_values`) exists only so a converted table's compare can fill a query
   alone with the value the table was last written with (8.10, "compares that fill the user's
   params"). It runs after `execute(hive)` inside every write, and is the bug that cost five
   hours (`.scratch/toolbox-8-12/issues/08-a-date-run-value-stops-a-later-write.md`: `TypeError:
   Object of type date is not JSON serializable`, after the warehouse had written). A part
   serving a part serving the Conversion, met on every scheduled write. The same pattern, smaller:
   `admin/sent.csv`, the Admin log, and the Lineage state's `record_after_a_change`, each
   written as a side effect of a send or a Project action.
2. **`project.py`, 12,887 lines, 577 functions, 115 of 257 commits fix-like** (the most of any
   file). By its own section markers: start to register about 1,900 lines; check, `do_next`
   and `run_workflow` about 1,050; Conversions, batches, compare and `write_decisions` about
   5,600 (lines 3789 to 9434); promote about 1,300; remove_conversion and the Reference sheet
   about 700; load and the logic cell about 500; run_tables, seed, `build_run` and lineage
   about 1,000. Close to half of it serves the Conversion.
3. **The Conversion as a whole**, about 12,000 lines: `converting.py` 3,609 (35 of 69 commits
   fix-like), `script_tags.py` 285, `comparisons.py` 550, most of `decisions.py` 2,162, and
   the 5,600 lines of `project.py` above, plus `convert.ipynb`, the largest notebook (24 KB),
   and per table a `conversion/` folder of 4 to 6 files (`checklist.md`, `scan.md`,
   `statement.hql`, `in_dev.hql`, `compare.md`, `pivot_filters.json`). What convert becomes
   once a builder exists is open in the map's "Not yet specified".
4. **The workbook code path (8.9, ADR 0016)**, 13 files, about 11,100 lines: the five
   `workbook_*` writers and readers, `workbook_check.py`, `pivot_filters.py`, `hive_executor.py`,
   `lean_hive.py`. Built so the code path equals Copilot files 11, 12, 15, 20, 23 and 24 rule
   by rule, though ADR 0016 records that 7.2 judged Excel conversion "not going to happen often
   enough to make code for it". Met rarely. Its reader and formula tree are the likeliest
   reuse for the builder (the user's own suggestion; ticket 02 weighs it).
5. **Workflows and their runner**: `workflows.py` 2,647 (42 of 103 fix-like) plus `run_workflow`
   and `do_next`, 7 notebooks of 5 to 24 KB, each step's "done" read back from files
   (`every_dev_decision_made`, `every_batch_converted` and some 40 more predicates). The
   Decisions machinery (file-state Decisions answered in a decisions cell, written into Table
   references by a step) is what most steps wait on.
6. **The Upgrade chain**: `upgrades.py` 3,079 (20 of 39 fix-like), 14 steps; `to_7_2` to
   `to_8_10` are lines 345 to 2860, about 2,500 lines, plus `tests/upgrade_from/7.1` to `8.9`
   (of 1,527 frozen files, 9.6 MB in all). Q5 deprecates every version before 8.10.
7. **Lineage tracking beyond the drawing**: Effective logic, Lineage state and Lineage
   difference (8.8, ADR 0015), 1,758 lines plus a hook in every Project action and every
   `export_hive()`. The user asked for it; met only when something upstream changes.

## Parts that exist only to serve another part

- `run_values.json` serves compare; compare serves the Conversion.
- `pivot_filters.py` reads the mark Copilot file 24 has Copilot write, so both workbook paths
  reach one Decision.
- `workbook_check.py` and `hive_executor.py` serve the workbook path's check of itself.
- `lean_hive.py` serves the workbook writers (the user's "Hive stays small").
- The Registry (`registry.csv`, `project_files.py`) and the refuse-and-put-back of 8.11 serve
  removal and the fresh start.
- `notebooks.py` serves the Project actions that read and write notebook cells (ADR 0010's
  logic cell); `project_templates.py` serves `start` and `new_*`.
- Database modules (`references/ops.py`) and the Reference sheet are written by refresh steps
  so Table references can be imported by Database (7.0); `refresh_reference_sheet` is a step
  in two Workflows.
- `START_FROM` and `leave_out` exist because a failed write stops the whole run; Q9 skips the
  day instead.
- `kinds.py`, `shared.py`, `public.py`, `checks.py`, `engine.py`, `trees.py` are the core's
  own plumbing, small and stable.

## Parts Copilot's role brought in

- The Copilot files themselves: 25 files, about 220,000 characters (`copilot/`), each at most
  9,000, with `tools/copilot_eval.py`, `excel_eval.py` and `metric_eval.py` to measure them.
- **Convertible Hive** (8.12): Hive Copilot writes so a Conversion takes it without a guess.
- **Steering** (8.12 tickets 04 and 05): Copilot to change only what's asked, briefly, keeping
  what worked; Copilot files only, no Toolbox code.
- The Metric request (file 19, 8.7).
- The workbook code path's shape: rule IDs that match Copilot files (F1, Q2, T1, P1, ...),
  and `pivot_filters.py`'s marks.
- Decisions that arise only from converting another's (or Copilot's) Hive: a Script tag's
  value, the name proposed for a workbook final, the database table for a pivot's cells, each
  Pivot filter, a column with no name (8.12), a guessed type.

## Part by part

Lines from `wc -l`; Bugs = fix-like commits / all commits touching the file. Frequency: D =
daily work, W = when a table is made or changed, R = rare. Needed: under the assumptions above.

### The core: writing a Statement

| Part | For | Came from | Lines | Bugs | Freq | Needed |
|---|---|---|---|---|---|---|
| `clauses.py` | Clause functions, `statement(...)` | v1/v2 | 1,923 | 12/35 | D | yes (the builder's target, unless 02 picks Hive text) |
| `conditions.py` | WHERE/HAVING/ON tests as named functions | v1 | 615 | 10/28 | D | yes |
| `calculations.py` | aggregates, row functions, date grouping | v1 | 894 | 12/28 | D | yes |
| `joins.py` | SEMI/ANTI/FULL join checks | 5.0 | 211 | 1/10 | D | yes |
| `windows.py` | windows | 5.0 | 595 | 3/14 | W | yes |
| `stacking.py` | UNION ALL, rollup, cube, is_total | 5.0 | 716 | 9/24 | W | yes |
| `tables.py` | Table reference, column, `literal` | v1 | 2,372 | 33/76 | D | yes |
| `keys.py` | Key worked out from clauses (ADR 0005) | 4.x | 521 | 5/17 | W | yes |
| `refusals.py` | Guards, Load limits, Warnings | v1 | 982 | 18/42 | D | smaller (a builder can't make most invalid states) |
| `trees.py`, `writing.py` | own tree; Hive through sqlglot (ADR 0001, 0009) | v2 | 610 + 1,316 | 5/18, 24/59 | D | yes |
| `engine.py`, `checks.py`, `kinds.py`, `shared.py`, `public.py`, `__init__.py`, `version.txt` | sqlglot range, import self-check, step kinds, shared helpers, public names, one version (ADR 0013) | v2 to 8.10 | 140+195+54+137+259+104 | small | D (silent) | yes |
| `hive_types.py` | Hive's common type, allowed type changes | 8.10/8.11 | 164 | 1/3 | W | yes |
| `running.py` | `run_query`, `run_execute`, `show_hive`, `export_hive` (ADR 0012) | 7.1 | 1,306 | 20/54 | D | yes |
| `unchecked.py` | Session settings, hand Hive, Admin log, `record_run_values` (ADR 0006) | 5.0 | 1,432 | 20/44 | D | smaller (drop `record_run_values`) |
| `admin.py` | Admin statements for your own tables | 5.0/8.11 | 1,367 | 10/30 | R | yes |
| `upkeep.py` | repair_partitions, compute_statistics, explain | 5.0 | 269 | 7/21 | R | yes |
| `describe.py` | DESCRIBE read once | 7.x | 441 | 4/9 | W | yes (feeds Table references and the builder's column lists) |
| `python_steps.py` | pandas steps declared for lineage | 7.0 | 454 | 8/18 | R | yes |

### Values filled in at run time

| Part | For | Came from | Lines | Bugs | Freq | Needed |
|---|---|---|---|---|---|---|
| `run_values.py` | a function's value traced into lineage | 8.4 | 846 | 8/20 | D | smaller (the loop's day is the main Run value) |
| Hivevars (in `run_values.py`, `.hivevars` files) | a place the warehouse fills | 8.7 | - | - | R | smaller or no (the loop passes the day) |
| `script_tags.py` | `<PARM/>` in another's Hive | 8.3 | 285 | 8/13 | R | only if convert stays |
| `seeding.py` | a History table's past rows | 8.10 | 907 | 3/6 | W | smaller (Q8: a Seed is the loop from an early day) |
| `scheduled_runs.py` + `build_run` | typed parameters, build in Lineage order, send | 8.6 | 1,160 + ~250 | 3/13 | D | yes, reshaped around the loop; `START_FROM`/`leave_out` no |
| `project.new_run_value` | writes a latest-Partition Run value | 8.5 | ~280 | - | W | smaller (ticket 03's snippet) |

### Conversion and the workbook path

| Part | For | Came from | Lines | Bugs | Freq | Needed |
|---|---|---|---|---|---|---|
| `converting.py` | another's Hive as Toolbox Python (ADR 0014) | 7.2 | 3,609 | 35/69 | R | open (map: what convert becomes) |
| `comparisons.py`, `compare_batch` | Statement vs the original | 7.2/8.0 | 550 + ~200 | 7/16 | R | only if convert stays |
| `run_values.json` | fills a compared query with the last write's values | 8.10 | ~60 | the five-hour bug | D (silent) | no |
| OVERWRITE | convert asks before overwriting | 8.12 | ~150 | new | R | only if convert stays |
| Convertible Hive | Copilot's Hive converts without a guess | 8.12 | docs only | - | R | smaller (builder path makes it the fallback) |
| `workbook_reader.py` | .xlsx read as data | 8.9 | 1,773 | 5/7 | R | maybe, as builder input (02) |
| `workbook_formula_reader.py`, `workbook_formulas.py` | formulas to Hive by file 11's rules | 8.9 | 392 + 1,892 | 1/1, 9/14 | R | maybe (02) |
| `workbook_m_reader.py`, `workbook_power_query.py` | Power Query to Hive | 8.9 | 421 + 1,390 | 0/1, 3/5 | R | smaller |
| `workbook_pivot_hive.py`, `pivot_filters.py` | PivotTables and Pivot filters | 8.9 | 1,260 + 861 | 8/11, 4/5 | R | smaller |
| `workbook_hive.py`, `workbook_totals.py`, `workbook_conversion.py`, `lean_hive.py` | a workbook's finals and totals into a batch | 8.9 | 417+215+611+92 | 6/10, 4/5, 5/6, 2/2 | R | smaller |
| `workbook_check.py`, `hive_executor.py` | the workbook's Hive run offline on its own Tables | 8.9 | 805 + 960 | 3/4, 4/7 | R | smaller or no |

### Project, Workflows and records

| Part | For | Came from | Lines / files | Bugs | Freq | Needed |
|---|---|---|---|---|---|---|
| `project.py` (all Project actions) | the Project's files made, removed, logged | 6.0 to 8.12 | 12,887 | 115/257 | W | smaller (about half serves convert) |
| `workflows.py` + runner | 7 Workflows of 1 to 8 steps, each step's state read from files | 8.0/8.1 | 2,647 | 42/103 | W | smaller (ticket 07) |
| `decisions.py` + `write_decisions` | Decisions read from Table references, answered in a cell | 8.1/8.4 | 2,162 + ~1,300 | 25/51 | W | smaller (a builder asks in its form; about half the kinds come from convert) |
| `project_files.py`, `registry.csv` | the Registry | 6.0/8.11 | 300 | 3/12 | silent | smaller |
| `notebooks.py`, `project_templates.py` | notebook JSON, Templates | 6.0/8.1 | 216 + 597 | 6/11, 12/37 | W | yes (or no if 04 picks one file per table) |
| Table notebook + `.hql` beside it | a table's logic cell (ADR 0010) and its exported Hive (8.2) | 6.0/8.2 | 2 files per table | - | D | ticket 04 decides |
| Table reference, Database module, Reference sheet | columns, types, Key; import by Database; a sheet to search | 6.0/7.0 | 1 file per table + 1 per Database + 1 csv | - | D | yes; Database modules and sheet smaller |
| Building blocks, prod copies | reused pieces; copied into prod | 6.0/8.5 | 1 file each | - | W | yes; prod copies smaller |
| `databases.py`, promote, `promoted.json` | Dev and Prod Databases (8.5) | 8.0/8.5 | ~1,300 in project.py | - | R | yes, smaller |
| `sent.csv`, `admin_log.md` | what was sent and by whom | 7.x/8.8 | 2 files | - | silent | smaller (the Q9 run log may replace sent.csv) |
| `admin/removed/` archive | removal archives, never deletes | 6.0 | folder | - | R | yes |
| `upgrades.py`, `tests/upgrade_from/` | carry a Project up a version | 7.2 | 3,079; 1,527 files | 20/39 | R | smaller (Q5: from 8.10 on; about 2,500 lines and 12 frozen versions go) |
| `lineage.py`, `project_lineage.py`, `html_page.py` | lineage pages, Markdown twins | v2/8.6/8.7 | 2,246 + 931 + 605 | 14/46, 4/15, 0/8 | R | yes (`html_page.py` is a candidate base for the builder's page) |
| `effective_logic.py`, `lineage_state.py`, `lineage_difference.py` | Lineage state and difference (ADR 0015) | 8.8 | 531 + 373 + 854 | 2/3, 5/8, 5/9 | R | yes, independent of builder and loop; a cost candidate for 08 |
| admin notebooks (check, remove, lineage, scheduled_runs, run_tables, new_block, refresh, check_references) | one-off actions by hand | 6.0 to 8.8 | 8 notebooks, 1 to 7 KB | - | R | smaller (ticket 07) |

## What this leaves for the grilling tickets

- Ticket 04: one file or two per table touches `notebooks.py`, ADR 0010, `export_hive` and the
  `.hql` beside each notebook.
- Ticket 07: the Workflow most affected by a builder is new_table (8 steps, 22 KB notebook);
  by the loop, schedule; by the open question on convert, convert and its 5,600 lines of
  `project.py`.
- Ticket 08: the lines most clearly removable under the two assumptions are the pre-8.10 Upgrade
  steps (~2,500), `run_values.json`, `START_FROM`/`leave_out`, and, if the builder replaces
  Copilot-then-convert as the main path, a large share of the Conversion and workbook code
  (~23,000 lines together), which no decision here settles.
