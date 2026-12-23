Beginner read of ticket 44, from the diff against c376b929. I read the changed docstrings, refusals and printouts, with the SavedTable class example (tables_9.py, from about line 180) and one Worked example Statement file (its docstrings and code, not its Hive). I ran nothing: message texts are read from the source, not from a real run. The diff changes no page in docs/, no README, no CHANGES.md and no CONTEXT.md. I did not reread the whole cheat sheet, as no first docstring line changed.

All paths are under <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-44-filetrue/. Line numbers are in sqlglot_composer/tables_9.py unless said otherwise.

THE STOPS

1. Lines 265-267, SavedTable: "hive(), preview(query), create(execute), write(execute), lineage() and export() each read the table's file ... as you last saved them, so an edit needs no restart."
   Then lines 534-535, change(): "To use the new columns, restart the notebook's kernel and import the table again", also printed at 1352.
   Expected: one rule. change() edits the file, so by the first text job_days.write(execute) already sees the new columns. My guess is that the restart is only for `job_days.fails` typed in my own notebook cell, because the notebook's job_days keeps its old columns. Neither text says that.
   Held: stuck. I had to read _read_afresh to form the guess.

2. Same lines 265-267: the list leaves out change(), remove(), promote() and `job_days.logic`. promote() does read the file again (line 483). change() works from the table the notebook imported. Lines 269-273 then show `to_hive(job_days.logic.write())`, which I would use to check an edit, and it still shows the old Hive.
   Expected: "every method", or a line naming what still needs a restart.
   Held: a reread.

3. The promote() printout for an open Decision line (line 496, text from project_9.py 881-906): "tables/mart_dev/job_days.py: its Decision line KIND waits on you (KIND = None ...). Edit that line. Use project.write_decision(...) only for fixed values."
   Expected: what this means for the prod copy just written. The copy has the same open line, but only the dev file is named. I could not tell whether to edit both, or edit dev and promote again. "Only for fixed values" also meant nothing to me.
   Held: stuck.

4. Lines 370-375, write(): "It passes over a Python step, and prints and logs that: run it yourself to save its rows."
   Then the printout, 395-397: "Run that function yourself, then save the rows it gives back. A Scheduled run saves them for you when python_step is given rows=."
   Expected: the docstring says running it saves the rows. The printout says I must save them afterwards, and gives no call for it. "Passes over" could mean "goes over" or "skips"; "skips" would be plain. I looked up rows= in help(python_step).
   Held: a reread, then a lookup.

5. Lines 374-375, write(): "In a Scheduled run's Loop, a CURRENT_DATE or CURRENT_TIMESTAMP in the Hive is sent as the Run day."
   Expected: to know Loop and Run day, and what is sent. CONTEXT.md defines Run day, and says there that `today()` and the Run values follow it, but does not mention CURRENT_DATE. For CURRENT_TIMESTAMP the text is not exact: it is sent as the start of that day, midnight, which only BuiltRun.run's docstring says ("the Run day, or the start of it"). A short before and after would settle it: CURRENT_DATE becomes DATE '2026-09-25', and CURRENT_TIMESTAMP becomes TIMESTAMP '2026-09-25 00:00:00'.
   Held: a reread and a CONTEXT.md lookup.

6. Lines 472-475, promote(): "It refuses, before any file is written, a PROD whose "location_root" is missing or still to fill in, or gives the prod copy the dev table's own folder. A Decision line still open, or a converted table whose compare failed or wasn't run, is named and stops nothing."
   Expected: a list of refusals. The first sentence changes subject halfway. "Is named and stops nothing" took a second read: it means promote() prints a line and carries on. "Its compare" is not introduced here. The docstring also omits one refusal the code makes: no single location= in the SavedTable(...) call.
   Held: a reread.

7. Lines 861-865, refusal: "promote() can't find the one location= of the table in tables/mart_dev/job_days.py." Fix: "write location= in the SavedTable(...) call itself".
   Expected: to see what is wrong. "The one location=" could mean none or two. The code refuses both, and the fix speaks only to none. Someone with two would see a location= sitting in the call and be puzzled.
   Held: a reread.

8. Lines 1416-1422, remove() refusal: "mart_dev.job_days can't be removed: <files> import it. ... In <files>, read another table in its place, or remove what no longer needs it, then try again."
   Expected: "take the import out, or remove that table, block or run first". "What no longer needs it" can be the import line, the file, or the table. The list of files is given twice, so with four files the message is long.
   Held: a reread.

9. Lines 757-758, after promote() or remove() when the recording fails: "Lineage state not recorded: ... Once it is fixed, record it with project.refresh_reference_sheet(), in admin/workbench.ipynb."
   Expected: a call with "lineage" in its name. A reference sheet sounds unrelated, so I checked its docstring, whose last paragraph does say it records the lineage state. "It" is the error the first time and the state the second. A few words would do: "which records it too".
   Held: a reread and a lookup.

10. project_9.py line 160, Project.table(): "the same object `from tables.mart_dev.job_days import job_days` gives. ... each read its file again, so they use what you saved in it since."
   Expected: the same object to mean the same old contents. "Since" has nothing after it: since the import. Building blocks are not mentioned here, though the class docstring includes them.
   Held: a moment.

11. Lines 1522-1526, Script tag refusal: with a None left, the fix is now "save it. Then try again". With none left, it is still "Restart the notebook's kernel, so Python reads the file again."
   Expected: the second to be gone, as the methods read the file again. I could not tell when a reader still meets it; perhaps through job_days.logic in a Scheduled run.
   Held: a moment.

12. Lines 978-983, promote()'s compare lines: "The compare of mart_dev.slow passed on some rows and couldn't check others: read the result marked Not compared in tables/mart_dev/slow.compare.md." and "No compare has checked mart_dev.slow against its original yet: in admin/onboarding.ipynb, run onboarding.compare(project.table("mart_dev.slow"), query=query)."
   Expected: to learn whether prod is safe to write. The failed line says to read the report "before you write the prod table"; these two say nothing about it. "The compare" as a noun needed a second look.
   Held: a moment.

READ WITHOUT STOPPING
- create()'s refusal for a location still holding <LOCATION>: it says what is wrong, why, and shows a folder to write.
- The refusal for a file that no longer imports: it names the file and gives Python's own error.
- The two refusals about PROD's "location_root": both give the file, the key and an example value.
- lineage()'s new sentence on Session settings, and the create() fix that now ends "Then try again."

THE THREE THAT COST THE MOST
1. Stop 1: "an edit needs no restart" beside change()'s "restart the notebook's kernel". Say what the restart is for: using the new columns as job_days.<name> in your own cells.
2. Stop 3: the open Decision line after promote() names only the dev file. Say that the prod copy has it too, and what to do, such as answer it in dev, then promote() again.
3. Stop 4: the passed-over Python step. The docstring and the printout differ on who saves the rows, and neither gives the call that saves them.
