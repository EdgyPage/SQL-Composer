# Does Hive 3.1's dynamic partition pruning prune the New-rows write's held side?

Research for Toolbox 8.10 ticket 17, 2026-11-29. Everything here was read from Hive's source at
tag `rel/release-3.1.3`, from its test results at that tag, from the Hive wiki and from Apache
JIRA. Nothing was run on a real Hive: each claim is what the code says, not what a cluster did.

The Hive in question:

```sql
INSERT INTO TABLE mart.x PARTITION (dt)
SELECT new_rows.*
FROM (SELECT DISTINCT a, b, dt FROM ... ) AS new_rows
LEFT JOIN (SELECT DISTINCT a, b, dt, TRUE AS held FROM mart.x) AS x
  ON new_rows.dt = x.dt AND new_rows.a <=> x.a AND new_rows.b <=> x.b
WHERE x.held IS NULL;
```

### Sources (rel/release-3.1.3 line numbers)

Source files are under https://github.com/apache/hive/blob/rel/release-3.1.3/ followed by the path.

- **[S1]** `ql/src/java/org/apache/hadoop/hive/ql/ppd/SyntheticJoinPredicate.java`: runs only on Tez with DPP on, L70-83; the rule TS...RS-JOIN, L86-89; the filter goes on the branch being walked, with the other side's keys as a dynamic list, L140-147, L177-203; the null-safe bail-out, L150-157; `getTargets`, L210-243.
- **[S2]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/Optimizer.java`: SyntheticJoinPredicate then predicate pushdown, on the non-CBO path L96-103 and the CBO path L104-109, both only with `hive.optimize.ppd`; static PartitionPruner L127-129.
- **[S3]** `ql/src/java/org/apache/hadoop/hive/ql/ppd/OpProcFactory.java`: TableScanPPD L412-432; FilterPPD L440-497; SimpleFilterPPD (CBO path: only synthetic predicates move unless the filter sits on a TS) L499-529; DefaultPPD, used for GROUP BY and SELECT, L739-764.
- **[S4]** `ql/src/java/org/apache/hadoop/hive/ql/ppd/ExprWalkerProcFactory.java`: a column moves through an operator by its `columnExprMap`, so a GROUP BY key moves and an aggregate doesn't, L84-117; a column computed by a function is not a candidate, L106-108; AND is split into its parts, L346-384.
- **[S5]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/DynamicPartitionPruningOptimization.java`: the FIL must sit directly on a TS, or every synthetic predicate becomes `true`, L124-151; the column must be a partition key of the TS's table, and partitions must remain after static pruning, L159-190; else semijoin reduction may be tried, L191-237; the event plan (SEL, hash GROUP BY, event operator) forks at the parent of the other side's RS, L431-495.
- **[S6]** `ql/src/java/org/apache/hadoop/hive/ql/parse/TezCompiler.java`: the order of the Tez passes L137-222 (DPP L145, stats L155, map-join conversion inside the stats-dependent passes L160, remove by size L170, cycle analysis L205, shared work L209); cycle removal L224-345.
- **[S7]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/ConvertJoinMapJoin.java` L1066-1096: when a join becomes a map join, pruning events forked off the big table's RS are removed, with the log line "Need to be removed together with reduce sink".
- **[S8]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/MapJoinProcessor.java` L504-543: for a LEFT OUTER or LEFT SEMI join, only the left side can be the big table.
- **[S9]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/RemoveDynamicPruningBySize.java` L54-63: an event whose estimated data size (compile-time statistics) is over `max.data.size` is removed.
- **[S10]** `ql/src/java/org/apache/hadoop/hive/ql/exec/AppMasterEventOperator.java` L66, L87-99: at run time, once an event's buffer passes `max.event.size`, the event is dropped ("Disabling AM events").
- **[S11]** `ql/src/java/org/apache/hadoop/hive/ql/optimizer/calcite/translator/SqlFunctionConverter.java` L556-561: `<=>` throws "<=> is not yet supported for cbo." (feature `Less_than_equal_greater_than`); L374 maps `IS NOT DISTINCT FROM` to the same `EQUAL_NS` token.
- **[S12]** `ql/src/java/org/apache/hadoop/hive/ql/parse/CalcitePlanner.java`: a join condition goes through RexNodeConverter, L2448-2461; a CBO failure records "Plan not optimized by CBO due to missing feature [...]" and re-plans without CBO, L525-560 and L577-594.
- **[S13]** `ql/src/java/org/apache/hadoop/hive/ql/parse/SemanticAnalyzer.java`: a join key written with `<=>` (token `EQUAL_NS`) is recorded as null-safe, L2908-2909, L2925-2926, L2942-2943, and set on the JoinDesc, L8777-8783; CTE materialization, L2006-2014 (`cte.reference >= threshold`), L2130-2146, L1379-1419 (a TEMPORARY table).
- **[S14]** `ql/src/java/org/apache/hadoop/hive/ql/plan/JoinDesc.java` L77-78, L524-542: `nullsafes` is one flag per key, and EXPLAIN shows it as `nullSafes: [...]` when any is true.
- **[S15]** `common/src/java/org/apache/hadoop/hive/conf/HiveConf.java`, settings and defaults, listed under "What DPP needs".
- **[S16]** `ql/src/java/org/apache/hadoop/hive/ql/parse/UpdateDeleteSemanticAnalyzer.java`: MERGE needs an ACID transaction manager, L92-93; with a WHEN NOT MATCHED THEN INSERT it is written as a RIGHT OUTER JOIN, L1051-1057.
- **[S17]** `ql/src/java/org/apache/hadoop/hive/ql/exec/ExplainTask.java` L348-356 and `common/src/java/org/apache/hadoop/hive/common/jsonexplain/DagJsonParser.java` L113-114: the user-level EXPLAIN prints the CBO info line.
- **[T1]** `ql/src/test/queries/clientpositive/dynamic_partition_pruning.q` (settings L1-11, map joins turned on at L126-128) and its results `ql/src/test/results/clientpositive/llap/dynamic_partition_pruning.q.out`. `data/conf/llap/hive-site.xml` L192-193 sets `hive.auto.convert.join=false` for the first half of the test.
- **[W1]** Configuration Properties: https://cwiki.apache.org/confluence/display/Hive/Configuration+Properties
- **[W2]** LanguageManual Explain: https://cwiki.apache.org/confluence/display/Hive/LanguageManual+Explain
- **[W3]** Common Table Expression: https://cwiki.apache.org/confluence/display/Hive/Common+Table+Expression
- **[W4]** Hive on Tez: https://cwiki.apache.org/confluence/display/Hive/Hive+on+Tez
- **[J1]** HIVE-7826, Dynamic partition pruning on Tez (0.14.0): https://issues.apache.org/jira/browse/HIVE-7826
- **[J2]** HIVE-23716, Support Anti Join in Hive (4.0.0-alpha-1): https://issues.apache.org/jira/browse/HIVE-23716
- **[J3]** HIVE-24998, IS [NOT] DISTINCT FROM failing with SemanticException (4.0.0-alpha-1). Its commit, `ac38d87603`, is the first to drop the "<=> is not yet supported for cbo" throw from SqlFunctionConverter (still there at `71d5f58617`, the commit before it): https://issues.apache.org/jira/browse/HIVE-24998
- **[J4]** HIVE-15986, Support "is [not] distinct from" (3.0.0): https://issues.apache.org/jira/browse/HIVE-15986
- **[J5]** HIVE-15269, Dynamic Min-Max/BloomFilter runtime-filtering for Tez (2.2.0), the semijoin reduction: https://issues.apache.org/jira/browse/HIVE-15269

### How DPP is made

- DPP is made in three steps [J1]. A synthetic predicate, "key IN (keys of the other side)", is put on each join input. Predicate pushdown moves it as far down as it can. If it lands on a table scan and the column is a partition column, an event operator is set up; otherwise the predicate is removed.
- The first step is SyntheticJoinPredicate [S1]. It runs only when `hive.execution.engine=tez` and `hive.tez.dynamic.partition.pruning=true` [S1 L70-83], and only when `hive.optimize.ppd=true` [S2 L96-109].

### 1. Does it make a pruning event for this shape?

**The null-safe keys stop it for the whole join.** Before it makes any predicate, SyntheticJoinPredicate checks the join's null-safe flags. If any key is null-safe, it returns without making one, for any key, on either side [S1 L150-157]:

```java
      // don't generate for null-safes.
      if (join.getConf().getNullSafes() != null) {
        for (boolean b : join.getConf().getNullSafes()) {
          if (b) {
            return null;
          }
        }
      }
```

- `new_rows.a <=> x.a` is parsed as the token `EQUAL_NS`, and its key is recorded as null-safe [S13 L2908-2909, L8777-8783]. So the join's flags are like `[false, true, true]` and the `=` on `dt` is dropped with the rest. No pruning event is made [S1, S13].
- With no synthetic predicate there is also no semijoin reduction: DynamicPartitionPruningOptimization only acts on the dynamic lists that predicate holds [S5 L137-141].
- Writing `IS NOT DISTINCT FROM` instead doesn't help: it becomes the same `EQUAL_NS` token [S11 L374, J4].
- The check is still there on Hive's master branch today, so a newer Hive doesn't change this.

**`<=>` also turns CBO off for the whole statement.** In 3.1.3, converting `<=>` to Calcite throws "<=> is not yet supported for cbo." [S11 L556-561]. A join condition goes through that converter [S12 L2448-2461]. The planner records "Plan not optimized by CBO due to missing feature [Less_than_equal_greater_than]." and plans the whole query again without CBO [S12 L525-560, L577-594]. HIVE-24998, in 4.0.0-alpha-1, removed the throw [J3]. On the non-CBO path SyntheticJoinPredicate still runs [S2 L96-103], and it still bails out on the null-safe keys.

The rest of this section answers the other questions as if every key were a plain `=`. It shows what the rest of the plan would do.

**Which side of an outer join can be a target.** `getTargets` [S1 L210-243]:

```java
    // calculate filter propagation directions for each alias
    // L<->R for inner/semi join, L<-R for left outer join, R<-L for right outer
    // join
    ...
        case JoinDesc.LEFT_OUTER_JOIN:
          vector.add(right, left);
          break;
        case JoinDesc.RIGHT_OUTER_JOIN:
          vector.add(left, right);
          break;
        case JoinDesc.FULL_OUTER_JOIN:
          break;
```

- When the walker reaches the right input of a LEFT OUTER JOIN, `targets[right]` holds `left`. It puts `right.keys IN (left's keys)` on the right branch [S1 L140-147, L159-203]. So the right, null-supplying side (the held side) is filtered by the left, preserved side (new_rows). The preserved side is never filtered. That is the safe direction, and the one this design needs.
- A FULL OUTER JOIN makes no predicate in either direction [S1 L233-234].
- A test shows it: `srcpart_date_n2 LEFT JOIN srcpart` has a Dynamic Partitioning Event Operator from the left side, targeting `srcpart` on the right [T1 .q.out L2987-3109, the event at L3045-3050, the join at L3072-3074].

**Through the held side's GROUP BY.** The synthetic filter is put just above the held side's RS into the join, after its DISTINCT [S1 L140-147, L203].
- On the CBO path, SimplePredicatePushDown moves synthetic predicates down even when the filter isn't on a table scan [S3 L499-529].
- GROUP BY and SELECT use DefaultPPD [S3 L739-764]. A column moves through an operator by its `columnExprMap`: a GROUP BY key maps to its input column and moves; an aggregate has no entry and stops [S4 L84-117]. AND is split, so each key's IN moves on its own [S4 L346-384].
- So `dt IN (...)` reaches the TableScan of `mart.x` as a FIL directly on it [S3 L412-432].
- A test shows DPP through a DISTINCT on the target side: `select distinct(ds) from srcpart` under a LEFT SEMI JOIN gets events targeting Map 1 and Map 5 [T1 .q.out L4032-4296, events at L4170-4175 and L4185-4190].
- `TRUE AS held` doesn't matter. The synthetic predicate names only the join keys `a`, `b` and `dt` [S1 L168-201], never `held`.
- A key computed by a function stops at the SELECT that computes it [S4 L106-108]. Only a plain column reaches the scan.

**What DynamicPartitionPruningOptimization needs** [S5]:
- the FIL's only parent is a TableScan; otherwise every synthetic predicate in it becomes `true` [S5 L124-151];
- the column is a partition key of that scan's table [S5 L167-170];
- static pruning has left at least one partition [S5 L172-190];
- the event plan forks at the parent of the other side's RS (the "generator") [S5 L431-495]. A ReduceSink on the source side is therefore needed, and the rule in [S1 L86-89] only matches TS...RS-JOIN paths.
- A key that isn't a partition column may get a semijoin reduction instead (min/max and bloom filter), when `hive.tez.dynamic.semijoin.reduction` is on and the scan already has a filter [S5 L191-237, J5].

**What TezCompiler removes later** [S6]:
- **Map join.** If the join becomes a map join, events forked off the big table's RS are removed [S7 L1066-1096]. For a LEFT OUTER JOIN only the left side can be the big table [S8 L525-529], and the left side is new_rows, the event's source. So when the held side is small enough to hash (under `hive.auto.convert.join.noconditionaltask.size`, by statistics), the pruning event is removed. It survives only as a shuffle (Merge) join. The same test query shows both: as a shuffle join it has the event [T1 .q.out L2987-3109]; with map joins on, it becomes a Map Join with `srcpart` broadcast and no event [T1 .q.out L5638-5739, L5665, L5682-5684]. A dynamically partitioned hash join keeps the RS [S7, called with `removeReduceSink=false`], but it is off by default [S15 L1963].
- **Max data size.** `hive.tez.dynamic.partition.pruning.max.data.size` is compared with the event's estimated data size from compile-time statistics; over it, the event is removed [S9 L54-63]. Here the event carries the distinct `dt` values of new_rows, which is small, unless statistics are missing and the estimate is wild.
- **Max event size.** `hive.tez.dynamic.partition.pruning.max.event.size` is checked at run time on the real event buffer. Past it, the event is dropped and nothing is pruned [S10 L87-99].
- **Cycles.** After the stats passes, any cycle of operators is broken by removing a pruning event or a semijoin branch [S6 L205, L224-345]. When it has to choose between pruning events, it removes the one with the smallest estimated data size [S6 L263-268]. In this shape the event's source doesn't depend on the held side's scan, so no cycle is expected.
- **Same table as the INSERT's target.** Nothing in SyntheticJoinPredicate, DynamicPartitionPruningOptimization or TezCompiler checks whether the scanned table is also written [S1, S5, S6]. Code outside those files wasn't read for it, so this isn't settled.

**CBO.** With `<=>`, CBO doesn't run at all [S11, S12].
- With plain `=`, Hive 3.1 has no anti-join: the Calcite operators at the tag have HiveSemiJoin but no HiveAntiJoin, and HIVE-23716 added it in 4.0.0-alpha-1 [J2]. Its description says that until then such queries were planned as a left outer join plus a null filter on the right side [J2].
- No rule that turns LEFT JOIN ... IS NULL into another join was found in 3.1. Whether CBO may swap the inputs wasn't checked. A swap wouldn't change the answer: a LEFT OUTER becomes a RIGHT OUTER, and the null-supplying side is still the target [S1 L230-232].

### 2. What DPP needs (HiveConf.java, rel/release-3.1.3)

| Setting | Default | Line | Role |
|---|---|---|---|
| `hive.execution.engine` | `mr` | L3476 | must be `tez` [S1 L73-75] |
| `hive.tez.dynamic.partition.pruning` | true | L3705-3709 | turns DPP on [S1, S5, S6] |
| `hive.tez.dynamic.partition.pruning.max.event.size` | 1 MB | L3710-3711 | run-time event buffer cap [S10] |
| `hive.tez.dynamic.partition.pruning.max.data.size` | 100 MB | L3713-3714 | compile-time estimate cap [S9] |
| `hive.tez.dynamic.semijoin.reduction` | true | L3715-3717 | min/max and bloom filter for keys that aren't partition columns [S5] |
| `hive.optimize.ppd` | true | L2109-2110 | without it no synthetic predicate [S2] |
| `hive.cbo.enable` | true | L1579 | CBO path; `<=>` turns it off per statement [S11] |
| `hive.auto.convert.join` | true | L1966-1967 | a map join removes events from the big side [S7] |
| `hive.auto.convert.join.noconditionaltask.size` | 10,000,000 | L1973-1974 | hash-side size for a map join |
| `hive.optimize.dynamic.partition.hashjoin` | false | L1963-1965 | keeps the RS, and so the event [S7] |
| `hive.optimize.cte.materialize.threshold` | -1 (off) | L2242-2244 | CTE materialization, see below |
| `hive.explain.user` | true | L2887-2889 | the user-level EXPLAIN, which prints the CBO line [S17] |

- The three `hive.tez.dynamic.partition.pruning*` defaults match HIVE-7826 [J1].
- Configuration Properties [W1], as read, has no entry for the three `hive.tez.dynamic.partition.pruning*` settings or for `hive.optimize.cte.materialize.threshold`. It lists `hive.tez.dynamic.semijoin.reduction` (default true, Hive 2.2, HIVE-15269) with no description. The Hive on Tez page [W4] is a design document and doesn't describe DPP. HiveConf is the authority here.

The other conditions, from the code:
- the join key on the target side reaches the scan as a plain partition column [S4, S5];
- no key in that join is null-safe [S1 L150-157];
- the join type lets the target side be filtered: inner, left semi, the right side of a LEFT OUTER, or the left side of a RIGHT OUTER [S1 L210-243];
- the join isn't turned into a map join with the event's source as its big table [S7, S8];
- the event's estimated size is under max.data.size, and its real size under max.event.size [S9, S10];
- it isn't removed to break a cycle [S6].

### 3. How a Plan shows it

- In the source side's vertex, after a hash Group By Operator, a **Dynamic Partitioning Event Operator** with `Target column: dt (string)`, `Target Input: <alias>`, `Partition key expr: dt` and `Target Vertex: Map N` [T1 .q.out L3045-3050; S5 L484-495].
- In the target vertex, the TableScan itself shows nothing about the event: the synthetic predicate has been replaced by `true` and cleaned off the scan [S5 L267-279]. The `Target Vertex` names that vertex [T1 .q.out L3056].
- The `Input:` list of PREHOOK/POSTHOOK, and EXPLAIN DEPENDENCY, still list every partition. They show static pruning only. DPP happens while the query runs [T1 .q.out L2989-2994, where all four `srcpart` partitions are listed beside a pruning event; W2 describes the inputs listing tables and partitions].
- For the New-rows write as written, the Plan has **no** Dynamic Partitioning Event Operator. Its join shows `nullSafes: [...]` with a `true` in it [S14 L532-542]. With `hive.explain.user=true`, EXPLAIN starts with "Plan not optimized by CBO due to missing feature [Less_than_equal_greater_than]." [S12 L538-539, S17].
- [W2] says nothing about dynamic partition pruning or the event operator.
- No test result was found in which a LEFT OUTER JOIN with `<=>` keys is EXPLAINed under DPP. The nearest are the `=` left joins above.

### Answer

**It does not prune.** Hive 3.1.3 makes no pruning event for this New-rows write. The scan of `mart.x` inside the held side reads every partition.
- The cause is `<=>`. SyntheticJoinPredicate makes no predicate for a join with any null-safe key, so the `=` on `dt` is lost with the rest [S1 L150-157, S13]. `<=>` also turns CBO off for the whole statement [S11, S12].
- With every key a plain `=`, the plan would prune only when all of these hold:
  - the execution engine is Tez, and DPP and PPD are on (their defaults, apart from the engine) [S15];
  - the join stays a shuffle join, because a map join removes the event: new_rows, the event's source, must be its big table [S7, S8];
  - the event's estimated size is under 100 MB and its real size under 1 MB [S9, S10].
- The LEFT OUTER direction and the DISTINCT are not problems [S1 L227-229, S4; T1].
- The Plan shows pruning as a Dynamic Partitioning Event Operator whose `Target Input` is `mart.x` and whose `Target column` is `dt`. The write as written has none, and its join shows `nullSafes` [S14].

### If it doesn't

What makes a shape prune is that the scan of `mart.x` sits under a join with no null-safe key, where `mart.x` is a target, and that join doesn't drop the event when it becomes a map join.

1. **Held side restricted by new_rows' days with a LEFT SEMI JOIN, or an inner join on the distinct days. Keep `<=>` outside.** Recommended.
   ```sql
   WITH new_rows AS (SELECT DISTINCT a, b, dt FROM ...)
   INSERT INTO TABLE mart.x PARTITION (dt)
   SELECT new_rows.*
   FROM new_rows
   LEFT JOIN (SELECT DISTINCT h.a, h.b, h.dt, TRUE AS held
              FROM mart.x h LEFT SEMI JOIN (SELECT DISTINCT dt FROM new_rows) d ON h.dt = d.dt) AS x
     ON new_rows.dt = x.dt AND new_rows.a <=> x.a AND new_rows.b <=> x.b
   WHERE x.held IS NULL;
   ```
   - **Prunes: yes.** The inner join has no null-safe key, and LEFT SEMI targets both directions [S1 L222-226]. The null-safe flags belong to each join on its own [S13 L8777-8783]. Its map join has `mart.x` as the big table [S8 L525-529], and the event comes from `d`, the small side, so the map join doesn't remove it [S7]. This is the usual DPP case, shown as a map join with an event [T1 .q.out L4317-4434]. The same with a semi join over a target-side DISTINCT is at [T1 .q.out L4032-4296]. DPP still works without CBO [S2 L96-103].
   - **Reads new_rows twice: yes, unless the CTE is materialized.** A CTE is inlined as a subquery at each reference unless it is marked for materialization [S13 L2130-2146]. With `SET hive.optimize.cte.materialize.threshold=2`, a CTE named twice is written once to a TEMPORARY table and then read from it twice [S13 L2009-2013, L1379-1419]. The code uses `reference >= threshold`, while HiveConf's description says "exceeds" [S15 L2242-2244]: source and description disagree, and the source wins. [W3] shows WITH ... INSERT but says nothing on inlining or materialization.
   - **A risk.** With an inner or semi join, a second predicate also goes the other way, onto `d`'s branch [S1 L222-226]. If new_rows' `dt` comes straight from a source table partitioned by that column, a second event targets that source. As a map join that reverse event is forked off `mart.x`, the big side, and is removed [S7]. As a shuffle join the two events form a cycle, and cycle removal drops the smaller one, which is likely the event pruning `mart.x` [S6 L263-268]. A materialized CTE avoids this, because its temporary table isn't partitioned. This wasn't run, so it isn't settled.

2. **Each null-safe key written as two plain keys.** `(n.a IS NULL) = (x.a IS NULL) AND coalesce(n.a, <any value of a's type>) = coalesce(x.a, <the same value>)` is true exactly when `n.a <=> x.a`, with no sentinel clash, and has no null-safe key.
   - **Reads new_rows twice: no.** CBO runs again [S11].
   - **Prunes: only as a shuffle join.** The LEFT OUTER direction allows it [S1 L227-229], and the `dt` predicate reaches the scan, though the computed keys stop at their SELECT [S4 L106-108]. If the held side is small enough to hash, the map join removes the event [S7, S8; T1 .q.out L5638-5739]. That is only when its statistics say it is under 10 MB, so the scan lost is small by that estimate. The Hive is longer, two conditions per nullable key.

3. **Days computed first, then a static IN list.** One `query` of `SELECT DISTINCT dt` from new_rows' source, then the write with `WHERE dt IN ('...', ...)` inside the held side.
   - **Prunes: yes,** at compile time, by the static PartitionPruner [S2 L127-129], whatever the join keys are. The Plan's `Input:` list shows only those partitions [W2].
   - **Reads new_rows twice: yes,** in two statements. The IN list grows with the number of days.

4. **NOT EXISTS or NOT IN.** Hive 3.1 has no anti-join. NOT EXISTS is planned as a left outer join plus an IS NULL filter [J2], which is the shape already examined. A `<=>` in the correlation brings the same bail-out back [S1, S11]. NOT IN adds NULL handling on top.
   - **Prunes:** no better than the original. **Reads twice:** no.
   - How the non-CBO path plans a correlated NOT EXISTS with `<=>` wasn't read in full.

5. **MERGE.** It needs an ACID transaction manager [S16 L92-93]. With WHEN NOT MATCHED THEN INSERT it becomes `target RIGHT OUTER JOIN source` [S16 L1051-1057], where the target, on the left, can be a DPP target [S1 L230-232]. An ON with `<=>` brings the same bail-out back.
   - **Prunes:** only with plain `=` keys, and only under the same map-join caveat. **Reads twice:** no.
   - Whether an insert-only MERGE needs `mart.x` itself to be transactional wasn't settled from the code read. It needs Hive ACID either way, so it doesn't fit a plain partitioned table.

**Not settled here:**
- whether the INSERT target being the scanned table matters anywhere outside the files read;
- whether the shared-work optimizer (`hive.optimize.shared.work`, default true, HiveConf L2217) merges the two inlined reads of new_rows in shape 1 [S6 L209];
- the exact run-time behaviour of each shape. Each needs an EXPLAIN, or a run's Tez counters, on a real Hive 3.1.
