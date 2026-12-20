# The catch-up loop is the user's cell; its helpers are the Toolbox's

Status: accepted 2026-12-20, built by Toolbox 8.13; supersedes ADR 0011's line "Should a
day-at-a-time workflow come back, it is written with `partition={...}` in the user's own loop,
not in the Toolbox", and leaves the rest of ADR 0011, a table's partitions its own, as it is

ADR 0011 took days out of the Toolbox: a table's partitions are any columns, and a
day-at-a-time workflow, should it come back, was to be written in the user's own loop. It came
back. A Scheduled run that missed days, or a new one that should first fill every day a table
holds, needs to run its Statements once for each of those days, as of that day, and the user's
own loop got the days wrong in ways the Toolbox could get right: a Partition written as
20260924 in one table and "2026-09-24" in another, today on a fixed offset that is an hour off
for half the year, and a failed day that stopped every day after it.

So in 8.13:

- **The loop is the user's cell.** Each new Scheduled run has a Days cell, where the user
  writes the days, such as `days_between(earliest_partition(job_events.dt, query),
  today_in("America/Chicago"))`, and a Loop cell, `for day in days: with log.day(day): ...`,
  that builds and sends the run's Statements once for each. The loop's bounds stay the user's:
  the Toolbox finds no gap, keeps no target table, and writes no log table in the warehouse.
- **Its helpers are the Toolbox's.** `days_between`, `as_day`, `earliest_partition` beside
  `latest_partition`, `today_in(zone)` on a zone's own clock, `as_of(day)`, and `run_log()`,
  whose `log.day(day)` runs each Run day as of that day and whose `log.done()` prints the days
  that failed as a `days = [...]` line to paste back in.
- **A failed day doesn't stop the run.** Its error is printed and written in the Run log, the
  rest of that day skipped, and the next day run, so the notebook ends as a success for the
  scheduler: the Run log, `run_log.csv` beside the notebook, and `admin/run_log.csv`, which
  `project.collate_run_logs()` writes from all of them, say which days failed.
- **Still no day in a table.** A Run day is the run's, never a table's: `today()`, `today_in()`
  and each Run value built on them give it, and a table's partitions stay its own (ADR 0011).

## Consequences

- A Scheduled run made before 8.13 keeps its Build and Run cells: an Upgrade never changes a
  file in `scheduled_runs/<name>/` beyond its lines, and how-to 31 shows how to add the loop by
  hand.
- A scheduler sees a run whose days failed as a success; the user reads the Run log for them.
- A Run value that reads a table, such as its latest Partition, gives the same on every Run
  day: only what is built on today() moves with the loop.
