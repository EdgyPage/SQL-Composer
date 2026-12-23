# The README tutorial and the how-tos

Type: task
Status: resolved
Blocked by: 42, 43, 44, 45
Size: L

## Question

What a user learns 9 from.

## Settled

Spec stories 59, 60; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The README tutorial and the how-tos written for 9; the beginner reader's report linked here.

## Files

- `docs/clean-branch-readme.md`
- `worked_examples/`

## Comments

- Coordinator, 2026-12-23. The old shell is still there while this is written, and its `project`
  module with it: teach 9's one import (ticket 42), `from sqlglot_composer import Project, SavedTable,
  Table`, and nothing of 8.x. What this ticket's own files no longer need of the old shell goes with it.
- Tests phase, 2026-12-23. `tests/test_docs_on_9.py`; the seam is the docs as a user reads and runs
  them: the README's blocks and how-to 1 run on a Project on disk, and each how-to's own words and
  code. They ask that nothing of 8.x is taught, that the one import is, that README step 1 and
  Templates name what `Project.start()` makes, that the tutorial leaves one file a table with its
  `.hql`, that a how-to's code calls each method of `Project` and `SavedTable` and each of onboarding,
  that one goes from the builder to `convert_workbook`, and where the Upgrade puts 8.x's files.
  Changed to 9: `test_how_tos.py`'s imports, `test_readme.py` (its run is now `run_the_readme`), and
  `test_docs_on_converting_again.py`'s unnamed column, now `COLUMN_1_NAME`. Dropped, as they hold the
  README and how-to 29 to 8.x's Workflow steps and Templates: README and how-to lines in
  `repo/test_one_source_of_steps.py`, two tests in `repo/test_workflow_graph.py`, one in
  `test_project_templates.py`. For the next phase: `tools/how_to_page.py`'s `example_project` and
  `example_workbook` copy 8.13's frozen projects, and must copy `example_projects/`, an edit outside
  Files. Keep how-tos 09, 21, 28 and 31 at their numbers, as the Upgrade's own text names 09, 21 and
  31. Keep the id `follow_a_workflow`, as the Workflows page and the usability scenarios link it. "Table
  reference" may stand in the README's Terms alone, as the engine's messages still say it.
  `worked_examples/references/` stays, as a gallery test names it.
- Implementation, 2026-12-23. The README and all 35 how-tos written for 9, each how-to at its number
  and id. How-to 02 is now "Add your source tables", 27 "Hand-written Hive with your tables' columns",
  34 "Load a table's past days". 29 is one table of jobs and their calls, no longer written by
  `tools/workflow_graph.py`, and the README holds no chart of it either. A source table's file is
  called just that; "Table reference" stands in the README's Terms alone. The README's tutorial types a
  file's `<...>` in by code, so its blocks run. `docs/main/examples.html` was written again by its tool,
  as three Worked examples lost 8.x's words. The how-tos were run, and their page rendered twice alike,
  with a copy of `tools/how_to_page.py` edited as below; `docs/main/how_to.html` waits for that edit.
  It is outside Files: copy `example_projects/` and `admin/job_hours.xlsx`, pin `admin/log.csv`'s clock,
  and say "its source tables" in the Getting started group's words, as the README does. Until then the
  Intermediate how-tos that copy the Example project fail. The new texts are not in the snapshot yet.
- Fix, 2026-12-23. The README no longer names bare `.py` and `.compare.md` endings, or by its path a file
  only the tutorial makes, so `test_every_path_the_readme_names_is_on_main` passes. Blocked on
  `tools/how_to_page.py`, outside Files: with a scratch copy edited as the Implementation note says, every
  how-to's steps pass, as does the test that they work in a copy of 9's Example project. What is
  left then is `docs/main/how_to.html`, to be written again by that tool, and the snapshot, for the
  whole-suite phase.
- Review fixes, 2026-12-23. README: sections 6, 8 and 9 make, write, export and compare in a step each;
  a Scheduled run's cells are bullets; `written` is now `character_count`, there and in how-tos 07, 09
  and 35. `STATEMENTS` in the docs tests is `WORKED_EXAMPLES`. Declined, each an edit outside Files:
  - "Source table" and "Decision line" in the glossary, and "source table" out of Original's _Avoid_
    list: `CONTEXT.md` is ticket 30's. The README keeps both words, as ADR 0018 and 9's own messages use them.
  - The gallery's 8.x header and its `from references` lines: `tools/example_gallery.py` writes them, and
    needs `worked_examples/references/` by that name; ticket 30 has the gallery's generator.
  - `docs/main/how_to.html`: it waits on `tools/how_to_page.py`, as above; ticket 30 has it too.
  - `tools/workflow_graph.py` still writes how-to 29 whole: take `HOW_TO`, `how_to_text()` and what only
    it uses out of the tool (ticket 48). Until then, don't run it, or put how-to 29 back after.
  - The beginner reader's report: its own phase, after this one, links it.
- WORDING, 2026-12-23. Beginner reader (29): [its report](../reports/29-beginner-reader.md), verbatim but
  for the worktree's path, which git may not hold. Reworded: stops 3, 5 to 10, 13 to 18, 24, 25 and 27 to
  36, and in part 2 (a link to the how-to that shows the file whole), 11, 21, 22 and 23. In how-to 20 the
  made-up `made_by` value is now `job_region_costs.hql`. For the user, as each changes a claim or what a
  page does: 2 (show the finished file in the README), 4 (when to restart), 11 (`project.check()` names
  no blank left in a Building block, though the README says it does), 19 (how-to 28 says the import stops
  at a file that differs, but it only warns), 20 (how-to 28 once the version is 9.0), 21 and 22 (show
  the old `.hql` line and the matching check) and 26 (two days' medians, one day's READS). Outside Files:
  1, 8, 12, 15 and 23, the Toolbox's own printouts.
- Finishing phase, 2026-12-23, its Files widened by the coordinator. `tools/how_to_page.py` copies
  `example_projects/` and `admin/job_hours.xlsx`, and pins `admin/log.csv`'s clock;
  `lineage_pages_left_out` and the frozen 8.13 copy are gone, and `docs/main/how_to.html` is written
  again. `tools/workflow_graph.py` no longer writes how-to 29. Beginner reader's stops: 2, the README shows
  the finished `job_teams.py`, held to the tutorial's by a test. 4, one rule on each page: a table's own
  calls need no restart. Running it showed two exceptions, which the pages name: `project.check(query)`
  and `onboarding.compare` use a file as first imported. 11, `project.check()` doesn't look inside a
  Building block, and the README says so. 19, how-to 28: a file that differs only warns. 21 and 22,
  how-to 08 shows the older `.hql` line, and the check after the edit. 26, how-to 26's READS takes the two
  days its medians do. No Copilot file teaches drafting a Formula workbook, so the README and how-to 33
  now give Copilot `copilot/formula_workbook.xlsx` for that. Left: the README charts code in
  `tools/workflow_graph.py`, which the README has no markers for; and Copilot files 01, 09 and 25, which
  still say to restart the kernel after an edit. Outside Files: `docs/main/workflows.html`, by its tool,
  for how-to 02's new title; and `tests/repo/test_export_clean.py`'s README paths, now read from
  `example_projects/`, not 8.13's. `test_every_name_a_scenario_lists_is_on_main` still fails: the
  usability scenarios name Copilot files ticket 31 cut, which is ticket 33's round to mend.

## Answer

The README's tutorial and all 35 how-tos are written for 9, each how-to at its number and id: one import, one file a table, the onboarding notebook, the builder, Scheduled runs as loops. Their code runs on 9's Example projects, and docs/main/how_to.html is written again, the same bytes each run. The [beginner reader's report](../reports/29-beginner-reader.md) is linked and its stops answered in the Comments; what it showed of the Toolbox itself, files read as first imported and restarts asked for in vain, is ticket 52.
