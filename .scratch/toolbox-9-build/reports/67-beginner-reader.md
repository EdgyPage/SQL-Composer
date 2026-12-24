Beginner reader, ticket 67 (SQL Builder stands alone), in <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-67-alone

HOW I READ IT
- I read the SQLBuilder docstring, the help, labels, refusals and Done messages, and the README, CHANGES, Workflows page source and glossary changes. I also read the notebook template and how-to 33, because the README sends me there. The full cheat sheet and the other docstrings didn't change, so I skipped them.
- I drove SQLBuilder() in memory: two tables given as CSV text, a Join, a name, Save all. The file writer was replaced by a print, so I wrote no file. I didn't tick a real CSV, press Replace, run convert or see it in JupyterLab.

RESULT
The main path works from the notebook alone. Loading two tables, joining on job_id, typing the database and pressing Save all gave a clean .hql, .txt and .xlsx. The Hive was what I expected: LEFT JOIN ... ON r.job_id = j.job_id, with only the columns I ticked. The empty-folder, missing-database, "two files for one table" and unfinished-Join messages each told me what to do next. I stopped 17 times.

STUCK

1. sqlglot_composer/project_templates.py:310-314, the text above the SQLBuilder() cell in admin/onboarding.ipynb
"Its button **Save as a table** writes the result's files for you. ... press **Save the Formula workbook**. To read a table's rows and run the result too, run `SQLBuilder(query=query)` instead"
Expected: the text beside the cell to match the controls. Neither button exists, and SQLBuilder(query=query) raises TypeError. This is the first text a beginner meets. The ticket's Comments already list it as left over.

2. worked_examples/how_to/33_convert_an_excel_workbook.py:349-396 and 406-410
"Under **Your tables** ... press **Read this table**"; "Under **The Hive**"; "**Run the Hive** does it for you"; "press **Save as a table**"; "**Save the Formula workbook**"
The parts are now Tables, Steps, SQL and rows, and Save, and those buttons are gone. inputs/, outputs/ and Save all are never mentioned. The README's SQL Builder paragraph (line 829 on) links to this page. Also in the ticket's Comments.

3. controls.py:512-516, the message after Save SQL or Save all, against README:826-827
Message: "give the .hql file to the person with the whole Toolbox. With it beside their Project's notebook, they run: onboarding.convert("job_teams", file="job_teams.hql", query=query)"
README: `file="outputs/job_teams.hql"`
I am the person with the Project, and the file is in outputs/. If I paste the printed line as it is, the path points beside my notebook, where the file isn't. I also have no `query` or `onboarding` in this cell, and nothing says where they come from. I had to work out that the two texts describe two different people.

A REREAD

4. controls.py:93-101, the SQLBuilder docstring (also docs/main/examples.html)
"With the database ops, a Group and total of the sample job_runs, by job_id, gives: SELECT job_id, SUM(duration_mins) AS total ..."
I did that: pressed Group and total, then ticked job_id. I got SELECT run_id, job_id, SUM(...) GROUP BY run_id, job_id, with five rows, because run_id is ticked already. The docstring doesn't say to untick it. It also doesn't say that the total starts as a sum of duration_mins.

5. docs/clean-branch-readme.md:1041-1044
"press **Save as Excel**: step 3 converts the file it names, in `outputs/`" then "run `onboarding.convert_workbook("drawing.xlsx", database="ops")`"
Is it "drawing.xlsx" or "outputs/drawing.xlsx"? Step 1 saved Copilot's workbook in admin/, so the path depends on whether I changed anything. Step 3 shows only the plain name.

6. builder_answers.py:384, shown when I press Save all with no database
"Not done. Before you run it, type the database job_runs and jobs are in, at "The database they are in"."
I pressed Save, so "run it" made me wonder what I had run. The field is on the Tables tab and I was on Save; the message names the field but not the tab.

7. controls.py:491-493 and 518, reopening the .xlsx
"Open the .xlsx file here again to go on with the drawing."
After reopening, the SQL said FROM <database>.job_runs again, though my file had been ops.job_runs.csv. Neither the save message nor the open message says the workbook doesn't hold the database. How-to 33 does say so.

8. The refusal of a saved name with a space, "job teams"
"The name of the table you save must be letters, digits and _, and not a pasted table's name."
I pasted nothing; my tables came from files. I wondered whether a CSV's table name was allowed.

9. builder_answers.py:213 and 479
"In the rows you pasted, some rows of one group tie on dt"; "SQL Builder can't run this SQL on the rows you pasted"
The same leftover word. The first also goes into the comment on top of the saved SQL, where the next person reads it. Elsewhere this is now "the rows you gave".

10. drawing.py:342, unticking my only file
"This is your only table. Add another before you take it off."
I expected unticking to undo ticking. To swap one CSV for another I must tick the new one first. But for the same table from another folder, line 228 says to untick the first one first, and this message then refuses that. I had to work out the way round: Add a table, untick, tick.

11. A CSV with semicolons, as some Excels save it (job_id;mins)
"Still needs: rename job_id;mins in the first line with only letters, digits and _, such as job_id_mins"
Following this gives one column called job_id_mins. The real trouble is the separator, which the message doesn't mention.

A MOMENT

12. controls.py:636
"Press a step above to add it, or choose one at Shape to see its questions."
Step or shape? The tab is Steps, the list is Shape, and the buttons add "a step" that becomes "Shape 1, Join". I took them as one thing.

13. controls.py:103-105 and 251-253
"the SQL as a .hql file ... the same as a .txt file"
I didn't know what .hql is, or why I would want the .txt too. I guessed the .txt is for a computer that can't open .hql.

14. docs/clean-branch-readme.md:822-823
"put CSV files in the folder `inputs/` beside the notebook"
The notebook is in admin/, so I guessed admin/inputs/. Nothing says whether I make the folder myself. Upload a CSV avoids this, but the README doesn't mention that button.

15. docs/clean-branch-readme.md:101 and project.py:806
"To draw a query from rows you paste, run the SQLBuilder() cell in that notebook."
Later I am told CSV files come first. I wondered whether there were two ways to start it.

16. CHANGES.md:126-127
"Each shape shows its rows beside its questions, and the SQL up to it: the Toolbox works them out, as it does for any workbook."
Which workbook? None has been mentioned at that point.

17. "What it writes into the workbook", under each shape's rows
Table.ExpandTableColumn(Table.NestedJoin(the rows before, ...
I opened it expecting SQL and found a language I don't know, with no name given. It is folded shut, so it cost little. It isn't new in this ticket.

THE THREE THAT COST THE MOST
1. Stop 1: the notebook's own text names buttons that are gone and a call that raises TypeError.
2. Stop 2: how-to 33, where the README sends me for SQL Builder, teaches the old screen throughout.
3. Stop 3: the line printed after Save has a path that isn't where the file was just saved, and it disagrees with the README.

Stops 1 and 2 are in files outside the ticket's list. Until they change, a beginner who starts from the Project's notebook meets the old instructions first.
