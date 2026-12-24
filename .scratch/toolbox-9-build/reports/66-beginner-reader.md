Beginner reader: ticket 66, scripts as they are at work

I read convert's changed docstring, the two CHANGES.md entries, the changed parts of how-to 33, and the changed messages. To see the messages in full I ran about 25 of the scripts in tests/test_convert_work_scripts.py, in a temporary folder outside the repo that removes itself. I kept to what the ticket changes, so I did not reread the whole cheat sheet. No file was edited.

All paths are under .claude/worktrees/t9-66-work-scripts/.

STUCK

1. sqlglot_composer/onboarding/script_events.py and conversion.py:723-724 (printed for "a_backup")
"mart_dev.bak_mart: given.hql line 2 reads mart.ordn before your script writes it, so tables/mart_dev/bak_mart.py reads the original, mart.ordn, for good. Once mart_dev.ordn_mart holds your rows, read that instead: ... put this in place of the line from tables.mart.ordn import ordn:"
- Expected: to be told whether my backup is right as converted, and in what order to write the two tables.
- Confused: "for good" could mean "permanently" or "it is fine". "Once it holds your rows" does not say whose rows, or after which run: the first write(), or a copy of the old rows?
- After the change bak_mart reads ordn_mart, so I would write ordn_mart first, and then the backup holds the new rows instead of the old ones. The message never says "write bak_mart before ordn_mart". The test needs that order too: _check_its_read_changed sets written_in_turn with the reader first.
- Held me: stuck.

2. The generated ord_mart.py, for the newest version by a STRING
"WRITE = None  # Decision: Choose "append", "replace_partition", "new_rows" or "newest_version". Changing WRITE leaves write() unchanged. Edit write() to match."
- Expected: "newest_version", as that is what the script does.
- Confused: write() already reads the table's own rows and replaces the whole table with INSERT_OVERWRITE. "Edit write() to match" makes me think it is wrong and needs rewriting, when it is right as it stands. Nothing says that convert kept the whole query on purpose, or that I should leave write() alone.
- Held me: stuck.

3. conversion.py, _why_not_a_property (printed for 'orc.compress'='ZLIB')
"tables/mart_dev/ordd_mart.py leaves it out, as compression="ZLIB" gives it there."
- Expected: either "convert wrote compression="ZLIB"" or "add compression="ZLIB"".
- Confused: "gives it there" reads as already done. I opened a generated file and saw no compression=. So the setting is lost unless I add it, and the line doesn't say so, nor that it goes inside SavedTable(...).
- The purge line (conversion.py:1113) is worse: "as purge=True or purge=False gives it there", though the script said 'true', so convert knows which one.
- Held me: stuck.

A REREAD

4. script_events.py:917
"if its SELECT gives no rows, your script empties that Partition, but write() leaves its old rows there."
- "That Partition" points at nothing: no Partition has been named yet. I had to find it in the code below. With two INSERTs, "one of its SELECTs ... that Partition" is harder still. Naming it, such as dt='2026-09-23', would do.

5. Same line: "run these admin.drop_partitions lines just before each write()"
- The sister message says "Put these lines in the cell that runs table.write(execute), just above that call". This one no longer does. The lines use `project` and `execute`, which they don't define, so I had to guess which notebook they belong in.
- I also wondered whether to run them every time or only when the SELECT is empty: "if ... no rows" and "each write()" pull apart.

6. script_events.py, _drop_calls (line 1564)
"In place of "...", write, in turn, that run's value of ${hivevar:old} and that run's value of ${hivevar:d}"
- I took "in turn" to mean one after the other in time. It means the first "..." and then the second. "That run's value" also has no run before it to point to. "The day you are running, the value of ${hivevar:d}" would be plainer.

7. conversion.py:138-139, docstring
"Where the lines it prints hold "...", write that run's value of the variable or tag it names."
- At this point I had not seen any printed lines to copy. "Lines" had meant messages in the sentence before, and "it" could be convert or the line. It made sense only after I had seen real output. A one-line example would settle it.

8. The table's file, "# CONVERSION: many_matches=True, as the original did; check it" (converting.py:1609)
- The notebook now sends me here for each warning, so this comment has to do the explaining. The original Hive has no many_matches, so "as the original did" stopped me. "Check it" does not say what to check: that each row matches at most once, or that repeats are wanted.
- The old printed line at least said that it turns a warning off. The comment does not.

9. worked_examples/how_to/33_convert_an_excel_workbook.py:138-140 and its step 5
"it counts the Opt-outs convert wrote in the file so that the query builds, for you to check in step 5"
- Step 5 explains only reads_all_partitions. The file has four comments: reads_all_partitions twice, many_matches and adds_up. Now that the four printed lines are gone, nothing on the page tells me what to check for the last two.

10. conversion.py, new_stage's version of stop 1
"put this in place of the line from tables.mart.ordn import ordn: from sqlglot_composer import Table / ordn = Table("mart_dev.ordn_mart", columns={...})"
- I expected an import, as the backup case gives. The reason, that two files can't import each other, is only in a code comment. A reader who "tidies" it back to an import breaks the file.

11. script_events.py, the refusal for two days equal by a SET value (line 419)
"The two fill one Partition only while dt = '${hivevar:d}' and dt = '2026-09-23' are the same, which another run can change."
- The reason took a reread, then was clear. The fix is one paragraph with three "Or, if" choices and a long INSERT inside it, and I had to split it up by hand to find my case. A line for each choice would help.

12. converting.py:2691, the refusal of a DELETE of some rows
"If the table has rows where order_id IS NULL, DELETE keeps them and NOT doesn't, so write (NOT (order_id = 1) OR order_id IS NULL) there."
- With little SQL, I did not know that NOT drops NULL rows, so I had to work it out. "There" means in place of NOT (...) after WHERE. Giving only the version that is always right would leave nothing to decide.

13. script_events.py:1318, a read after a TRUNCATE
"replace stage.sd there with the SELECT at given.hql line 2, in brackets, as in FROM (SELECT * FROM (SELECT ..., '${hivevar:d}' AS dt FROM ...) n WHERE 1 = 0) sd."
- A query built to give no rows looked like a mistake until the next sentence explained it. My likely error, a TRUNCATE in the wrong place, is not offered as a way out.

A MOMENT

14. CHANGES.md:188, "**Fewer lines from convert, that hold on each day.**"
- I could not read "hold on each day" as a heading. It means the code to copy is right whichever day you run it.

15. conversion.py:143-145, docstring
"DELETE works for whole Partitions, and ALTER TABLE ... RENAME TO for a table the script builds."
- "Works" for what? I first read it as something the Toolbox runs. It means convert accepts these in a script. The second half has no verb of its own.

16. conversion.py, the count line
"convert turned 2 warnings off, so that each query builds."
- It sounds like something went wrong, or was hidden from me. How-to 33 says it is not an error, but the printed line doesn't. It also never uses the word "opt-out", which the docstring and the how-to use for the same thing.

READ WITHOUT A STOP
- The refusals for a variable with no SET line, for IF NOT EXISTS, for a table the warehouse doesn't have, and both for RENAME. Each names the line and gives a fix I could do at once.
- "takes them out" reads correctly now.
- The DAY Decision for a tag inside a SET line shows an answer I could copy.
- One count in place of four long lines makes how-to 33's output much easier to read.

THE THREE THAT COST THE MOST, MOST COSTLY FIRST
1. Stop 1, "reads the original ... for good. Once ... holds your rows": it leaves out the order to write the tables in, and a backup written second would save the wrong rows with nothing to warn me.
2. Stop 2, "Edit write() to match" on a newest version by a STRING: it invites me to rewrite a write() that is already right.
3. Stop 3, "leaves it out, as compression="ZLIB" gives it there": it sounds done, but is mine to do.
