Beginner reader, ticket 36: 15 stops (3 stuck, 8 rereads, 4 moments).

What I read: the diff of the Toolbox's files in <worktree>: its docstrings, refusals, marks, checklist lines, import warning and printouts. I printed some marks and refusals in memory. I did not run a whole Upgrade, so the assembled report and checklist are read from the code. The ticket changes no doc page, cheat-sheet line or Hive, so I had no Hive to work out. I changed no file.

Paths below are under sqlglot_composer/.

STUCK

1. upgrade_tables.py:890 (text at 881), the mark for project.remove_reference
   "Toolbox 9's Project has no remove_reference. Import the table from its file in tables/ and call its remove() in its place."
   Expected: to follow it literally. A Table reference is usually a source table, so its file holds a Table, and Table has no remove(); only SavedTable has one (I checked with hasattr). Following the mark ends in an AttributeError. This one is wrong, not only hard to read. It needs its own sentence saying what to do with a source table.

2. upgrade_tables.py:899-901, the mark for any call with no listed replacement
   "Toolbox 9's Project has no new_run_value. Run help(Project) after `from sqlglot_composer.project_9 import Project` to see what it can do."
   Expected: the replacement, or a plain "there is none". I read the Project's method list and found nothing for new_run_value, so I could not tell whether the feature is gone, renamed or unneeded. The same text covers remove_scheduled_run, seed_tables, rename_table, export_project_lineage, promoted_tables, scan_hive and others. For export_reference_sheet, 9 does have refresh_reference_sheet, and the mark does not say so.

3. upgrade_tables.py:626-630, with the fixed ending at 24-29, the two-meanings refusal
   "The name f has two meanings, one in the logic of mart.team_day and one in references/mart__team_day.py. ... Rename f in the logic, everywhere it is used there. An import takes a different name with as."
   "Why it matters: The Upgrade needs to find each table and its imports without running your files."
   "Usual fix: Check the named file and its imports, then run the Upgrade again."
   Expected: "Usual fix" to hold the fix. The real fix is in "What happened", and the other two lines are about another problem, so I went looking for a broken import. "An import takes a different name with as" also took two reads; an example such as `from x import f as team_f` would do it. The refusal does not say that nothing was changed.

REREAD

4. project.py:3823-3832, the refusal when a table would stop
   "project.upgrade() stopped, since a table that worked before would stop in Toolbox 9. mart.team_day stops, from building_blocks/a.py: NameError: ... (made from references/mart__team_day.py and tables/mart__team_day/mart__team_day.ipynb)."
   "stop" has two meanings here: the Upgrade stopped, and a table "stops". For a table I would say "can't be imported". "stops, from <file>" does not read as English, and "(made from ...)" comes straight after building_blocks/a.py, so it seems to say that the Building block was made from those files.

5. project.py:3829-3831, the same refusal's fix
   "Change the code the error names in the file the table was made from"
   When the error names tables/mart/team_day.py, that file is gone, since the Project was put back. I had to work out that I edit the old reference or notebook. When it names a Building block, "the file the table was made from" is the wrong place to look.

6. project.py:3821
   "mart.team_day stopped before the Upgrade too, so it needs you."
   "Stopped" how, and needs me to do what? "couldn't be imported before the Upgrade either. Fix <file>, then run project.check()" would answer both.

7. project.py:3818
   "mart.team_day wasn't checked, since importing it uses the warehouse. tables/mart/team_day.py: ValueError: A table tried to use the warehouse during the Upgrade."
   A ValueError made me think something had failed. Nothing says that it may well work, or what to do next (import it once yourself). The code's own docstring says "may well work"; the printout does not.

8. upgrades.py:463-466, with project.py:3929, put back after a kill
   "An Upgrade was stopped partway. Put the Project back as it was before that Upgrade."
   I read the second sentence as an order to me, not as something already done. "The Toolbox has put the Project back" would settle it. In check(), the next words are "Run project.upgrade() again.", which is an order, so the first looks like one even more. In upgrade(), "Upgraded the Project from ... to 9.0" follows, which reads as if both were steps of the job.

9. upgrades.py:317-320
   "project.upgrade() found no line for a mark above line 4 of a file."
   Which file? It is never named, though the caller, mark(), has the name. "Mark" is not explained either; it means an # UPGRADE comment.

10. upgrade_tables.py:915-918
   "Toolbox 9 calls check on a Project. Write `from sqlglot_composer.project_9 import Project`, then `Project(\".\").check(...)`, with the path to your Project's folder in place of the dot."
   "calls check on a Project" took a reread. I also wondered whether the dot is right as it stands when my script is in the Project's top folder. It is, but the text tells me to replace it.

11. project_9.py:361-385, Project.check docstring
   "Nothing else in the check changes a file. ... The check refuses only when an Upgrade was stopped partway and it can't read `admin/upgrade_unfinished.zip`"
   "Nothing else" refers to the putting back described four paragraphs earlier, so I went up to find what the first thing was. The refusal case sits in the middle of the paragraph about `query`, which it has nothing to do with. Moving both beside the opening paragraph would fix it. That opening is also a rare case placed before what check() normally lists.

A MOMENT

12. upgrade_tables.py:911-914, the mark for project.load
   "Import the table's own file in its place, as in `import tables.mart.team_day as team_day`."
   When the name is a variable, the mark shows mart.team_day, which may not be my table, and does not say it is an example. The example gives me the module, while project.load("mart.team_day") sounds as if it gave the table. The marks for references say `from tables.ops.jobs import jobs`, so I compared the two forms. With `from sqlglot_composer.project import load`, the import line and each call get the same mark.

13. project.py:3910-3912, before 8.10
   "First use Toolbox 8.10 to bring the Project to 8.10. Then copy in Toolbox 9.0 and run project.upgrade()."
   Clear about the order, but not about where to get 8.10 or what "use" means: copy its folder in and run project.upgrade().

14. upgrades.py:1419-1421, checklist line
   "kept tables/mart__team_day/notes.py, a file of yours. Toolbox 9 reads no table from an old Table folder, so move the file wherever you like"
   It is listed under "Done for you", yet asks something of me. "Old Table folder" is a glossary word; tables/mart__team_day/ is what I can see.

15. project_9.py:121-123, Project.upgrade docstring
   "If a step fails, the Project's files go back ... If the kernel dies partway, run project.upgrade() again: it puts the files back first."
   Clear. I only wondered whether the second call then also finishes the Upgrade. It does; "then upgrades" would say so.

READ WITHOUT STOPPING: the text of tables/__init__.py (project_9.py:74), the unreadable-zip refusal (upgrades.py:417), and the references marks for a single table.

THE THREE THAT COST THE MOST
1. Stop 1: the remove_reference mark names a remove() that a source Table does not have.
2. Stop 2: the help(Project) mark leaves me without a replacement or a "there is none".
3. Stop 3: the two-meanings refusal, whose "Usual fix" is not the fix.
