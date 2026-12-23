# The dev tools off the old shell

Type: task
Status: resolved
Blocked by: 29, 30, 31, 46, 47
Size: M
User-facing: no

## Question

What in `tools/` still imports what 28 deletes.

## Settled

Step 28e of the [inventory](../reports/audit-of-the-old-shell/inventory.md).

## Done when

- No file in `tools/`, `worked_examples/`, `docs/`, `copilot/` or `.claude/` imports or teaches a module 28
  deletes; a test holds it. The usability scenarios, their Projects and the journeys are 9's.
- `tools/in_use_project.py` is cut to what its test calls.

## Files

- `tools/`
- `tests/`

## Comments

- Coordinator, 2026-12-23. Already done elsewhere: `tools/workflow_graph.py` and `docs/workflows.md` are gone (30), the
  how-to page (29), the Copilot evaluation's tasks and scorer (32), and the scenarios' `reads.json` names main's
  files (1884e4c8). The usability scenarios still ask for 8.x's Workflows and start from 8.13's frozen Project: rewrite each
  dev scenario, W1 to W14 and E1 to E4, and the held-out H1 and H2, for what a user does in 9, a table stored as Parquet
  (ticket 51) and a changed column among them; drop one whose job 9 no longer has, and say which.
  No scenario is run here. `docs/usability-loop.md` says what is true of them.
- **Tests phase.** New: `tests/repo/test_off_the_old_shell.py`, on the text of every file in `tools/`, `worked_examples/`, `docs/`, `copilot/` and `.claude/`, and on what `tools/in_use_project.py` defines against what its two tests read. Changed to 9: `tests/test_usability_loop.py` (its runs hold a Project `Project.start()` made; `onboarding.ipynb` and `workbench.ipynb` take the Workflow notebooks' place in the score; the warehouse keeps a changed column and a table's format), `tests/journeys/test_usability_scenarios.py` (each scenario's words, key and starting Project are 9's, a dev scenario each for Parquet and a changed column, and `docs/usability-loop.md` names the scenarios that start from a Project) and `tests/test_in_use_project.py` (the test of the generator's refusal is dropped, as the generator goes). The seam is `usability_loop`'s and `SavedWarehouse`'s public calls and each scenario's own files; `test_each_scenarios_reference_end_passes_its_answer_key` holds each rewritten scenario to its key. Readings to confirm: a cell added to the workbench fails no run, as the README has the user run `promote()` and `change(...)`, which it has no cell for; the four blocks of `docs/main/examples.html` that import 8.x's `project` come from docstrings in `sqlglot_composer/`, outside Files, so the test lists them for ticket 28.
- **Implementation phase.** `tools/in_use_project.py` is cut to what its tests call; `tools/usability_loop.py` finds and scores 9's Project; `tools/workflow_warehouse.py` keeps an added, renamed or retyped column and a table's format, and reads `DATE '2026-09-21'` as a Loop writes it. Every scenario is rewritten in `tools/usability_scenario_files.py` and built again, none dropped. W3 is the Parquet table; W5 is now the added column, in place of the day it removed. 9 has no Seed and names no Original, so: W7 lost its seed limit; W11 loads its past days through a Scheduled run's Loop; W12 lost the original's past days and its compare, and keeps the New-rows write; W13's history tables start empty, so a copy can match its original. W8's Run days are the week's seven, so its key starts two days before Monday, as `mart_prod.team_days` rewrites three days. H2's key asks for 9.0, or the Toolbox's version once later: until the raise only its reference end reaches that, so give it to no agent before then. Outside Files, as the first comment asks: `docs/usability-loop.md`. New Hive and message text from these ends isn't in `tests/snapshot/known.txt` yet: the whole-suite phase writes it.
- **Fix phase.** `tools/usability_scenario_files.py`: W5 moved to its own `changed_table_scenarios`, and W14's paths listed by `converted_files`, for the standard's long-body and dense-comprehension rules. The other failures are only texts `tests/snapshot/known.txt` lacks, every test body passing: the scenarios' are this ticket's; three of `tests/test_example_projects.py`'s were tried on the base commit and fail the same there, whose snapshot is older than ticket 51's merge. The whole-suite phase writes both.
- **Review fixes.** Every finding fixed but one part. The export's cheat sheet no longer lists `project.py`, and the Example projects page says `Project.start()`; two new tests hold both. `forget_the_projects_modules` now forgets 9's `tables` too, and the scenarios use it, keeping the connection.
- Answered, not fixed here: 8.x's `project` still shows where the text comes from files outside Files, each counted in `tests/repo/test_off_the_old_shell.py`, whose line goes with the text. For ticket 28: the docstrings in `sqlglot_composer/` behind four blocks of `docs/main/examples.html`, and the comment `sqlglot_composer/upgrades.py` writes in `admin/project_version.txt`, on `docs/main/example_projects.html`. In `worked_examples/how_to/16_check_data_quality.py` and `18_look_across_rows.py`, step 2 still says to import "the `project` module", which its code doesn't.
- Outside Files, by its own tool: `docs/main/example_projects.html`, from `tools/example_projects_page.py`.
- **Fix phase, after the whole suite.** Two long lines wrapped. Both goldens in `tests/hive_corpus/` written again by `tools/hive_corpus.py`, at 30.23.0 and 30.34.0: each only loses the case `doc:project.rename_table`, 8.x's, which ticket 30 took out of the gallery the corpus reads. The 100 errors left are teardowns alone, for texts `tests/snapshot/known.txt` lacks: 83 are the same on the base commit, and 17 are the rewritten scenarios'. A whole-suite run with `SNAPSHOT_WRITE=1` writes them.

## Answer

No file in tools/, worked_examples/, docs/, copilot/ or .claude/ imports or teaches a module ticket 28 deletes, held by tests/repo/test_off_the_old_shell.py, whose counted exceptions are texts written in sqlglot_composer/ that go with 28. The usability loop finds and scores 9's Project, and each of its scenarios, W1 to W14, E1 to E4, H1 and H2, asks for what a user does in 9, a Parquet table (W3) and an added column (W5) among them. tools/in_use_project.py is cut to what its tests call. The whole suite passed at the pin but for the snapshot; the coordinator stopped the run at 30.34.0, which the merged tree repeats.
