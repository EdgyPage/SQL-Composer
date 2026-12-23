Beginner reader, ticket 52: 12 stops, none left me fully stuck.

**Scope.** I read the changed docstrings, refusals, printouts, README sections and how-tos, plus the changed Copilot sources, all from the diff and the files around it. I did not read the whole cheat sheet or every public docstring, and I ran nothing. Paths are under <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-52-afresh/.

**Overall.** The one rule, "save the file and go on", is easy to take in, and I met it in the same words almost everywhere. Removing the `del sys.modules[...]` lines from how-tos 08 and 09 takes away two bad places. `project.export_project_lineage()` reads much better than the import and the print loop.

## Stops

1. **worked_examples/how_to/35_change_and_clean_up_a_saved_table.py:67** (printed by sqlglot_composer/tables_9.py:1643)
   > "This notebook's job_notes has its new columns too. Change any column write() names by its old name yourself."
   - Expected: what to do after adding a column.
   - Confused: I only added owned_on, so there is no "old name". The next job is to add owned_on to write(), and the printout never says so. I learned it from step 3, and from the last printed line, "it leaves out owned_on". A retype would print the same words, though it makes no new column and no old name.
   - Held: a reread, close to stuck.

2. **sqlglot_composer/tables_9.py:104**, the refusal of check_columns
   > "In slow.py, fill in COLUMNS and check the Hive. Save it, then try again."
   - Expected: fill in, save, then look at the Hive.
   - Confused: "it" reads as the Hive, not the file. The order also looks wrong: hive() shows the file as last saved, so I must save before I check.
   - Held: a reread.

3. **worked_examples/how_to/09_convert_someone_elses_hive.py:311-315**
   > "so this page's `query_in_dev` answers with the rows that would be there:" / "compare reads the table's file as you last saved it, your answers in it:" / `minutes_by_job = project.table("mart_dev.minutes_by_job")`
   - Expected: code that shows what each colon promises.
   - Confused: two paragraphs in a row end in a colon, and the code under the second is about `stored` and `query_in_dev`, which the first one introduced. The code also loads minutes_by_job again, though step 6 did already. Right after "as you last saved it", that made me think I must load the table again after an edit.
   - Held: a reread.

4. **docs/clean-branch-readme.md:623**
   > "to use, in a cell, a name you imported before the edit, such as a Building block, or a new column you typed into the file;"
   - Expected: a short list of when to restart.
   - Confused: I first read "a new column" as a second example of "a name you imported". It is a separate case. How-to 35:109 says a new column works "with no restart", so I had to work out that the difference is change() against typing it in myself. Nothing in the README says that.
   - Held: a reread.

5. **docs/clean-branch-readme.md:657-660**
   > `report = project.export_project_lineage()  # -> ProjectReport` / "The report it gives back says what it wrote."
   - Expected: to see the lines, as in how-to 07:467, which calls it bare and shows "Wrote admin/lineage/...".
   - Confused: assigned to `report`, the call shows nothing. I had to guess that I should print it. "ProjectReport" isn't explained here.
   - Held: a moment.

6. **sqlglot_composer/project_9.py:546**, Project.check
   > "a blank such as "<LOCATION>" left in a table's settings, or one such as <NUMBER_COLUMN> left in a Building block a table imports;"
   - Confused: one blank has quotes and the other has none, and I wondered whether that matters. "a Building block a table imports" also needed a second pass. That a block no table imports yet is not checked is only implied.
   - Held: a reread.

7. **sqlglot_composer/project_9.py**, the docstring of Project.export_lineage_difference (just below line 502)
   > "Show which columns changed between two recordings of the Project's Lineage state." / "with the chains that reach them"
   - Expected: to know what a recording is and when one is made.
   - Confused: "recording", "Lineage state" and "chains" are not explained, and nothing says that export() makes a recording. How-to 07 step 8 explains it well.
   - Held: a reread, and a look in how-to 07.

8. **docs/clean-branch-readme.md:620** and **CHANGES.md:111**
   > "`project.check(query)` and `onboarding.compare(...)` alike"
   - Confused: is plain `project.check()` included? The README's own steps mostly use that form. The docstring says yes. How-tos 09:248 and 33:338 write `project.check()`, which is clearer.
   - Held: a moment.

9. **docs/clean-branch-readme.md:772**, convert's printout (sqlglot_composer/onboarding/conversion.py)
   > "Save your answers, then run print(project.check()), as in admin/workbench.ipynb."
   - Confused: the README and how-tos run `project.check()` with no print, so I wondered what print adds. "as in" also left me unsure whether I must move to that notebook or can stay where I am.
   - Held: a moment.

10. **sqlglot_composer/onboarding_comparison.py:384-387**
    > "you can set its Decision in slow.py to match an existing Partition such as ... Save it and run onboarding.compare again"
    - Confused: "it" follows a Partition's name, so I looked back to find that it means the file.
    - Held: a moment.

11. **sqlglot_composer/project_9.py:241** against **sqlglot_composer/tables_9.py:445**
    > "hive(), preview(query), create(execute), write(execute), lineage(), export() and change(execute, ...) each read its file again" / "Each of these calls reads the table's file"
    - Confused: the first list leaves out promote(), while the second covers promote() and remove() too. I wondered whether promote() copies an older version of my file.
    - Held: a moment.

12. **sqlglot_composer/onboarding/conversion.py:137-138**
    > "to find open Decisions and older exports. It needs no restart."
    - Confused: "older exports" of what? It means an .hql older than its .py. "It" could be the check, the export or the notebook.
    - Held: a moment.

## The three that cost the most

1. **change()'s printout (stop 1).** It talks about an old name after an add, and never says to add the new column to write(). Suggestion: word it by what changed, such as "Add owned_on to preview() and write() yourself" after an add, and keep the old-name sentence for a rename.
2. **How-to 09, step 8 (stop 3).** Suggestion: move the "compare reads the table's file" sentence above the paragraph on `query_in_dev`, end it with a full stop, and drop the second `project.table(...)` line if the page runs without it.
3. **The README's restart list (stop 4).** Suggestion: make the typed-in column its own bullet, and say that a column change() adds needs no restart.

Stop 2 is a close fourth and the cheapest to fix: "In slow.py, fill in COLUMNS and save the file. Check its Hive with hive(), then try again."

## Read without a stop

- How-to 08 step 5, how-to 29's job list, and how-to 32's changed lines.
- How-to 33's sentence on compare, and how-to 07 steps 6 to 8.
- The onboarding notebook's "Compare a converted table" text, and the two workbench lineage cells.
- The Script tag refusal ("replace each None with the tag's value ... and save it. Then try again").
- The changed lines of Copilot sources 01, 08, 09 and 25.
