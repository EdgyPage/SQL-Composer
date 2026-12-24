# Beginner reader: ticket 50, 9's own words and the raise

**Scope.** I read only what the diff from 77cfa9c2 changes for a user:
- the docstrings, refusals and printouts in `sqlglot_composer/`
- how-tos 16, 18 and 28
- the lineage pages' intro and legend
- `warehouse.py`'s docstring
- the changed lines of Copilot files 00 to 02. The other Copilot files I saw only in the change summary.

For context I also read sections 1 to 4, the Scheduled run section and the Update section of `docs/clean-branch-readme.md`, and the 9.0 notes in `CHANGES.md`. I did not read the full cheat sheet, every docstring, or one Worked example start to finish. I ran one call, `show_hive(admin.change_column(...))`, and nothing else. All paths are under `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-50-raise/`.

**Result.** 12 stops: 1 stuck, 6 rereads, 5 a moment. Most of the change reads more easily than before, as "before Toolbox 9" is gone from the help.

## Stops

**1. `sqlglot_composer/upgrade_driver.py:302-304` (what `project.check()` and the Upgrade say for a Project before 8.10). Stuck.**
> "First copy in Toolbox 8.10, its sqlglot_composer folder into the Project, restart the kernel and run project.upgrade(). Then copy in Toolbox 9.0 the same way, restart the kernel again and run project.upgrade()."

- Expected: the lines to type after each restart, since a restart forgets `project`.
- Confused: `project.upgrade()` appears twice, but the two are opened differently. By `CHANGES.md`'s own table, 8.x has `from sqlglot_composer import project`, and 9.0 has `from sqlglot_composer import Project`, then `project = Project(".")`. If I use 9's lines in 8.10, the import fails. The message doesn't say this, and how-to 28 (line 19) says only "use Toolbox 8.10".
- Also: "copy in" doesn't say to delete the old folder first, which how-to 28 lists as a common mistake.
- Would help: give the import line for each of the two runs, and say "in place of the old one".

**2. `sqlglot_composer/admin.py:632-636` (`change_column`). A reread.**
> "It changes no file. show_hive(...) of it also prints the column's line to write in the table's columns=, so the two match once you send it."

- Expected: one meaning of "file". Three lines above, "no file is written" means the table's data files in the warehouse. Here "no file" means my Python file.
- Confused: "the two" is never named. I worked out that it is the warehouse's table and my `columns=`.
- Then `job_days.change(execute, rename={"events": "event_count"})` uses a table and column this example never made; the example above is `daily_runs` and `runs`.
- Would help: "It doesn't edit your Python file", and `daily_runs.change(execute, rename={"runs": "run_count"})`.

**3. `sqlglot_composer/table_files.py:54` (what `show_hive` printed for that example). A reread.**
> "-- Change the column in its Table reference to match, its line as "run_count": "bigint"."

- Expected: the words the help had just used, "the table's columns=".
- Confused: it says "Table reference", so I had to look that up in the README's Terms. "Its line as" also took a second read. This line isn't in the diff, but the new help now points at it.

**4. `sqlglot_composer/lineage/project_lineage.py:709-710` (first paragraph of every Project lineage page). A reread.**
> "Each box is a table: one with its own table file, a Saved table with none, or one read but not written here."

- Expected: every Saved table to have a file, as the README's Terms say: "Its file holds one `SavedTable(...)`".
- Confused: "a Saved table with none" contradicts that. I guessed it means a table that only a Scheduled run writes. The page never says so.

**5. `sqlglot_composer/lineage/project_lineage.py:1003-1004` (the legend). A moment.**
> "table file" / "Saved table with no table file"

- Expected: names of kinds of table. A box labelled "table file" reads as if the box were a file. The old "table with a ..." form said what the box is. "table with its own file" would keep that.

**6. `sqlglot_composer/onboarding/conversion.py:442-444` (what convert prints). A reread.**
> "Correct that statement in a copy of the script that holds it alone, then convert the copy."

- Expected: a step I can do in order.
- Confused: "that holds it alone" could describe the script or the copy, and "it" could be the statement or the table. I settled on: make a new `.hql` holding only this one statement, correct it there, convert that file.
- Would help: "Copy that statement alone into a new file, correct it there, then convert that file."

**7. `sqlglot_composer/saved_tables.py:710-711` (`promote()`). A moment.**
> "The prod copy has the same open Decision lines. Answer them in the dev file, then run promote() again."

- The instruction is clear and was needed. I stopped to ask whether the prod copy is safe to use meanwhile, and whether a second `promote()` overwrites it. The docstring answers the second: the old copy goes to `admin/removed/`. Nothing answers the first.

**8. `worked_examples/how_to/16_check_data_quality.py:47-49`. A reread.**
> "Import the Toolbox, pandas, each table from its file in `tables/ops/`, and your query and execute. This how-to reads three of its tables, each holding 14 days"

- Expected: "its" to point at something just named. The old text named the `ops` Database; the new text doesn't, so "its tables" has no owner.
- "each table" also sounds like every table in the folder, when the code imports three. "the three tables, each from its file" would fix both.

**9. `worked_examples/how_to/16_check_data_quality.py:47-62`. A moment.**
> ">>> connect(conn)" / ">>> project = Project(".")"

- Expected: the sentence above to cover every line, as how-to 18's new text does: "then connect and open the Project". How-to 16's text stops at the imports, so the last two lines arrive unexplained.

**10. `worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:76-78`. A moment.**
> "In yours, last written by 8.13, it prints `Upgraded the Project from 8.13 to 9.0.` instead"

- Expected: my own case. The page is for 8.10 or later, and `CHANGES.md` says `main` readers may come from 8.10, 8.11 or 8.12. "In yours, last written by 8.13" states as fact something I may not match. "If yours was last written by 8.13, say" would do, with a word that an older one names more than one checklist, as step 5 assumes.
- The first sentence, "This page's Project was made with 9.0, so there is nothing to do", is a clear improvement.

**11. `sqlglot_composer/unchecked.py:542` (`unchecked_column`). A moment.**
> "Written with its braces doubled, ${{hivevar:bucket_mins}}, it gives the same Hive."

- Expected: a reason to do it. The old text gave one (older Conversions wrote it so). Now I wondered which form is right, since a paragraph above says a brace meant as a brace "is written twice", and the one just above says this one needn't be. "Either way works; you needn't double them" would settle it.

**12. `sqlglot_composer/unchecked.py:1023-1028` (`set_admin_log`). A reread.**
> "In a Project, a path you give here changes nothing: the log is always its admin/log.csv ... What follows is for anywhere else."

- Expected: the first sentence, "Set where the Admin log is written", to hold for me. Every how-to works in a Project, so the function does nothing for me, and I learn it only after the example. I reread to be sure "What follows" covers the rest of the help.
- Would help: put it in the first line: "Set where the Admin log is written, outside a Project."

## The three that cost the most

1. **Stop 1**, the way up from before 8.10: the same `project.upgrade()` needs a different import in each version, and the message doesn't say so. Someone following it would get an import error.
2. **Stops 2 and 3 together**, `admin.change_column`: "file" in two senses, an unnamed "the two", an example on a table I hadn't met, and a printout that uses another word for the same thing.
3. **Stop 4**, "a Saved table with none" on each Project lineage page: it contradicts the README's definition of a Saved table.

## What read well

- `run_query` and `run_execute`: one log inside a Project and one outside, with no version history to read past.
- `export_lineage`: the new sentence on where a Saved table's own `lineage()` writes replaces a long paragraph I would have had to study.
- How-to 18's step 2 now lists exactly what its code does.
- The version reads 9.0 in the package docstring, how-to 28, the page titles, the lineage footers and the changed lines of Copilot files 00 to 02.
