# A Partition picked for a Final query's table

Type: task
Status: resolved
Blocked by: 16
Size: M

## Question

A Final query's table comes from a SELECT, so it has no Partition: its New-rows write reads the
whole table each build and gives the WholeTableReadWarning, and its Seed copies the Original
whole, as the Seed's limit has no Partition to limit by (tickets 12 to 14's Answers). The user,
2026-11-29, asked whether convert should propose the Original's Partition: "allow users to pick
a column to partition on. I can add or edit in a date from an upsteam join."

## Settled

1. **A Decision of a Final query's table**, `"partition": "dt"` (or a list of column names, in
   order), in the convert notebook's decisions cell: the user picks it. Optional, so it blocks
   nothing; unanswered, the table stays unpartitioned as today, with its Warning.
2. **Any column the Final query gives**, including one the user adds or edits into the Final
   query's logic, such as a date from an upstream join. The step refuses a name the query
   doesn't give, naming the columns it does.
3. **Proposed** only where a named Original (ticket 13) is partitioned by columns the query
   gives: those, in the Original's order, made and marked `# proposed`, as a Key from a query
   is, so accepting it is pasting it. Otherwise nothing is proposed, and nothing is open.
4. **What answering does**: the Table reference's partition columns and the Table notebook's
   write() take the Partition, the partition columns moved last in the write's columns as Hive
   needs; the Seed's limit is proposed from the partition column again (ticket 05's rule, a
   date column giving `{"months": 1}`); the New-rows write no longer warns. The Original's
   column-order check (ticket 13) reads the columns in this order, so a dt-partitioned
   Original matches.
5. **Answered after the table is created**: refused while the dev table exists, saying to
   drop it with the convert step's remake (or remove_table and convert again), as Hive can't
   repartition a table in place.

## Done when

- Answering `partition` gives the Table reference, write() and the Seed's limit as above; the
  WholeTableReadWarning is gone; answering again changes it; no answer keeps today's table.
- The proposal from a partitioned Original, and none without one.
- The refusals: a column the query doesn't give, and an answer once the dev table exists.
- **Tests**: through the convert Workflow's journey on its stand-in warehouse or the Example
  database, as `tests/test_final_queries.py` does; the Seed limited by the picked column.
- How-to 09's "A long script ending in a Final query" teaches the answer in place of the
  partition-by-hand paragraph; Copilot file 13 names it (within 9,000 characters, its changed
  tasks asked again); CHANGES.md's 8.10; the decisions cell's comment and write_decisions'
  docstring. The beginner reader runs over these texts.

## Answer

Built 2026-11-29, on dev at 6f6675fb, after ticket 16. No version raise: 8.10 stays.

- **The answer** (Settled 1): `{"mart_dev.fails": {"partition": "dt"}}`, or a list of columns
  in order, in the convert notebook's decisions cell (`decisions.PARTITION`), for a table a
  Final query made; `None` takes a Partition away; `"proposed"` accepts one proposed, as
  "key", "kind" and "write" do (the beginner reader's third costliest stop). Never open:
  unanswered, the table stays unpartitioned with its Warning, and check() asks nothing.
- **Where it is written**: the Table reference itself, its `partitioned_by=` line, the one
  place a table's Partition is kept (`decisions.with_partition`): each partition column moved
  last in `columns={...}`, as Hive lists a partition column after the others, and the line
  written under them. write() needs no change: INSERT_INTO matches its columns by name, so
  its Hive becomes `INSERT INTO mart_dev.fails PARTITION(dt) ...` with dt last, and, as the
  table has a Partition, no WholeTableReadWarning. A Table reference changed since convert
  wrote it is kept when the batch is converted again (`_BatchFiles`), so the answer survives
  that too.
- **Any column the Final query gives** (Settled 2), as its Table reference lists them. A date
  added from an upstream join is one once it is in the logic's SELECT and the Table
  reference's columns: the refusal of a column the query doesn't give names the columns it
  does and says so (`_partition_columns_problems`). Reading the logic's SELECT instead would
  run the notebook in the check, and write() needs the column in the Table reference anyway.
  Also refused: a column named twice, every column (a table needs one that isn't a partition
  column), an answer that is no column's name, list, None or "proposed", "proposed" where
  nothing is, and a table no Final query made.
- **Proposed** (Settled 3) when "original" is answered and the Original's DESCRIBE, read
  already for ticket 13's checks, lists partition columns the query gives, each, and one
  more: those, in the Original's order, made and marked `# proposed: ops.job_history, its
  Original, is partitioned by dt; answer "partition" in the decisions cell to change it`
  (`_partition_proposed`). check() lists it among the lines proposed. An answered Partition
  is kept over any proposal; an Original taken away, or one partitioned by no column the
  query gives, takes a proposal away again, as Settled 3's "otherwise nothing is proposed"
  reads once a proposal was made. Convert itself proposes nothing: the Original is named
  after convert, in the decisions cell, and the Table reference keeps the proposal when the
  batch is converted again.
- **What answering does** (Settled 4): the Table reference and write() as above; the SEED,
  where it isn't answered (a proposal, or open with nothing proposed), proposed again by
  ticket 05's rule from the Partition, `{"months": 1}` where a partition column of the
  Original, or, with none, of a table its write reads, holds dates (`seeding.proposed_seed`,
  through `_write_each_seed_proposed_again`, which ticket 13's re-proposal now shares); the
  Warning gone. The Original's order check reads the columns in the order the Partition leaves
  them (`_columns_differing(..., partitioned)`), so a dt-partitioned Original matches; and,
  past the spec, an Original named before is checked again where only "partition" is
  answered (`_originals_to_check`), as its Seed copies by place (the beginner reader's
  costliest stop).
- **Answered after the table is created** (Settled 5): refused, saying "drop it with
  admin.drop_table first, then answer "partition" again, and the step that creates it creates
  it partitioned". Settled 5's "the convert step's remake" names nothing the Toolbox has, so
  the refusal names admin.drop_table. "Created" is admin/sent.csv's create and, given the
  query, a DESCRIBE that still finds it (`_is_created_in_dev`): admin/sent.csv keeps a create
  after a drop, so without the DESCRIBE a dropped table would be refused for good. The same
  Partition answered again is no change, so it isn't refused.
- **Words**: the decisions cell's comment (every Workflow notebook, how-to 29, the Example
  projects and the pages written again by their tools), write_decisions' docstring (a
  paragraph, and its refusals), decisions.py's list of Decisions, how-to 09's section (a
  "partition" bullet; the partition-by-hand paragraph replaced by the answer, run on the page,
  and the proposal from an Original, with which Partition goes with which Original), its
  "Check it worked", CHANGES.md's two 8.10 bullets, and Copilot file 13's P15 and R13, 8,829
  characters: R12 lost "Promoting is file 16's.", which the header and P14 say already, and
  R13 was tightened.
- **Copilot file 13's changed tasks**, arm C objective 13, dev and held out (T31, T32, T33,
  T37, T38, T39, T45, T46), asked again on haiku in round 2026-11-29-t15-c13: 8 of 8 pass.
  Recorded in `.eval-local/`. The proxy noted R2's "steps 3 to 7" where the steps list ends at
  step 6, older than this ticket.
- **Tests**: `tests/test_final_queries.py`, through convert and write_decisions on the
  stand-in warehouse: the answer writing the Table reference and write() with no Warning;
  answering again, a list, None; no answer; each refusal (a column not given, twice, every
  column, no column's name, a table no Final query made, created in dev, and answered once
  dropped); the proposal from a partitioned Original, none from an unpartitioned one, taken
  away with its Original, kept under an answer, accepted with "proposed", refused where
  none is; both answered together, each order; a recorded Original checked again; the SEED
  proposed again with an Original, without one, and kept when answered.
  `tests/journeys/test_workflow_journeys.py`'s
  `test_a_final_querys_table_partitioned_as_its_original_is_seeded_its_last_month` runs the
  convert Workflow to its end: dt proposed, the Seed copying only the Original's last month by
  dt, and no Warning (warnings raised as errors). `tests/test_decisions.py`'s answer list names
  "partition". Both snapshots written again from whole-suite runs, at the pin and at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 6f6675fb)

Standards: no hard breach. Settled:

- **Fixed**: `_partitions_checked` returned what it checked, against "a prefix means one
  thing": it is `_partitions_to_write`, which refuses first, as its docstring says.
- **Fixed**: `partitioned` assigned, then overwritten: an if/else.
- **Fixed**: `_write_seeds_proposed_again` and `_write_seed_proposed_again` differed by a
  letter: the loop is `_write_each_seed_proposed_again`; both read the recorded Original
  through one function, `_recorded_original`.
- **Fixed**: `kept` and `written` in `with_partition` are `others` and `partitioned_by`;
  `PARTITIONED_BY_LINE` and `PARTITION_PROPOSED`, read in decisions.py alone, are private.
- **Answered, not changed**: `said` as a refusal line's start is the name the neighbouring
  refusals use (`_pivot_filter_tables_problems`, `_months_problems`). The three
  `_..._and_other_answers` each split one answer for its own job, as ticket 13's review
  settled for two of them. The `(columns, why)` tuple is the shape the kind, write and seed
  proposals travel in (ticket 12's review), and the standards weigh against a class for one;
  `why` empty for an answer is what `seed_block` and `kind_block` take too.
  `[table._name for table in tables_read_by(preview)]` is the existing line of
  `reference_from_logic` and `_seed_proposal`, the name every Toolbox file reads.
- **Answered**: Copilot file 13's R12 line (above); R13 has no worked pattern: file 13 has 171
  characters left.

Spec: nothing missing. Settled:

- **Answered**: "no WholeTableReadWarning" is held: `write_hive` and the journey build with
  warnings raised as errors.
- **Recorded above**: the Table reference's columns, not the logic's (Settled 2); Settled 5's
  "remake"; the behaviour past the spec (a column twice, every column, None, a proposal taken
  away, the same Partition answered again once created, the recorded Original checked again,
  "proposed").
- **Answered, not changed**: a logic that doesn't build gives no tables it reads, so the SEED
  proposed with no Original says no partition column of what it reads holds dates, as ticket
  05's rule says for none; the SEED line, which check() names while open, tells the user.
- **Answered, not changed**: an Original named before this ticket gets its proposal when
  "original" is answered again, Settled 3's "a named Original"; 8.10 isn't exported, so no
  Project outside dev holds one.

### Beginner reader (newest Opus)

Its report: [reports/15-beginner-reader.md](../reports/15-beginner-reader.md), 27 stops.
Fixed here only what was clearly wrong (its last section says how): the order check of a
recorded Original, "proposed", a dropped table refused for good, and the wording of the
decisions cell, write_decisions, the refusals, how-to 09, Copilot file 13 and CHANGES.md.
Left for the user:

- whether the held side reads less once partitioned (ticket 17's research): the how-to shows
  no Hive after the answer;
- "partition" under "all_tables", refused, as each table's Partition is its own;
- "(ticket 15)" in write_decisions' docstring, as its neighbours' "(ticket 12)";
- "replace_partition" beside "partition" and PARTITIONS;
- a date column of a table its write reads, in the SEED's proposal (ticket 05's rule);
- what a month's Seed loads for a Final query reading a typed-in day;
- "as its Original or Partition changed", and "partitioned by no column its Final query
  gives";
- a History table that isn't a Final query's has no "partition" answer.
