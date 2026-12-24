Beginner reader, ticket 63, worktree `.claude/worktrees/t9-63-events`.

## What I read and how

- I read CHANGES.md, CONTEXT.md, convert's docstring, and every printed line, KIND/WRITE reason and refusal the ticket changes.
- The ticket changes no public docstring, no `>>>` example, no README and no how-to. I did not do the full cheat-sheet and Worked example pass.
- I ran 28 short scripts through the changed code in memory, writing no files. That calls the same functions convert calls, but not `convert()` itself. The messages quoted as output are from those runs.
- The "no SET line" line and the bare-variable refusal (stops 4 and 12) I read in the code only.

## Stops

**1. `sqlglot_composer/onboarding/script_events.py:746-749` - stuck**
> "your script drops the whole table at job.hql line 1, but write() replaces only the Partitions it fills and keeps the others. For your script's result, drop the table's Partitions with admin.drop_partitions before each write()."

- I expected a call I could copy. `admin.drop_partitions(t, *, where=...)` requires a `where`, and its help says nothing about picking every Partition. I could not tell what to pass for "the table's Partitions".
- I also did not know where "before each write()" goes: the notebook, the table's file or a Scheduled run.
- This line follows the most common script, DROP, CREATE, INSERT into a Partition. Lines 753-755, 776 and 785 give the same advice.
- Would help: one example call in the line with the table's own partition column, such as `where=at_least(day_r.dt, "0")`, or whichever form you recommend for "all".

**2. `script_events.py:270` with 753-755 - stuck**
> "your script empties each Partition with dt ... at a.hql line 2, and write() keeps the rows it doesn't replace there."

- Printed for `DROP PARTITION (dt<date_sub(current_date,30))`, a usual way to keep 30 days. I read "dt ..." as cut-off text. The next sentence says to drop "them", but the line never says which.
- Would help: show the condition as the script writes it, `dt < date_sub(current_date, 30)`.

**3. `script_events.py:790-791` - stuck**
> "So each write() adds to the rows left there. To start each run with none, as your script does, change INSERT_INTO to INSERT_OVERWRITE in write()."

- The instruction is clear, but the same file is proposed `KIND = "history"` and `WRITE = "append"  # its INSERT INTO adds every row it gives`. After the change, both lines describe the old write. I did not know whether to change them, or to what.
- Would help: name the KIND and WRITE to set along with it.

**4. `sqlglot_composer/onboarding/conversion.py:670-674` - stuck**
> "no SET line in your script gives ${run_day} a value, so write() refuses to run."

- The ticket's comments say write() does not yet refuse `${run_day}` or `${hiveconf:run_day}`, and `hivevar_problems` in saved_tables.py matches only the `${hivevar:...}` form. A beginner who trusts this line would think an unset variable is safe to try, and the Hive would be sent.
- The line should not ship until that check is in.
- Smaller: `SET hivevar:run_day=...` showed me a different spelling from my `${run_day}`. I had to guess they are the same variable.

**5. `script_events.py:753-755` - a reread, nearly stuck**
> "your script empties each Partition with dt = '2026-01-01' at job.hql line 2, and write() keeps the rows it doesn't replace there. For your script's result, drop them with admin.drop_partitions before each write()."

- Printed for DROP PARTITION, then `INSERT INTO ... PARTITION (dt) SELECT job, dt ... WHERE dt='2026-01-01'`. The generated write is an INSERT OVERWRITE that fills that same Partition, so I could not see which rows are kept.
- I think it matters only when the SELECT gives no rows. The line at 774-777 says exactly that, much more clearly: "If one of its SELECTs gives no rows...".
- Would help: use that wording for this case.

**6. `script_events.py:1094-1098` and 1089-1090, the "reads between" refusal - a reread, twice**
> "In a copy of the script, if it should read only the rows written there by then, put the SELECT at job.hql line 2, in brackets, where job.hql line 3 reads r.s, as in FROM (SELECT ... FROM ...) s, the columns named as the table's. Or, if job.hql line 3 should read every row..."

- "it" has no owner until the second choice names line 3. Three "line N" references in one sentence made me go back to the script.
- "the columns named as the table's" reads as if a word is missing.
- Would help: start with "If line 3 should read only...", and end with "Give its columns the names r.s has".

**7. `script_events.py:1103-1106`, the "no rows" way out - a reread, twice**
> "put the SELECT at job.hql line 4, in brackets, where job.hql line 3 reads r.s, held to no rows, as in FROM (SELECT * FROM (SELECT ... FROM ...) n WHERE 1 = 0) s"

- I did not know the `WHERE 1 = 0` trick. Using line 4's SELECT, which has nothing to do with line 3, looked like a mistake. The code comment has the reason: "Any write of the table gives its columns". The message does not.
- Would help: add "its SELECT is there only to give the columns; WHERE 1 = 0 keeps every row out".

**8. `script_events.py:1127-1128` - a reread**
> "job.hql line 2 replaces what the Partitions it fills held, and job.hql line 3 adds to what its own held."

- "fills held" is two verbs in a row, and "its own" needs a guess (its own Partition).
- Would help: "line 2 replaces the rows already in its Partition, and line 3 adds to the rows already in its Partition".
- The fix after it was clear.

**9. `script_events.py:1141 on, 1310-1319`, the longest refusal - a reread**
> "if the two fill different Partitions and each run should replace them, join them in one INSERT with UNION ALL, such as INSERT OVERWRITE TABLE r.day PARTITION (dt) SELECT ..., '1' AS dt FROM ... UNION ALL SELECT ..., dt FROM ..., with dt last in each SELECT. If each run should add rows, make both INSERT INTO. If a.hql line 3 replaces every row..."

- Three choices run together in one paragraph, with Hive in the middle and no mark where it starts or ends. I knew UNION ALL only by name.
- Would help: each choice on its own line.

**10. `script_events.py:717-719` - a reread**
> "the query at job.hql line 2 is in the WITH of r.x, which reads its rows before a later INSERT OVERWRITE replaces them, and not here."

- "and not here" hangs so far from "is in the WITH of" that I read it as "does not replace them here".
- `r.x` is the script's name, while the line starts with the dev name `dev.s_r`, so I had to match the two.
- Would help: "dev.s_r leaves out the query at line 2. It is in dev.x_r's WITH instead, as only dev.x_r reads those rows."

**11. `script_events.py:1248-1249`, the KIND comment - a reread**
> `KIND = "history"  # write() replaces only the Partitions it fills, though its script drops it first`

- "it" is the write, then the table. "though" made me unsure whether the proposal was good or a warning.
- For a temporary table it ends "though its script makes it new", which I could not picture.

**12. `sqlglot_composer/onboarding/converting.py:1673-1675` - a reread**
> "In a copy of the script, write SET d=2026-01-01 with no quotes, and '${d}' with them in each place that reads it."

- I had to work out that "them" is quotes. The reason, that the quotes move from the SET line to where it is read, is not said.

**13. `script_events.py:676-681` - a moment**
> "as in SET hivevar:d=...;. Then convert the copies"

- `;.` looks like a typo. "has the value a.hql sets" also took a second read.

**14. `script_events.py:1239` - a moment**
> "your script makes the table new, which empties it, at job.hql line 1, but..."

- Printed for CREATE TEMPORARY TABLE. The word "temporary" would have told me at once.

**15. `script_events.py:782` - a moment**
> "dev.stg_r: your script empties it at job.hql line 4, after its last write, and write() doesn't."

- "write() doesn't" what? Empty it. "its last write" and "write()" are also two different things side by side.

**16. `CHANGES.md:170-174` - a reread**
> "A table filled twice with a reader in between gives each reader its own rows."

- "reader" sounded like a person. Also, as written this always works, but in my runs two INSERT INTOs with a read between them were refused.
- Would help: "with a query reading it in between", and "or convert stops and says what to change".

**17. `CONTEXT.md:376-377` - a reread**
> "Where a script fills a table again between two of its readers, a Conversion folds the rows it held then into the first."

- "then" and "the first" (first reader? first fill?) both needed a guess. "into the first reader's query" would settle it.

## A silent case

For a CREATE TEMPORARY TABLE that is filled and never read, the note is "folded into : a Derived table there", with nothing after "into" (`script_events.py:924`). I did not check whether the user sees this note, or what convert says when no table is left.

## Clear at first read

- DROP TABLE, CREATE TABLE, INSERT INTO becoming INSERT OVERWRITE, with the comment "its script drops it first, then writes it whole".
- The CREATE TABLE LIKE refusal and the VALUES refusal. Both show the exact Hive to write.
- The "make both INSERT OVERWRITE / make both INSERT INTO" fix.

## The three that cost the most

1. **Stop 1**: `admin.drop_partitions` is advised with no call to copy, and its required `where=` has no obvious value for "all Partitions". It also appears most often.
2. **Stop 2**: "each Partition with dt ..." hides which Partitions the user is told to drop.
3. **Stop 3**: changing INSERT_INTO to INSERT_OVERWRITE leaves KIND and WRITE saying the opposite.

Stop 4 cost me less reading time, but it matters most to fix, because the line is untrue today.
