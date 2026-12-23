# Beginner reader: ticket 26, the Example projects on 9's layout

**What I read.** The diff changes nothing in `sqlglot_composer/`, so there are no changed public docstrings or refusals. I read:
- both project READMEs, the table files in `tables/mart_dev/` and `tables/ops/` with a sample of their Hive (`.hql`), and the Building blocks and templates;
- the workbench, onboarding, Run log and Scheduled run notebooks;
- parts of the lineage pages, the Lineage difference, and parts of `docs/main/example_projects.html` with its printouts.

I did not reread the whole cheat sheet or a Worked example, because this ticket doesn't change them. I ran one thing: `import example_database` from a project's `admin/` folder. I took the Scheduled run and workbench outputs from the committed page.

Paths below are under the repo's top folder. "Page" is `docs/main/example_projects.html`.

**Overall:** `alerts_per_severity.py` is a good first file, and `KIND` / `WRITE` with their short comments read easily. Most of the cost is in the weekly Scheduled run and in the printouts that stop partway.

## Stuck

**1. The weekly run adds up a week but writes only 3 of its days.**
- `example_projects/intermediate/scheduled_runs/weekly_team/weekly_team.ipynb`, Days cell: "# Days: today alone, for a run once a week. A wider range catches the tables up, each Run day writing its own 3 days, and adds up the same week each time."
- I expected a run once a week to write the week it adds up.
- The page's printout shows the three writes holding `BETWEEN '2026-09-22' AND '2026-09-24'`, while `week_totals` reads `BETWEEN '2026-09-21' AND '2026-09-27'`. So 2026-09-21 is never written. In a real warehouse, a run once a week would leave 4 days of each full week out of the total, unless something else writes them.
- If the comment means "run it over a wider range or your totals are short", it should say so. As written, the default looks correct and gives wrong numbers. This may be a fault in the example, not only in its wording.

**2. The Setup cell can't find `example_database`.**
- Both READMEs, "Running it" (`starter/README.md` line 70, and the same in intermediate): "Copy the `sqlglot_composer` folder into this folder first. Then open `admin/workbench.ipynb` in Jupyter and run its cells".
- The first code cell runs `import example_database`. The notebook puts only the Project folder on `sys.path`, and `example_database/` is at the repo's top. I tried the import with only the Project on the path and got `ModuleNotFoundError: No module named 'example_database'`.
- The README names only one folder to copy. It needs to say to copy `example_database` too.
- Only someone with the dev repo meets this, since the page leaves out this section.

**3. Both workbenches stop at their preview on the page.**
- Page, `admin/workbench.ipynb` in both projects: `table.preview(query)` gives "The Example database couldn't run this Hive: it has no table mart_dev.daily_job_runs." Every later cell then says "Not run: a cell above stopped, as Run All stops."
- I expected the notebook I'm told to use most to show me rows, a lineage and an export. It shows none of them.
- "Why it matters" says a name is probably spelt wrong. I went back to check the spelling, but nothing was wrong.
- The explanation, and the advice to name `mart_dev.daily_job_runs` or `mart_dev.job_day_facts`, is in the "Running it" section, which the page leaves out.
- Naming one of those tables in the committed notebooks would fix it.

## A reread

**4. `weekly_team` also fails on the page, after three writes that "worked".**
- Page, Loop output: "3 of 4: mart_prod.team_days worked", then "4 of 4: week_totals failed", because "it has no table mart_prod.team_days".
- I expected a table just written to be there. The page's introduction does say a write "shows its Hive and changes nothing", but that is a long way above. A line beside this notebook would help.

**5. `WEEK` is said to be text, but the code uses it as a date.**
- `weekly_team.ipynb`: the scheduler can pass `WEEK`, "such as `"2026-09-23"`", and then `day = WEEK` and `day.weekday()`.
- Plain Python would raise an error on a string. Only `daily_team`'s parameters cell explains it: "build_run reads it as a date in the Loop."

**6. "The build adds the writes".**
- Same notebook, `statements()`: `"""What each Run day sends, by name: the build adds the writes of the tables it reads."""`
- The function returns one SELECT, but four Statements are sent. I found the reason only by reading the printout. The top text says "the Loop writes it first" without saying that `project.build_run` finds the tables itself.

**7. `run_day` is a function that only returns `today()`.**
- `daily_team.ipynb`, scheduled cell: "run_value(today) would give the same. This function names it, so the lineage calls the Run value run_day."
- I had to work out why `run_value` takes a function without brackets, and why anyone would add this wrapper. The project ships no Scheduled run lineage page, so the reason given can't be seen anywhere.

**8. The example's own last day is mixed into real logic.**
- `intermediate/building_blocks/days_rewritten.py` line 25: `return min(today().isoformat(), EXAMPLE_LAST_DAY)`.
- I reread it to see why `min` is taken of two strings, and why a production table would stop at a fixed day. The docstring does explain it and says what to write in mine. If I copied the file without reading that, my table would be stuck on 2026-09-24 with no error.

**9. "or the Example database's last day once today is past it".**
- `job_day_costs.py` lines 34 and 35, and the same in `job_day_facts.py` and `team_days.py`: "The last day write() writes: the Run day, worked out again for each one a Scheduled run's Loop runs, or the Example database's last day once today is past it."
- `DAY = last_day_written()` is at the top of a module, and Python runs that once, on import. "Worked out again" contradicts what I know. The answer is in `build_run`'s docstring: "Each build reads the table files again". The comment could say that.

**10. The starter README tells me to use `run_value(today)`, but no starter file does.**
- `starter/README.md` lines 35 and 36: "A table a Scheduled run writes each day would read `run_value(today)` in its place".
- I couldn't tell whether that means `equals(job_runs.dt, run_value(today))`, or where to import it from. The intermediate tables then do it a third way, with `DAY = last_day_written()`.

**11. The table that `export()` belongs to.**
- Both READMEs, the `.hql` row: "the table's `export()`, the workbench's last table cell".
- The last table cell is the commented-out `table.create(execute)`. `export()` is the one before it.

**12. A "restart" event that isn't in the data.**
- `intermediate/building_blocks/events_per_job.py` lines 6 to 8: "a restart, the event the scheduler sends from 2026-09-26 on ... changed an hour after the Project was made, so the Lineage difference in admin/lineage/ shows what it changed (Toolbox 8.8)."
- The data ends on 2026-09-24, and `ops/job_events.py` describes `event_type` as "start / finish / retry / fail". I looked for a restart and found none. "(Toolbox 8.8)" means nothing to me. The README explains the change much better.

**13. The converted files reuse their names.**
- `mart_dev/job_hours.py` lines 23, 24, 45, 54 and 55: `job_events as job_events_2`, then `job_events = derived("job_events", ...)`, `e = AS(job_events, "e")` and `o = AS(o, "o")`.
- I had to trace which `job_events` was the real table and which was the calculated one. `team_failures.py` does the same with `e = AS(e, "e")`.

**14. The Decision comments on `SOURCE_1`, `SOURCE_2` and `PIVOT_FILTER_1`.**
- `job_hours.py` lines 40 to 42: `SOURCE_1 = "keep"  # Decision: Replace None with "keep" to accept this proposal. ...`, over 250 characters on one line.
- It is already `"keep"`, so I couldn't tell whether anything was left to do. The example call in the comment passes `"ops.my_table"`.
- `PIVOT_FILTER_1` says "Editing this line leaves the rows unchanged", so I wondered why it is a setting at all.

**15. The page's introduction still describes Workflow notebooks.**
- Page introduction, written at `tools/example_projects_page.py` line 461: "A Workflow's notebook starts with its names cell empty, so it stops at the first step that needs a name".
- Neither project has a Workflow notebook or a names cell now. I looked for one in the folder list.

## A moment

**16.** `tables_9` and `project_9` in every import, such as `from sqlglot_composer.tables_9 import SavedTable`. I wondered what the 9 was, and why `SavedTable` isn't imported with the rest. `building_blocks/runs_per_job.py` imports a `Table` from `sqlglot_composer`, while `tables/ops/jobs.py` imports one from `tables_9`, and nothing says whether they are the same.

**17.** `intermediate/warehouse.py` docstring: "Keep it importing nothing from references/, building_blocks/ or tables/". There is no `references/` folder any more. This ticket didn't change the file, but it is now wrong beside the new layout.

**18.** `intermediate/README.md` line 100: "its `# CONVERSION:` marks, deleted once checked". No file shows one, so I can't tell what they look like.

**19.** `mart_dev/budget_overruns.py` lines 7 to 10: "It is a History table, not a Rebuilt one" for a table that "holds no day". "History" made me think of days. The paragraph does settle it, in one long sentence.

## The three that cost the most

1. **The weekly run writes 3 days and adds up 7** (stop 1). It looks right, runs without an error and would give short totals.
2. **Both workbenches stop at the preview on the page** (stop 3). The reader never sees rows, lineage or an export from the main notebook, and the message suggests a spelling mistake.
3. **`import example_database` fails when I follow "Running it"** (stop 2). The first cell stops, and the README doesn't mention the missing folder.
