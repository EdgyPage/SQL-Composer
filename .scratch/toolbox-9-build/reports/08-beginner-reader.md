Beginner reader on ticket 08 (admin/, the workbench and the log). Worktree: .claude/worktrees/t9-08-admin. Diff checked against e9e0be0b.

What I read: every public docstring the diff changes or adds in sqlglot_composer/project_9.py (the module docstring, start, log_action, logged_sends) and in sqlglot_composer/project_templates.py (SAVED_TABLE_9, TEMPLATES_9 and WORKBENCH_CELLS). I ran start() in a new scratch folder. In that folder I ran it a second time, deleted one template and ran it a third time, then ran it from a subfolder. I also printed the workbench cells and ran the workbench's table cell against the empty Project. The printouts match the docstring's example word for word. I made no edits.

## Stops

1. project_9.py:200, "Make a Project in the folder you're working in, once, from a notebook there."
   Line 213 then says "Run again in a Project's own folder, it adds only what the Project lacks". "Once" reads as "never run this again", and the next paragraph tells me I can. I had to read the whole docstring again to see that "once" was advice, not a rule. Cost: a reread.

2. project_9.py:206/253, "Next: in admin/workbench.ipynb, fill in connect(...) with your connection."
   I expected the next step to be how to make my first table. The workbench's table cell names `project.table("mart_dev.team_days")` (project_templates.py:705). On a fresh Project, running it refuses with "The Project has no table mart_dev.team_days: there is no tables/mart_dev/team_days.py." Neither the docstring, the printout nor the workbench says how a table gets into tables/. I guessed you copy admin/templates/saved_table.py to tables/<db>/<table>.py by hand and rename it, but nothing confirms that. project_9 has no new_table. Cost: stuck.

3. project_9.py:209, "templates/, the Templates you may edit, for a Saved table's file and a Scheduled run"
   If I edit them, what reads them? In 8.x, project.py:29 says new_table, new_block and new_scheduled_run read admin/templates. Nothing in project_9 reads them. I couldn't tell whether editing a template changes anything. This is the same gap as stop 2. Cost: stuck.

4. project_9.py:301-303, `logged_sends`: "Your query or execute, `send`, adding a "sent" line to admin/log.csv ..."
   It's public, so it shows up in the cheat sheet. Its first line is a noun phrase, not a verb, and it reads like plumbing I'm meant to call. I can't tell if I should wrap my own query with it, or if the table does that for me. The ticket says tables_9 will call it, which a beginner never sees. Cost: a reread, then a guess.

5. project_9.py:295, log_action: "when, the kind "action", the table it was on ..."
   log.csv's header is `when,kind,table,what`. The argument is called `action`, but it lands in `what` as "start: made ...", and the `kind` column holds the literal word "action". I expected the action name to go in a column of its own. I had to run start() and open log.csv to see where each argument ends up. Cost: a reread, plus running it.

6. project_9.py:210, "log.csv, the Project's log" (and the module docstring: "admin/log.csv is its one log")
   CONTEXT.md has an **Admin log** (Admin statements, Unchecked statements, Project actions) and a **Run log** (run_log.csv, admin/run_log.csv). Is log.csv the Admin log under a new name, or a third log? "Its one log" seems to contradict the Run log in scheduled_runs/<name>/run_log.csv, which the scheduled_run template written into admin/templates/ still points to. I had to look these up in CONTEXT.md (counted as a stop). Cost: stuck. I couldn't settle it.

7. project_templates.py:481/498/532, inside the scheduled_run template that start() writes into admin/templates/: "a Saved table whose Table notebook's logic it uses" and "`admin/run_logs.ipynb` collates every Scheduled run's Run log"
   The new Saved-table template (line 641ff) is "a module, not a notebook", and start() makes no admin/run_logs.ipynb. So the 8.x template sitting next to the 9 one describes files that 9's Project doesn't have. It is also a "# %%" notebook in .py form, while the ticket's tests say "no notebook templates". Cost: a reread across both templates.

8. project_templates.py:660-662, `KIND = "<rebuilt or history>"` / "# How a History table's write keeps the rows before: None for a Rebuilt table." / `WRITE = None`
   I can see None is for a Rebuilt table, but nothing says what to write for a History table. Cost: stuck on History. Rebuilt is fine.

9. project_templates.py:643, "Fill in every <...> below, brackets and all: Python stops at the first one left in."
   The docstring above this line holds `<DB>.<TABLE>`, and Python won't stop on that one. The first one it does stop on is the import at line 651, `from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>`. That line also made me wonder how to read a table that isn't in my tables/ folder (in 8.x that was a Table reference). Cost: a moment.

10. project_templates.py:710 with :670, `table.preview(query)` against the template's `def preview() -> Statement:`
    The table file's preview() takes nothing and gives back a Statement. The workbench's table.preview(query) takes my query and gives back rows. Two functions with one name and different calls. The comment "The rows its preview() reads" helped, but only after rereading it. Cost: a reread.

11. project_9.py:70, "# What a send gives back: rows from a query, nothing from an execute."
    This comment has no constant under it, just a blank line and then `class Project`. It looks like a leftover from the TypeVar that review took out. Someone reading the source looks for the name it describes. Cost: a moment.

12. project_9.py:229, the refusal "the folder 'beginner08_35851' is one."
    It names only the folder's last part, not its path. From a deep subfolder I'd have to hunt for which parent that is. The full path would settle it. Cost: a moment.

13. Workbench markdown, project_templates.py:692, "Name any table of the Project, then run the cells below it"
    The connect cell comes before the table cell, and the connect line is commented out by default. If I run "the cells below it" without connecting first, preview(query) fails. The markdown doesn't mention that order. Cost: a moment.

## The three that cost the most
1. Stop 2 (with stop 3): after start(), nothing says how a first table gets into tables/. The workbench's sample table doesn't exist and refuses at once, and admin/templates/ has no reader in project_9.
2. Stop 6: which log is admin/log.csv? "Its one log" against CONTEXT.md's Admin log and Run log, and the Run log that the scheduled_run template still describes.
3. Stop 7: the scheduled_run template that start() writes into a 9 Project still speaks of Table notebooks and admin/run_logs.ipynb, which a 9 Project doesn't have.
