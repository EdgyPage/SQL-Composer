Beginner reader on ticket 05 ("What a table does: hive, preview, rows, export"). Worktree: <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-05-methods, diff against 66150393.

What I read: everything a user sees in the change. That is the docstrings in <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-05-methods/sqlglot_composer/tables_9.py (the module docstring, Table, its two calls, _ColumnNamedAsACall's refusal, SavedTable and its five calls, Logic.write and Logic.file_path) and the two new refusals. To see the printouts I ran the calls on the Example database, using the test file's job_days, jobs and job_logic files in a temporary Project that was then deleted: hive(), write(print), export() twice, the .hql it wrote, lineage(), preview(query), latest_partition on an unpartitioned table, and job_logic.rows(query). The README and cheat sheet don't list tables_9 yet (it is a working name), so I had no cheat-sheet line or README Worked example to read for this ticket. Line numbers are tables_9.py's.

STOPS

1. L8: "What a table does is a call on it."
   I expected a sentence saying what the module gives me. "A call on it" reads oddly. The next sentence makes clear it means "method". A moment.

2. L12-13: "Those names are working ones, beside the old shell, and toolbox-9-build ticket 28 renames them (ADR 0018)."
   "The old shell", "ticket 28" and "ADR 0018" are maintainer words. As a user I can't tell whether to import Table from here or from sqlglot_composer, or what will break when it is renamed. A moment.

3. L45 and L49: `class Table(TableReference):` ... "It takes Table(...)'s arguments (see help(Table) in sqlglot_composer)."
   Inside a class called Table, help(Table) suddenly means a different Table, the one in sqlglot_composer. There are now two classes named Table, and which one my file imports changes what `.rows` does. A reread.

4. L53-56: "the newest value of its first partition column ... every column of its rows in that newest Partition"
   For a table partitioned by [dt, region], "that newest Partition" really means the newest dt, all regions together. "First partition column" is the only hint. I also had to work out that the method latest_partition(query) and the function latest_partition(col, query) share a name and take different arguments. A moment.

5. L58-60 against L218-219 and the TypeError's fix.
   The Table docstring says reach the call as `Table.rows(t, query)`. SavedTable's says `SavedTable.hive(t)`. The refusal I got says "Call SavedTable.rows(job_logic, ...)". I had to work out that all three are the same rule (call it through the class). L218 also says "A column named as one of these calls, or `logic`". But `logic` is a property, not a call. I checked: `SavedTable.logic(t)` gives "TypeError 'property' object is not callable". So with a column named `logic`, nothing tells me how to reach the table's logic at all. Stuck.

6. The TypeError: "job_logic.rows is job_logic's column rows, so job_logic.rows(...) calls a column, not the table's call."
   "Column rows" and "the table's call" took a second read to parse. The fix line is clear. A reread.

7. L185-186: "`job_days.hive()` prints the Hive of create() and each write, as show_hive([create(), write()]) does"
   Line 182 has just told me write may give a list. So `[create(), write()]` is a list with a list inside it, and I couldn't tell whether that is right. The test writes `[create(), *write()]`. A reread.

8. hive()'s printout heads the steps "-- 1 of 3", "-- 2 of 3", "-- 3 of 3" with no names. The .hql that export() writes heads the same steps "-- 1 of 3: create()", "-- 2 of 3: write()[0]".
   I expected the same headings in both. The reason is only in a code comment (L240-241), which a user never sees. A moment.

9. L237-238: "Print ... and return that same text too."
   In a notebook, `job_days.hive()` as a cell's last line shows the Hive twice: once printed, and once as the returned string full of \n. I had to guess whether to write `_ = job_days.hive()`. A moment.

10. L188-189 and L249-251: "the Session setting "dynamic_partitions" first ... once"
   hive() shows the two SET lines inside each write step (twice for two writes). write(print) sent them only once, before both writes. Both are right, but I had to work out why the shown Hive and the sent Hive differ. A reread.

11. L190-191: "returns the HTML and Markdown files' paths, as export_lineage does"
   I have never met export_lineage. In a notebook, the return value shows as a tuple of two full WindowsPath(...) objects. A moment.

12. L192-193 and L277: "records the Project's Lineage state, as export_hive() does in a Table notebook"
   "Lineage state" and "Table notebook" stopped me, so I looked them up in CONTEXT.md (L595 and L126). I also wondered whether a Table notebook still exists in 9 now that the table is its own .py. A reread plus a lookup.

13. export()'s printout: "Not recorded, its rows from before kept: ops.jobs: its file isn't imported where export() ran, so it isn't read"
   With L283-284: "The state is recorded from every table file the notebook has imported."
   I only exported job_days and did nothing wrong, yet I got a warning about a table I never touched. The line gives no fix. Rereading the docstring, I guessed that I must import every table file of the Project in my notebook before export(), but nothing says so, and nothing says whether "rows from before kept" is harmful. Stuck.

14. L251: "A Python step is passed over: your own call saves its rows."
   I couldn't tell what "your own call" meant. I read it as: write(execute) silently skips part of what writes my table. I looked up "Python step" in CONTEXT.md (L542, "saves to a table themselves"), and it made sense after that. A reread plus a lookup.

15. L281-282: "A Hivevar's value goes in <table>.hivevars beside it, as export_hive() writes it."
   "Hivevar" is another glossary word, and I couldn't tell when this file appears. My example had none, so I saw nothing. A moment.

16. L188 and L210: `job_days.write(execute)` against `job_days.logic.write`, and `job_days.preview(query)` against the file's own `def preview()`.
   "write" now means three things: the file's function that gives Statements, `logic.write`, and a method that sends to the warehouse. Typing `job_days.write()` expecting the Hive would fail for want of execute. A reread.

17. L237: "Print the Hive of create(), when the file has one"
   L131-132 says the file holds create, preview and write. So I had to wonder whether create is optional (for hive() only, or for export() too). A moment.

18. L214-216: "Call it in the table's own file: called from a function another file defines, it would take that file's."
   It is clear once I unpacked "that file's" as "that other file's create, preview and write". A moment.

Not stops: the ValueError for latest_partition on an unpartitioned table ("Read all its rows with jobs.rows(query) instead") read cleanly. So did preview(query)'s rows, the .hql's header and the "no change since the last recording" line on the second export.

THE THREE COSTLIEST
1. Stop 13: export()'s "Not recorded ... ops.jobs: its file isn't imported where export() ran" warning. It gives no fix, and I had to infer from L283-284 that every table file must be imported in the notebook first.
2. Stop 5: the clash rule. It says `Table.rows(t, query)` in one place, `SavedTable.hive(t)` in another and `SavedTable.rows(job_logic, ...)` in the refusal. And for a column named `logic`, the docstring's own advice fails, because `SavedTable.logic(t)` raises "TypeError 'property' object is not callable".
3. Stop 10, with 7 and 8: hive()'s output and write(execute)'s sends differ (the SET lines repeated in each step against sent once; no step names against the .hql's "1 of 3: create()"). The docstring's `show_hive([create(), write()])` also nests a list.
