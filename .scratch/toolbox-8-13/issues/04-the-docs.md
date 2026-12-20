# The docs

Type: task
Status: resolved
Blocked by: 02, 03
Size: M
User-facing: yes

## Question

What a user reads about the loop, the day helpers and the Run log.

## Done when

- How-to 31 (`worked_examples/how_to/31_schedule_a_run.py`): seed a table with a wide range and then run daily; add the loop
  to a Scheduled run made before 8.13, by hand; read a Run log and the collated one.
- `CONTEXT.md`: **Run day** and **Run log** (map Q6).
- `docs/adr/0017-the-catch-up-loop-is-the-users-cell.md`: supersedes ADR 0011's own-loop line.
- `tools/copilot_sources/18_scheduled_runs.txt`: the loop section and the helpers, written
  through `{names: ...}`; `copilot/` written again; no evaluation round (the user, 2026-12-20:
  "Write the copilot documents but don't actually test them", as 9 changes them).
- `CHANGES.md` 8.13, the README's Update bullet, `example_projects/` written again (a new
  Scheduled run there showing the loop), main's pages written again.
- The beginner reader's report linked here.

## Files

- `worked_examples/how_to/31_schedule_a_run.py`, `docs/clean-branch-readme.md`, `docs/adr/0017-*`, `docs/main/`.
- `CHANGES.md`, `CONTEXT.md`.
- `tools/copilot_sources/18_scheduled_runs.txt`, `copilot/`.
- `example_projects/`, `worked_examples/` as generated; `tools/example_project_sources/` and
  `tools/example_project.py` for the new Scheduled run; `docs/workflows.md`.
- `tools/workflow_graph.py` (the Workflows overview's Scheduled run paragraph) and
  `docs/workflows.md` it writes.
- The Toolbox's words that still teach the Build and Run cells: `export_run_hive`'s message
  and `.hql` header in `sqlglot_composer/project.py`, `build_run`'s and `run`'s printed lines
  (`results[day][...]`), the Scheduled run templates' comments, and
  `sqlglot_composer/scheduled_runs.py` (`run_log`'s clock read through `conditions.utc_now`, so
  the tests' pinned clock pins `run_started`); their tests.
- The tests that pin what these generate or count (the gallery, the how-tos, the Example
  projects, the journeys, `tests/test_copilot_files.py`), and `tests/snapshot/known*.txt`,
  written by the whole suite with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: a builder can't spawn agents, so the Copilot evaluation's round for
  file 18 is run by the coordinator after the commit; write file 18 and `copilot/`, and leave
  the round. The beginner reader's stops from ticket 02 (the glossary's Run day, Run log and
  Loop cell; the README, how-to 31 and `docs/workflows.md` still teaching the Build and Run
  cells, `results[...]` and START_FROM) are this ticket's: see
  `.scratch/toolbox-8-13/reports/02-beginner-reader.md`. A failed day leaves the notebook
  successful for the scheduler (planning map Q9): say so where the loop is taught.
- Tests phase, 2026-12-20: `tests/test_docs_on_the_catch_up_loop.py` (22 failing) reads the docs as a user does: how-to 31 (Days and Loop cells, `earliest_partition` then daily, a run made before 8.13 by hand, `collate_run_logs`/`admin/run_log.csv`, a failed day a success for the scheduler), the README's Scheduled runs and its 8.12 Update bullet, no "Build cell"/"Run cell" in the README or `docs/workflows.md` (that text is `tools/workflow_graph.py`'s), CONTEXT's Run day and Run log, ADR 0017's Status, CHANGES opening with 8.13, file 18's `{names: ...}` and text, and a new Example Scheduled run besides weekly_team (`example_project.SCHEDULED_RUNS`) with a range in its Days cell, a Loop cell and Statements reading `today()`. `test_docs_on_converting_again.py`'s CHANGES test now reads the 8.12 section, not the first.
- The user, 2026-12-20: "You can skip the 8.13 copilot related tasks that relate to user
  testing ... Write the copilot documents but don't actually test them." No evaluation round
  for file 18 in 8.13.
- Implement phase, 2026-12-20: how-to 31 rewritten around the Days and Loop cells (statements on `run_value(run_day)` reading `today()`, `earliest_partition` shown then two days run, the Run log read with pandas less `run_started`, `collate_run_logs`, "A run made before 8.13" by hand); README's Scheduled runs and its 8.12 Update bullet; CONTEXT's Run day and Run log; ADR 0017; CHANGES 8.13; file 18 (Loop in W1, Days in W2, 8,723 characters, W2's own-Statement pattern and R9's START_FROM dropped to fit); the new Example Scheduled run `daily_team` (catches up from `ops.job_events`'s oldest Partition, 15 Run days), `tools/example_project.py` pinning `conditions.utc_now`; how-to 32, the journey and `test_upgrades.py` (`DAILY_TEAM`, in `GAINED_BY_HAND["8.13"]` and `AWAITING_ITS_STEP` until the raise) follow it. Regenerated `example_projects/`, `copilot/`, `docs/main/how_to.html`, `docs/main/example_projects.html` (utc_now pinned as conftest pins it). Left: `docs/workflows.md` is `tools/workflow_graph.py`'s text (outside Files), so its two tests fail; snapshots for the whole-suite phase; `scheduled_runs.run_log` takes `now` by name, so `times_pinned` doesn't pin `run_started`; `export_run_hive`'s message and `.hql` header still say "Build cell" (sqlglot_composer, outside Files).
- Fix phase, 2026-12-20: the scheduled-run journey's KNOWN_ACTIONS raised 14 to 15: the Example project's schedule notebook now names both runs, so the journey types NAME for weekly_team. The other journey and the two Example project tests fail only on the snapshot (daily_team's new Hive), for the whole-suite phase. Blocked: `docs/workflows.md`'s two tests need `tools/workflow_graph.py`'s overview text (its "Build cell"/"Run cell" paragraph, lines 85-91) rewritten for the Days and Loop cells and `run_log`, and that tool is outside Files; `test_workflow_graph` holds the page equal to the tool's output, so the page can't be edited alone.
- Review-fix phase, 2026-12-20: fixed: `entry()` and a new `changes_section(version)` live once, in `test_docs_on_converting_again.py`, and the catch-up test imports both; the 8.13 CHANGES test reads the `## 8.13` section, not the first, so 8.14 won't break it; how-to 31's failed-day paragraph is decision bullets, and "A run made before 8.13" has a Goal, steps that say what's next, and a Done when; daily_team's `run_day` says why it wraps `today()` (it names the Run value's lineage box); file 18's R1 says what `START_FROM` is for. Regenerated `copilot/`, `example_projects/`, `docs/main/how_to.html` and `docs/main/example_projects.html` (utc_now pinned to conftest's noon).
- Review-fix phase, declined: the beginner reader's report (a builder can't spawn agents; the beginner-reader phase writes it); the snapshots (the whole-suite phase writes them with SNAPSHOT_WRITE=1; the only errors left in the touched files are snapshot teardowns); `docs/workflows.md`'s two failing tests and `export_run_hive`'s "Build cell" message and `.hql` header (`tools/workflow_graph.py` lines 85-91 and `sqlglot_composer/project.py`, outside Files, handed to the maintainer); the journey's KNOWN_ACTIONS 14 to 15 and lineage counts (they follow from daily_team, which Done when asks for); file 18's W2 own-Statement pattern (R11 points to file 03, which teaches it, and file 18 is at 8,796 of 9,000 characters); the loosened 8.12 test (no change needed, as the reviewer says).
- Wording phase, 2026-12-20: the beginner reader's report is
  [reports/04-beginner-reader-first.md](../reports/04-beginner-reader-first.md) (its worktree path written
  as `<user folder>`). Fixed: "seed" for the catch-up now "catch up" (how-to 31, README,
  CHANGES; stop 10); "runs as of" now "takes as today" (CONTEXT's Run day, how-to 31; 11);
  "the last two days" named as the 23rd and 24th (3); step 6 says the added writes keep the
  same 3 days on both Run days (5), that `results`' key is a date or the pasted text (4, also
  the README), and that the build's `results = built.run(...)`/`results["team_day"]` lines
  name one Run day's rows (1); "A run made before 8.13" step 1 imports the Table reference (17);
  the 8.13 Update bullet's convert sentence set apart (19); the Example README's weekly_team row
  says `NAME` lists both runs (9). Regenerated `example_projects/intermediate/README.md`,
  `docs/main/how_to.html` and `docs/main/example_projects.html`. Left for the user: stops 1's
  and 6's messages, 7, 8 (sqlglot_composer and its templates), 2, 5's docstring, 16, 18, 20.
- Coordinator, 2026-12-20, on the first build's block: Files widened (above) to
  `tools/workflow_graph.py` and the Toolbox's Build-cell words, done in this ticket. START_FROM
  in a loop: inside `log.day` a failure names only the day (02's Comments), so the docs say a
  failed day is run again by `days = [...]`; START_FROM stays for a run with no loop. Copilot
  file 18's header says the version.txt version; the raise to 8.13 is ticket 06's.
- Fix phase (second build), 2026-12-20: `tools/workflow_graph.py`'s Scheduled run paragraph rewritten for the Days and Loop cells, `log.day`, `run_log.csv`, `run_log()` and `log.done()`; `docs/workflows.md` regenerated by it, so its two tests pass. The two journeys' and two Example project tests' errors are only snapshot teardowns (daily_team's new Hive), for the whole-suite phase. Left: `tools/workflows_page.py`'s schedule tips (lines 174-181) still name the Build and Run cells on `docs/main/workflows.html`; that tool is outside Files.
- Review-fix phase (second build), 2026-12-20: fixed: the Toolbox's words no longer teach the
  Build and Run cells: `export_run_hive`'s and `export_run_lineage`'s lines and `.hql` header,
  `built_run_of`'s refusals, `effective_logic`, `run_values`' hivevars= fix and
  `scheduled_runs` now name the run's `project.build_run(...)` call, built as of today, or the
  Loop cell; inside `with log.day(day):` the build's and `built.run`'s lines name
  `results[day]` (how-to 31's lines and its paragraph follow); `run_log` reads
  `conditions.utc_now`, so conftest's clock pins `run_started` (in UTC), with tests in
  `test_scheduled_runs.py`; `test_upgrades.py`'s `FILES_DAILY_TEAM_ADDS` above its comment;
  `tests/markdown_sections.py` holds `markdown_section` and `context_entry`, which both docs
  tests import in place of each other's. `admin/scheduled_runs.ipynb`'s first cell now names
  the build_run call, so it waits in `AWAITING_ITS_STEP` for ticket 06's step to write it
  again. Regenerated `example_projects/`, `docs/main/how_to.html`, `docs/main/examples.html`
  and `docs/main/example_projects.html` (utc_now pinned to conftest's noon). The only errors
  left in the touched tests are snapshot teardowns, for the whole-suite phase.
- Review-fix phase (second build), declined: `project.py`'s warehouse.py text ("a Scheduled
  run's Run cell") is a Project's own warehouse.py, which only an Upgrade step rewrites
  (`upgrades.py`'s `_WAREHOUSE_WORDS_8_6`): ticket 06's raise; `tools/workflows_page.py`'s
  schedule tips (`docs/main/workflows.html`) are outside Files, handed to the maintainer;
  beginner-reader stops 1 and 6 are fixed by the above; 7 (weekly_team is the run made before
  8.13, kept as it was for the Upgrade), 8 (the Template's own examples, as every new run has
  them), 2, 16, 18 and 20 stay the user's call;
  the tests-phase diff isn't kept, and the 8.12 test is a refactor, as the reviewer says; the
  snapshots are the whole-suite phase's.
- Wording phase (second build), 2026-12-20: the beginner reader's report is
  [reports/04-beginner-reader.md](../reports/04-beginner-reader.md); the first build's moved to
  `04-beginner-reader-first.md`. Fixed: how-to 31 and the README say `START_FROM` stays `""`
  in the loop, since each Run day's build would pass over the same steps, and a failed day is
  run again by `days = [...]` (stop 1); how-to 31 names write()'s DAY, the logic cell's
  `DAY = "2026-09-24"` (2); "A run made before 8.13" imports the Table reference in the
  `# scheduled` cell (3); `build_run`'s docstring says its example line names `results`
  outside `log.day` and `results[day]` inside (6); a pasted day is looked up as
  `results["2026-09-24"]` (7, how-to and README); `keep_default_na=False` explained (8); only
  team_day has a Run log yet (9); `run_log`'s "first line with text" now "first line that
  isn't blank" (10); `tools/workflow_graph.py`'s `log.done()` "closes" now prints the failed
  days (11). Regenerated `docs/workflows.md`, `docs/main/how_to.html` and
  `docs/main/examples.html`. Left for the user: 4, 5, 12, 13, 14, 15, 16, 17.

## Answer

How-to 31 rewritten around the Days and Loop cells and the Run log, with "A run made before
8.13"; the README's Scheduled runs and Update bullet; CONTEXT's Run day and Run log; ADR 0017;
CHANGES 8.13; Copilot file 18 written, not evaluated (the user, 2026-12-20); a new Example
Scheduled run, daily_team; the Build and Run cell words gone from the Toolbox, the Workflows
overview and its page. The whole suite passes at the pin and at 30.34.0, both snapshots
written. Left for ticket 06: weekly_team.hql's header and the Project's warehouse.py words,
which only the Upgrade step rewrites. The reader's reports: `reports/04-beginner-reader.md`
and `reports/04-beginner-reader-first.md`.
