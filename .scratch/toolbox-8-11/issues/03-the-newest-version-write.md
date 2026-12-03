# The Newest-version write

Type: task
Status: open
Blocked by: 01, 02
Size: L

## Question

A History table whose rows are replaced when a newer version of their Key arrives, tracked
by a column such as version_n: the user's script did it with a staging table, a snapshot view,
a Partition overwrite of main, and both filled again from main for the next run.

## Settled

The map's Q19 to Q22, Q27 and Q28, and CONTEXT.md's **Newest-version write** and **Version
column**:

- A fourth answer to a History table's "write", `"newest_version"`, beside "append",
  "replace_partition" and "new_rows", and a new Decision, `"version": "<column>"`; the Key is
  the table's Key Decision. Open until both are answered; promote waits on them, as on any.
- Its Hive: the new rows and the table's rows in the Partitions they land in, one row per Key
  and Partition by the Version column, highest kept, a tie to the new row
  (`ROW_NUMBER() OVER (PARTITION BY <key>, <partition> ORDER BY <version> DESC, <new first>)
  = 1`), written with INSERT OVERWRITE of those Partitions. It reads only those Partitions of
  the table (a Self-read, ticket 01). Lean, as the repo's Hive must be: no CTE read twice, no
  column unused.
- The Version column: any type Hive orders but array, map and struct, refused naming its
  type; a string warns that '10' sorts before '9'.
- convert proposes `"newest_version"` and the Version column, marked `# proposed`, where the
  table's write keeps one row per key by a column (`ROW_NUMBER() ... ORDER BY v DESC = 1`, or
  a join to `MAX(v)`), and proposes folding the staging table and the snapshot view into it; a
  view is offered for folding as a Staging table is (Q27). Main is the state the next run
  reads: the repopulate writes are the notes ticket 02 keeps.
- A Key whose newer version lands in another Partition keeps its older row there (Q20); a row
  marking a delete is out of scope (Q21).

## Done when

- Answering "write": "newest_version" and "version" writes the Table reference and write();
  each refusal (no Key, no Version column, a column the table lacks, a type refused, the
  answer on a Rebuilt table).
- The proposal from the user's shape, with both staging loads; none where nothing keeps one
  row per key.
- The Seed copies the Original as today.
- **Tests**: two journeys through the convert Workflow to its end on the stand-in warehouse,
  one per staging load: proposal, fold, write twice, a newer version replacing, an older one
  left out, a tie, a Key in another Partition kept; the Hive at both sqlglot versions; the
  snapshot written again at the pin and at 30.34.0.
- `write_decisions`' docstring, decisions.py's list, the decisions cell's comment.
