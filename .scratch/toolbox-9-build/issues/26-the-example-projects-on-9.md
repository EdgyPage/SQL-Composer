# The Example projects on 9's layout

Type: task
Status: resolved
Blocked by: 35, 36, 38, 39, 40
Size: L

## Question

The Example projects remade.

## Settled

B8; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `example_projects/` remade on 9's layout, a `mart_dev` and a `mart_prod` (B8), their Scheduled runs as loops; the generators in `tools/` writing them; the Example database unchanged.

## Files

- `example_projects/`
- the generators in tools/

## Comments

- Tests phase: `tests/test_example_projects.py`, written again for 9 (its `GROUPS` line in `tests/workers.py` goes with its 8.x fixture). Seams: the generator's command (`tools/example_project.py --project <name> --into <folder>` against the committed folder); the committed Project on disk, opened as `Project(root)` (layout, `check(query)` with nothing left to do, so each `KIND` is answered, `export()`, `promote()`); each Saved table's `create()` and `write()` into the stand-in `Warehouse`, its rows against pandas; and `daily_team` and `weekly_team` run cell by cell as a scheduler runs them. The table names stay 8.x's, in `mart_dev`; which ones go into `mart_prod` is the generator's choice, at least one a project.
- Implementation: `tools/example_project.py` makes each project with 9's own calls (`start`, `add_table`, `convert`, `convert_workbook`, `compare`, `promote`, `new_scheduled_run`, `export`), its sources one file a table in `tools/example_project_sources/<project>/tables/`. Choices left open: `mart_prod` holds the starter's `daily_job_runs` and `team_day` and the intermediate's `job_day_costs`, `job_day_facts` and `team_days`; both Scheduled runs import from `tables/mart_prod/`; a table that replaces its days is `KIND = "history"`, `WRITE = "replace_partition"`; the tables keep their fixed `DAY` or `READS`, the Example database's last day; the conversions are written and compared in dev's stand-in warehouse; the Building block's later change stays unpromoted; no Scheduled run has a `.hql` or a lineage page, as 9 has no call for them, so the Project lineage page is there instead.
- Routine edits outside Files: `tests/test_compare_9.py` and `tests/test_convert_workbook_9.py` name `job_hours.xlsx` at its new path, `example_projects/intermediate/admin/`. In `tests/test_example_projects.py`, the opened copy's `.hql` files are touched, since git keeps no file times and `check()` compares them.
- More routine edits outside Files: eight tests of the old shell that open an 8.x Project (`test_check_open_kinds`, `test_check_unrecorded`, `test_conversion_chart`, `test_effective_logic`, `test_lineage_difference`, `test_lineage_notebook`, `test_lineage_state`, `test_nothing_left_behind`) now open the frozen `tests/upgrade_from/8.12/`; `tests/repo/test_export_clean.py` names the new lineage page; `docs/main/example_projects.html` written again by its tool.
- Left for the maintainer, as each needs more than a changed path: the how-tos and three journeys, which copy `example_projects/intermediate` as an 8.x Project; `tests/repo/test_levels.py`'s `references/`; `tests/test_upgrades.py`'s Upgrade into these projects, which waits for the raise to 9; and the README's links into the Example projects page.
- Fix: the lines over ruff's limit in the seven tests that open `tests/upgrade_from/8.12/` are wrapped. Routine edit outside Files: `tests/repo/test_levels.py`'s `PROJECT_LEVELS` names `tables` as Level 0, beside `references`, for the Building blocks' imports.
- Blocked, each on an edit outside Files: the six Upgrades in `tests/test_upgrades.py` need 8.13's Example projects frozen in `tests/upgrade_from/8.13/` (ticket 27's file) and compared with in place of `example_projects/`, which made all six pass when tried; the two journeys need that copy too, and 8.13's `scheduled_run_cells` and `LATER_CHANGES`, which the generator no longer gives; `test_there_are_both_example_projects_with_every_level` and `test_each_example_project_has_its_database_modules` check logic cells and Database modules, which 9 doesn't have; and the README's 8.x paths and link in `docs/clean-branch-readme.md` are ticket 29's.
- Review fixes: `_finish_conversion` uses `split_table_name` and a plainer first line; the days a Scheduled run passes are hinted `str | Column`; the tests' fixtures are renamed; and the three tables `weekly_team` writes now end on the Run day (`last_day_written` in `building_blocks/days_rewritten.py`), no later than 2026-09-24, the Example database's last day, so a range of Run days catches them up, which a new test holds.
- Declined: the suite left red by the tests under "Blocked" above. Each needs an edit outside Files, tickets 27's and 29's, or a test of 8.x's shell retired, so it goes to the maintainer.
- Declined: touching the `.hql` files in the opened copy. Git keeps no file times, so without it the test would pass or fail by checkout order; the generator test still holds each `.hql` to its `.py`. That `check()` may name them in a fresh checkout is `project_9.py`'s `_older_hql_lines`, outside Files.
- WORDING. Beginner reader (26): [its report](../reports/26-beginner-reader.md), verbatim but for the worktree's path, which git may not hold. Reworded in the sources, the projects and the page written again by their tools: stops 4 (a clause in the page's introduction), 5, 6, 7, 8, 9, 10, 11, 12, 18 and 19. For the user, as each changes a claim or what an example does: 1 (the weekly run writes 3 days and adds up 7), 2 ("Running it" names only `sqlglot_composer` to copy, and the notebooks import `example_database` too), 3 (the workbenches name a table whose preview stops) and 15 (the page's sentence on a Workflow's notebook). Outside Files: 13 and 14 (the names and Decision comments a Conversion writes), 16 (`tables_9` and `project_9`) and 17 (`warehouse.py`'s docstring names `references/`).
- Finishing phase, on the coordinator's word, with the ticket's Files widened. 8.13's Example projects are frozen in `tests/upgrade_from/8.13/`, without their Lineage pages; the Upgrades are compared with them, and the how-to page and two journeys copy them until tickets 28 and 29 (the how-to page adds each left-out Lineage page by its name, so its list of files, and the page, stay byte for byte as they were). `weekly_team`'s Days cell runs the last 7 Run days up to the end of `WEEK`'s week, or today, and `WEEK` is now a `str`, since the Days cell reads it before `build_run` does; a test holds that no day of the total is left unwritten. The workbenches name `mart_dev.daily_job_runs` and `mart_dev.job_day_facts`, both READMEs name the two folders to copy, and the page's sentence on Workflow notebooks is now about the onboarding notebook. `Project.check()` names a `.hql` only when its `.py` is over a minute newer. `tests/repo/test_levels.py` holds 9's Levels, its Saved tables' files now checked too: source tables, then Building blocks, then Saved tables. Routine edits: `docs/main/examples.html`, written again for `check()`'s docstring, and the smallest edits to `docs/clean-branch-readme.md`. The usability scenarios W8 and W10, and `tests/test_usability_loop.py`, start from the frozen 8.13 copy too, since their steps use 8.13's Workflows; and `tests/repo/test_export_clean.py` takes the paths inside a Project the README names, such as `references/ops.py`, from that copy, as the README still teaches the calls that make them, until ticket 29.

## Answer

example_projects/ is remade on 9's layout by tools/example_project.py, with 9's own calls: a mart_dev and a mart_prod, one file a table, and Scheduled runs as loops. weekly_team's Loop runs 7 days, so every day its total adds up is written. Both workbenches and every table preview run on the Example projects page. The Example database is unchanged. 8.13's projects are frozen in tests/upgrade_from/8.13/ (part of ticket 27), where the old shell's tests, how-tos, journeys and usability scenarios read them until 28 and 29. check() calls a .hql old only when its .py is over a minute newer, since git keeps no file times.
