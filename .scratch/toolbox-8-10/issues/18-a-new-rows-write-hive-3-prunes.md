# A New-rows write Hive 3 prunes

Type: task
Status: open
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
