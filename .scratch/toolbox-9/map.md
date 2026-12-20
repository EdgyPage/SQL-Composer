# Toolbox 9: fewer moving parts, a builder before an LLM, and catch-up runs by default

Label: wayfinder:map

## Destination

A Toolbox 9 spec: every redesign decision settled (what stays and what goes, one file or two
per table, the HTML builder, the Workflows compressed, the catch-up loop, the move from 8.10
on), ready to break into build tickets on a build map of its own.

## Notes

- Charted 2026-12-19 from the user's request, after a scheduled run cost five hours on 8.12
  ticket 08's bug: "I want less moving pieces and to revisit assumptions about our design that
  necessitate so many moving parts and llm dependence for a user experience."
- Every ticket here is a decision, not a build. Grilling tickets call the `grilling` and
  `domain-modeling` skills; research tickets the `research` skill; the prototype `prototype`.
- Read `CONTEXT.md` and `docs/adr/` (0001 to 0016) before any ticket: 9 may overturn an ADR,
  and a ticket that does says which, so a new ADR can supersede it.
- The Toolbox at charting: 57 files, about 63,000 lines in `sqlglot_composer/`; 7 Workflows
  (change_a_saved_table, convert, new_table, promote, references, schedule, upgrade).

### Settled while charting (grilling, 2026-12-19)

- **Q1 Destination**: a Toolbox 9 spec, as above.
- **Q2 Rewrite or evolve**: not decided up front; an audit of what each part is for decides it
  (tickets 01 and 08).
- **Q3 Who 9 is for**: the user at work first (Hive, Jupyter, offline, a scheduler that catches
  up missed days). The beginner reader stays only as a check on wording, never a reason to add
  a part.
- **Q4 Copilot**: the HTML builder is the preferred path over typing to an LLM; the Copilot
  files are developed in parallel with it, the user: "I don't want any drift" between them.
- **Q5 The chain**: 9 carries a Project from 8.10 on; every version before 8.10 is deprecated,
  the user: "all versions under 8.10 are safely deprecated".
- **Q6 The loop**: the for loop is a Scheduled run's default: the update logic runs once per
  day from the day after a table's latest Partition to today. The user picks the dates; the
  Toolbox gives a reliable, timezone-proof latest-Partition-to-today snippet, the user: "I
  don't want to think too hard about accommodating every type of date pass in, but it should
  be pretty reliable to pull the latest partition from a table and calculate a difference to
  today's date".
- **Q7 Today**: a date the scheduler passes in when given; otherwise today in the Project's
  named timezone, such as "America/Chicago", never a fixed UTC offset.
- **Q8 Seed**: a Seed and catch-up are one loop, a Seed the loop from an early start day.
- **Q9 A failed day**: skip it and go on, the user: "Upstream tables I don't manage may be
  facing their own issues that I don't want to crash my run on", with a run log kept outside
  the Scheduled run's notebook saying which days failed.
- The user, on the builder: "Maybe the html builder can work with our existing excel
  conversion code" (ticket 02 weighs it).

## Tickets

- [01 What each part of the Toolbox is for, and what it costs](issues/01-what-each-part-is-for.md) (research)
- [02 The HTML builder's design fork](issues/02-the-html-builders-fork.md) (research)
- [03 A reliable latest Partition and today](issues/03-latest-partition-and-today.md) (research)
- [04 One file per table?](issues/04-one-file-per-table.md) (grilling, after 01)
- [05 The HTML builder, rough](issues/05-the-html-builder-rough.md) (prototype, after 02)
- [06 The catch-up loop as the default Scheduled run](issues/06-the-catch-up-loop.md) (grilling, after 03)
- [07 The Workflows compressed](issues/07-the-workflows-compressed.md) (grilling, after 01 and 04)
- [08 Rewrite or evolve, and the move from 8.10](issues/08-rewrite-or-evolve.md) (grilling, after 01, 04 and 07)

## Decisions so far

<!-- one line per resolved ticket: its name as a link, and the gist -->

- [What each part of the Toolbox is for, and what it costs](issues/01-what-each-part-is-for.md):
  the Conversion (about 12,000 lines), `project.py` (12,887) and the workbook path (11,100)
  cost most; `run_values.json`, `START_FROM` and `leave_out` aren't needed under the builder
  and the loop; the Upgrades before 8.10 go (Q5).
- [The HTML builder's design fork](issues/02-the-html-builders-fork.md): a page from disk can't
  run Python or an SQL engine; cheapest and least drift is a recipe the Toolbox writes as Hive,
  best a Formula workbook through the existing Excel conversion, one reader for the builder
  and Copilot.
- [One file per table?](issues/04-one-file-per-table.md): yes, one `.py` per table (its
  `Table(...)`, Decisions and logic) in a folder per Database, `tables/<db>/<table>.py`, the
  `.hql` beside it; one shared workbench notebook; no `exec` (ADR 0010 superseded), no
  generated per-Database files.
- [The Workflows compressed](issues/07-the-workflows-compressed.md): no Workflow notebooks,
  each Workflow one action answered in the table's file; `Table`, `SavedTable(Table)` and
  `Project` objects; the one-time machinery in `onboarding/` with its own notebook beside the
  daily workbench; one Toolbox folder with subfolders, its import check walking them.
- [Rewrite or evolve, and the move from 8.10](issues/08-rewrite-or-evolve.md): keep the SQL
  engine in `core/` unchanged, rewrite the shell; the user's logic code unchanged; one `to_9`
  Upgrade after the steps to 8.12, Scheduled runs rewritten only line by line; 8.12 to main
  first.
- [The HTML builder, rough](issues/05-the-html-builder-rough.md): shapes joined by lines,
  each a step showing its rows, drawn by the lineage pages' module so they look alike.
- [The builder and the Copilot files in step](issues/09-builder-and-copilot-in-step.md): both
  written from what the Excel conversion reads, two tests holding them; the builder opens a
  workbook Copilot drafted; the Workflow Copilot files cut.
- [The builder and someone else's Hive](issues/10-the-builder-and-other-peoples-hive.md): the
  builder page is the one door for drawing, a workbook or a Hive conversion; Hive converts in
  Python and opens there drawn read-only; Hive edited as shapes ruled out for now.
- [The build order, and what ships as 8.13](issues/11-the-build-order.md): 8.13 (approved)
  ships the loop helpers and Run log on today's layout; 9 is built on a `toolbox-9` branch in
  eight phases; the spec and a fresh build map come next.
- [The catch-up loop as the default Scheduled run](issues/06-the-catch-up-loop.md): a visible
  loop section of each Scheduled run, from a start the user picks (such as the earliest
  Partition) to an end, each pass as of its Run day; helpers in the Toolbox; a failed day
  skipped; each run's CSV Run log in its own folder, collated by an admin notebook.
- [A reliable latest Partition and today](issues/03-latest-partition-and-today.md): `tzdata`
  is pinned already; `today_in(zone)`, `as_day`, `days_to_run` snippets tested; `SHOW
  PARTITIONS` for the latest.

- **Destination reached, 2026-12-19**: the spec is
  [`.scratch/toolbox-9-build/spec.md`](../toolbox-9-build/spec.md), built through
  `.scratch/toolbox-9-build/map.md`; 8.13 through `.scratch/toolbox-8-13/map.md`. This map is
  closed.

## Not yet specified

- Nothing yet: the last fog became The builder and the Copilot files in step, The builder
  and someone else's Hive, and The build order (2026-12-19).

## Out of scope

- Upgrades from any version before 8.10 (Q5).
