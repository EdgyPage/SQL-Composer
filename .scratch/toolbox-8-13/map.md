# Toolbox 8.13: the catch-up loop on today's layout

Label: wayfinder:map

Split out of the Toolbox 9 planning map (`.scratch/toolbox-9/map.md`, ticket 11, Q1), so the
user's 8.12 Scheduled runs can catch up missed days and seed tables before 9 is built. The
user (2026-12-19): "my main goal with the loop idea is to build in a section on the scheduled
runs with helper code to help run sql inside a loop from some arbitrary start point (could be
earliest available partition) to some period end. This design helps me when making tables to
seed the tables directly and then I change the loop to be run daily." The raise to 8.13 was
approved by the user: "all as you said, 8.13 approved".

**Never exported** (the user, 2026-12-19: "can we keep 8.12 off main and 8.13 off main too?
this will mean less irrelevant code for me to review when 9 lands on main", then "Force main
back to 8.10"): main goes from 8.10 straight to 9; 8.12 and 8.13 are dev's alone.

Built by the phased build (`.claude/workflows/phased-build.js`), on dev. 9's branch,
`toolbox-9`, takes 8.13 by merging dev forward.

## For you, in short

1. **A loop in each new Scheduled run.** Its Days cell says where the loop starts and ends,
   such as the earliest Partition of a table to today in your timezone; each pass runs the
   run's Statements as of its Run day, so code written for a daily run catches up unchanged.
   Seed with a wide range, then set it to run daily.
2. **Helpers that get the days right.** `earliest_partition` beside `latest_partition`,
   `as_day` for a Partition written as 20260924 or "2026-09-24", `today_in("America/Chicago")`
   on the zone's own clock, `days_between`, and `as_of`.
3. **A failed day doesn't stop the run.** Its error is printed, the next day runs, and the run
   ends printing the failed days as a `days = [...]` to paste back in.
4. **A Run log.** Each run writes a CSV beside its notebook, one line per Run day: ok or failed,
   and why. An admin notebook collates every run's log into one, sorted.
5. **`overwrite=True` goes**, as 8.12 said it would: convert takes `OVERWRITE` alone.

## Notes

- Read the Toolbox 9 map's ticket 06 (the catch-up loop) and research 03 (on the branch
  `research/toolbox-9-03`: `git show research/toolbox-9-03:.scratch/toolbox-9/research/03-latest-partition-and-today.md`)
  before any ticket: they hold the design and the tested snippets.
- What exists at 8.12 (dev at 9bb90daf): `latest_partition(column, query)` in
  `run_values.py` (a date, a number for digits such as 20260924, or text);
  `today(utc_offset_hours)` and the private `run_as_of(day)` in `conditions.py`, which an
  8.10 Seed uses, so today() and each Run value built on it give that day; `tzdata==2026.5`
  pinned. `latest_partition`'s return is unchanged in 8.13: `as_day` reads what it gives.
- A Scheduled run is `scheduled_runs/<name>/<name>.ipynb`, made by
  `project.new_scheduled_run` from `admin/templates/scheduled_run.py`; its Build cell calls
  `project.build_run(statements, ...)` and its Run cell `built.run(query, execute)`. The
  scheduler runs the notebook with no reach outside it, so its Run log is written beside it.
- No Upgrade step moves, renames or takes out a file in `scheduled_runs/<name>/` (the user,
  2026-11-14). 8.13's Upgrade leaves every existing Scheduled run as it is: the loop is in new
  ones, and how-to 31 shows how to add it to an old one by hand.
- ADR 0011 stays for Partitions; its line "a day-at-a-time workflow is written in the user's
  own loop, not in the Toolbox" is superseded by a new ADR 0017 (the loop is the user's cell,
  its helpers the Toolbox's).

## Settled (Toolbox 9 map, tickets 03, 06 and 11)

- **Q1** The loop's bounds are the user's, in a cell they edit; no target table, no gap
  detection, no log table in the warehouse (06).
- **Q2** Each pass runs as of its Run day: `today()`, `today_in(zone)` and each Run value
  built on them give that day (06 Q1 a).
- **Q3** Today is the scheduler's date when given, otherwise today in a named zone, never a
  fixed offset (map Q7); `today(utc_offset_hours)` stays for the code that uses it.
- **Q4** A failed day: its error printed, the rest of that day skipped, the next day run; the
  failed days printed at the end as `days = [...]` (06 Q3, map Q9).
- **Q5** A Run log per run, a CSV beside its notebook; an admin notebook collates them, sorted
  (06 Q3b).
- **Q6** Terms: **Run day** and **Run log** (`CONTEXT.md`).
- **Q7** 8.13 drops `overwrite=True` (8.12's Q23).

## Tickets

- [01 The day helpers](issues/01-the-day-helpers.md)
- [02 The loop section and the Run log](issues/02-the-loop-and-the-run-log.md)
- [03 overwrite=True dropped](issues/03-overwrite-true-dropped.md)
- [04 The docs](issues/04-the-docs.md)
- [05 An in-use 8.10 Project, as a fixture](issues/05-an-in-use-project.md)
- [06 8.13: the Upgrade step and the raise](issues/06-eight-point-thirteen.md)

01, 03 and 05 run side by side; 02 waits on 01; 04 on 02 and 03; 06 on all.

### Who owns which file

| File | Ticket |
|---|---|
| `sqlglot_composer/run_values.py`, `conditions.py`, `__init__.py`'s exports | 01 |
| `sqlglot_composer/scheduled_runs.py`, `project.py`'s `new_scheduled_run`, `project_templates.py`, a new `admin/run_logs.ipynb` | 02 |
| `project.py`'s convert, `converting.py` (overwrite) | 03 |
| `worked_examples/how_to/`, README, `CHANGES.md`, `CONTEXT.md`, `docs/adr/0017-*`, `tools/copilot_sources/18_*`, `worked_examples/`, `example_projects/` | 04 |
| `tools/in_use_project.py`, `tests/in_use/` | 05 |
| `sqlglot_composer/version.txt`, `upgrades.py`, `tests/upgrade_from/8.12/` | 06 |

`project.py` is shared by 02 and 03, each a different function; 03 merges after 02 if both
touch its imports.

## Decisions so far

(each ticket's pointer, as it resolves)

- 01: the day helpers, `as_of` the one context manager (0439bc73).
- 02: the Days and Loop cells, `run_log()` with `log.day` and `log.done`, `project.collate_run_logs()` and `admin/run_logs.ipynb` (26d619e3).
- 03: convert refuses `overwrite=True`, its fix the OVERWRITE to paste (aca6fb1b).
- 04: how-to 31, ADR 0017, Run day and Run log, Copilot file 18 (not evaluated), the Example run daily_team (d069f2a9).
- 05: the in-use 8.10 Project, frozen in `tests/in_use/8.10/` with 8.10's Hive and rows beside it (2d5628c8).
- 06: the raise to 8.13 and `upgrades.to_8_13`; the Example projects frozen at 8.12 (aed808c4). Every ticket resolved: 8.13 is built, on dev, never exported.

## Out of scope

- Changing what `latest_partition` returns (it stays; `as_day` reads it).
- The builder (Toolbox 9, map ticket 11 Q1).
