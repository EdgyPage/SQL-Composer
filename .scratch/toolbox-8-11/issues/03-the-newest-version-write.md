# The Newest-version write

Type: task
Status: resolved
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

## Answer

Built 2026-12-03, on dev at 4d50566c (tickets 01, 02 and 04 merged), beside tickets 06 and 07.
No version raise: 8.10 stays until ticket 10.

- **The write** (`clauses.INSERT_OVERWRITE(..., newest_version=<table>.<column>)`,
  `running._newest_version_insert`): the new rows, `is_new` 1, stacked with UNION ALL on the
  rows the table holds, `is_new` 0, as `every_version`; `ROW_NUMBER() OVER (PARTITION BY <Key
  less the Partition partition= names>, <each partition column filled from the rows> ORDER BY
  <version> DESC, is_new DESC) AS version_rank`, kept at 1 from `ranked`; INSERT OVERWRITE of
  the Partitions written. A Partition named with partition={...} filters the rows held by its
  value, and each piece is read once. A column of the table named like a marker gets `_row`
  (`_name_not_in`), and the held rows' alias `_held`, so no name is read as two things.
- **What it refuses** (`clauses._version_column_name`): anything but one of the table's own
  columns outside its partitioned_by, its fix naming one; a table with no Key; a type Hive
  can't order, an array, a map or a struct (`hive_types.is_ordered`, a new row in the
  standards' table, which `tables._check_partitions` now calls too). A string warns,
  `TextVersionWarning`, that '10' comes before '9' (`refusals.warning_text_version`, No
  opt-out). The Key needs no proof from the rows: the write makes one row per Key.
- **Decisions** (`decisions.TableWrite.NEWEST_VERSION`, `TABLE_VERSION`): "write":
  "newest_version" and "version" beside it write a VERSION line after the table's WRITE and
  rewrite write() to `INSERT_OVERWRITE(..., newest_version=<short>.<version>)`; "version"
  alone changes the column; any other write answered later takes the VERSION line out. Refused:
  no Key, no Version column, a column the table lacks (with its "did you mean"), "proposed"
  where none was, a partition column, a type not ordered, a "version" for a write that isn't
  one, either on a Rebuilt table, and "newest_version" under "all_tables" (each table names its
  own column). A text column is written, and the report warns.
- **convert** (`converting.newest_version_of_hive`, `make_newest_version_writes`, `_Keeper`):
  an INSERT whose SELECT keeps `ROW_NUMBER() OVER (PARTITION BY k ORDER BY v DESC) = 1` over a
  UNION ALL, or joins a UNION ALL to `GROUP BY k, MAX(v)` on k and v, one branch reading the
  table itself, k and v among its outputs, is proposed "newest_version" and v, marked
  `# proposed`, with its Key; its logic keeps only the new rows, the ranking or the join taken
  out and each CTE no longer read dropped. None is proposed where nothing keeps one row per
  key (4 cases tested). new_table proposes it from a hand-written write()'s Hive.
- **Staging** (`converting.staging_tables`, `refilled_for_newest_version`, `fold_staging`):
  a view a batch makes and drops is a Staging table, proposed folded (Q27); an INSERT staging
  table filled again for the next run, proposed kept as before, is proposed folded where a
  Newest-version write's new rows read it, in a second pass after the views. A folded view's
  subquery whose alias clashes with its reader's is renamed `<alias>_<short>`. A choice the
  user gives with staging= still wins.
- **The Seed** copies the Original as today: the journeys check the seeded rows.
- **Words**: INSERT_OVERWRITE's docstring (a paragraph, the Hive explained, a `>>>` example),
  WRITE_COMMENT, VERSION_COMMENT, the decisions cell, write_decisions' and new_table's
  docstrings, convert's staging words, CONTEXT.md's Newest-version write (a newer version
  "the same Key but for its partition columns") and its Staging table (views, the refilled
  INSERT). The README, how-tos and Copilot files are ticket 08's; Copilot file 06's source was
  trimmed two words to stay under 9,000 characters once INSERT_OVERWRITE's signature grew.
- **Ticket 02's tests** (`tests/test_written_read_written.py`) now keep the snapshot view with
  staging=, as a view is proposed folded by default.
- **Tests**: `tests/test_newest_version_write.py` (16: the Hive of both Partition kinds, the
  rows kept on the Example database's executor, newer, older, tie, written twice, a Key in
  another Partition, each refusal and the warning, the Hive read back);
  `tests/test_newest_version_decision.py` (11); `tests/test_newest_version_convert.py` (4:
  BY MAX with both loads, staging kept by choice, no proposal, a CREATE at the top);
  `test_refusals.py`'s `test_warning_text_version_warns`; and the journey
  `test_convert_a_state_based_script_into_a_newest_version_write`, once per staging load
  (INSERT INTO staging with ROW_NUMBER, INSERT OVERWRITE staging with MAX): convert, 6 folded,
  the proposals, accepted, compare Passed, the Seed, then two runs of the write: a newer
  version replacing, a tie to the new row, an older one left out, a Key in another Partition
  kept. Both snapshots written again from whole-suite runs, at the pin and at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 4d50566c)

Standards: two hard findings, both fixed or answered. Settled:

- **Answered, not changed**: the CTE `new_rows` read twice where the Partition is filled from
  the rows. It is read once as rows and once, DISTINCT, for the Partitions they land in, which
  the held rows are joined to, so Hive reads only those Partitions of a table that may hold
  years (dynamic partition pruning). Reading the new rows once would mean reading every
  Partition of the table held. A partition= write, the common one, reads each piece once. The
  user's lean-Hive rule is about waste; this is the one read that keeps the table's scan
  small. If the user would rather read the whole table once, it is one branch to drop.
- **Fixed**: one way per job: `hive_types.is_ordered` for "Hive can order this type" (clauses,
  project and now tables.py; a row in the standards' table), and `refusals.text_version_said`
  for the text-version sentence, which both the warning and write_decisions' report use.
  trees.py's tuple parses a type's inner types, another job.
- **Fixed**: `_newest_version_checked` is `_version_column_name`; `fold_newest_versions` is
  `make_newest_version_writes`; `more, kept` are `folded_now, kept_now`; the three
  `not any(each is note ...)` are `_is_among`; the conditional expressions are `if`s; the
  shared "answered, else made, else proposed" is `_answered_or_written`.
- **Answered, not changed**: the TableWrite cascades and `_WRITE_BY_HAND`, each switch on its
  own job (the Hive, the call written, the refusal), as for the three writes before;
  `only_new_rows` and `newest_version` beside each other, as INSERT_INTO and INSERT_OVERWRITE
  take them; `SHARED_WRITES_IN_WORDS`, the writes all_tables may answer, a different list;
  `_unmatched_proposed_or_replaced`, one refusal of two cases; the two keepers' common tail,
  three lines each; the keeper code in converting.py beside the fold it feeds, ~300 lines,
  where a split would be a module of its own for one caller; `fold_staging`'s `found`, which
  the second pass needs.

Spec: nothing missing once the snapshots and Example projects were written again. Settled:

- **Fixed**: a Version column on a Rebuilt table has its own refusal, before "its write isn't
  one", tested; a partition column is refused as a Version column, in INSERT_OVERWRITE and in
  write_decisions.
- **Answered, not changed**: the CTE read twice (above). The pruning is Hive's, from the join
  on the partition columns, as ticket 17 of 8.10 researched; the stand-in warehouse can't show
  it, and the test holds the join. The all_tables refusal, the marker renames and CONTEXT.md's
  Staging table entry are what the Settled lines need: "each names its own Version column",
  "no column read as two things" and Q27's views. Ticket 02's state-based tests keep the view
  with staging=, as the default is now to fold it.

### Beginner reader (newest Opus)

Its report: [reports/03-beginner-reader.md](../reports/03-beginner-reader.md), 13 stops. Fixed:
the Key in another Partition (its costliest: the docstring and CONTEXT.md now say "the same Key
but for its partition columns", and the example says job 1 on another day), the example Hive's
ROW_NUMBER and is_new (a paragraph maps them), WRITE_COMMENT's "the VERSION line below" (now
"which a VERSION line names under it"), the fix suggesting a Key column (now the table's last
column outside its partitions, run_id in the example), the no-Key fix for a hand-written Statement, "but" for "except",
VERSION_COMMENT's "it" and "another", write_decisions' "made", the all_tables refusal, the
decisions cell's list of writes and all_tables, and the text-version fix's "year first, such as
'2026-09-24'". Left for the user:

- "answered, nothing proposed" on a VERSION line reads as history, as on every answered line.
