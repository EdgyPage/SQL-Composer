Beginner reader on ticket 07, project.check() (worktree .claude/worktrees/t9-07-check, diff against 2a4ad1a1)

Scope: the ticket changes no README, cheat sheet entry, Worked example or Example database page. It changes the module docstring and the new `Project.check` docstring in `sqlglot_composer/project_9.py`, plus the lines `check()` prints. I read the two docstrings. To see exactly what a user sees, I ran each situation the tests build through `check()` in a throwaway temp folder: clean, an open KIND, a placeholder KIND, an older .hql, a broken import, a stale pasted Toolbox folder, and a query whose warehouse differs and one whose warehouse matches. No repo file was touched.

Stops

1. sqlglot_composer/project_9.py:92-95, the first docstring line: "What waits on you in the Project, a line for each, naming its file and what settles it: first a Decision line still open, then a `.hql` older than its table's `.py`, a table file that doesn't import, with its error, and a pasted Toolbox folder that isn't as its download has it."
   Expected: a short cheat-sheet line saying what check does. Confusing: it is one long sentence listing four kinds of finding. "a pasted Toolbox folder that isn't as its download has it" made me stop. I didn't know I had pasted a Toolbox folder, or that check would look for one. It only became clear from `_pasted_toolbox_lines`. Held me: a reread.

2. project_9.py:97-98: ">>> project.check()" / "Nothing to do: 2 tables checked."
   Expected: an example of what a finding looks like, since the docstring is all about the lines it names. Confusing: the only example is the all-clear, so I couldn't tell what a finding line looks like until I ran it. I also had to work out which 2 tables. Both the source (a plain Table) and the Saved table count, though with a query only the source is compared. Held me: a moment.

3. project_9.py:100-101: "Given your `query`, it also sends DESCRIBE for each source table, each Table that isn't a SavedTable".
   Expected: words I know. Confusing on three counts. First, DESCRIBE is SQL I don't know. Second, "source table" is defined inline as "each Table that isn't a SavedTable". I looked it up, and CONTEXT.md lists "source table" under _Avoid_ in the Original entry (line 217), where it means something else (the original table a converted script writes). Third, the docstring says "SavedTable" (the class) while the glossary says "Saved table". I also had to read the type hint `Callable[[str], pd.DataFrame]` to learn that `query` is my own function taking SQL and returning a DataFrame. Held me: stuck for a while, and counted as a CONTEXT.md lookup.

4. project_9.py:101-102: "as check_table_reference does".
   Expected: the docstring to say what the comparison prints. Confusing: it sends me to another function. When I ran it, the line said "ops.job_events differs from its Table reference." Before that, the docstring had only said "source table" and "Table", never "Table reference", so I didn't know the file `tables/ops/job_events.py` was the Table reference. Held me: a reread, plus a lookup of the Table reference entry in CONTEXT.md (line 300).

5. The query finding, from core/tables.py:1904 and seen in the run: "ops.job_events differs from its Table reference. / Problems: /   - minutes is bigint in the table: change its line to "minutes": "bigint","
   Expected: "a line for each, naming its file", as the check docstring and the module docstring (line 8-9) promise. Confusing: this finding names no file (tables/ops/job_events.py). It spreads over three lines where every other finding is one. It ends with a trailing comma, so I wondered whether I should paste the comma too. Held me: a reread.

6. project_9.py:224-225, the open Decision printout: "tables/mart_dev/team_days.py: its Decision line KIND waits on you (KIND = None  # TODO: nothing proposed: its INSERT OVERWRITE fills Partitions from its rows' own dt). Answer it in that line, or with project.write_decision(...)."
   Expected: to be told which answers are allowed. Confusing: when KIND is None with "nothing proposed", the line doesn't say the choices are "rebuilt" or "history". The placeholder case shows them, the None case doesn't. Also, `write_decision(...)` hides its arguments. I had to find the write_decision docstring to learn it is write_decision("mart_dev.job_days", "KIND", "history"). Held me: a reread, plus one lookup.

7. project_9.py:238: "run {path.stem}.export() to write it again", printed as "run team_days.export() to write it again."
   Expected: something I can type in the notebook I am in. Confusing: `team_days` is a name inside the table's file. In my check notebook I have `project`, not `team_days`. I guessed `project.table("mart_dev.team_days").export()`, or importing from tables.mart_dev.team_days, but the line doesn't say which. Held me: stuck for a moment, and I had to guess.

8. project_9.py:102-104: "It changes no file, and refuses nothing: a file that doesn't import is one of the lines".
   Expected: plain wording. Confusing: "refuses" is the Toolbox's word for raising an error. I had to infer that from context. Held me: a moment.

9. The return type `Verdict` (project_9.py:91).
   Expected: the docstring to say how I test the result in code. Confusing: printing it shows lines, but nothing in the docstring says it has `.ok`. I only found that in the tests. Held me: a moment.

10. project_9.py:256 with :266, the pasted-folder printout, which repeats "Delete the sqlglot_composer folder in your Project, then copy the whole folder in again from the download." on every line.
   Expected: one instruction for one problem. Confusing: with two stale files I got the same fix twice and wondered whether I had to do it twice. The fix itself was clear. Held me: a moment.

The three costliest stops
1. Stop 3 (project_9.py:100-101): "source table" is a word CONTEXT.md lists under _Avoid_ for another meaning, alongside "SavedTable" against "Saved table", DESCRIBE and an undescribed `query`.
2. Stop 7 (project_9.py:238): "run team_days.export()" names something I don't have in my notebook.
3. Stop 5 (core/tables.py:1904, as printed by check(query)): the query finding breaks the docstring's promise of one line naming its file, and ends with a trailing comma.
