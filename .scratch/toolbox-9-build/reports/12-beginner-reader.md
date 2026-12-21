Beginner reader report: ticket 12, change and remove (worktree t9-12-change, diff against e9e0be0b)

What I read: the module and class docstrings in sqlglot_composer/tables_9.py, the new change() and remove() docstrings, and the refusals in the diff. I also ran every call the change() docstring shows, three refusals and remove(), in a scratchpad copy of the test's Project (job_events, then job_days). I edited nothing in the repo.

STOPS

1. tables_9.py:219 "changes the table in the warehouse, with CASCADE, and its columns in its file"
   I expected a plain summary line. CASCADE is SQL I don't know, and nothing here explains it. The change() docstring explains it 200 lines later (line 417), and the printout explains it again. Held me: a moment.

2. tables_9.py:415 "add_columns= adds each column ... after the table's other columns"
   I took this to mean the new column goes at the end. But the file now reads `"fails": "bigint", "dt": "string"`, so it went before dt. I had to work out that "other columns" leaves out the partition column. Held me: a reread.

3. tables_9.py:420 "add_partitions= adds the Partitions it names to the table's list, as admin.add_partitions does, and edits no file"
   "The table's list" of what? I guessed it means the list of Partitions the warehouse keeps. The docstring example uses `equals(job_days.dt, ...)`, but it doesn't say where `equals` is imported from. The no-change refusal (line 644) writes `equals(t.dt, ...)`, and in the drop printout `t` is a name I never made. Held me: a reread.

4. tables_9.py:426 "leaving its Decision lines, create(), preview() and write() as they were"
   "Decision lines" stopped me, so I looked up Decision in CONTEXT.md:167. After that I still couldn't see which lines in job_days.py are Decision lines. KIND = and WRITE =, maybe? Held me: stuck (CONTEXT lookup).

5. tables_9.py:428 "Import the table again to use its new columns."
   How do I import it again? The test does it with `Project(...).table(...)` after it clears sys.modules. A notebook user who writes `from tables.mart_dev.job_days import job_days` a second time gets the cached module, so the columns stay the same. The report line (761) repeats the sentence and still doesn't show how. Held me: stuck.

6. tables_9.py:431 "a type Hive 3 refuses"
   Which types? The retype printout is the only place I learned that a new type can't be undone. That warning belongs in the docstring, before I run the call, not after it is sent. This line is also wider than the others. Held me: a moment.

7. Printout after rename=/retype= (admin.py:738): "No file is written: Hive changes the table's definition alone."
   A few lines later the same printout says "Wrote tables/mart_dev/job_days.py:". So is a file written or not? It took me a while to see that the first "file" means the warehouse's data files and the second means my Python file. Held me: a reread, close to stuck.

8. Printout after every change: "Not recorded, its rows from before kept: mart_dev.job_days: INSERT_OVERWRITE(job_days): it leaves out fails."
   The docstring says change() "records the Project's Lineage state". The printout says "Lineage state: the first recording ..." and then right after that "Not recorded". I couldn't tell what was recorded and what wasn't, or whether I did something wrong. After the rename, it also says "it also selects events". After that, every later call, including retype, printed "Lineage state: no change since the last recording". But CONTEXT.md:595 says the state includes column types, so I expected a retype to be recorded. Nothing tells me the fix is to edit write() first. Only line 761 hints at it ("change any column write() names by its old name yourself"), and it is mixed into the same report. Held me: stuck (a CONTEXT lookup for Lineage state).

9. Drop printout: "-- 1 of 2: steps[0]"
   I never made anything called steps. It's an internal name showing through show_hive. Held me: a moment.

10. Drop printout (admin.py:153): "that, not the Table reference, decides whether the files go"
    What Table reference? In 9, I thought the table's file was the table. I looked up Table reference (CONTEXT.md:300): "a Level 0 script describing one table". I still couldn't tell whether that is my job_days.py. The missing-column refusal (admin.py:643) also says "as its Table reference lists them". Held me: a reread plus a lookup.

11. add_partitions printout: "-- admin.add_partitions(mart_dev.job_days, where=equals(job_days.dt, ...)) adds the Partition ..."
    I called job_days.change(...), but the comment names a different call, with the table as a string-like name rather than my variable. Then "Can be undone: admin.drop_partitions(t, where=...)". What is t? Is admin something I import? Held me: a reread.

12. tables_9.py:422 "purging its data and what the warehouse keeps about it"
    I understood it after a pause ("what the warehouse keeps about it" means its definition). Held me: a moment.

13. Quoting in the printouts: the call is echoed as `add_columns={'fails': 'bigint'}` in single quotes, though I typed double quotes, and the edit lines use double quotes (`"fails": "bigint"`). Held me: a moment, wondering whether it rewrote what I typed.

14. Edit line: "- write the column minutes as "minutes": "bigint" in tables/mart_dev/job_days.py"
    For a retype, the name repeats. I had to read it twice to see that only the type changes. "make minutes bigint (was int)" would read better. Held me: a moment.

15. The rewritten file: columns={...} is now one line of about 120 characters. The original was wrapped. Held me: a moment (cosmetic, but I noticed my file got messier).

16. tables_9.py:461-465, remove() docstring, and its printout: "Moved tables/mart_dev/job_days.py to admin/removed/20261220-195831-mart_dev.job_days/." then "Lineage state: no change since the last recording."
    I had just removed a table, and the lineage reported no change. The docstring said the warehouse table stays. The printout doesn't repeat that, so a user who skips the docstring may think the table is gone. Held me: stuck on the "no change" line.

17. Refusal for drop_table=True with another change: "make the other changes once the table is created again."
    This is clear, and the no-change and missing-column refusals are clear too, except for the Table reference wording in stop 10. No stop.

The three most costly stops
1. Stop 8: "Not recorded, its rows from before kept ..." after every change(). It contradicts the docstring's promise to record the Lineage state, it doesn't tell me how to fix it, and it quietly stops every later change from being recorded (the retype said "no change").
2. Stop 5: "Import the table again to use its new columns". There's no way given to do it, and a plain second import in a notebook gives back the old columns.
3. Stop 7: "No file is written: Hive changes the table's definition alone." printed right above "Wrote tables/mart_dev/job_days.py". The word "file" means two different things in one printout.

Files: <user folder>/.claude/worktrees/t9-12-change/sqlglot_composer/tables_9.py and <user folder>/.claude/worktrees/t9-12-change/sqlglot_composer/admin.py (lines 153, 643 and 738 produce the printout text above). Scratchpad run script: <scratchpad>/br12/run.py
