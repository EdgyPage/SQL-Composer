Beginner reader: ticket 43, "A Project of 9 that knows itself"

Scope: I read the user-facing text the diff against c376b929 changes: docstrings, refusals, `check()` lines, the workbench and onboarding cells, and the example log. I did not read the whole Toolbox, and I did not open CONTEXT.md; the terms that would have sent me there are marked "would look up". I printed the loop, KIND/WRITE, blank, upgrade, not-a-Project and outside-a-Project messages by calling the code. I read the other messages in the source. Paths are under <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-43-itself/.

STOPS

1. sqlglot_composer/unchecked.py:1165 (`set_admin_log`)
   "In a Project of Toolbox 9 the log is always its admin/log.csv, which gets a line for every Statement sent, so a path you give here changes nothing."
   Expected: the function does what its first line says, "Set where the Admin log is written", as the example shows with "logs/admin_log.md".
   Confused: this is the last sentence, and it cancels everything above it for someone in a Project of 9. Two sentences earlier it says "inside a Project the Project's admin/admin_log.md". It also says the call "returns the path now in force", which can't be true if the path changes nothing. The refusals at lines 1175-1177 still send me to "admin/admin_log.md".
   Held me: stuck. I read the docstring three times to decide whether to call it at all.
   Would help: say it second, right after the first line, and correct the "in force" sentence.

2. sqlglot_composer/running.py:1218-1221 (`run_execute`)
   "inside a Project, its admin/admin_log.md; outside one, admin_log.md beside the script ... In a Project of Toolbox 9, each Statement it sends is a line of admin/log.csv."
   Expected: one place to look for what I sent.
   Confused: my Project is "a Project" and also "a Project of Toolbox 9", so I took it to mean two logs. Only the code told me 9 has just the one. Nothing says how to tell whether mine is one of 9.
   Held me: stuck, until I read the code.
   Would help: "inside a Project, its admin/log.csv (admin/admin_log.md before Toolbox 9)".

3. sqlglot_composer/running.py:1163-1164 (`run_query`)
   "adds an entry to the Admin log (help(set_admin_log) says where). In a Project of Toolbox 9, each Statement it sends is a line of admin/log.csv."
   Confused: the same question, milder. Is the Admin log the same thing as admin/log.csv? The pointer leads to stop 1.
   Held me: a reread.

4. sqlglot_composer/project_9.py:433 (`check`)
   "A Project an older Toolbox last wrote comes next, with the call that upgrades it, then an unfinished column change..."
   Expected: a sentence about what the check prints.
   Confused: "A Project ... comes next" reads as though a second Project follows. It means a line saying that this Project is behind.
   Held me: a reread.
   Would help: "Next it says when an older Toolbox last wrote the Project, and names the call that upgrades it."

5. sqlglot_composer/project_9.py:437-446 (`check`'s list)
   "open Decision lines, and a KIND or WRITE that isn't one of its values"
   Expected: the values, or where to find them, since I am told they can be wrong.
   Confused: "Decision line", KIND and WRITE aren't explained here, and the only example is "Nothing to do: 2 tables checked." Would look up "Decision". I never see what a finding looks like. The printed line itself is clear: it lists the values.
   Held me: a reread.
   Would help: one example of a finding.

6. sqlglot_composer/project_9.py:456-458 (`check`; not changed here, but in the same docstring)
   "leave the local file alone and use the two cells."
   Confused: which two cells, in which notebook?
   Held me: stuck. I found no answer in the docstring.

7. sqlglot_composer/project_9.py:483 with line 971 (two tables that import each other at the top)
   "... doesn't import, so nothing in it was checked: ... Fix the file, then check again." followed by "A loop among your tables: mart_dev.a reads mart_dev.b; mart_dev.b reads mart_dev.a."
   Expected: one problem, one message.
   Confused: by the code's order, each file first gets an ImportError line saying only "Fix the file", and the loop line that explains it comes after. I would start hunting for a typo in the first file.
   Held me: a reread. The loop line itself is good: it names the tables, the files and the change.
   Would help: put the loop first, or have the import line point to it.

8. sqlglot_composer/project_9.py:1010-1011 (`check`'s line for WRITE)
   "its Decision line WRITE can't be \"newest\". It takes None, \"append\", \"replace_partition\", \"new_rows\" or \"newest_version\"."
   Confused: I can fix the spelling, but I can't tell when None is right. The reason (None is for a rebuilt table) is only in a code comment.
   Held me: a moment.
   Would help: "None for a rebuilt table, or ...".

9. sqlglot_composer/project_databases.py:160-163 (`database_settings` outside a Project)
   "neither the folder you're working in nor one above it holds admin/log.csv, the file a Project is known by, or admin/registry.csv, as one from before Toolbox 9 is."
   Confused: "as one from before Toolbox 9 is" needed unpacking. The usual fix, "Run it from a notebook or script in your Project", no longer says what to do with no Project yet. The old text said to make one with project.start().
   Held me: a reread.

10. sqlglot_composer/upgrade_driver.py:300-301 (a Project from before 8.10)
   "First copy in Toolbox 8.10 and run project.upgrade(). Then copy in Toolbox 9 and run project.upgrade()."
   Confused: copy what, into where, and from where do I get an old 8.10? It doesn't say to restart the kernel between the two, though the message for newer Projects does. I would run the second upgrade with the first Toolbox still loaded.
   Held me: a reread. The other upgrade message (line 340) names the notebook, the cell and the checklist, and I could follow it.

11. sqlglot_composer/project_templates.py, workbench intro (from line 714)
   "Fill in connect(...) in the first cell and run it. Then name any table of the Project and run the cells below it"
   Expected: the next cell to be the one where I name a table.
   Confused: the next cell is now `project.check()`, which the intro never mentions. I wasn't sure whether to run it each time or skip it.
   Held me: a moment.

12. sqlglot_composer/project_templates.py:760-761 (workbench, Optional Project actions)
   "To see which columns' logic changed since the recording before the newest, export the Lineage difference."
   Confused: "the recording before the newest" took unpicking, and nothing here says what a recording is or what makes one. The intro's "records the Project's Lineage state" is the only clue, a dozen cells up. Would look up "Lineage state" and "Lineage difference".
   Held me: stuck.
   Would help: "what changed between your last two table.export() calls that recorded a change", if that is right.

13. sqlglot_composer/project_templates.py:769-774 (the two lineage cells)
   "# print(*lineage.export_project_lineage(project.root), sep=\"\\n\")"
   Expected: `project.export_project_lineage()`, like the cells either side, `project.new_block(...)` and `project.refresh_reference_sheet()`.
   Confused: why this one is a function of another module, takes project.root, and needs print(*..., sep=...). Also, the text above says to remove the # "before its call", but here the import's # must come off too, and the comment doesn't say so as the create and write cells do.
   Held me: a reread.

14. example_projects/intermediate/admin/log.csv:28-29
   "2026-09-25T06:00:00,sent,,SET hive.exec.dynamic.partition=true"
   Confused: the table column is empty, so I wondered whether the log had missed something. A SET line names no table, but nothing a user reads says so.
   Held me: a moment.

WHAT READ WELL
- The blank line: "tables/mart_dev/a.py: line 1 still holds the blank <LOCATION>. Write what it stands for in its place, then check again."
- The not-a-Project line, which ends with exactly what to type: Project("..").
- `write_decision` on a missing table, which names the file it looked for.
- The onboarding steps, which now point at a cell that exists instead of asking me to make one. "Run the cell that holds `table.create(execute)`, as its comment says" worked first time.

THE THREE THAT COST THE MOST
1. Stop 1, `set_admin_log`: the last sentence cancels the rest of the docstring, and "returns the path now in force" contradicts it.
2. Stop 2, `run_execute`: two logs named for what is one Project, with no way to tell which applies.
3. Stop 12, the workbench's "since the recording before the newest": I couldn't tell what it compares with what.

Nothing was edited or committed.
