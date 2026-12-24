# Scripts as they are at work

Type: task
Status: open
Blocked by: nothing
Size: M

## Question

A third attack on convert, 2026-12-24, on ticket 63's code: 173 new scripts of an analyst's kind, run twice against the sqlite3 oracle. 116 gave the same rows, 16 were
named by a line, 21 refused, 11 were wrong and 3 crashed. The earlier attacks' faults are gone, but for one form of `several-7`.

## Settled

By the coordinator. The rule stays 63's: the events decide, and nothing is silently wrong.

1. **A newest version by a STRING date keeps its history.** `ROW_NUMBER() .. ORDER BY updated_at DESC` over the table and the new day, kept where it is 1: when the
   Newest-version write can't be proven, for a text order or anything else, write() keeps the script's whole query, the read of the table itself included, and never
   the new day's rows alone. (`make_newest_version_writes` cuts the tree before the Unchecked fallback.) Look for every other place that falls back after it changed a tree.
2. **Printed code never drops a day the script keeps.** Where a value came from a SET line or a tag, the line to copy holds `"..."` and says which value goes there, for each
   day; so too with TRUNCATE of a day and `DROP PARTITION (dt >= ..)`.
3. **A bare or temporary table filled twice** is read as `several-7` was: each reader gets the fill before it, the line is true, and a difference in columns doesn't crash.
4. **A table read before its write, by another table that is kept:** dev reads its own table once it holds rows, or a line says it reads the original for good and what to change. A
   view reads what its table holds when it is read, so it takes the dev name.
5. **Two days that are the same only because of a SET value** are never one left out for good: a line, or a refusal, says so.
6. **DELETE of a day, then INSERT INTO it,** is a day run again: an INSERT OVERWRITE of it, as `DROP PARTITION` then INSERT is, where the WHERE is the Partition; else refused with
   advice that works.
7. **`SET hivevar:d=<PARM="DAY"/>` then `'${hivevar:d}'`:** one answer works, and the Decision's line shows it.
8. **A Database named by a variable,** `${hivevar:src}.orders`, is filled in from its SET line, for a read table and a written one; unset, it is asked for by its name. A warehouse's
   "Table not found" is said in the Toolbox's words.
9. A comment holding `;` is read as a comment. "line 4 and line 4" and "takes out them" are mended.
10. **Read past, with no refusal:** ADD JAR, CREATE DATABASE, DESCRIBE, SET TBLPROPERTIES (kept as the table's `properties=` where they are ones it takes, else named in a line), and
    `PARTITION (..) IF NOT EXISTS`, if its rows can be the script's; if not, refused with why. `ALTER TABLE .. RENAME TO` after a build under a temporary name, the usual swap, gives the
    table its last name.
11. **Fewer lines.** An ordinary script prints nothing a beginner can't act on. `added JOIN(c, many_matches=True), which turns a warning off, so the query builds` was printed for 33 of
    132: say it in the table's file beside the join, and in the notebook only as a count with where to look. The lines for two fixed days in one write are said in two short sentences,
    with the code only where a `SELECT` could really give no rows for a day the script fills each run.

## Done when

- Each is a test, by its script, against the oracle or by its message; every advice is carried out by a test.
- `tests/test_convert_made_scripts.py` makes these forms too: bare and temporary tables, a SET day that moves between two runs, a newest version by each type.
- The Hive corpus, the Example projects and the gallery change only by the lines of 11.
- Of the attack's ordinary scripts that convert, more than two in three print nothing.

## Files

- `sqlglot_composer/onboarding/`, `sqlglot_composer/core/`, `sqlglot_composer/saved_tables.py`
- `tests/`, `tests/snapshot/` apart; `tools/`; `docs/clean-branch-readme.md`, `CHANGES.md`, `CONTEXT.md`, `docs/agents/standards.md`, how-tos on converting; what the tools write

## Comments

- The attack's scripts and what each gave are in the build's scratch folder, `t66/`: `new1` to `new5`, `.py` and `.out`.
