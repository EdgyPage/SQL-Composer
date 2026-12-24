# An INSERT fills its table by place

Type: task
Status: open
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
- Each case of the three agents is in it, by its Hive, with the right rows or a refusal that names the way out; and generated scripts beside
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
