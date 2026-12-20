# The loop section and the Run log

Type: task
Status: open
Blocked by: 01
Size: L
User-facing: yes

## Question

A new Scheduled run's Days and Loop cells in place of its Build and Run cells, each failed day
skipped and logged, and the admin notebook that collates every Run log (map Q1, Q4, Q5;
Toolbox 9 ticket 06 Q2, Q3).

## Settled

Map Q1, Q4, Q5.

## Done when

- **The template's loop section**, every line visible, such as:

      # Days: where the loop starts and ends
      first_day = earliest_partition(job_events.dt, query)  # or as_day(latest_partition(...)) + one day, or a date
      last_day = today_in("America/Chicago")                 # or RUN_DATE, or a date
      days = days_between(first_day, last_day)

      # Loop: each Run day built and sent
      log = run_log()
      for day in days:
          with log.day(day):  # as of day; a failure printed and logged, the next day run
              built = project.build_run(statements, run_values={}, leave_out=[])
              built.run(query, execute)
      log.done()            # the failed days, as days = [...]

  The Steps text says how to seed (a wide range) and then run daily (`first_day = last_day`).
- **`run_log()`** writes `scheduled_runs/<name>/run_log.csv` beside the notebook, a line per
  Run day appended (the run's start, the Run day, ok or failed, the error's type and first
  line); `log.day(day)` runs its block `as_of(day)`, catches an error, prints it, logs it and
  goes on; `log.done()` prints the failed days as `days = [...]`, or that none failed. A run
  that isn't a Scheduled run's notebook is refused, as `build_run` refuses one.
- **`START_FROM`** within a day still works as 8.12's does; the loop doesn't need it.
- **`admin/run_logs.ipynb`**, made by `project.start()` and the Upgrade (05): one cell,
  `project.collate_run_logs()`, which reads every `scheduled_runs/*/run_log.csv` and writes
  `admin/run_log.csv`, sorted by Run day then run, and prints the failed lines.
- Tests through the notebook as a scheduler runs it, on the Example database: three days, the
  second failing, the third run, the log's three lines, the printed `days = [...]`.

## Files

- `sqlglot_composer/scheduled_runs.py`: `run_log`, its `day` and `done`.
- `sqlglot_composer/project.py`: `new_scheduled_run`'s template, `collate_run_logs`, `start()`.
- `sqlglot_composer/project_templates.py`: the Scheduled run template, and `run_logs.ipynb`'s.
- `tests/test_scheduled_runs.py`, `tests/test_run_logs.py`: new tests.
- `sqlglot_composer/public.py` and `tests/repo/test_toolbox_checks.py` (`PUBLIC_NAMES`,
  `PROJECT_NAMES`), and the README's name count in `docs/clean-branch-readme.md`, for any new
  public name.
- Any existing test that pins the Scheduled run template's or `project.start()`'s text or
  files (such as the Example projects' and the how-to's generated copies), and the generated
  files their generators write again (`example_projects/`, `docs/main/`).

## Comments
