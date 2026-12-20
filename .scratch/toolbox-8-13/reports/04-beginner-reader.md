Beginner reader on ticket 04 (toolbox-8-13, the docs), second build. Worktree: <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t813-04-docs, diff from d440f6e4.

What I read: the docstrings this diff changes (build_run, export_run_hive, export_run_lineage and export_project_lineage in project.py; BuiltRun.run, run_log and use_parameters' refusal in scheduled_runs.py; run_values.py's hivevars= fix), how-to 31 from start to finish (worked_examples/how_to/31_schedule_a_run.py, my Worked example), the README's Scheduled runs section and its 8.13 Update bullet, CHANGES 8.13, CONTEXT's Run day and Run log, ADR 0017, docs/workflows.md, the Example README rows, daily_team's notebook and .hql, and Copilot file 18's rules. Most of the earlier report's stops are fixed. The loop's printouts now say results[day][...] everywhere, "the last two days" is now "the 23rd and 24th", "catch up" has replaced "seed", "takes as today" reads well, and the Build-cell words are gone from export_run_hive's line and the .hql header. I didn't have to open CONTEXT.md for a word. The how-to defines Run day and Run log inline, so I counted no stop for the glossary.

## Stops

1. How-to 31:102 `Keep START_FROM.`, :140 `START_FROM: str = ""  # a table or SELECT to start from; "" sends all`, README:1540 `START_FROM: str = "", which every run keeps`, Copilot file 18 R1 `Keep START_FROM ..., which a rerun passes to start at a table`. Also BuiltRun.run's docstring (scheduled_runs.py, around line 543): `Inside a with log.day(day): block, the day is printed and logged as failed ... Otherwise it prints ... START_FROM`.
   - What I expected: something saying what START_FROM does in a loop.
   - What confused me: the README's rerun story with START_FROM was removed, and a failed day now gives a `days = [...]` line. But every new run still has to keep START_FROM, and every Run day prints `START_FROM = ""` (how-to :257, :390). If I set it, does it skip writes on every Run day or only the first? Only the docstring hints that it's for a run with no loop, and the how-to and README never say so.
   - **Stuck.**

2. How-to 31:62 `the last 3 days, ending on DAY, in one write`, then :307 and :339, where Run day 2026-09-23 writes `BETWEEN '2026-09-22' AND '2026-09-24'`.
   - What I expected: Run day 09-23 writes 09-23, or at least a window that ends on it.
   - What confused me: DAY is never named. Only :533 ("the same 3 days on both Run days") and the Common mistake at :680-694 let me guess that DAY is a Run value reading the latest Partition.
   - **A reread**: I had to work out why the Hive came out this way.

3. How-to 31:620-622 (A run made before 8.13, step 1): `In its setup cell, import ... and, to catch up, the Table reference ..., such as from references.ops__job_events import job_events`. README step 6 (around line 1608) says instead: `its Table reference imported in the # scheduled cell`.
   - What I expected: one place for the import.
   - What confused me: the Template, daily_team and how-to :159 also put it in `# scheduled`. I stopped to work out whether the setup cell would break export_run_hive, which runs only the imports above `# scheduled`.
   - **A reread.**

4. example_projects/intermediate/scheduled_runs/daily_team/daily_team.hql:18 `COUNT(CASE WHEN job_events.event_type = 'start' THEN 1 END) AS runs`. How-to 31:264 shows the same SELECT, from the same Intermediate Example project, as `IN ('start', 'restart')`.
   - What I expected: the same Hive in both places.
   - What confused me: I worked out that the Example's .hql and lineage were exported at 06:00, before how-to 32's 08:00 change. Nothing on the page says the .hql is a snapshot from earlier in the Example's story. weekly_team.hql has the same gap, but daily_team is new and I compared it directly.
   - **A reread.**

5. daily_team.ipynb, Loop cell comment (it comes from the Template): `run_values={"period_end": RUN_DATE} gives a parameter of yours, RUN_DATE ... leave_out=["mart.daily_job_runs"] ... such as results[day]["week_totals"]`.
   - What confused me: daily_team has no RUN_DATE, no period_end, no mart.daily_job_runs and no week_totals. Its only result is team_day. I searched the Project for daily_job_runs.
   - **A moment.**

6. project.py build_run docstring: its example prints `Built 1 Statement in order, and sent nothing: results = built.run(query, execute) sends them.`, while the text right below says `It is called in the Loop cell ..., once for each Run day`.
   - What confused me: the how-to prints `results[day] = ...`. I understood only after reading results_name() that the example runs outside a `log.day` block.
   - **A moment.**

7. How-to 31:535, and the same rule in the README (around line 1648): `its day as days lists it: a date from days_between, or the text you pasted, such as "2026-09-24"`.
   - What confused me: after a pasted rerun line, `results[datetime.date(2026, 9, 24)]` (:523) would raise KeyError, so the lookup depends on how `days` was written.
   - **A moment.**

8. How-to 31:548 `pd.read_csv("run_log.csv", keep_default_na=False)`.
   - What confused me: why that keyword? I guessed it stops pandas from turning an ok day's empty error columns into NaN, but the page doesn't say so.
   - **A moment.**

9. How-to 31:571 `Wrote admin/run_log.csv: 2 lines, from 1 Scheduled run; 0 failed.`
   - What I expected: three runs, since the copied Project also holds weekly_team and daily_team.
   - What confused me: I guessed that only team_day has a run_log.csv yet.
   - **A moment.**

10. scheduled_runs.py run_log docstring: `the error's type and first line with text`.
    - What confused me: "first line with text" means the first non-blank line, I think, but the how-to and README just say "its first line".
    - **A moment.**

11. docs/workflows.md:33 `which log = run_log() opens and log.done() closes`.
    - What confused me: nothing else says log.done() closes anything. Everywhere else it prints the failed days. I wondered whether forgetting log.done() loses Run log lines.
    - **A moment.**

12. How-to 31:158-159 (and the README step 6 rule): the setup cell imports `days_between, earliest_partition, run_log, today_in`, but `run_value, today` and `job_events` are imported in the `# scheduled` cell, and the Days cell then uses job_events.
    - What confused me: I wondered why the imports are split.
    - **A moment.**

13. How-to 31:687 and README (around line 1627): `run_values={"period_end": datetime.date(2026, 9, 24)}`, given as the fix for moving a write's days with the run.
    - What confused me: inside the Loop cell, a fixed date pins every Run day to the 24th. That is the opposite of "move with the run", and the page doesn't warn about it.
    - **A moment.**

14. daily_team.ipynb `run_day` docstring: `run_value(today) would give the same; this function names it, so the lineage's box for the Run value says run_day`.
    - What confused me: if `run_value(today)` works, why does how-to 31 teach writing a function? This answers it, but only in the Example, not on the how-to page.
    - **A moment.**

15. CHANGES.md 8.13, What's new: `as_of(day) runs a block as of a day`, next to `log.day(day)`.
    - What confused me: I didn't know when I'd use as_of rather than log.day. ADR 0017 lists both but doesn't say.
    - **A moment.**

16. CHANGES.md 8.13: `overwrite=True` is refused under "To update" and is gone under "What's new", and the Upgrade bullet in the same section also marks convert notebooks.
    - What confused me: a convert change, said three times, inside a version about the loop. I reread to check whether it was 8.12's or 8.13's.
    - **A moment.**

17. copilot/18_scheduled_runs.txt:1 `(sqlglot Composer 8.12)` on a file that teaches 8.13's Days and Loop cells.
    - What confused me: I wondered whether I had the wrong file. The ticket says the raise is ticket 06's, so this may be timing.
    - **A moment.**

## The three costliest

1. Stop 1: START_FROM is kept, printed every Run day and in every rule, but nothing a user reads says what it does inside the loop, now that a failed day is run again with `days = [...]` (how-to 31:102/140, README:1540, Copilot file 18 R1, BuiltRun.run's docstring).
2. Stop 2: `ending on DAY` (how-to 31:62) is never named, so the added writes' `'2026-09-22' AND '2026-09-24'` on Run day 09-23 has to be reverse-engineered from :533 and the Common mistakes.
3. Stop 3: the catch-up Table reference is imported "in its setup cell" in how-to 31:620-622 but "in the # scheduled cell" in the README's step 6, the Template and daily_team. Stop 4 (daily_team.hql's `= 'start'` against the how-to's `IN ('start', 'restart')`) is close behind.
