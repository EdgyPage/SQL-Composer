Beginner reader, ticket 53 (an INSERT fills its table by place)

I read the changed `compare` docstring, the unchanged `convert` docstring beside it, `CHANGES.md`, and every changed refusal and printed line. I read `CONTEXT.md` only where a word stopped me. I did not read the full cheat sheet or a Worked example, as the task was only what this ticket changes.

To see the real output I ran 11 small scripts through `convert` and four compares, in temporary folders that were then deleted. I changed nothing in the repo. I did not run an upgrade, so stop 14 is from the source alone. The paths below are under `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-53-by-place/`.

## Stops: the refusals

**1. `sqlglot_composer/onboarding/converting.py`:3044, `_JOIN_OR_TAKE_OUT`. Stuck.**
"If they fill different Partitions, join them in one INSERT with UNION ALL. If the later one replaces the earlier, take out the earlier one"
- My script had INSERT OVERWRITE for day 23, then INSERT INTO for day 24. Those two mean different things, and I was told to join them in "one INSERT".
- Nothing says whether the joined one should be OVERWRITE or INTO. OVERWRITE would wipe what day 24 already held, and INTO would double day 23. Neither gives my script's rows, so the advice looks wrong for this case.
- It also doesn't say that PARTITION (dt = '...') must become PARTITION (dt), with the day as the last column. With my SQL I couldn't write that unaided. A three-line example would settle it.

**2. `converting.py`:2974. A reread.**
"one replaces rows where the other only adds to them, maybe in another Partition, so one write may not leave the rows the two do"
- My two Partitions were typed in and plainly different, so "maybe" made me doubt my script.
- "one" and "the other" don't say which line is which, though both line numbers come just before. "Line 2 replaces, line 4 adds" would do.
- "may not leave the rows the two do" took two readings in all three of these refusals.

**3. `sqlglot_composer/onboarding/conversion.py`:181, the frame around those refusals. A reread.**
"What happened: convert("minutes", ...) couldn't read the Hive as a table's query or write."
"Usual fix: Check that statement in a copy of the script, then convert the copy."
- I looked for a typo. The Hive was read fine; it is the two writes together that convert won't join.
- "that statement" is one, but two are named. The real fix is at the end of "Why it matters", and "Usual fix" doesn't mention it.
- This frame is older than the ticket, but the ticket sends new refusals through it.

**4. `converting.py`:3040, `_READ_ITS_QUERY`. A reread.**
"Have the later one read the earlier one's query in place of team_x.minutes. Then, if they fill different Partitions, join them ..."
- I needed three readings to see that it means: put the first SELECT, in brackets, where the second says FROM team_x.minutes.
- It is two edits in a row with no example.

**5. `converting.py`:1853, a number past the last column. A reread.**
"given.hql line 2: its ORDER BY names column 5, at line 3 of the statement, and its SELECT gives 2."
- There are two line numbers counted from two different places. The ORDER BY is on line 4 of my script. I looked at line 3 and found the SELECT.
- I'd expect one number, the script's.
- "gives 2" needed a second look: 2 columns.

## Stops: what convert prints

**6. `conversion.py`:644, the DESCRIBE misfit line. Stuck.**
"the INSERT at given.hql line 1 doesn't fit the columns DESCRIBE gives team_x.minutes: job_id, mins, dt. So convert named the table's columns from your script alone."
- My script gives only job_id and dt. The file convert wrote has `mins` too, listed after `dt`, the partition column.
- The Decision line in that file then says "it leaves out mins". So the columns did not come from my script alone, and the two messages contradict each other. This looks like a fault, not only wording.
- The line doesn't say what doesn't fit, such as "it gives 1 value, and the table takes 2". It also gives no fix.

**7. `conversion.py`:637, the by-place line, for a script with a UNION ALL. A reread, nearly stuck.**
"Hive fills a table by place, so in the INSERT at given.hql line 2 its mins went to job_id and its job_id went to mins."
- My first branch was right and only the second was swapped. The line names the INSERT, not the branch. I checked the first SELECT, saw `job_id, mins`, and thought convert was wrong.
- The UNION line at 641 exists for this, but it did not print here. It should say which branch.

**8. The same line, for an INSERT that lists its columns. A moment.**
For `(mins, job_id, dt) SELECT job_id, duration_mins, dt` it says "its job_id went to mins and its duration_mins went to job_id".
- The first half is useful. The second half is an ordinary source column filling a column of another name.
- I expect many scripts to have harmless pairs like this, and they would hide the real one.

**9. The same line, its first words and its last. A moment.**
"Hive fills a table by place ... convert did the same. Check that the script meant it."
- "by place" is not in `CONTEXT.md`. I guessed "by position, not by name", which is right. Saying "by position, not by name" once would do it.
- It doesn't say what to do if the script did not mean it: fix the script and convert again, or edit the .py?

**10. `conversion.py`:651, two fixed days in one write. A reread.**
"its 2 INSERTs are one write. It replaces only the Partitions its rows fall in. If one of its SELECTs gives no rows, your script empties that Partition, but write() keeps it."
- I read "keeps it" as "keeps it empty". It means the old rows stay. "leaves its old rows there" is clearer.
- This is a real difference from my script, and the line gives me nothing to do about it.

**11. `converting.py`:3405, the reason on the KIND line after a TRUNCATE. A reread and a look in `CONTEXT.md`, one stop.**
`KIND = "rebuilt"  # its script empties it first; write() replaces each Partition it fills, and keeps others`
- `CONTEXT.md`:434 says a Rebuilt table is one "each write replaces whole". The comment says this write keeps other Partitions, which is what the glossary calls a History table.
- The next line is `WRITE = None` with no comment, so I couldn't tell whether it was waiting on me.
- My script emptied the table and this doesn't, but convert printed nothing about it.

## Stops: compare

**12. `sqlglot_composer/onboarding/comparison.py`:50, the docstring. A reread.**
"If the script has no CREATE for that table, compare asks for its columns with DESCRIBE. It pairs them with yours by place, and says when it guessed."
- "place" again, with no gloss.
- "guessed" what, and when? Only a real report showed me: it guesses when I rename columns in the .py. The docstring never mentions renaming. One clause would fix it: "if you renamed a column in the .py, it guesses the pair from the order".

**13. `sqlglot_composer/onboarding/compared_rows.py`:203, the "Not compared" result. A reread.**
"compare guessed which is which from their order, and the rows differ that way, so the guess or the rows may be wrong. In m_team_x.py, give them the original's names, then run onboarding.compare again."
- I had renamed the columns on purpose, and the only way out is to undo that. It doesn't say whether I can rename them back afterwards.
- "give them" means the columns, but the nearest noun is "the rows".
- The names must change in three places (columns, SELECT and key), and it doesn't say so.
- The warning above it in the report, "Check the Decisions below", points at Decisions that aren't there. That sentence is older than the ticket.

## Stops: the upgrade checklist

**14. `sqlglot_composer/upgrades.py`:263 and 289. A moment.**
"3 Decisions still wait on you. admin/upgrade_9.0.md says how to list them."
- The count is clear, but I had to open a file to find a one-line command. The checklist itself gives it, `print(project.check())`, so the printed line could too.

## Read without stopping

- `CHANGES.md`:154 is clear, and gave me the idea before I met it in the output. It says convert "stops and names the two lines", which it does.
- The report line "The original's note was not compared, as mart_dev.m_team_x has no such column."
- The report line "compare guessed the pairs for job_id and mins from the order of the columns, so check them."
- The Hive for a swapped INSERT, `duration_mins AS job_id`. After the printed line, I could see at once why it came out that way.

One gap: the `convert` docstring lists what convert prints, but says nothing of values going by position, or of convert stopping when two INSERTs can't be one write. I met both first as output.

## The three that cost the most

1. **Stop 1**, "join them in one INSERT with UNION ALL": it doesn't say OVERWRITE or INTO, and for an OVERWRITE followed by an INTO neither gives the script's rows.
2. **Stop 6**, the DESCRIBE misfit line: it says the columns came from my script alone, but the file has `mins` from the warehouse's table, and its Decision line says the write leaves it out.
3. **Stop 7**, the by-place line for a UNION: it blames the INSERT when only the second branch is swapped, so I checked the wrong SELECT.
