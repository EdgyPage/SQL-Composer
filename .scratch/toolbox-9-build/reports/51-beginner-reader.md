Beginner reader: ticket 51, ORC or PARQUET

Paths are under <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-51-parquet.

I read only what the ticket changes: docstrings, refusals, printouts, the onboarding text, the Template and the Example projects. For the Worked example I read mart_dev.job_notes, the Parquet table, from .py to .hql. I did not read the whole cheat sheet or every docstring. I printed the "other format" message by calling its function. I read the other messages in the source.

STOPS

1. sqlglot_composer/tables_9.py:949-953 (printed by create(execute) and project.check(query))
"To have it in PARQUET, make it again. First make sure its write can give every row again, as this deletes the table and all its rows: set table = project.table("mart_dev.job_days"), then run table.change(execute, drop_table=True), table.create(execute) and table.write(execute)."
- Expected: a recipe I could run and end up with the same rows in Parquet.
- Confused: a history table's write() saves only the days it names. The SavedTable docstring's own job_days has DAY = "2026-09-24" and "replace_partition". The recipe runs table.write(execute) once, so I would drop every day and get one back. "Make sure its write can give every row again" hints at this, but it doesn't say that a history table needs a write for each day, or how to do that. I also read "this deletes" twice to see that "this" meant the steps after the colon, not the check.
- Held: stuck. It is also the one place where a misreading loses data.
- Suggestion: put the warning in its own sentence, before the calls. For KIND = "history", say that one write gives back only the days it names, and that each day must be written again.

2. sqlglot_composer/project_templates.py:809-813 (onboarding notebook; also example_projects/*/admin/onboarding.ipynb)
"Leave `PROD` unchanged." and, in the next bullet, "add `"stored_as": "PARQUET"` to both `DEV` and `PROD`"
- Expected: PROD to stay alone, as I had just been told.
- Confused: the two bullets contradict each other. On a new Project PROD still holds "<PROD_DATABASE>", so I wasn't sure I could add a setting beside a blank. No reason is given for needing both.
- Held: stuck for a while, then I guessed that adding to PROD is allowed.
- Suggestion: "Leave PROD's other settings unchanged", plus a short reason: "a setting in one and not the other is refused".

3. sqlglot_composer/project_databases.py:139-141 (admin/databases.py's text)
""stored_as" is the file format of each new Saved table ... add it to both, such as "stored_as": "PARQUET", or leave it out of both for ORC. A table's own file says its format, so changing this changes no table you have."
- Expected: PROD's value to decide the format of my prod tables.
- Confused: promote() copies the dev file, so a promoted table keeps the dev format whatever PROD says. I only learned that from the ticket. If I set DEV to PARQUET and PROD to ORC, nothing tells me that promoted tables stay PARQUET. The promote() docstring doesn't mention the format either.
- Held: a reread, then a guess.
- Suggestion: add "a promoted table keeps its dev file's format".

4. sqlglot_composer/tables_9.py:555-557 with 560-566 (create(execute)'s printout)
"Before you act on the next line, run project.check(query), which reads the format from the warehouse itself." This follows "Sent create() of ... it is as it was, its file format too: project.check(query) compares that with the file's." The "other format" line comes next, and then "Next, check the table's rows with its preview(query), then save them with its write(execute)."
- Expected: one thing to do next.
- Confused: when the formats differ I get check(query) twice, then a drop recipe, then "Next, ... write(execute)" as if nothing were wrong. I couldn't tell whether to write now or stop. The first sentence also makes every ordinary create longer.
- Held: a reread.
- Suggestion: when the formats differ, leave out "Next, ..." or say "once the formats agree". Mention check(query) once.

5. sqlglot_composer/tables_9.py:534, 555 and 562, and the recipe's project.table(...)
"run project.check(query)"
- Expected: `project` to be the name I imported.
- Confused: database_settings' example has `from sqlglot_composer import project` and project.start(), so `project` looks like a module. Here it must be project = Project(".."), and in my own notebook I may have imported only the table. Nothing in this printout says where `project` or `query` comes from.
- Held: a reread, and a look in project_9.py.
- Suggestion: in the printout, write project = Project("..") once.

6. sqlglot_composer/tables_9.py:946-948
"mart_dev.job_days is stored as ORC in the warehouse, by the CREATE in admin/log.csv, but tables/mart_dev/job_days.py says PARQUET."
- Expected: "by" to say who or what stored it.
- Confused: "by the CREATE in admin/log.csv" reads as if the log file created the table. It means "according to".
- Held: a reread.
- Suggestion: "According to the CREATE in admin/log.csv, mart_dev.job_days is stored as ORC in the warehouse, but ..."

7. sqlglot_composer/tables_9.py:415-418 (help(SavedTable))
"Hive can take a column out of a Parquet table, not out of an ORC one."
- Expected: how to choose between the two.
- Confused: this is the only difference given, so Parquet looked simply better and I wondered why ORC is the default. docs/main/how_to.html has the answer (Hive reads ORC fastest, more tools outside Hive read Parquet), but the help and the onboarding notebook don't.
- Held: a reread and a search.
- Suggestion: add that one sentence from the how-to.

8. sqlglot_composer/project_9.py:523-525 (project.check)
"For each Saved table it sends DESCRIBE FORMATTED, and names one the warehouse holds in another file format than its file's stored_as=, with what to do."
- Expected: "names one" to mean it names a single table.
- Confused: it means each such table. I also didn't know DESCRIBE FORMATTED, or how it differs from the DESCRIBE in the sentence before. "File" stands for two things here: the data's file format and my .py file.
- Held: a reread.
- Suggestion: "It also asks the warehouse for each Saved table's file format (DESCRIBE FORMATTED), and gives a line for each that differs from stored_as= in its .py file."

9. example_projects/intermediate/tables/mart_dev/job_hours.py:35 against job_notes.py:27
`stored_as="ORC",  # "ORC" or "PARQUET"` and `stored_as="PARQUET",  # its file format: "ORC" or "PARQUET"`
- Expected: the same comment everywhere.
- Confused: converted files drop "its file format:", so in those files I had to guess what the two words are about. The comment also doesn't say it has to be chosen before create().
- Held: a moment.
- Suggestion: use the longer comment in onboarding/conversion.py:892 and onboarding/adding.py:102 too.

READ WITHOUT STOPPING
- The refusal of a wrong value (project_databases.py) names the file, the Database, the value, the two allowed words and "in capitals".
- The convert report, "your Hive says STORED AS TEXTFILE, a format the Toolbox doesn't write, so ... says stored_as="ORC"", is clear.
- In job_notes, stored_as="PARQUET" in the .py becomes STORED AS PARQUET in the .hql, which is what I expected, and the README line points to it.
- The Template's comment and the onboarding advice for one table ("before you create it in the warehouse") are clear.

THE THREE THAT COST THE MOST, MOST COSTLY FIRST
1. Stop 1: the drop, create, write recipe, which for a history table brings back only the days its write names.
2. Stop 2: "Leave PROD unchanged", then "add to both DEV and PROD".
3. Stop 4: create's printout, which gives a drop recipe and then says to go on and write. Stop 5, where `project` comes from, makes it worse.
