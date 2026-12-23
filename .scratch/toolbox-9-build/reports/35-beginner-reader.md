Beginner reader, ticket 35. Worktree: <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-35-log

SCOPE
I read the changed docstrings, refusals and printouts. I also ran promote(), check() and change() in a throwaway temp Project, with an execute that fails on purpose, to see the real text. The diff changes no README, how-to, Copilot file, CHANGES.md or CONTEXT.md. I skipped the cheat sheet and the Worked example, as the change touches neither. Nothing was edited in the repo.

Files: `tables_9.py`, `project_9.py` and `project_log.py` are in sqlglot_composer/. Stops marked (older text) are not new wording, but the change now puts them in the reader's path.

STOPS

1. tables_9.py:882, with the refusal for a column the table has already. STUCK.
"Check the error below, then call change() again with only these."
- A call with add_columns=, rename= and add_partitions= failed at the second statement. In a notebook my reflex is to run the same cell again. That gave: "mart_dev.job_days has a column fails already. ... Usual fix: Give the new column a name no other column has, or change fails with rename= or retype=."
- I expected "that part is done, leave it out". The fix as written would have me add a second column under another name. Nothing says that my earlier stopped call added it.
- Suggest: the refusal adds "If a change() that stopped added it, leave it out of this call."

2. tables_9.py:881-882, the "Still to do:" list. REREAD.
"- rename the column events to event_count in tables/mart_dev/job_days.py"
"- add_partitions=equals(job_days.dt, "2026-09-25")"
- "Call again with only these" made me expect something to paste. The first line is English and the second is an argument, so I had to turn the first back into rename={"events": "event_count"} myself.
- "in tables/mart_dev/job_days.py" also reads as if I should edit the file by hand, when change() does that.
- Suggest: print the call to make, job_days.change(execute, rename={...}, add_partitions=...). The code already writes such calls for its messages (`_change_call`).

3. tables_9.py:472-473, docstring. REREAD.
"If a Statement fails, the file and the log hold the changes made before it, and change() prints the ones left."
- When the only (or first) statement failed, it printed nothing after the Hive, just the raw error. I looked for the "Stopped" line and wondered whether the file had been edited, because the text above it said "will: make the column minutes string ... in tables/mart_dev/job_days.py".
- Suggest: print "Stopped: 0 of 1 statement worked. Nothing was changed in <file>." there too, or have the docstring say it prints this only when an earlier one worked.

4. tables_9.py:879-880, when a drop stops halfway. REREAD.
"Stopped: 1 of 2 statements worked. tables/mart_dev/job_days.py holds the column changes that worked. Still to do: - drop mart_dev.job_days"
- I gave drop_table=True and no column changes, so I looked for what had been written to my file. Nothing had.
- It also doesn't say what the 1 that worked did. It set external.table.purge to true, so a later drop by any route deletes the data. That is worth saying.

5. The line after the stop, from the Lineage state. STUCK. (older text, now printed on the stop path too)
"Not recorded, its rows from before kept: mart_dev.job_days: INSERT_OVERWRITE(job_days): it leaves out fails."
- "Its rows from before kept" sounded like rows of my table. I guessed it means lines of lineage_state.csv. "It leaves out fails" reads as broken English until you see that `fails` is the column.
- What I need to do is add the new column to the SELECT in write(), and nothing says so. Straight after an error, I took it for a second failure.

6. The Hive comment on a rename or retype. REREAD. (older text)
"No file is written: Hive changes the table's definition alone."
- A few lines above, change() says it will edit tables/mart_dev/job_days.py, and the docstring says it writes the file after each statement. I had to work out that "file" here means the table's data files in the warehouse. "No data file" would settle it.

7. tables_9.py:409-412, promote() docstring. REREAD.
"A prod copy promoted before that differs, such as one edited by hand, is moved to admin/removed/ first, and promote() says where. It logs itself in admin/log.csv."
- I first read "before that differs" as one phrase. Then: differs from what? From the dev file, from the last promote, or from the new copy? The run shows it is the new copy: an ordinary dev edit moves the old prod copy too.
- "It" could be the prod copy or promote().
- Suggest: "If a prod copy is there already and isn't the same as the new one, because you edited it by hand or changed the dev file since, promote() moves it to admin/removed/ first and prints where. promote() adds a line to admin/log.csv."

8. tables_9.py:665, promote()'s printout. REREAD.
"Moved tables/mart_prod/job_minutes.py, which differed, to admin/removed/20261222-181022-mart_prod.job_minutes/tables/mart_prod/job_minutes.py."
- "Differed" from what, again. An ordinary re-promotion after a dev edit prints exactly the same words as one that replaces a hand edit, so I can't tell whether something of mine was set aside.
- The path holds the table's name three times and takes a second look. Suggest "which differed from the new copy", and naming a hand edit when check() would have named it.

9. tables_9.py:708-710, check()'s new line. REREAD.
"... was edited by hand after promote() wrote it. Make the same edit in its dev file, then promote again: that moves this copy to admin/removed/ and writes a new one."
- Good: it says what to do. But I stopped at two things. It doesn't name the dev file (I guessed tables/mart_dev/job_minutes.py, and building_blocks/<name>.py for a block). It also doesn't say what to do if I don't want the edit, which is to promote again without copying it.

10. tables_9.py:465-467, change() docstring. A MOMENT.
"After each one that works, it writes that change's columns into the table's file and a line into admin/log.csv, leaving the file's Decision lines (KIND = and WRITE =), create(), preview() and write() as they were."
- One long sentence, with two things written and a list of things left alone. "Leaving ... as they were" is the key fact for me: my SELECT is not updated. It deserves its own sentence, with "so add a new column to write() yourself".

11. admin/log.csv, opened after the run. A MOMENT.
"change: - add ""fails"": ""bigint"" to the columns in tables/mart_dev/job_days.py"
- The stray "- " after "change:" is the printout's bullet carried into the log. It looked like a minus sign, as if something was taken off.
- A failed send is a "sent" line with an "action" line "send: failed, with RuntimeError: the warehouse is down" below it. I expected a failure to be marked on its own line. Reading down it is clear, but filtering on kind = sent hides the failure.

12. project_log.py:4-7, module docstring. A MOMENT.
"The kind "action" is a Project action, and "sent" a Statement sent to the warehouse ... A Statement that fails has an "action" line after it"
- A failed Statement isn't a Project action, so I reread to see whether "action" had two meanings. It does. The first line says "It isn't for you to call", so few users will reach this.

READ WITHOUT STOPPING
- promote()'s "Wrote ..." lines.
- check()'s docstring, project_9.py:354-358.
- "Stopped: 1 of 3 statements worked."
- The missing-log refusal: its fix says exactly what to do.

THREE COSTLIEST, MOST COSTLY FIRST
1. Stop 1: running the stopped cell again gives a refusal whose usual fix would add a second, wrongly named column.
2. Stop 5: "Not recorded, its rows from before kept ... it leaves out fails", printed right after a failure, with no word on adding the column to write().
3. Stop 2, with 3 and 4: the "Stopped" message gives no call to paste, prints nothing when the first statement fails, and talks of column changes when a drop stops.
