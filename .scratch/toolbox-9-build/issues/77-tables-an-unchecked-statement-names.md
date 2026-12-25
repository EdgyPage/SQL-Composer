# The tables an Unchecked statement names, by sqlglot

Type: task
Status: resolved
Blocked by: 74
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. For FROM ops.a a, mart_dev.b b the regex finds ops.a alone.
graph.in_order then puts the reader before the write it reads, and swapping the comma for JOIN
puts it right. So a Scheduled run reads yesterday's table with no message. EXTRACT(YEAR FROM dt)
makes dt a table on the Lineage page. Comma joins are common in the older Hive that people
convert.

**The change.** Tests first: the comma join, FROM (a JOIN b), EXTRACT(YEAR FROM dt), a comment
holding 'from the', a CTE's name left out, and in_order on the two writes above. Then add to
sql_builder/core/writing.py, beside read_unchecked_select, a cached reader giving each table as
(name, reads or writes), in the text's order. It answers only for a SELECT, a UNION, an INSERT,
a CREATE ... AS and a MERGE. Every other statement (ALTER, DESCRIBE, CREATE ... LIKE, a Command)
and any text sqlglot can't read gives None. unchecked.tables_read_and_written calls it first and
falls back to today's regex, so graph.py and running.py stay as they are. Leave out a table
whose name or database holds a Hive variable, as today, and have dotted_lower_name write such a
name as it is spelled rather than drop its database. Say in CHANGES.md that a run may now order
writes differently, or name a loop it didn't see before.

**The evidence, as run.** Run on the same text. `SELECT a.x FROM ops.a a, mart_dev.b b ...`:
regex ['ops.a'], SelectFacts and converting both ['ops.a','mart_dev.b']. graph.in_order on two
unchecked_hive writes, a reading mart_dev.b by a comma and b writing it, gives ['a','b']; with
JOIN in place of the comma, ['b','a']. A table convert itself wrote from `SELECT -- taken from
the old job\n job_id, EXTRACT(YEAR FROM dt) ...` gives tables_read {'the','dt','ops.job_runs'},
and its Lineage page says 'It reads dt and ops.job_runs'.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/unchecked.py:1239-1264 (_READS, _WRITES, tables_read_and_written);
  sqlglot_composer/sql_builder/core/writing.py:835 (read_unchecked_select's tables);
  sqlglot_composer/onboarding/converting.py:3409 and :3416 (tables_it_reads, tables_named).
  Readers of the regex: lineage/graph.py:716 and :734, running.py:945, scheduled_runs.py:633,
  unchecked.py:1132, :1172, :1194

## Comments

- 2026-12-25, built. Each fault in Settled was run first. The comma join, `FROM (a JOIN b)`, `EXTRACT(YEAR FROM dt)` and `in_order` on the two writes failed as told, and each has a test that failed for that reason.
  `writing.tables_in_query` is the cached reader. `unchecked.tables_read_and_written` asks it first and falls back to the words. In `test_build_run.py`, a run whose INSERT lists `mart.teams` after a comma now sends that table's write first.
- **Not borne out.** A comment holding "from the" no longer names a table: ticket 74 had mended it. A plain CTE's name was left out already.
- **A name with a Hive variable isn't always left out today, as Settled says.** `${db}.runs` is, and still is. `mart.runs_${env}` is known as `mart.runs_`, and `mart.${runs}` as `mart.`, by what writes it and what reads it alike,
  and that puts a run in order. Leaving them out would have lost that order, so they keep those names. A variable inside a longer name, which sqlglot can't read, is read past, so a comma beside one is seen too.
- **`graph.py` did not stay as it was.** Once `FROM ops.x x, stg s` counts as a read of `stg`, a `DROP TABLE stg` at the end of a run was sent before that INSERT, as it already was for a JOIN. TRUNCATE gave no rows and no message.
  Now a DROP TABLE or TRUNCATE TABLE waits on what was given before it and reads the rows it clears, and a later fill of the table waits on it (`_place_cleared`), so a staging table filled twice in one run is read after each fill.
- **A write's read of its own table, seen only by sqlglot, is not told**: after a comma, or in a MERGE. What reads its own table waits on every other write of it, so telling it turned round two writes given in the right order, or refused them as a loop.
- Near relations, fixed the same way: MERGE named no table; a view and a temporary table made by CREATE ... AS weren't written, so what read a view could be sent before the view and yesterday's rows be read; `INSERT OVERWRITE DIRECTORY`
  wrote a table named `directory`, and `INSERT OVERWRITE TABLE ${db}.c` one named `table`; `TRIM(BOTH ' ' FROM x)` and `IS NOT DISTINCT FROM y` read a table.
- Outside Files: `lineage/graph.py`, as above; `onboarding/converting.py`, whose filter of sqlglot's warning moved to `writing.without_sqlglots_warning`, so that both use one; and its row in `docs/agents/standards.md`.
- **Left, wrong rows first.** Each was built or ordered to see it.
  - `DELETE FROM b` counts as a read of `b`, so a run given a DELETE and then an INSERT INTO `b` sends the INSERT first, and the day's rows are deleted. It did so before. A MERGE after a DELETE is now turned round the same way.
    Calling a DELETE a write would mend both, but a run given only the DELETE would no longer add that table's own write, so it needs a decision.
  - An Unchecked INSERT that reads its own table by FROM or JOIN waits on every later write of it, before and now. A MERGE given after it is now one of those.
  - A run with a MERGE by hand of a Project table no longer adds that table's own write, as with an INSERT by hand.
  - A view that reads a table, and a write of that table from the view, are now refused as a loop, as with CREATE TABLE ... AS.
  - LOAD DATA and UPDATE still name no table, and text sqlglot can't read, such as one with a Script tag, still misses a table after a comma.
  - `project_log._WRITES_ROWS` still logs a table named `table` or `directory` for the two INSERTs above.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the names with a variable in the new tests.
