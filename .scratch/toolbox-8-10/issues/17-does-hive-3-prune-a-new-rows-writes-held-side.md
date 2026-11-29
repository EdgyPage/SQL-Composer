# Does Hive 3 on Tez prune a New-rows write's held side?

Type: research
Status: resolved
Blocked by: -
Size: S

## Question

The New-rows write (ticket 12) LEFT JOINs the new rows to `(SELECT DISTINCT <every column>,
TRUE AS held FROM <table>)`, `=` on each partition column. The map's round 4, Q19 assumed Tez's
dynamic partition pruning then reads only the Partitions the new rows land in; ticket 14's
beginner reader couldn't see it (stop 6), and ticket 16 narrows INSERT_INTO's docstring to what
is certain. The user, 2026-11-29, took the research (Q3c).

Find out, from Hive 3.1's own source and docs: does `hive.tez.dynamic.partition.pruning`
prune the partitioned table's scan when it is read through a `SELECT DISTINCT` (a GROUP BY)
subquery on the join's other side, with the partition column in the ON's `=` and `<=>` on the
rest? Which settings and conditions it needs (the join's side, a map join or not, statistics,
`hive.tez.dynamic.partition.pruning.max.data.size`), and what a Plan shows when it does
(the Dynamic Partitioning Event Operator). If it doesn't, what shape would prune without
reading the new rows twice.

## Done when

- `research/hive-3-new-rows-pruning.md` with each claim's source, as
  `research/hive-3-implicit-conversions.md` does, and a one-paragraph answer here.
- A recommendation: keep the Hive and say so in the docstring, or a changed shape as a ticket.

## Answer

Resolved 2026-11-29: [research/hive-3-new-rows-pruning.md](../research/hive-3-new-rows-pruning.md),
read from Hive's source at `rel/release-3.1.3`, its test results, wiki and JIRA; nothing was run
on a real Hive. **The New-rows write as written does not prune.** Before it makes any pruning
predicate, `SyntheticJoinPredicate` returns if any key of the join is null-safe
(`SyntheticJoinPredicate.java` L150-157, "don't generate for null-safes"; still so on master).
So the `<=>` keys drop the `=` on the partition column too, and the held side's `SELECT DISTINCT
... FROM <table>` reads every Partition. `IS NOT DISTINCT FROM` is the same token. `<=>` also
turns CBO off for the whole statement in 3.1 ("<=> is not yet supported for cbo",
`SqlFunctionConverter.java` L556-561; lifted only in 4.0, HIVE-24998), the new rows' own query
included. The rest of the design is sound if every key is a plain `=`: the null-supplying right
side of a LEFT OUTER JOIN is a valid target (`getTargets`), the predicate is pushed through the
DISTINCT to the scan, and `TRUE AS held` plays no part. Three conditions remain: Tez with
`hive.tez.dynamic.partition.pruning` and `hive.optimize.ppd` on (their defaults); the join staying
a shuffle join, since a LEFT OUTER map join hashes the held side and removes the event
(`ConvertJoinMapJoin.java` L1066-1096); and the event under `max.data.size` (100 MB, estimated)
and `max.event.size` (1 MB, at run time). A pruned Plan shows a Dynamic Partitioning Event
Operator with `Target column: dt` and `Target Input` the table. Today's Plan has none: its join
shows `nullSafes: [...]`, and EXPLAIN opens with "Plan not optimized by CBO due to missing
feature [Less_than_equal_greater_than]".

**Recommendation: change the shape, as a new ticket, and narrow the docstring now.** Until that
ticket lands, INSERT_INTO's docstring and how-to 09 should not say the write reads only the
Partitions its rows land in. Today it reads the whole table, as the WholeTableReadWarning
already says of a table with no Partition. The shape to build is the research's shape 2: match
each column that isn't a partition column with two plain `=`, `(n.a IS NULL) = (x.a IS NULL) AND
coalesce(n.a, v) = coalesce(x.a, v)` (with v any value of the column's type, from the Table
reference). It is true exactly where `<=>` is, with no clash with a real value. It keeps one
INSERT INTO, reads the new rows once (Hive stays small), brings CBO back, and prunes when the
held side is too large to hash, which is when pruning matters. A held side small enough to hash
is read whole, and it is small by Hive's statistics. Shape 1 (the held side LEFT SEMI JOINed to
the new rows' distinct days) prunes even as a map join, but reads the new rows twice unless
`hive.optimize.cte.materialize.threshold` is set, and its reverse event can form a cycle that
drops the event wanted. Keep it only as a fallback. The new ticket's Done when should include
one EXPLAIN on a real Hive 3.1 showing the event, since nothing here was run. Separately, a row
whose partition column is NULL never matches with `=`, so every write adds it again: the same
ticket should decide that case.
