# An INSERT fills its table by place

Type: task
Status: resolved
Blocked by: 50
Size: L

## Question

Hive fills a table's columns by place: an INSERT's first SELECT column goes to the first column its list names, or the table's first with
no list, and the last ones to its dynamic Partition columns. UNION ALL joins its branches by place too. convert matches by name in several
of these, so a script whose names and places disagree converts into code whose rows land in the wrong column or Partition, and nothing
says so. Stacking several INSERTs into one write also doubles, drops or keeps days Hive wouldn't. Three agents that tried to break
50's column lists found it on 2026-12-23, over 260 cases; most of it is older than 9.

## Settled

By the coordinator, 2026-12-23. The spec asks that a Conversion writes the rows its script wrote.

- **One rule, in one place.** One function works out, for an INSERT, the table column each SELECT column fills, by place: from the CREATE
  TABLE, else the DESCRIBE answer where convert has `query=`, else the INSERT's own list, else the SELECT's names, with the last N columns
  going to the N dynamic Partition columns in the PARTITION clause's order whichever of these gives the rest. Everything else reads that:
  the table's columns, KIND, WRITE, `partitioned_by`, the stacking, and compare's pairs.
- A name that disagrees with its place is converted as Hive runs it, and convert prints one line saying which value went where, as it
  is likely a fault in the script.
- **UNION ALL** branches are named by place from the first one.
- **Fixed Partition values** stand at their column's place in the table's order, in every piece.
- A partitioned table's INSERT with no PARTITION clause fills every Partition column from its rows, as PARTITION (dt) does.
- **Several INSERTs into one table** are one write only where one write gives the same rows and keeps the same days, over any rows the
  table already holds. A later overwrite replaces an earlier piece only when it names no Partition of a table with none, or the same fixed
  value for every Partition column, with SET values filled in first. Where the text can't tell (two dynamic overwrites, one dynamic and one
  fixed, an INTO of a day nothing overwrote, a piece that reads the day an earlier one wrote) convert refuses, naming both lines and
  the way out: join them in one INSERT with UNION ALL when they fill different days, or take out the one that is replaced.
- KIND, WRITE and their reasons come from the writes that are kept. After a TRUNCATE, the reason says what write() really replaces.
- **Clauses after the names change.** An old output name is only an alias or a bare column; a CAST or a literal has none. A subquery's own
  columns are never rewritten. Numbers in ORDER BY and GROUP BY, in ROLLUP, CUBE and GROUPING SETS too, follow their column; one past the last
  is refused with its line. Check Hive's own manual for whether SORT BY, DISTRIBUTE BY and CLUSTER BY read a number as a place.
- **A list that leaves out a column** keeps the list, or gives NULL for what it leaves out; the table's Partition columns stay last.
- **compare** reads a Partition value as its column's own type, sorted as that type; pairs a renamed Partition column; pairs by place when
  convert knew the places, and says so when it guessed; and its report names each of the original's columns it did not compare.
- The Upgrade's checklist names how many Decisions still wait, when any do.
- A clean script, whose names and places agree, converts to the same bytes as before: the Hive corpus, the Example projects and the gallery
  do not change.

## Done when

- `tests/test_convert_by_place.py` holds an oracle apart from the Toolbox's own engine and names: it runs a script's INSERTs under Hive's
  by-place rules (sqlite3, from the standard library, runs each SELECT; the test itself places the columns and replaces the Partitions),
  runs the converted `create()` and `write()` the same way, both over a table that already holds rows, twice, and compares every row.
- Each case of the three agents is in it, by its Hive, with the right rows, a refusal that names the way out, or a printed line that says
  so and what gives the script's rows (amended 2026-12-24, by the coordinator, for a TRUNCATE before an INSERT INTO one Partition); and generated scripts beside
  them, from a fixed seed: column order, names that agree or not, lists, fixed, dynamic and part-fixed Partitions, UNION ALL and two
  INSERTs, with never a silent difference.
- Each compare case has its test in `tests/test_compare.py`.
- The hive corpus keeps its bytes at both sqlglots.

## Files

- `sqlglot_composer/onboarding/`, `sqlglot_composer/upgrades.py`, `sqlglot_composer/upgrade_driver.py`,
  `sqlglot_composer/upgrade_tables.py`, `sqlglot_composer/comparisons.py`, `sqlglot_composer/core/`
- `tests/`, `tests/snapshot/` apart
- `docs/clean-branch-readme.md`, `CHANGES.md`, `CONTEXT.md`, how-tos on converting, `tools/copilot_sources/`, only where a sentence is untrue
- what the tools under `tools/` write

## Comments

- The cases, each with its Hive, what it gave and where: `reports/53-by-place-cases.json`.
- Tests phase: `tests/test_convert_by_place.py` (the sqlite3 oracle `ByPlaceHive`, the cases and 80 made scripts), the "paired by place" part of
  `tests/test_compare.py`, and `test_the_checklist_names_how_many_decisions_still_wait` in `tests/test_to_9_accepted.py`. The seams: `onboarding.convert`, then
  the table's `create()` and `write()`; `onboarding.compare`'s report; `project.upgrade()`'s checklist. They pin these words: a refusal of several INSERTs says
  both line numbers, "UNION ALL" and "take out"; the one printed line says "place"; a guessed pair says "guess". Left untested: two fixed days in one dynamic
  write when a SELECT gives no rows, where Hive empties that day.
- Implement phase: `converting._columns_filled` is the one rule; `_fill_tables_by_place` names each INSERT's and UNION's columns by it as the batch is read, `_pieces_and_mode` says
  which writes stack, and `compared_rows.paired_columns` pairs by the same places. Choices left open: the printed line comes only where a value's name is another column's of the
  table, not for every alias that differs; numbers in SORT BY, DISTRIBUTE BY and CLUSTER BY are left as values, from memory of Hive's manual, which wasn't opened; a DESCRIBE answer
  the INSERT doesn't fit is ignored; after a TRUNCATE a partitioned table stays "rebuilt", its reason saying other Partitions are kept; a compare that fails on two or more guessed
  pairs says "Not compared". Two fixed days stay one write, though it keeps a day whose SELECT gives no rows, where Hive empties it: convert prints a line that says so.
  Three older tests pinned what this ticket changes and were edited: `test_a_table_read_before_the_script_writes_it_is_read_as_it_was`,
  `test_a_later_overwrite_of_one_partition_replaces_only_its_writes`, `test_a_query_kept_whole_leaves_no_name_decision_nothing_reads`.
- Fix phase: the oracle `ByPlaceHive` moved, unchanged, to `tests/sqlglot_checks/by_place_hive.py`, as a shared test imports no sqlglot; the suite's
  other failures were the snapshot, which the whole-suite phase writes.
- Review fixes: every Standards finding is fixed. `core/writing._identifier` is now `name_in_hive`, which convert shares.
  Fixed from Spec: numbers in GROUP BY and ORDER BY follow their column past a fixed Partition value; the printed line comes for every name that disagrees with
  its place, and for a UNION's later branches, in a CREATE ... AS, a CTE, a subquery or a folded Staging table; convert says which INSERT a DESCRIBE answer
  doesn't fit; and a piece that reads its own table is refused only where it may read an earlier piece's Partition, with a way out of its own.
- Hive's manual was read (LanguageManual SortBy, hive.apache.org, 2026-12-24): ORDER BY takes a number as a place; DISTRIBUTE BY and CLUSTER BY do too since
  HIVE-28572 with `hive.orderby.position.alias` and `hive.cbo.enable` on, and are by name before; SORT BY is by name. So a number in DISTRIBUTE BY or
  CLUSTER BY now follows its column, which changes nothing in an older Hive, where it is a constant.
- Declined: refusing two overwrites of different fixed days. Settled's list of refusals leaves them out, its fixed-value rule is about stacking them, and
  cases 7 and 17 and `test_a_later_overwrite_of_one_partition_replaces_only_its_writes` expect one write. A SELECT that gives no rows still leaves its day as
  it was, where Hive empties it; convert prints that. The user hasn't agreed to that difference: it is theirs to decide.
- Declined: using a DESCRIBE answer for only the INSERTs that fit it. One table can't be named by two orders, so all of its INSERTs go by the script, and
  convert now says so.
- Wording phase: the beginner reader's report is [reports/53-beginner-reader.md](../reports/53-beginner-reader.md), saved with the worktree path as `<user folder>`.
  Fixed: stop 2 (each line is named with what it does; "may not give the same rows as the two"), 4 (put the query, in brackets, where the later one reads the
  table), 5 in part ("gives 2 columns"), 9 in part and 12 ("by place, not by name"; when compare guesses), 10 in part ("leaves its old rows there"), 13 in part
  ("those columns", "everywhere it uses them") and 14 (the printed line gives `print(project.check())`). Left, as each changes what is claimed or done: stops 1, 3, 6,
  7, 8 and 11, the rest of 5, 9, 10 and 13, and the `convert` docstring's gap.
- Fix phase, after the whole suite: `converting._unions_over` is a loop, not a comprehension inside one. What is left is the snapshot, for the whole-suite phase
  to write. In seven of the failing files 38 of the 102 snapshot errors were there before this ticket, at 49627316, as no snapshot was written after
  `32180d71` and `8757550b`: the "isn't a version an Upgrade starts from" and "has no function write" texts are theirs. The others sampled are this ticket's: a UNION ALL's
  later branches named, compare's pairs, and the Decisions still waiting.
- Whole-suite phase: the suite passed at the pin and at 30.34.0. Outside edits, all of them routine: `tests/snapshot/known.txt` and `known-30.34.0.txt`, each written again
  by a whole-suite run with `SNAPSHOT_WRITE=1` on its own sqlglot. No outside edit is left undone.
- Finish phase: three of the reader's scripts converted again. Stop 7 is still so: a UNION's swapped second branch is told as the INSERT's. Stop 6's contradiction
  didn't come back for a SELECT that gives one value too few: the file has only the script's columns.
- 2026-12-24, the reader's stops and the questions left, settled by the coordinator. Tests are in `tests/test_convert_by_place.py` and
  `tests/test_compare.py`; no Copilot file, how-to, gallery, Example project or corpus text changed.
  - 1: an INSERT that replaces beside one that adds has its own refusal: each by its line, and the choice, both INSERT OVERWRITE or both INSERT INTO.
    Where they may fill the same Partition, the first choice is one INSERT OVERWRITE with UNION ALL instead, as two overwrites would be refused again.
    UNION ALL advice shows `PARTITION (dt)` and dt last, with the user's own table and values. Tests do what the refusals say, and it converts.
  - 2 and 3: a refusal of two writes says it can't turn the two into one, by line, and its way out is under "Usual fix".
  - 4: one edit, with an example. It no longer asks for a UNION ALL that isn't needed, so Settled's two ways out come only where the read isn't the one reason.
  - 5: one line number, the script's own. In a FROM with several INSERTs each INSERT is named by its own line too.
  - 6: a fault. DESCRIBE's answer filled in the types the script left open and added the table's other columns too. Now the file has the script's columns alone,
    Partition columns last, so there is no Decision about a column it leaves out; the line says what doesn't fit and what to do.
  - 7: the line names the UNION's branch. 8: only a value named as another of the table's columns is printed. 9: "by position, not by name", and what to do.
  - 10: the line names `admin.drop_partitions`; `CHANGES.md` has the exception. The two INSERTs stay one write.
  - 11: convert prints that the script empties the whole table and that dropping the Partitions before each write() gives its rows. Where each INSERT names its
    Partition, KIND is now "history" and WRITE "replace_partition", as `CONTEXT.md` has it: write() replaces some Partitions. Where the rows choose them, KIND stays
    "rebuilt", its reason says what write() keeps, and WRITE says there is nothing to answer.
  - 12: "by position, not by name"; it already said when compare guesses. 13: rename the columns with `table.change(execute, rename=...)`, which a test does, and
    back again after; the warning no longer points at Decisions that aren't there. 14: done before; nothing left. The `convert` docstring says both things.
  - The snapshots know none of the new texts yet: the whole-suite phase writes them.

## Answer

convert fills a table by place, as Hive does. One function, `converting._columns_filled`, says which column each SELECT value fills, and the table's columns, KIND,
WRITE, `partitioned_by`, the stacking and compare's pairs all read it. Where a name disagrees with its place, convert writes what Hive does and prints which value
went where. Several INSERTs become one write where the text shows one write is enough; otherwise convert stops, naming both lines and the ways out. Numbers in GROUP BY,
ORDER BY, DISTRIBUTE BY and CLUSTER BY follow their column. compare reads a Partition value as its column's type, says when it guessed a pair, and names each
column it left out. The Upgrade's checklist counts the Decisions still waiting.

Done when, line by line:

- The oracle: holds. `tests/test_convert_by_place.py` runs both sides twice over a table that holds rows; the oracle itself is in `tests/sqlglot_checks/by_place_hive.py`.
- Each case of the three agents, and the made scripts: holds, as amended. After a TRUNCATE, an INSERT INTO one Partition is one write that keeps the other Partitions,
  which the script empties; convert prints that and what gives the script's rows, and KIND's reason agrees.
- Each compare case has its test: holds, in `tests/test_compare.py`; the checklist's is in `tests/test_to_9_accepted.py`.
- The hive corpus keeps its bytes at both sqlglots: holds. Neither corpus file changed, nor did the Example projects or the gallery.

Two overwrites of different fixed days stay one write, though a SELECT that gives no rows leaves its day's old rows, where Hive empties it: convert prints that, and
`CHANGES.md` names the exception. The beginner reader's stops are settled, as the last Comment says.
