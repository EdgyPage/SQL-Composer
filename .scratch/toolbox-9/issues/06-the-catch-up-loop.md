# The catch-up loop as the default Scheduled run

Type: grilling
Status: resolved
Blocked by: 03

## Question

With the loop the default (Q6), a day that fails skipped (Q9) and today from the scheduler or
the Project's timezone (Q7): what does a Scheduled run's notebook hold, and what does the user
set? Its parameters (start day, end day, or none for "from the latest Partition to today");
which table's latest Partition it reads; a Rebuilt table, written whole, in a loop (once, or
each day); a History table; a table with no days; what reads a table the loop has not yet
caught up; the run log outside the notebook (Q9) and how a later run retries a skipped day;
and a Seed as the loop from an early start (Q8). Overturns or keeps ADR 0011 (tables have no
days).

## Answer

Grilled 2026-12-19. The user set the frame: "my main goal with the loop idea is to build in a
section on the scheduled runs with helper code to help run sql inside a loop from some
arbitrary start point (could be earliest available partition) to some period end. This
design helps me when making tables to seed the tables directly and then I change the loop to
be run daily." So no automatic catch-up engine: no target table, no gap detection; the loop's
bounds are the user's, in a cell they edit.

- **The Run day, and as of** (Q1 a): each pass of the loop builds and runs as of its Run day:
  `today()` in the user's logic, and each Run value built on it, gives that day, so code written
  for a daily run catches up unchanged. Passing the day in explicitly stays open to the user.
- **The loop section** (Q2), in place of today's Build and Run cells, every line visible:

      # Days: where the loop starts and ends
      first_day = earliest_partition("source_db.events", query)  # or latest_partition(...) + 1 day, or a date
      last_day = today_in("America/Chicago")                      # or RUN_DATE, or a date
      days = days_between(first_day, last_day)

      # Loop: each Run day built and sent
      for day in days:
          with as_of(day):
              built = project.build_run(statements)
              built.run(query, execute)

  Seeding is a wide range; daily is `first_day = last_day` or `latest_partition(...) + 1 day`.
  A Seed is this loop (map Q8).
- **The helpers live in the Toolbox** (Q4): `earliest_partition`, `latest_partition` (a day,
  whatever the column's format), `today_in(zone)`, `days_between`, `as_of`, tested as research
  03's snippets are.
- **A failed day** (Q3, map Q9): its error printed, the rest of that day skipped, the next day
  run; at the end the run prints the days that failed as a `days = [...]` to paste back in.
- **The run log** (Q3b b): the scheduler runs a script with no reach outside it, so each run
  writes its own CSV log in its own folder, `scheduled_runs/<name>/` (the user: "this helps me
  look specifically at a script's run log"): the run, the Run day, ok or failed, the error.
  An admin notebook reads every such log in its expected place and writes one run log, sorted
  (the user: "Admin script reads in all the csvs in the expected locations in scheduled run
  logs"). Writing a new file there moves none (CLAUDE.md's rule for `scheduled_runs/`).
- **ADR 0011** stays for Partitions (any columns, none a day to the Toolbox); its "a
  day-at-a-time workflow is written in the user's own loop, not in the Toolbox" is superseded:
  the loop is the user's cell, its helpers the Toolbox's. The build writes the new ADR.
- **Terms for the glossary**, written when 9 is built: **Run day** (the day one pass of a
  Scheduled run's loop runs as of) and **Run log** (a Scheduled run's own CSV of each Run day's
  outcome, and the admin notebook's sorted collation of them).
- Dropped while grilling: a target table whose Partitions pick the days, gap detection, and a
  log table in the warehouse.
