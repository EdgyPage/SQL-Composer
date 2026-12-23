# Beginner reader: ticket 38, a column change with a way out

I read the changed docstrings, refusals and printouts of `change_column`, `change.run`, `cancel_column_change` and `check`. I also ran five of the ticket's tests to see the real printouts, and built the ORC refusal's suggested code in memory, where it builds. I did not see a real cancel report: I read its lines in the code. No page in `docs/`, `CHANGES.md` or `CONTEXT.md` is in this change, so I judged the text on its own. I changed nothing in the repo; one small capture script and its output are in the session scratchpad.

Paths are under `.claude/worktrees/t9-38-wayout/`.

## The stops

**1. `sqlglot_composer/schedule/backfill.py:192-196`, the refusal of a day with no rows. Stuck.**
What prints:
> Usual fix: ... To write the day with no rows, repeat the two cells and add the day to empty_days= in change.run(...), such as empty_days=["2020-01-01"].
> Opt-out: none - this one can't be switched off.

One line gives me the switch, and the next says there isn't one. I reread it to see whether `empty_days=` was real. `refuse(...)` is called without `opt_out=`, so the default line prints. Moving the `empty_days=` sentence into `opt_out=` would cure it.

**2. `sqlglot_composer/column_changes.py:919-925`, "reads nothing by the Run day". Stuck.**
> Limit an input by the day, such as WHERE(equals(job_runs.dt, run_value(today))). If every day should get these rows, add same_rows_each_day=["mart.run_history"] to change.run(...).

It has the same contradiction: it goes through `_stop_change`, which passes no `opt_out`, so "none - this one can't be switched off" follows the switch.
"Reads nothing by the Run day" also took a second reading. I first took it as "reads no rows". "Its SELECT has no condition on the Run day" would say it at once.

**3. `sqlglot_composer/project_9.py:351-353`, change_column's docstring. Stuck.**
> Hive can't take a column out of a table stored as ORC, so remove=True refuses one and says how to keep the column with NULL in it. For a table stored another way, ...

I expected to know whether my table is ORC. My table files don't mention a format. I had to open `core/tables.py` to learn that ORC is what a table gets when `stored_as=` is left out, so `remove=True` refuses most tables. Needed: "ORC, the format a table has unless its file gives stored_as=".
"Refuses one" also held me: one what, column or table?

**4. `sqlglot_composer/column_changes.py:697-704`, the ORC refusal. A reread.**
> Hive refuses ALTER TABLE ... REPLACE COLUMNS with fewer columns on an ORC table while schema evolution is on, as it is unless your warehouse turned it off.

I don't know "schema evolution", and "as it is unless" has to be read twice. The Usual fix is good: it is code I can paste, and it builds. Two things were left open:
- It says "stored as ORC", but my file never says so (stop 3).
- With several tables named, it doesn't say whether to edit each one or just the first. If the first writes NULL, the later ones read that NULL already.

**5. `sqlglot_composer/column_changes.py:1174-1175`, the preview of a removal. A reread.**
> For Parquet, check how your warehouse reads the columns. This warning applies when it reads by position. Hive never takes a column out of an ORC table.

- "Never" disagrees with the refusal's "unless your warehouse turned it off".
- I only see this preview when no Saved table on the path is ORC, so the last sentence made me look for an ORC table I don't have.
- "Check how your warehouse reads the columns" doesn't say how to check.

**6. `sqlglot_composer/column_changes.py:221-224`, the cells printed after a day with no rows. A reread.**
> change.run(query, execute, days=["2020-01-01"])

The refusal above says to add `empty_days=`, but the cell to repeat, printed last, lacks it. Pasting the cell as printed gives the same refusal again. I expected one of the two to be the full call, such as `change.run(query, execute, days=["2020-01-01"], empty_days=["2020-01-01"])`.

**7. `sqlglot_composer/column_changes.py:1079-1081`, run's docstring. A reread.**
> If there are none, it leaves the rows the table holds for that day and names the day. To write it with no rows, repeat the two cells with empty_days=["2026-09-23"].

"Write it with no rows" doesn't say what happens to the rows already there. The refusal gives the reason, that they may not be possible to make again, but the docstring doesn't. Missing: "This can delete the day's rows."
"The two cells" are first explained in the paragraph above as those from `project.check()`. `empty_days=` goes only in the second.

**8. `sqlglot_composer/column_changes.py:1083-1085`, run's docstring. A reread.**
> The call stops before any edit if a History table's SELECT reads nothing by the Run day, as each day would then get the rows the source holds now.

"Run day" is not explained here. The paragraph above says "as of that day", so I looked it up in `CONTEXT.md`, which describes it as a Scheduled run's day, not a column change's. I counted that as part of this stop. "Before any edit" is also not quite true on a resumed change, where the files may already be edited.

**9. `sqlglot_composer/column_changes.py:1240-1244`, the cancel report. A reread.**
> Its rows weren't written again. Write mart.all_runs once more.
> Its rows weren't written again for 2026-09-23.

The first tells me to write the table but not how. The second gives no step at all. After a cancel, the change's cells are gone, so I don't know what to run for a past day, or whether leaving it means NULL in the new column.

**10. `sqlglot_composer/project_9.py:365-367`, cancel_column_change's docstring. A reread.**
> It puts back each table's file whose ALTER wasn't sent. A table whose ALTER was sent has its new columns in the warehouse, so its file keeps the change.

"File whose ALTER": a file has no ALTER, a table does. "Has its new columns" is stated as sure, while the report allows for an ALTER that was sent with no answer. I also wanted to know how to finish the job: may I run the same `change_column` again after a cancel, when some tables already have the column? Nothing says.
There is no example of the report, so I couldn't picture it.

**11. `sqlglot_composer/column_changes.py:776-777`, readers outside the change. A moment.**
> Outside this change, these read run_id and stop working without it. Take it out of each one first:

Clear, and well placed at the top. "First" means before the second cell, which I worked out. Could be "before you run the second cell".

**12. `sqlglot_composer/column_changes.py:802-804`, the preview of a History table. A moment.**
> History table. The Project runs write() with each missing day as today.
> Each write replaces the rows the table holds for that day with what its SELECT gives now.

The new second line is the useful one. The first, unchanged, still made me pause: "missing" from what, and "as today"? No day is missing at a first preview.

**13. `sqlglot_composer/schedule/backfill.py:221-222`, a later day written again. A moment.**
> mart.checked_runs read the old rows of 2026-09-23, so the Project writes 2026-09-24 again.

It names the day but not whose old rows they were. I had to guess they were mart.run_history's. The run docstring never says that a retry may write days I didn't give in `days=`, so this was a surprise.

**14. `sqlglot_composer/project_9.py:377-382`, check's docstring. A moment.**
> a table file that doesn't import or whose `write()` doesn't build, with its error, and a pasted Toolbox folder that differs from its download

The list is one long sentence, and "doesn't build" is new to me. The printed line itself, "its write() doesn't build: ... Fix the file, then check again", is clear.

## What read well

- The failed day's line, "Column change of status, Run day 2026-09-23, failed: RuntimeError: ...", says what ran, which day and why.
- "To give up the change, run project.cancel_column_change()." at the end of each waiting message, so I never felt trapped.
- "was edited while the change waited. The Project uses it as it is now:", with the changed lines.

## The three that cost the most

1. **"Opt-out: none" straight after the opt-out** (stops 1 and 2, `schedule/backfill.py:192-196` and `column_changes.py:919-925`). Both messages contradict themselves at the moment I must decide about rows I may not get back.
2. **ORC is the default, and the docstring doesn't say so** (stop 3, `project_9.py:351-353`). I would try `remove=True`, thinking it didn't concern me, and be refused.
3. **The printed cell leaves out `empty_days=`** (stop 6, `column_changes.py:221-224`). Pasting what I'm told to paste brings the same refusal back.
