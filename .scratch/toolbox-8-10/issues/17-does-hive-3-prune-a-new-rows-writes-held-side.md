# Does Hive 3 on Tez prune a New-rows write's held side?

Type: research
Status: open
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
