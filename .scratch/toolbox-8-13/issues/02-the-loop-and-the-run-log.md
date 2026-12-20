# The loop section and the Run log

Type: task
Status: resolved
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
- `tests/journeys/test_workflow_journeys.py`: `KNOWN_ACTIONS` and the scheduled-run journey,
  which reads the Days and Loop cells in place of the Build cell, and reruns a failed day by
  its `days = [...]` line in place of START_FROM.
- `tools/example_projects_page.py`: pins `conditions.utc_now` as `tests/conftest.py` does.
- `tools/example_gallery.py`'s entries and `docs/main/examples.html` (written by it) for
  `run_log` and `project.collate_run_logs`; and any test counting the gallery's entries.
- `tests/snapshot/known.txt`, `tests/snapshot/known-30.34.0.txt`: written by the whole suite
  with SNAPSHOT_WRITE=1.
- `sqlglot_composer/project_lineage.py`: `_build_call` finds `build_run` nested in the Loop
  cell (its `for` and `with`), so `export_run_hive`, `export_run_lineage` and
  `export_project_lineage` read the new template.
- Any existing test that pins the Scheduled run template's or `project.start()`'s text or
  files (such as the Example projects' and the how-to's generated copies), and the generated
  files their generators write again (`example_projects/`, `docs/main/`).

## Comments

- Tests phase: `tests/test_scheduled_runs.py` (new) pins the template's Days and Loop cells in place of Build and Run (their lines, the Steps' "wide range" and `first_day = last_day`), `run_log()`, `log.day` and `log.done` through `from sqlglot_composer import run_log` from a Scheduled run's folder (as of each day, a failure printed, logged and the next day run, the Run log's columns `run_started,run_day,result,error_type,error` appended under one header, `days = [datetime.date(...)]` printed, refused outside a Scheduled run with FileNotFoundError), and three days run cell by cell as a scheduler runs the notebook on the Example database, the second failing; `tests/test_run_logs.py` (new) pins `admin/run_logs.ipynb` and `project.collate_run_logs()` (admin/run_log.csv with a `scheduled_run` column, sorted by Run day then run, the failed lines printed, a run with no log passed over). Edited: `test_new_scheduled_run.py`'s cell order, and `run_log` in `PUBLIC_NAMES` (123 to 124) and `collate_run_logs` in `PROJECT_NAMES`. All fail at import or on the missing template and notebook; the end-to-end test's new Hive is a snapshot entry for the whole-suite phase.
- Implement phase: `run_log()` in `scheduled_runs.py` gives a `RunLog` (`day`, a context manager running its block `as_of` the day, catching `Exception`, printing and appending a line; `done`, printing `days = [...]` or "No Run day failed"), refused through `_scheduled_run_notebook`, which now takes its `why`; `RUN_LOG`, `RUN_LOG_COLUMNS` and `COLLATED_RUN_LOG` live in `project.py` (scheduled_runs.py imports project.py); `project.collate_run_logs()` prints and returns None, sorting by Run day, run, then run start; `admin/run_logs.ipynb` is `ADMIN_NOTEBOOKS["run_logs"]` (and `tests/test_project.py`'s list). Choice left open: the Days cell defaults to `first_day = last_day` (daily) with `earliest_partition(job_events.dt, query)` in its comment and the Steps, not a `<...>`, so a filled-in run builds from outside its notebook with the same three placeholders as 8.12. Left for others: `project_lineage._build_call` reads only a cell's top level, so `export_run_lineage`, `export_run_hive` and `export_project_lineage` refuse the Loop cell's nested `build_run` (outside Files); the snapshot entries (the run_log() refusal, the end-to-end Hive) are the whole-suite phase's.
- Fix phase: `test_no_template_speaks_of_a_day` lets the scheduled_run Template name `first_day` (its Days cell, by this ticket's design); `test_upgrades.py`'s `AWAITING_ITS_STEP` holds `admin/run_logs.ipynb` and `admin/templates/scheduled_run.py` until ticket 05's step makes them; how-to 28's expected Upgrade lines gain `added admin/run_logs.ipynb`. Regenerated: `example_projects/starter/` (tools/example_project.py) and `docs/main/how_to.html` (tools/how_to_page.py). Blocked: `example_projects/intermediate/` can't be regenerated, and the 26 export_run_lineage/export_run_hive failures (test_html_page, test_project_lineage, test_run_lineage_and_describe_logic, test_scheduled_runs) stay, until `sqlglot_composer/project_lineage.py`'s `_build_call` finds `build_run` nested in the Loop cell's `for`/`with` (e.g. `ast.walk` over each cell in place of its top-level `.body`) - outside Files.
- Review fixes phase: fixed `RunLog`'s `failed`/`days_run` to `failed_days`/`days_started`, and `collate_run_logs`'s comprehension to a plain loop over named `row`s (`rows`, not `lines`). Declined, one line each:
  - Standards, a class and `with log.day(day):` in place of a plain function: the ticket's Done when sets this Loop cell word for word (`log = run_log()`, `with log.day(day):`, `log.done()`), so the shape is the spec's, not the build's.
  - Standards, `day`/`done`/`run_log` not verbs: the same quoted lines name them; renaming is the map's call, not a fixer's.
  - Standards, `inspect.currentframe().f_back` as `FrameType`: every caller-frame site in the Toolbox (running.py, comparisons.py, lineage.py, upkeep.py) passes it the same way; one site checking for None would make two ways.
  - Standards, the Run log's CSV split between project.py and scheduled_runs.py: scheduled_runs.py imports project.py, so the columns live once in project.py; the writer needs the run's notebook, which only scheduled_runs.py finds.
  - Spec, `first_day = last_day` and `today_in("America/Chicago")` in the Days cell: kept, as the Implement note says; the quoted lines say "such as", and `earliest_partition(...)` stays in the comment and the Steps' seed.
  - Spec, the test exemption and `AWAITING_ITS_STEP`: already recorded in the Fix phase note; 05 removes the waiver.
  - Spec, the extra printed lines and `__repr__`: kept, each Run day's start and end shown in a scheduler's output; not public.
  - Spec, `_build_call` and `example_projects/intermediate/`: still blocked, outside Files (`sqlglot_composer/project_lineage.py`); `export_run_hive`, `export_run_lineage` and `export_project_lineage` refuse a Loop cell until `_build_call` walks each cell (`ast.walk`), and only then can `intermediate/` be written again. A ticket naming that file, or this one's Files widened, is the maintainer's.
- Wording phase: the beginner reader's report is `.scratch/toolbox-8-13/reports/02-beginner-reader-first.md` (moved there when the second report took its name). Fixed: stop 1 (run_log's first line, now a verb under 80 characters), 2 (run_log's example runs as a doctest, from `project.start()` to a failed day and `log.done()`'s printout), 4 (log.day says "as if today were that day"), 11 (digits such as 20260923), 12 (Step 5 says to put the `days = days_between(...)` line back), 14 (collate_run_logs counts lines and prints "Run day ... of the Scheduled run ..., started ...", its first line under 80 and its example run as a doctest), 15 (run_logs.ipynb says where to find the `days = [...]` line), 16 (the module docstring's "but for"), 17 (log.done's "as run_log.csv records"). Regenerated `example_projects/starter/` (tools/example_project.py). Left for the user: stops 3, 5-10, 13 and 18 (glossary, README, how-to 31, workflows.md, `_build_call`, and what a failed day means for the scheduler).
- Coordinator, 2026-12-20, on the first build's questions (the user's goal: "implement the
  8.13 and 9 tickets. merge to dev at will"):
  - `project_lineage._build_call` is in Files now (above): fix it there.
  - A failed day doesn't fail the notebook: the user, planning map Q9, "skip and go on ...
    Upstream tables I don't manage may be facing their own issues that I don't want to crash
    my run on". The Run log and `log.done()` say which days failed.
  - Inside `log.day`, a failure names only the day to run again: `built.run`'s START_FROM line
    is not printed there, so `log.done()`'s `days = [...]` is the one rerun instruction.
  - A SELECT's rows are kept: the Loop cell starts `results = {}` and each pass is
    `results[day] = built.run(query, execute)`, so `results[day]["week_totals"]`.
  - The Days cell stays daily by default, `earliest_partition(...)` in its comment, as now.
  - The names `run_log`, `log.day`, `log.done` and the `with` shape stay, as Done when quotes
    them.
  - The README, how-to 31, `docs/workflows.md`, `CONTEXT.md` and `CHANGES.md` are ticket 04's;
    `admin/run_logs.ipynb` in an Upgrade is ticket 06's. Leave them.
- Fix phase 2: `project_lineage._build_call` walks each cell (`ast.walk`), so the Loop cell's nested `build_run` is found; three E501 lines rewrapped (project.py, project_templates.py, test_upgrades.py). `test_project_lineage.py`'s `BUILD_CELL` is the Loop cell, 6 (5 is now the Days cell). `example_projects/intermediate/` written again (tools/example_project.py), so how-to 28's added `added admin/run_logs.ipynb` line is taken out again (the 8.0 step finds it there); `AWAITING_ITS_STEP` holds `scheduled_runs/weekly_team/weekly_team.ipynb`, which ticket 06's step leaves as it was (then `LEFT_AS_IT_WAS["8.13"]`). Regenerated `docs/main/how_to.html` (tools/how_to_page.py) and `docs/main/example_projects.html` (tools/example_projects_page.py, run with `conditions.utc_now` pinned as conftest pins it: the tool pins `conditions.today` but not `utc_now`, which the Days cell's `today_in` reads; that one-line pin in the tool is outside Files). Left: the two snapshot entries, the whole-suite phase's.
- Review fixes phase 2: fixed `results = {}` and `results[day] = built.run(query, execute)` in the Loop cell (and the Steps' and "What the loop prints" text); no START_FROM rerun line inside `log.day` (`run_built` checks `_RUN_DAYS_OPEN`, which `log.day` holds while its block runs; the end-to-end test pins it); `log.done()` prints `days = ["2026-09-24"]` through `python_literal`, as the Days cell reads text; the failed-day line is one function, `project.failed_run_day(row)`, "Scheduled run daily, Run day 2026-09-24, failed: RuntimeError: ...", no stray `: ` on a blank error, printed by `log.day` and `collate_run_logs` (which adds "(the run started ...)"); the Run log's row written with `csv.DictWriter` on `RUN_LOG_COLUMNS`, as it is read. Regenerated `example_projects/` (tools/example_project.py) and `docs/main/how_to.html`, `docs/main/example_projects.html` (utc_now pinned as before). Declined, one line each:
  - Standards, renaming `day`/`done` and the class with `with`: the Coordinator (2026-12-20) settled "The names `run_log`, `log.day`, `log.done` and the `with` shape stay, as Done when quotes them."
  - Standards, glossary words (Run day, Run log, Loop cell) and the public names: `CONTEXT.md` is ticket 04's, as the Coordinator's note says; `run_log` and `collate_run_logs` are this ticket's Done when and Files (`public.py`, `PUBLIC_NAMES`, `PROJECT_NAMES`).
  - Spec, Days cell order (`last_day` first, `first_day = last_day`): accepted by the Coordinator as the daily default; `earliest_partition(...)` stays in its comment.
  - Spec, tests-phase.diff missing, the extra prints and `__repr__`, `export_run_hive` in the text: notes only, already recorded above; nothing to change.
- Wording phase 2: the second beginner reader's report is `.scratch/toolbox-8-13/reports/02-beginner-reader.md`. Fixed: stop 1 (a failed day logs its error's first line with text, its spaces run together, so a Toolbox refusal gives its "What happened:" line; `test_a_refusal_is_logged_by_its_what_happened_line`), 3 (log.day, run_log and Step 5 say a failed day doesn't fail the notebook, so the scheduler shows success), 5 ("seed" now "catch up" in Step 4 and the Days cell, apart from the glossary's Seed), 6 (START_FROM's comment no longer says a failed run prints it), 8 (the Days cell's "or a parameter"), 9 (`results[day]`'s day is as `days` lists it), 10 (run_log's first line: "which runs each Run day and records how it went"), 12 (both doctests import what they use), 13 (collate_run_logs "adds nothing to the Admin log"), and stop 2 narrowed (the Run day term: a Statement built on them writes that day's Partitions; a Run value reading a table gives the same each day). Regenerated `example_projects/` (tools/example_project.py), `docs/main/how_to.html` and `docs/main/example_projects.html` (utc_now pinned as before). Left for the user: stops 2 (weekly_team's Run values ignore the Run day), 4 (rerun by a parameter), 7 (ticket 06's Upgrade), 11 (ticket 04's glossary), 14 (which day export_run_hive builds as of).
- Coordinator, 2026-12-20, on the second build's questions: Files widened (above) to the
  journey test, the Example projects page's clock, the gallery and the snapshots. weekly_team's
  Run values stay as they are (a Run value's `today()` already reads the Run day through
  `as_of`); a rerun's days come from the pasted `days = [...]`, not a scheduler parameter;
  `export_run_hive` builds as of today, as before. Resume at the whole suite.
- Fix phase 3: the scheduled-run journey runs to the Days cell (its `days`, nothing sent) in place of the Build cell, reads `results[day]` (a date, then the pasted text), and reruns the failed day by pasting `log.done()`'s `days = ["2026-09-25"]` into the Days cell and putting `days_between(...)` back, its Run log ok, failed, ok; `KNOWN_ACTIONS` rises 12 to 14, the two typed lines where START_FROM was one parameter (the Template's Step 5). `docs/main/examples.html` written again (tools/example_gallery.py) for `run_log` and `project.collate_run_logs`. Left: test_scheduled_runs.py's two teardown errors are the snapshot entries (the run_log() refusal, the end-to-end Hive), the whole-suite phase's.

## Answer

Built by the phased build (2026-12-20). A new Scheduled run's Template has a Days cell
(`last_day = today_in(...)`, `first_day = last_day` by default, `earliest_partition(...)` in its
comment and in the Steps for catching up) and a Loop cell (`results = {}`, `log = run_log()`,
`with log.day(day):` building and running each Run day as of that day, `log.done()`) in place of
its Build and Run cells. `run_log()` (`scheduled_runs.py`, public) appends a line per Run day
to `scheduled_runs/<name>/run_log.csv`, prints a failed day and goes on, with no START_FROM line
inside a day, and `log.done()` prints `days = [...]` to paste back; outside a Scheduled run's
notebook it is refused. `project.collate_run_logs()` writes `admin/run_log.csv` sorted by Run
day then run and prints the failed lines; `admin/run_logs.ipynb` is made by `project.start()`.
`project_lineage._build_call` walks each cell, so the lineage and Hive exports read the Loop
cell. The tests run three days through the notebook on the Example database, the second
failing; the journey reruns a failed day from its pasted `days = [...]`. The whole suite passes
at the pin and at 30.34.0, both snapshots written with SNAPSHOT_WRITE=1.

Waiting on others: `admin/run_logs.ipynb` written by an Upgrade is ticket 06's `to_8_13` (the
Coordinator, 2026-12-20; `AWAITING_ITS_STEP` holds it until then). The README, how-to 31,
`docs/workflows.md`, `CONTEXT.md` and `CHANGES.md` are ticket 04's.
