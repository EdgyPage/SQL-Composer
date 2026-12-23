Beginner reader, ticket 45. I read the changed docstrings, refusals and printouts in the worktree `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-45-conversions`. I ran the tests' own examples in temporary folders to see what is really printed. No page in `docs/`, `CHANGES.md`, `CONTEXT.md` or the Worked examples changes in this diff, so I didn't read the cheat sheet or a Worked example. Paths below are inside `sqlglot_composer/`.

## Stops

**1. The warning I'm told to read isn't there. STUCK.**
- Where: `onboarding/conversion.py:582`, printed as: "mart_dev.slow: added FROM(r, reads_all_partitions=True) so the query builds. Read the warning it turns off at # CONVERSION: in tables/mart_dev/slow.py."
- Expected: the warning's text at `# CONVERSION:`.
- Confused me: the file only says `# CONVERSION: reads_all_partitions=True, as the original did; check it` (`converting.py:1684`). Nothing says what the risk is or what to check. For `many_matches=True`, which can multiply rows, I would have moved on without knowing. It is also a refusal that was turned off, not a warning, since the query wouldn't build without it.
- Suggestion: put the reason in the line, for example "FROM(r) reads every Partition of ops.job_runs, as your Hive does. If you want only some days, add a WHERE on dt."

**2. An unset Hivevar sends me to a function my file doesn't have. STUCK.**
- Where: `tables_9.py`, `hivevar_problems`: "Nothing sets ${hivevar:run_date}, so Hive would read it as text: give it a value, as SET hivevar:run_date=... in session_settings() does, or write the value in its place."
- Expected: to find `session_settings()` in `slow.py`.
- Confused me: the generated `slow.py` for this case has no `session_settings()`, and the message doesn't show how to write one. "In its place" is the string in `equals(r.dt, "${hivevar:run_date}")`, which I had to hunt for. The Usual fix, "Change that value in tables/mart_dev/slow.py", is wrong here too, as the trouble is that there is no value.
- Suggestion: give the easy fix first and in full: "replace ${hivevar:run_date} in slow.py with the value, such as 2026-09-24". Then show the function to add, or say to put the SET line in the script and convert again.

**3. The REVIEWED line gives a fact, not a reason. STUCK.**
- Where: `onboarding/conversion.py:490`, printed as: "given.hql line 2 is kept as an Unchecked statement: INSERT_OVERWRITE(totals_rep) writes rows made by GROUP_BY(rollup(r.job_id, r.status)). The Toolbox skips its Guards for it."
- Expected: after the colon, why the Toolbox couldn't take it.
- Confused me: writing rows made by a rollup sounds normal. Only the first part of the refusal is kept, and its "Why it matters" is dropped. It also names Python (`INSERT_OVERWRITE`, `rollup`) that appears nowhere in my Hive or in the file, which holds only `unchecked_hive(...)`. The workbook version is harder still: "sum_of(sum_of(job_runs.duration_mins)) has SUM(job_runs.duration_mins) inside it, which already works over many rows itself."
- I also can't tell what I am checking the Hive for.
- Suggestion: say "the Toolbox can't write this", then the why part, in the Hive's own words.

**4. The left-out table's line has lost its fix. STUCK.**
- Where: `onboarding/conversion.py:428`: "Left out rep.bad, as Hive would refuse it: given.hql line 2 writes rep.bad, and equals(r.job_id, ...) compares r.job_id, a bigint column, with r.status, a string column, which Hive 3 refuses as an unsafe compare. Correct that statement in a copy of the script, then convert it."
- Expected: how to correct it.
- Confused me: when this statement is the only one, the refusal explains it and suggests a CAST. Beside other tables, that help is gone. `equals(...)` isn't in my Hive, which says `r.job_id = r.status`. "Then convert it" also doesn't say whether to convert the whole copy, which would meet the files just written, or only that statement.
- The line is easy to miss, as it sits between "Wrote" lines and the Lineage state line.
- Suggestion: add the CAST in Hive, and say to convert that one statement alone.

**5. "so its answer has none". A reread.**
- Where: `tables_9.py:115`: "The Script tag <PARM="DAY"/> stands inside quotes already, so its answer has none: answer "2026-09-24"."
- Expected: "your answer must not have quotes".
- Confused me: "has none" reads as if my answer were empty. The suggested answer is itself shown in quotes, so I had to work out that those are Python's. The file's line is `DAY = "'2026-09-24'"`.
- Suggestion: "write DAY = "2026-09-24", without the inner single quotes".

**6. Is the Key already in the file, or do I add it? A reread.**
- Where: `onboarding/conversion.py`, `what_changed`: "job_id looks like its Key, from the query, so key= in tables/mart_dev/slow.py gives it."
- Expected: an instruction, as in `add_table`.
- Confused me: "key= ... gives it" didn't tell me it was already written, and I opened the file to find out. `add_table`'s line for a source says "add key=["alert_id"]", so two lines that look alike ask for opposite things.
- Suggestion: "so convert wrote key=["job_id"] in ... Check that it's right."

**7. "which only the next run reads". A reread.**
- Where: `onboarding/conversion.py:576`: "left out the write at given.hql line 3, which only the next run reads. stage_rep.original.hql still has it."
- Expected: whether leaving it out is safe.
- Confused me: if the next run reads it, leaving it out sounds like losing something. I had to go back to the script to see that line 1 fills the same table again. The neighbouring line, "as a later INSERT OVERWRITE replaces its rows", was clear at once.
- Suggestion: say what happens to the next run's rows, and whether I need to do anything.

**8. SUM becomes count_rows. A reread.**
- Where: `converting.py:1187`: "SUM(CASE WHEN r.status = 'FAILED' THEN 1 END) becomes count_rows(where=...), a count of those rows: it gives 0 where the SUM gave NULL, for a group with no such row."
- Confused me: "those rows" and "no such row" have nothing before them to point to. I worked out that a job with no FAILED run gets 0 instead of NULL. It doesn't say how to get the NULL back.

**9. "for its types" in the convert docstring. A reread.**
- Where: `onboarding/conversion.py:123`: "A statement that Hive itself would refuse for its types is left out and named, and the tables beside it convert."
- Confused me: types of what? An example would do: "such as comparing a bigint column with a string column".
- It also isn't always so. When it is the only table, or another table reads it, convert stops and writes nothing, and the docstring doesn't say that.

**10. "opt-out" in the convert docstring. A reread, and one look in CONTEXT.md.**
- Where: `onboarding/conversion.py:121-123`: "each opt-out it added and the column that looks like the Key."
- Confused me: opt-out isn't explained here, and neither is Guards two lines later ("The Toolbox's Guards do not check it"). `CONTEXT.md` has no entry for opt-out, and I found it only inside Guard's.
- Suggestion: "each opt-out it added, a keyword such as many_matches=True that turns one check off".

**11. preview's docstring. A reread.**
- Where: `tables_9.py`, `SavedTable.preview`: "An answer that would match no row, or a Hivevar nothing sets, stops it before anything is sent; a Script tag still to answer is sent as the text it is."
- Confused me: "answer" to what? The word Script tag comes only at the end. It is also odd that a wrong answer is refused while no answer at all is sent and matches nothing. The docstring gives no reason and no example.

**12. A workbook's Pivot filter and a script's look alike but take different fixes. A reread.**
- Where: `onboarding/conversion.py:509`: "With this Pivot filter, the slicer on status keeps FAILED. Replace None with "keep" to keep only those rows. For other rows, edit the condition on status in this file first, then write "keep"."
- Confused me: writing "keep" after changing the condition to something else feels backwards. The first "keep" means these rows, and the second means whatever I wrote. I also wondered whether leaving None drops the filter. It doesn't, as the condition is in the file either way.

**13. "PivotTable1 of runs.xlsx line 1". A moment.**
- Where: the REVIEWED line for a workbook.
- Confused me: a PivotTable has no line 1, so I looked for a row 1 in the sheet.

**14. `.remove()` with no word on what it removes. A moment.**
- Where: `onboarding/workbook.py:126`: "mart_dev.pivot_blank holds one value of PivotTable1, from an earlier conversion, and this one doesn't write it. If nothing needs it, run project.table("mart_dev.pivot_blank").remove()"
- Confused me: does it remove files, or the warehouse table too? I would hesitate to run it. "One value of PivotTable1" also doesn't name the filter or the value, though the file does (status = FAILED).

**15. Two defaults for one Hivevar. A moment.**
- Where: `tables_9.py:1318`: "Hive keeps one value for each NAME: give them one default, or a NAME each."
- Confused me: NAME in capitals had to be matched to the first argument of `hivevar("RUN_DAY", default=...)`. Showing that call would settle it.

## What read well, with no stop
- The refusals for a list given to `staging=` or `rename=`, for a workbook given to `convert`, for `convert("mart.spare", ...)`, and for a CREATE that can't be read: each says what to type next.
- `add_table`'s Key line: "If each row has its own alert_id, add key=["alert_id"] in ...".
- The line that says the warehouse couldn't describe a source, with its `sources=` example.
- `add_table` filling in the location. The file's first line now names the script it came from.

## The three that cost the most
1. Stop 1: "Read the warning it turns off at # CONVERSION:" points to a warning that isn't there. It is printed for almost every conversion of a partitioned table.
2. Stop 2: an unset Hivevar is refused with a fix that names `session_settings()`, which the generated file doesn't have.
3. Stop 3: the REVIEWED line says what the query does, in Python names I never wrote, and not why it was kept or what to check. Stop 4, the left-out table, has the same cause: the refusal's reason and fix are cut away.
