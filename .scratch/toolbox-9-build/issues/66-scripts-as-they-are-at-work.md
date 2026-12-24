# Scripts as they are at work

Type: task
Status: resolved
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
- Tests phase: `tests/test_convert_work_scripts.py` (a test for each of Settled's 11, 51 failing) and `tests/test_convert_made_scripts.py` (a SET day that moves in a third of the 420 seeds, bare
  temporary tables, 48 newest versions by five types) test `convert` in a Project, then `create()` and `write()`, against `ByPlaceHive`. The oracle now reads comments, DELETE, RENAME, `IF NOT EXISTS`,
  and a view live. The shared runner, `tests/converted_scripts.py`, runs a `Case` with `days` on one day, then the next, changes the day where a user does, and pastes the printed code as it was
  printed, its `"..."` filled in with the variable the line names. What they fix of the wording: `In place of "..."` names the variable; a read of the original for good says "for good" and both
  tables, and shows under it the code to put in place of the original's import; the count of 11 is one line with the number, `# CONVERSION:` and each file. "Prints nothing" is counted as the attack
  did, leaving out the Key's line, and that one count. `test_convert_counts_the_opt_outs_it_added_and_the_file_names_each`, renamed, holds 11 in place of a line for each. Already right, kept as
  guards: a newest version by a number or a TIMESTAMP, a tag's `"..."`, `--` comments, a written table's `${hivevar:db}`.
- Implement phase: all of Settled's 11, in `onboarding/converting.py`, `script_events.py` and `conversion.py`. Choices the ticket left open: (1) convert tries the Newest-version write first,
  then the script's whole query, then that query Unchecked. (4) A backup keeps reading the original, and its line shows the import of the dev table, or a `Table(...)` where the two files would import
  each other; a view's own reads come after its tables' last write, and a statement that reads it earlier gets the rows of then in its `WITH`. (5) Two writes' days equal by a SET value are refused; two
  that differ on this run are still taken as two. (6) A DELETE is a day's only where each condition is on a Partition column; (10) `IF NOT EXISTS` in a PARTITION is refused; a table renamed that the
  script doesn't build is refused, unless dropped after, and `external.table.purge`, the compression, `transactional` and `EXTERNAL` get a line. A variable is a name only beside other letters or
  after a word such as FROM. One test helper mended, `answer_shown`: it read the answer already given as a second hint. Left for the whole-suite phase: the snapshots.
- Fix phase: four older expectations followed Settled. (5) The by-place case of a SET day beside the same fixed day is now a refused one, and two hivevars of one value are refused, their advice
  carried out. (4) In the state-based script the view reads main in dev, main's write holds the view's rows of before it, and `rep.main` gets no file. (11) The no-rows line starts "if its SELECT".
- Fix phase, after the whole suite: how-to 33 shows 11's one count, and `docs/main/how_to.html` and `docs/main/example_projects.html` are written again by their tools. `test_a_preview_adds_a_sent_line`
  failed before this ticket, from 63: `preview` hid from `run_query` that the Project's log had its line. Here `saved_tables.py` gives `run_query` the logged query when no SET line gives a value;
  `toolbox-9`'s 5026aaad fixes it with a SET value too, so where the two meet in a merge, take 5026aaad's.
- Review fixes phase: every finding holds and is fixed, but the last, which is the merge's. `why_kept_whole` is `refuse_what_hive_would`, and its caller asks for the history first.
  `PARTITION (..) IF NOT EXISTS` is now read as a plain fill where the script, above it, drops the table or that Partition and nothing between may add it again; any other is refused as before.
  Both RENAME refusals and "after line 3 changes it" have a test that carries their advice out. That last one also advised moving the statement below a line it is already below: left out now.
- `SavedTable.preview`: nothing to change here. The merge into `toolbox-9` must take 5026aaad's version of it, not this ticket's three lines.
- Wording phase: the beginner reader's report is [66-beginner-reader.md](../reports/66-beginner-reader.md), as given but for one local path written relative. Fixed: stops 3 to 7, 9, 10 and 12
  to 16, and 11's reason. Not split into lines: 11's fix, as a refusal's "Usual fix:" is one line. Left for the user, as each changes what a sentence claims: 1 (which table to write first, for a
  backup), 2 (a WRITE left open beside a write() that is right), 8 (what a `# CONVERSION:` line asks to check) and the rest of 13 (a TRUNCATE in the wrong place). `docs/main/how_to.html` is
  written again by its tool.
- Found in the wording phase, from before it: `write_query` in `conversion.py` has a 53-line body, over the standard's 50, so
  `test_the_tree_rules_hold_but_for_the_known_breaks_which_only_shrink` fails until it is split. For the next phase.
- Fix phase, after the second whole suite: `write_query`'s body is under 50 lines again, its proposed write and Decision lines now in `write_and_decisions`, with no text changed.
  `docs/main/example_projects.html` is written again by its tool. The other failures are the snapshot only, left for the whole-suite phase.
- Whole-suite phase: `tests/snapshot/known.txt` and `tests/snapshot/known-30.34.0.txt` are written again with `SNAPSHOT_WRITE=1`, each on its own sqlglot.
- Outside Files: the two snapshots, and `docs/main/how_to.html` and `docs/main/example_projects.html` by their tools. Nothing outside Files is left undone.
- **Last fixes, 2026-12-24,** as the coordinator decided. Every Done when line holds now.
  - The missing test: scripts that set `external.table.purge` and `orc.compress`, their printed advice carried out, and `create()` sends the property. A compression the Toolbox doesn't write is named with those it does.
  - Reader's stop 1: the line for a table that reads another before its write says which of the two to write first, and that a Scheduled run orders them the other way; the oracle gives the script's rows in that order,
    and not in the other. New: where the table reads that one after its write too, no order is right, and the old line's advice gave wrong rows. The line now has the script keep the earlier rows in a table, `<table>_before`.
  - Stop 2: a WRITE line convert leaves open says what write() does, to leave it as it is, and what is asked: `"newest_version"` where it keeps each Key's newest row, else the nearest word.
  - Stop 8: each `# CONVERSION:` line says what to check, from `WHAT_TO_CHECK` in `converting.py`; a test holds that every opt-out a refusal names has its words.
  - Stop 13: the refusal of a read after a TRUNCATE, or a DELETE of the same rows, also offers to move that statement above the fill.

## Answer

Settled's 11 are built, in `onboarding/converting.py`, `script_events.py` and `conversion.py`. A newest version keeps its history whatever type its version is. Printed code to copy holds `"..."` where
a SET line or a tag gives the value, and names that value. A bare or temporary table filled twice, a DELETE of whole Partitions, a build then RENAME, a Database named by a variable and a view made
before its table is filled all convert; ADD JAR, CREATE DATABASE and DESCRIBE are read past. A DELETE of some rows, two days equal only by a SET value, and an `IF NOT EXISTS` that may find its Partition
are refused with a way out. The opt-outs convert adds are one count, with the files to check.

Done when:

- **Each is a test, every advice carried out:** holds, in `tests/test_convert_work_scripts.py`, the purge and compression lines among them.
- **The made scripts make these forms:** holds, in `tests/test_convert_made_scripts.py`.
- **The corpus, the Example projects and the gallery change only by 11's lines:** holds. The corpus and `example_projects/` are unchanged, and the Example projects page by one line. How-to 33 also
  explains its `# CONVERSION:` lines, as 11 took the printed ones away. The snapshots hold only hashes, so they can't show which text changed.
- **More than two ordinary scripts in three print nothing:** holds, leaving out the Key's line and the one count, over about one in five of the attack's ordinary scripts.

Two older expectations changed with Settled, 4 and 5: a view reads its table's dev name, and a SET day beside the same fixed day is refused.
