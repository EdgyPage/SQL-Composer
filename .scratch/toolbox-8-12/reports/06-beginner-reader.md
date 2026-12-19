# Beginner reader: ticket 06, The docs

Saved as the reader gave it, but its two absolute paths are written relative to the repo, as
no tracked file may hold a local path.

Beginner reader report: ticket 06, "The docs" (toolbox-8-12). Scope: `git diff 3f305471` in the t812-06-docs worktree.

What I read, in order: how-to 09's two new sections and its two new "If" bullets (worked_examples/how_to/09_convert_someone_elses_hive.py, lines 42-45 and 960-1044), how-to 01's changed lines, the README template's three changes (docs/clean-branch-readme.md), the Workflows overview's two new tripping points (tools/workflows_page.py), the CHANGES.md 8.12 section and the CONTEXT.md Decision entry. No public docstring or `>>>` example changed. The new how-to text is prose, so it has no output to run. I read how-to 09's steps 3 and 6 for context.

## Stops

1. how-to 09, line 964: "convert lists each in COLUMN_NAMES in the table's Table reference, with a name proposed". The README and CHANGES.md say the column is listed under `"columns"` in the decisions cell. Here it is COLUMN_NAMES in a Table reference. I couldn't tell if these are two places, or one thing with two names, or which one I type into. Step 6 of the same page (line 222) says "You open no Table reference". **Held me: stuck.**

2. how-to 09, lines 995-997: "Check that it worked: COLUMN_NAMES is gone from the Table reference". This self-check sends me to open the Table reference, which step 6 told me I never open. The other check in the same sentence ("`project.check()` names no "columns" Decision") is enough for me and doesn't contradict step 6. **Held me: a reread.**

3. how-to 09, lines 1011-1014, the example OVERWRITE that lists `"references/mart__alerted_runs_ops_reports.py": "overwrite"`. Step 6 said each Decision answer is written into the Table reference. If I leave this line as "overwrite", do I lose the answers I gave? Or are they written in again from DECISIONS, which is still in the notebook, when I run "Run up to your Decisions" again ("Then go on from its Decisions as before")? Nothing says, so I couldn't tell whether this file is safe to overwrite. I'm not sure if I should keep it. **Held me: stuck.**

4. how-to 09, lines 978 and 986: `"mart.fails_by_job_ops_reports"`. This table appears nowhere else on the page. The batch I followed made alerts_by_severity, alerted_runs and fail_history, and no script shown has `SUM(r.duration_mins)`. I searched back for the script that makes this table and found none. **Held me: a reread.**

5. how-to 09, lines 961-963, and CHANGES.md: "such as `SUM(r.duration_mins)`, which Hive names `_c0`, `_c1` and so on". This reads as if one column has several names. Then "here total_mins for the second column", which is `_c1`. I had to work out that the number is the column's place in the SELECT, counted from 0, so `_c1` is the second column. The example SELECT isn't shown, so I couldn't check that the SUM is the second column. **Held me: a reread.**

6. how-to 09, lines 970-971: "If the script writes the column into a table whose columns are known, the name proposed is that table's column at the same place." What makes a table's columns "known"? Does it mean a table in my references? It also says "at the same place": I know only a little SQL and didn't know that an INSERT matches columns by their place. **Held me: a reread.**

7. how-to 09, lines 990-991: "one a CTE or a sub-query gives is keyed by its name, such as "run_counts._c1"". I don't know what a CTE is. I also read "its name" first as the column's name, then worked out that it means the CTE's name. **Held me: a reread, plus a lookup I couldn't make in the docs I was reading.**

8. how-to 09, line 1006: "If no file it would write holds anything else". README line 985 says "any file that holds something else". Something other than what, exactly? I guessed: "contents other than what convert would write now". **Held me: a reread.**

9. how-to 09, line 1009: "an OVERWRITE to paste, a line a file, each "overwrite"". "a line a file" read like a typo until I saw the example. **Held me: a moment.**

10. OVERWRITE itself (how-to 09, line 1017; README, line 987). The page already shows Hive's `INSERT OVERWRITE TABLE` (lines 101 and 395). Now OVERWRITE is also a variable in the names cell, with "overwrite" as one of its answers. For a second I thought this was about the Hive. **Held me: a moment.**

11. how-to 09, lines 1040-1043, and README, lines 233-234 and 993-995: "the batch's own batch.md and scripts/, while still as convert last wrote them, are moved to admin/removed/ and written again without asking (if you edited one, it is listed like any other file)". I didn't know convert keeps its own copy of my scripts in a scripts/ folder. In the README's admin/removed/ list, "for the batch's own batch.md and scripts/" comes without that context. I reread it to see that edited copies are asked about and unedited ones are not. **Held me: a reread.**

12. CHANGES.md, 8.12's What's new: "or the finished batch of the same name". Nothing tells me what a "finished" batch is or where it is kept. I guessed: one whose compare has run. **Held me: a moment.**

13. CHANGES.md, To update: "`project.convert(..., overwrite=True)` still works, with a warning, as `overwrite={"all_files": "overwrite"}`". I had to reread "as" to see that it means "it is read as if you had given". **Held me: a moment.**

14. CHANGES.md, Copilot line: "and a write selects its table's columns in their order, so convert takes it without a guess. Say "plain Hive" for Hive with no such rules." "Say" to whom? I guessed: to Copilot, in my request. I also didn't follow "a write selects its table's columns in their order" with my small SQL. **Held me: a reread.**

15. CONTEXT.md, Decision entry: "the name of a column its Hive gives no name of its own (`_c0`, `_c1` and so on, by its place in its SELECT)". In "its Hive" and "its SELECT", "its" means the table, but the nearest noun is "a column". I had to parse "a column its Hive gives no name of its own" twice. This was a lookup in CONTEXT, so it counts as a stop. **Held me: a reread.**

16. how-to 01, lines 181-182: "`project.convert(...)`, run again, each file you answer `"overwrite"` in its OVERWRITE, in the names cell." At this point in the docs I haven't met the convert notebook or OVERWRITE. Line 186 repeats "in OVERWRITE" with nothing to point to. **Held me: a moment.**

17. how-to 09, line 1037: "while it is stopped, check() names it, with its OVERWRITE". Is the OVERWRITE that check() prints the one I need to paste, or does it show my answers? I guessed: the one to paste. **Held me: a moment.**

## The three that cost the most, most costly first

1. **Stop 3: is it safe to answer "overwrite" for a Table reference?** The example's own OVERWRITE suggests "overwrite" for `references/mart__alerted_runs_ops_reports.py`. That file holds my Decision answers, and nothing says whether they survive (for example, written in again from the DECISIONS still in the notebook).
2. **Stop 1: COLUMN_NAMES in the Table reference against `"columns"` in the decisions cell.** One feature has two names in two places. Step 6 says I never open a Table reference, so I couldn't tell where to answer. Stop 2's self-check, which sends me to the Table reference, makes this worse.
3. **Stop 4, with stop 5: the `mart.fails_by_job_ops_reports` example.** No script on the page makes that table. Without the SELECT I couldn't see which column is `_c1`, or why `_c1` is "the second column".
