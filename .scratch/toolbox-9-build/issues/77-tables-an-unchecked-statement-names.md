# The tables an Unchecked statement names, by sqlglot

Type: task
Status: open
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
