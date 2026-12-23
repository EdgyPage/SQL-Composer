# Beginner reader: ticket 29, the README and the how-tos

**What I read.** All paths below are under `<worktree>/`. "README" is `docs/clean-branch-readme.md`; "how-to N" is the file starting with N in `worked_examples/how_to/`.
- In full: the README, how-tos 01-03, 05-09, 28-35, and the Worked example `worked_examples/statements/saved_table.py`.
- Changed lines, or parts, only: how-tos 04 (to line 330 only, so changes after that are unread), 10-27, `mart__runs_to_review.py`, `named_lists_and_lookups.py` and `docs/main/examples.html`.
- I did not build the export preview or read the cheat sheet, and I ran none of the docs' steps. I listed the public calls of `Project` and `SavedTable`, and read four of their docstrings.

**Verdict.** 36 stops: 8 stuck, 20 rereads, 8 a moment. The story itself (add, build, save, lineage, promote, convert) reads in order, and each step's "Done when" helped. Most of the time went on things the page or a printout tells me to do that don't work or disagree with another page.

## Stuck

1. **README:231-236, 547, 644, 709, and most how-tos** (first at how-to 02:97): "`Lineage state: 6 columns changed (6 added): project.export_lineage_difference() shows them.`"
   - Expected: to type that call and see them. `Project` has no such method; I listed its public calls. README:606 and how-to 07:502 use `lineage.export_lineage_difference(project.root)`.
   - It is printed after nearly every action, so it is the call I'd try first. The text comes from `sqlglot_composer/lineage/lineage_state.py:423`, outside this ticket's files.

2. **README:495-503**, section 6 step 3: "`"SELECT(<SOURCE_TABLE>.<COLUMN>)": "SELECT(jobs.job_id, jobs.team)"`"
   - Expected: to see the file I'm filling in. The README never shows the Template or the finished file, only a dict of text replacements, so I had to rebuild it in my head. This is the main step of the tutorial. How-to 06:101 and 164 show both.

3. **README:264-266**: "run `project.check(query)` ... and `check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24"))`"
   - Up to here I have imported only `Project, SavedTable, Table`, `onboarding`, `Path` and the warehouse names, so both `check_key` and `equals` would be a NameError. The star import comes in section 3. The block below doesn't run `check_key`, and "Done when it says `Nothing to do`" isn't what `check_key` says.

4. **README:568 against README:712 and 734, and how-to 06:323 against how-to 09:240**: "Each call on a table reads its file as you last saved it, so an edit needs no restart", then "restart the kernel, open the Project, and run the table's `hive()`".
   - Do I restart or not? How-to 09 says I must after answering, then edits the same file in step 9 and calls `hive()` with no restart. If the restart is only for tables imported with `from tables...`, nothing says so.

5. **How-to 09:145-168**, the converted file: "`from sqlglot_composer import script_tag_function as run_value`", then "`from sqlglot_composer import run_value`", then "`r = AS(r, "r")`"
   - One name is imported twice with two meanings, and the order matters. The notes under the file (204-210) explain KIND, Decision lines and rows() but not this, `TAGS`, or why `r` is renamed to `r`.

6. **How-to 27:80**: "A column is `jobs.job_id`, not `jobs.job_id`, though you reach it in Python as `jobs.job_id`"
   - The same name three times. From "refuses a name of three parts" I guess the second should be `ops.jobs.job_id`.

7. **How-to 08:328-330 and 354-356**: "To use the two cells ... The second cell adds its entry for you", then "follow the two cells it prints"
   - It prints one line, `change = project.change_column(...)`. I looked for the second cell and couldn't find it. It appears only in how-to 35, after running the first.

8. **How-to 35:69-71**: "Lineage state: no change since the last recording. / Not recorded, its rows from before kept: mart_dev.job_notes: INSERT_OVERWRITE(job_notes): it leaves out owned_on."
   - I had just added a column and it said "no change", then something like an error. I read "its rows" as the table's data; it seems to mean rows of `lineage_state.csv`. README:483 prints the same for a new file that has no rows from before.

## A reread

9. **README:240**: "its Key, as `key=["run_id"],` under `partitioned_by=`". `ops.jobs` has no `partitioned_by=`, and the code below puts the key straight after the table's name instead.
10. **README:241 and 246**: step 2 tells me to list `avg_retry_secs` in `does_not_add_up=`, but the code adds only the Keys. I looked for the missing line.
11. **README:432-434 and 504-505**: the block is "Done when no `<...>` or TODO line is left", but the page never fills it in, and `project.check()` then says "Nothing to do". README:931-932 says `project.check()` names a file with one left. Does it look at Building blocks?
12. **README:482**: "Building blocks changed: runs_per_job, which no column's logic uses yet, or whose change left each column's logic as it was." I had added a different table, and couldn't tell which half applied.
13. **README:519**: "`PRIMARY KEY (job_id) DISABLE NOVALIDATE`". Not explained in the README. I took it to mean Hive checks the Key, the opposite of how-to 06:317.
14. **README:761**: "`onboarding.convert_workbook("costs.xlsx", database="ops")`". I expected `mart_dev`, where the table goes. How-to 33:84 says it is where the workbook's rows came from. How-to 09:75 also passes `database="ops"` to `convert`, and README:699 does not.
15. **README:710**, and each converted Decision line: "Edit that line. Use project.write_decision(...) only for fixed values." "Fixed values" made sense only after how-to 09:560.
16. **README:798-803**: "as of that day: `today()`, `today_in(...)` and each Run value built on them, a function of yours called as a Statement is built, give the Run day." Four new ideas in one sentence; I found the verb on the third try.
17. **README:827-831**: `first_day = earliest_partition(...)`, then `first_day = last_day`, "so each run takes today alone". The steps never say what `last_day` is set to. How-to 31:126 does.
18. **README:833-835**: "read the Run log, or what `log.done()` printed, a `days = [...]` line to paste into the Days cell and run again". I couldn't tell which of the two was the line to paste.
19. **README:1041-1045 against how-to 28:150-152**: the README says a file that differs "only warns". The how-to says the import "stops, naming each file that differs".
20. **How-to 28:74 and 94**: "The Project is at 8.13 already", then "Find your files in 9's layout". Am I on 8.13 or 9? Probably only the version raise still to come, but it needs a second look once 9.0 is set.
21. **How-to 08:299-313**, "Keep each `.hql` as new as its `.py`": it says check names an old `.hql`, but the step only exports once and never shows that line. "5 columns changed (1 retyped, 3 added, 1 removed)" also puzzled me, as I had only filled in a file; it comes from the out-of-date `jobs.py` planted in step 1.
22. **How-to 08:358**: "Done when each table matches, and it ends `Nothing to do`". The page shows only the failing run, never the matching one.
23. **How-to 33:97**: "added FROM(job_events, reads_all_partitions=True), which turns a warning off". How-to 03:404 taught me this is a Load limit, which refuses. Four of these lines together looked like something had gone wrong.
24. **How-to 33:134**: "marked (rule PF3, in Copilot file 24)". I'm not using Copilot, and nothing on the page says what rule PF3 is.
25. **How-to 31:322**: "read its Run log, as step 7 shows". The Run log is step 6; step 7 is the scheduler.
26. **How-to 26:113-127 and 171**: the page works out medians over two days, but the file's READS takes one day. With one run of job 1 that day the difference would be 0, not the -1.0 shown. I didn't know which I was meant to save.
27. **How-to 35:233**: I called `job_day_facts.change(execute, add_partitions=...)`, and the Hive's comment says `admin.add_partitions(...)`. The undo it names is in `admin` too, before `admin` is imported (line 254).
28. **How-to 12:217**: "`repr(table).split("'")[1]`". I stopped to work out that this is only the table's name, and wondered why a Table has no simpler way to give it.

## A moment

29. **README:94**: imports `SavedTable` and `Table`, which no later README step uses by name.
30. **README:514**: `text = job_teams.hive()` prints even though I assigned it. How-to 06:280 explains it; the README doesn't.
31. **README:523**: `<BLANKLINE>` in the middle of Hive. I guessed it stands for an empty line. It is in the how-tos too.
32. **README:602**: `lines_on_what_it_wrote = lineage.export_project_lineage(project.root)` shows no output, so I don't see that it worked.
33. **README:643**: "No Scheduled run imports tables/mart_dev/job_teams.py." Scheduled runs aren't explained until after step 9, and I couldn't tell if this was good or bad.
34. **README:343-344**: "the same tables as the story's Project's, and its `query` and `execute`, standing in for yours". Whose `query`?
35. **How-to 16:42**: "holds `tables/`, `tables/` and `warehouse.py`". Named twice; how-tos 14 and 15 say `building_blocks/`.
36. **How-to 20:364-378**: `'made_by'` is `mart__job_region_costs.ipynb`. No table has a notebook of its own in this version, so I looked for one.

## The three that cost most

1. **`project.export_lineage_difference()`** (stop 1): the most repeated instruction in the docs, and it doesn't exist on `Project`.
2. **Filling in the first Saved table** (stop 2): README section 6 step 3 never shows the file, before or after.
3. **Restart or no restart** (stop 4): the pages contradict each other on something I do after every edit.

Close behind: `check_key` and `equals` used before they are imported (stop 3), a quick fix in the README.

I changed no file.
