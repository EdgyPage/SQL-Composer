# A New-rows write Hive 3 prunes

Type: task
Status: resolved
Blocked by: -
Size: M

## Question

Ticket 17's research ([research/hive-3-new-rows-pruning.md](../research/hive-3-new-rows-pruning.md))
found the New-rows write reads the whole table on Hive 3.1 though the table has a Partition:
its `<=>` keys stop `SyntheticJoinPredicate`, so Tez's dynamic partition pruning makes no
predicate even for the `=` on the partition column, and `<=>` turns CBO off for the whole
statement. Ticket 15 then ended the WholeTableReadWarning for a partitioned table, which the
Hive doesn't bear out. The user, 2026-11-29, took the research's recommendation: change the
shape in 8.10, before its export ("All as you said", Q1 and Q2).

## Settled

1. **The shape** (the research's shape 2): each column that isn't a partition column is matched
   with two plain `=`, `(n.a IS NULL) = (x.a IS NULL) AND coalesce(n.a, v) = coalesce(x.a, v)`,
   `v` a value of the column's type from the Table reference, true exactly where `<=>` is. Each
   partition column keeps its plain `=`. No `<=>` and no `IS NOT DISTINCT FROM` is left in a
   New-rows write. One INSERT INTO, the new rows read once (Hive stays small); the held side's
   `SELECT DISTINCT ..., TRUE AS held` and its `WHERE held IS NULL` stay as they are.
2. **The texts say what it does**: INSERT_INTO's docstring, the WholeTableReadWarning's fix,
   CONTEXT.md's **New-rows write**, how-to 09's paragraph and CHANGES.md's bullet say that, with
   a Partition, Hive can read only the Partitions the new rows land in, by its dynamic partition
   pruning, where the join isn't made a map join (a held side small enough to hash is read
   whole, and is small), and that the Plan shows it as a Dynamic Partitioning Event Operator on
   the partition column. Checked with `run_query(explain(statement(...)), query)`, as now.
3. **A NULL partition value** (Q2a): a row whose partition column is NULL never matches with
   `=`, so each write adds it again. INSERT_INTO's docstring says so; no Hive and no refusal
   for it.
4. **The WholeTableReadWarning** stays as ticket 15 left it: given for a table with no
   Partition, not for a partitioned one.

## Done when

- `tests/test_new_rows_write.py` holds the new shape: no `<=>`, the two `=` per column that
  isn't a partition column, the plain `=` per partition column, and that it finds the same new
  rows as before on the stand-in warehouse, NULLs matching, over the existing cases.
- Each column type the Table reference allows gets a `v` of its type (a test per kind: string,
  number, date or timestamp, boolean, and any the Toolbox lets a Table reference name).
- The texts of Settled 2 and 3; the generated how-tos, pages, Example projects and both
  snapshots (at the pin and at 30.34.0) written again by their tools.
- **On a real Hive 3.1**: not run here, as nothing in this repo reaches one (ADR 0004). The
  ticket's Answer gives the user the one EXPLAIN to run, and what to look for in it (the
  Dynamic Partitioning Event Operator, `Target column: dt`, no "Plan not optimized by CBO").
- The code-review skill, and the beginner reader over the changed texts.

## Answer

Built 2026-11-29, on dev at a1fb1daf. No version raise: 8.10 stays.

- **The shape** (Settled 1), `running._new_rows_tree`: each partition column the rows fill
  keeps its plain `=`; every other column is matched by `running._null_safe_match`'s two plain
  `=`, `(new_rows.a IS NULL) = (held.a IS NULL) AND COALESCE(new_rows.a, v) = COALESCE(held.a,
  v)`. No `<=>` and no `IS NOT DISTINCT FROM` is left in a New-rows write; the held side's
  `SELECT DISTINCT ..., TRUE AS held` and `WHERE held IS NULL` are unchanged, and the new rows
  are read once. sqlglot's pretty printer writes each bracketed `IS NULL` over three lines
  (`(` / `a IS NULL` / `) = (` ...), so each non-partition column takes six lines of the ON
  where it took one. Hive's `ISNULL(a) = ISNULL(b)` is the same test on one line, and
  reads back stably; it isn't the Settled text, so it isn't used: say if you want it.
- **`v`**, `tables.null_stand_in`, from the column's type in the Saved table's Table reference:
  `''` for string, varchar and char; `0` for every number type, decimal included; `FALSE` for
  boolean; `CAST('1970-01-01' AS DATE)`, `CAST('1970-01-01 00:00:00' AS TIMESTAMP)` and
  `CAST('' AS BINARY)`. Any value of the type works, since the `IS NULL` match beside it keeps
  a NULL from matching `v`. At the top level Hive's COALESCE widens a number or a text to the
  column's type (an int `0` beside a bigint, `''` beside a varchar), so the plain literals are
  exact.
- **The nearest true thing, for the types with no `v`.** Settled 1's `v` "from the Table
  reference" can't exist for a column with no type (`columns={"a": None}`), and for an array,
  a map or a struct Hive's COALESCE needs a `v` of exactly the column's type, which the Hive
  sqlglot writes can't give: it writes `NAMED_STRUCT(...)` as `STRUCT(...)`, whose field names
  differ, and `CAST('' AS VARCHAR(n))` as a string, so an `ARRAY(...)` of varchars has the
  wrong type (checked at the pin). A New-rows write into a Saved table with such a column,
  other than a partition column, is therefore refused when INSERT_INTO is called
  (`clauses._check_each_column_matched`), naming the columns and saying to give the type, or
  to drop only_new_rows=True. No converted table meets it: convert writes every untold type as
  string (`project._untyped_as_string`), and its types are only plain ones
  (`converting._HIVE_TYPES`). A partition column needs no `v`, so one of any type, or none, is
  fine.
- **The texts** (Settled 2 and 3): INSERT_INTO's docstring (the two `=`, why not `<=>`, the
  refusal, the pruning where the join isn't a map join, the Dynamic Partitioning Event Operator,
  and the NULL partition value added again by each write), the WholeTableReadWarning's fix,
  CONTEXT.md's **New-rows write**, how-to 09 (the Hive shown, a sentence on the two `=`, and
  the paragraph after the "partition" answer, which names the Plan's event and the NULL dt),
  and CHANGES.md's bullet. A NULL partition value is said in INSERT_INTO with what to do,
  `WHERE(is_not_null(...))` where you don't want such rows, and the every-column Key said to
  hold for every other row. `running._new_rows_tree`'s docstring, which said
  "so Hive reads only the Partitions they land in", says "can", where the join stays a shuffle
  join. The WholeTableReadWarning is unchanged (Settled 4).
- **Removed**: the `NullSafeEQ` Node kind (`trees.KINDS`, `writing._SAME_PARTS`), which only
  the New-rows write built. Kept: writing.py's `<=>` transform, which writes someone else's
  `<=>` as Hive reads it on any version, and the stand-in warehouse's `<=>`, for Hive read
  from a script.
- **Tests**: `tests/test_new_rows_write.py`: both Hive shapes; a `v` per type, string, varchar,
  char, bigint, tinyint, double, decimal, boolean, date, timestamp and binary, with no `<=>`;
  the refusal for no type, an array, a map and a struct; a partition column of no type
  allowed; and the existing cases on the stand-in warehouse (a second write adds none, a row
  differing in one column added, a NULL not added twice, a row held on another day new) all
  pass on the new shape. `tests/test_write_decision.py`'s read-back of a New-rows write's Hive
  uses the new shape.

- **Written again by their tools**: `docs/main/examples.html` (`tools/example_gallery.py`),
  `docs/main/how_to.html` (`tools/how_to_page.py`), `tests/hive_corpus/sqlglot_composer.txt`
  and `-30.34.0.txt` (`tools/hive_corpus.py`, at each sqlglot), and both snapshots,
  `tests/snapshot/known.txt` and `known-30.34.0.txt`, from whole-suite runs with
  `SNAPSHOT_WRITE=1`, every test passing, at the pin (30.23.0) and at 30.34.0. No Example
  project, Workflow notebook or Copilot file holds a New-rows write's Hive, so none changed.

### On a real Hive 3.1

Not run here: nothing in this repo reaches a Hive (ADR 0004). To check it at work, on a
Saved table partitioned by dt that holds a few days, with Tez:

    from sqlglot_composer import explain, run_query
    print(run_query(explain(project.load("mart_dev.<your table>").write()), query))

or, by hand in Beeline, `SET hive.execution.engine=tez; SET hive.auto.convert.join=false;`
and then `EXPLAIN` followed by the Hive `show_hive(project.load(...).write())` prints. The
second SET makes the join a shuffle join whatever the table's size, so the Plan shows whether
the event is made at all; leave it out to see what a real run does.

What to look for:

- in the vertex that reads the new rows, after a Group By Operator, a **Dynamic Partitioning
  Event Operator** with `Target column: dt (string)`, `Target Input:` the held side's scan of
  the Saved table, and `Partition key expr: dt`: that is the pruning;
- **no** "Plan not optimized by CBO" line at the top of the Plan (`hive.explain.user=true`,
  the default): with `<=>` it said "Plan not optimized by CBO due to missing feature
  [Less_than_equal_greater_than]";
- no `nullSafes:` on the join, in `EXPLAIN EXTENDED` or with `hive.explain.user=false`.

Without the second SET, a small held side becomes a **Map Join Operator** with no event: the
rows held are then read whole, but are under `hive.auto.convert.join.noconditionaltask.size`
(10 MB by default), as the texts say. The `Input:` list of PREHOOK/POSTHOOK lists every
Partition either way: dynamic pruning happens while the query runs, which the run's Tez
counters show.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against a1fb1daf)

Standards, settled:

- **Fixed**: three closing brackets in `tests/test_new_rows_write.py` that a text edit had
  moved from four spaces to two.
- **Fixed**: `null_stand_in` reused `word` for a match and then a string: it reads the type's
  name with `hive_type_name`, as the module does elsewhere.
- **Fixed**: `_column_match`, now for a partition column alone, is `_partition_column_match`;
  `held_together`, beside the `held` marker, is `nested`.
- **Answered**: `tables.py` imports `Node` from `.trees` already, so `-> Node | None` is true.
- **Answered, not changed**: the pruning sentence in six texts is what Settled 2 asks, each in
  its own place, for its own reader. "Map join", "dynamic partition pruning" and "Dynamic
  Partitioning Event Operator" are Hive's words, which Settled 2 names, as the user meets
  them in a Plan; none is a Toolbox term, so none goes in the glossary.
  `null_stand_in`'s branches read `type_family` rather than repeat it; only date, timestamp
  and binary, which it has no family for, are read by name.

Spec, settled:

- **Fixed**: the same three brackets; a line wrap in how-to 09.
- **Recorded above, for the user**: the refusal of a column with no `v` (no type, an array, a
  map or a struct) is new: a Saved table with such a column could write
  `only_new_rows=True` before this ticket. It is the nearest true thing to Settled 1's `v`
  "from the Table reference".
- **Answered, not changed**: Copilot files 06 and 13 name `only_new_rows=True` and none of its
  Hive, so nothing in them is untrue; no Copilot file changed, so no evaluation was asked
  again. The Upgrade tests need nothing: no version raise, and no frozen Project uses
  `only_new_rows`.
- **Answered**: the equivalence holds for each type given a `v`: the `IS NULL` match makes a
  NULL match only a NULL, and COALESCE converts both sides alike. Binary's `=` in a join is
  the one the reviewer couldn't confirm for Hive 3.1; `<=>` needed the same comparison, so
  it is no change, and the EXPLAIN above would show a refusal.

### Beginner reader (newest Opus)

Its report: [reports/18-beginner-reader.md](../reports/18-beginner-reader.md), 11 stops.
Fixed here only what was clearly wrong (its last section says how): INSERT_INTO names the
example's own sides and says why the `IS NULL` half is there and each type's `v`; the map-join
sentence, which parsed two ways, in all five texts; a NULL partition value beside "adds
nothing the second time" and "a Key of every column always holds", with what to do; `<=>`
said; the refusal's fix for an array, a map or a struct; and "each column" in CONTEXT.md and
CHANGES.md. Both snapshots were written again after these fixes, from whole-suite runs at the
pin and at 30.34.0. Left for the user:

- the refusal of a New-rows write into a Saved table with a column of no type, or an array,
  a map or a struct (not a beginner stop, but new behaviour: see above);
- what a map join is, which no text defines, as it is Hive's word for what the user reads in
  a Plan;
- what a Plan looks like with and without the pruning, which this Answer gives for a real
  Hive 3.1 and no text a user reads does;
- how-to 09's "the Warning under the step above", where the step shows only "Converted
  job_fails: ...", older than this ticket;
- no Hive shown after the "partition" answer in how-to 09;
- `(a IS NULL) = (b IS NULL)` written over six lines per column by sqlglot's printer, where
  Hive's `ISNULL(a) = ISNULL(b)` would take one.
