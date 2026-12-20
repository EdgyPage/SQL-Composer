Beginner reader on ticket 04 (toolbox-8-13, the docs), worktree <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t813-04-docs, diff from d440f6e4.

What I read: the README's Scheduled runs section and its 8.13 Update bullet (docs/clean-branch-readme.md), CONTEXT.md's Run day and Run log, how-to 31 from start to finish (worked_examples/how_to/31_schedule_a_run.py), CHANGES.md 8.13, ADR 0017, the new daily_team source and both generated Example Scheduled run notebooks, the Example project README, and Copilot file 18. No sqlglot_composer docstring changes in this diff. I read conditions.days_between only to settle one stop.

## Stops

1. worked_examples/how_to/31_schedule_a_run.py:386 (and again at 519), printed inside the loop: `Sent 4 Statements in order. results holds the rows of team_day, by name, as results["team_day"].`
   I expected `results[day]["team_day"]`, which is what line 533 and the README teach. The printout names the old shape, and in the loop `results` is the per-day dict. Line 376 does the same: `results = built.run(query, execute) sends them`, while the Loop cell writes `results[day] = ...`. Two printouts on the same screen contradict the cell I just ran. **Stuck**: I couldn't tell which one is right until I reached line 533.

2. how-to 31:102 `Keep START_FROM.` / :140 `START_FROM: str = ""  # a table or SELECT to start from; "" sends all`, and Copilot file 18 R1: `Keep START_FROM: str = "", which a rerun passes to start at a table`.
   The old explanation (pass the printed START_FROM to rerun) was taken out of the README and the how-to, and a failed day now prints a `days = [...]` line instead. So I couldn't tell what START_FROM is for in a loop. If I set it, does it skip the earlier writes on every Run day, or only the first? Is it still printed anywhere? The Example weekly_team notebook's comment still says `as a run that failed prints it`. **Stuck.**

3. how-to 31:216-227. `first_day, last_day` → `(datetime.date(2026, 9, 11), datetime.date(2026, 9, 25))`, then "this page runs the last two days alone", then `days_between("2026-09-23", "2026-09-24")`.
   The last two days of 11..25 are the 24th and 25th, not the 23rd and 24th. I reread to check whether `last_day` meant something else. **A reread.**

4. how-to 31:523 `results[datetime.date(2026, 9, 24)]["team_day"]` together with README "its day as `days` lists it: a date, or text you pasted" (line ~1650) and how-to :558 `days = ["2026-09-24"]`.
   I worked out that the dict key is a date on a normal run but a str after the pasted rerun line, so the same lookup would KeyError on a rerun. This made me look up days_between (sqlglot_composer/conditions.py:93, "as datetime.dates"). **A reread plus a look-up.**

5. how-to 31:290-356, the added writes on Run day 2026-09-23: `region_costs.dt BETWEEN '20260922' AND '20260924'` and `job_events.dt BETWEEN '2026-09-22' AND '2026-09-24'`.
   I expected Run day 09-23 to write that day. Instead it writes the 24th, a day after the Run day, and both Run days print identical Hive for these two tables. The explanation is at :528-531 and in the Common mistake at :676-684 ("its own last 3 days on every Run day"). The docstring at :62, "ending on DAY", doesn't say what DAY is. **A reread.** I had to work out why the Hive came out this way.

6. how-to 31:602, the printout of `export_run_hive`: `built as its Build cell builds them`. The same text is in example_projects/intermediate/scheduled_runs/daily_team/daily_team.hql, header line 3.
   The page has just told me a new run has no Build cell. The ticket already notes this as outside Files. **A moment.**

7. Example weekly_team notebook, parameters cell (generated): `# passes text, which the Build cell reads by the hint` and `START_FROM ... # a table to start from, as a run that failed prints it`. daily_team's own cell says "each Run day's build". The two Example runs disagree. **A moment.**

8. Both Example notebooks' Loop cell comment: `leave_out=["mart.daily_job_runs"]` and `such as results[day]["week_totals"]`. In daily_team the result is `team_day`, and I couldn't find mart.daily_job_runs in this Project. I checked whether I had missed a table. **A moment.**

9. example_projects/intermediate/README.md:118, weekly_team's row: `its names cell NAME = ['weekly_team', 'daily_team']`.
   This is the row for one run, but it shows a list of two names, while how-to 31:88 teaches `NAME = "team_day"`. I wondered whether new_scheduled_run takes a list. **A moment.**

10. how-to 31:220 `The first run seeds: a wide range`, :13 `Seed it with a wide range of days`, README:1607 `Seed with a wide range, then run daily`, and CHANGES.
    "Seed" is a glossary word (a History table's Seed). CONTEXT's Run day entry says it "isn't ... a Seed's day: a Seed loads a History table's past days once". The docs use "seed" for a catch-up while the glossary says the two are different. **A look-up in CONTEXT.md (counted).**

11. CONTEXT.md:95 `One day a Scheduled run's loop runs as of, one of the days its Days cell lists`, and how-to :10 `each a day the run runs as of`.
    "Runs as of" with nothing after it doesn't parse on first read. I had to read on to the `today()` clause to get it. **A reread.**

12. how-to 31:190 `with log.day(day):  # as of day; a failure printed and logged, the next day run`.
    As a Python reader, a `with` block that swallows exceptions and also changes what `today()` returns is surprising. The comment says both, but I stopped to believe it. Step 7's "A failed day doesn't fail the notebook" confirms it later. **A moment.**

13. how-to 31:148-149 against :158. The setup cell imports `days_between, earliest_partition, run_log, today_in`, but `run_value, today` and `job_events` are imported in the `# scheduled` cell. The Days cell depends on `job_events`, which comes from the `# scheduled` cell. I wondered why the imports are split. **A moment.**

14. how-to 31:117-118: `take their days as text, day: str, and a Run value is written in the Hive as the date it gives`, while `run_day()` returns `datetime.date` (:162).
    The signature says str but I'm passing a date-returning Run value, and Copilot R3 says to use `str(RUN_DATE)`. Why no str() here? It's because a Run value is rendered as a date. **A reread.**

15. how-to 31:171 `team_days.write_days(run_value(run_day), run_value(run_day))`: the same value for first and last. I quickly worked out that it means one day. **A moment.**

16. how-to 31:569 `Wrote admin/run_log.csv: 2 lines, from 1 Scheduled run`. The Example project has weekly_team and daily_team as well, so I expected 3 runs. I guessed the other two have no run_log.csv yet. **A moment.**

17. how-to 31:624 (the "A run made before 8.13" Days cell) `# daily; to catch up: earliest_partition(job_events.dt, query)`. Step 1 of that section lists the imports to add but not the `job_events` Table reference this comment needs. **A moment.**

18. how-to 31:683 and README:1627 `run_values={"period_end": datetime.date(2026, 9, 24)}` inside the Loop cell. A fixed value inside the loop would pin every Run day to the same day. The docs don't say whether that's intended or a trap. **A moment.**

19. README:2161-2167, the Update bullet "If your Project was at 8.12": `A convert notebook that still gives convert's overwrite= the value True, which convert now refuses, is marked`. A convert change in the middle of a Scheduled-run bullet made me reread, to check whether it belonged to 8.12 or 8.13. CHANGES says "as 8.12 said". **A moment.**

20. copilot/18_scheduled_runs.txt:1 `# Copilot file 18: Scheduled runs (sqlglot Composer 8.12)`, with a body all about 8.13's loop (and sqlglot_composer/version.txt reads 8.12). I wondered whether I had the wrong file. The version raise is the user's step, so this may just be timing. **A moment.**

## The three costliest

1. Stop 1: the loop's printout still says `results["team_day"]` and `results = built.run(...)`, contradicting `results[day][...]` (how-to 31:376, 386, 509, 519, which comes from build_run/run's messages in sqlglot_composer).
2. Stop 2: START_FROM is kept, but nothing says what it does in a loop, now that the rerun story is `days = [...]` (how-to 31:102/140, file 18 R1, the weekly_team notebook's comment).
3. Stop 3: "the last two days" are 09-23 and 09-24 while last_day is 09-25 (how-to 31:216-227). Stop 4 is close behind: results keys are dates, or str after a pasted rerun line.
