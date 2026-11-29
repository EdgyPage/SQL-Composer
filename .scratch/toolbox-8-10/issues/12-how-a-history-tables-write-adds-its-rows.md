# How a History table's write adds its rows, and the New-rows write

Type: task
Status: resolved
Blocked by: -
Size: L

## Question

The user, 2026-11-28: the systems their scripts come from "assume the slect statements are
being merged in to a shard of a database that grows with time and automatically removes
duplicates", which the final output's Hive never says. Today a History table's write appends
(`INSERT INTO`) or replaces a Partition, and the Key check reads only the rows written, so
nothing drops a row the table holds already. Settled in the map's "Final queries" (rounds 1
to 4, 2026-11-28); CONTEXT.md's **New-rows write** and **History table**.

## Settled

1. **Duplicates are identical rows** (round 1, Q1, answer c): a row identical to one the table
   holds is left out; a row with the same Key and other values is a new row.
2. **A Decision of every History table**, `"write"`: `"append"`, `"replace_partition"` or
   `"new_rows"` (round 2, Q6, Q11), answered in a Workflow's decisions cell as `"kind"` is,
   under a table or `all_tables`. Proposed from the Hive: `INSERT INTO` append, a Partition
   overwrite (a value given or dynamic) replace_partition; a Final query's table (ticket 11)
   History with `new_rows` (round 2, Q10), its reason "a Final query's rows are stored outside
   the script, as a table that grows". A Rebuilt table has no `write` line, as it has no Seed.
   `new_table` answers it too.
3. **Within one write**, a second copy of a row is left out too (round 2, Q7); NULLs match NULLs
   (round 2, Q8). The Seed copies the Original as it is.
4. **The Key** (round 2, Q9): every column is proposed for a `new_rows` table, the only Key it is
   sure to keep; the user may answer a narrower one, checked on the rows each write adds, as
   every Key is today.
5. **The Hive** (round 4, Q19), one `INSERT INTO`, each piece read once:

   ```sql
   INSERT INTO TABLE mart_dev.x PARTITION (dt)
   SELECT new_rows.* FROM (SELECT DISTINCT ... ) new_rows
   LEFT JOIN (SELECT DISTINCT <every column>, TRUE AS held FROM mart_dev.x) x
     ON new_rows.dt = x.dt AND new_rows.a <=> x.a AND ...
   WHERE x.held IS NULL
   ```

   Partition columns matched with `=`, so Tez's dynamic partition pruning reads only the
   Partitions the new rows land in; every other column with `<=>`. A static Partition value
   filters the held side by it.
6. **The Python** (round 4, Q20): `INSERT_INTO(mart.x, partition={...}, only_new_rows=True)` in
   the Table notebook's `write()`; the `"new_rows"` answer writes it.
7. **A Warning on a table with no Partition** (round 2, Q12): each write reads the whole table,
   which grows; its opt-out on the call, as every Warning has.

## Done when

- `INSERT_INTO(..., only_new_rows=True)` writes the Hive above; on the Example database a second
  write of the same rows adds none, a row differing in one column is added, rows with NULLs
  aren't added twice, and a duplicate within one write is stored once.
- The `write` Decision is proposed from each write shape above, accepted as 8.5's proposals are,
  answered again to change it, offered once under `all_tables`; write_decisions refuses an
  answer that isn't one of the three and one for a Rebuilt table, and promote refuses a
  History table whose write is open.
- The Key proposal and the no-Partition Warning, each with its test.
- **Tests**: the builders' tests for the Hive and the Warning; the convert and new_table
  journeys on the stand-in warehouse for the proposals and answers (as ticket 04's are).
- CONTEXT.md (already holds **New-rows write**, 2026-11-28); `INSERT_INTO`'s docstring and the
  decisions cell's comment name the answer; how-to 33's DECISIONS show it. The beginner reader
  runs in ticket 14.

## Answer

Built 2026-11-28, on branch `claude/t12-new-rows-write-6f3def` off dev at 967a189b.

- **The New-rows write**: `INSERT_INTO(table, ..., only_new_rows=True)` writes Settled 5's
  Hive (`running._new_rows_tree`): the Statement's own SELECT, made DISTINCT, as
  `(...) AS new_rows`, LEFT JOINed to `(SELECT DISTINCT <each column written>, TRUE AS held
  FROM <table> [WHERE <each named Partition>]) AS <table>`, `=` on each partition column the
  rows fill, `<=>` on every other column, `WHERE <table>.held IS NULL`; each piece read once.
  A Partition named with `partition={...}` filters the held side by its value and is left out
  of the match, as it is of SELECT. Two new Node kinds, `Subquery` and `NullSafeEQ`, and
  `new_rows.*` as a Column named `*`. sqlglot's Hive writes `<=>` as `IS NOT DISTINCT FROM`,
  which Hive reads only from 3.0, so the Toolbox's dialect writes `<=>` (`writing.py`); the
  Example database's executor, which has no `<=>`, is taught Hive's (`hive_executor.py`), as
  it is taught Hive's `=`. The marker is `held`, `held_row` where the table has a column
  called held; the held side is named for the table, `held_rows` where that is `new_rows`.
- **The Key** (Settled 4): a New-rows write's Keys are its query's and every column it writes
  (`keys.statement_keys`), so a GROUP_BY's Key is still proven and a narrower Key is checked
  on the rows each write adds, as today; the refusal says "only_new_rows=True keeps one row
  for each different ...". convert proposes every column as the Key of a table whose write is
  proposed `new_rows` (`project._proposed_keys_of_write`).
- **The Warning** (Settled 7): `refusals.warning_whole_table_read`, a `WholeTableReadWarning`
  at the user's line, for a New-rows write into a table with no Partition; its opt-out is
  `INSERT_INTO(..., only_new_rows=True, reads_whole_table=True)`, a keyword this ticket names.
  `reads_whole_table=True` without `only_new_rows=True` is refused, as is either given as
  anything but True or False.
- **The `"write"` Decision**: a `WRITE = ...` line after KIND in each History table's Table
  reference (`decisions.WRITE_LINE`; `TableWrite`, a StrEnum; `table_write`, `proposed_write`,
  `has_write_line`, `write_block`), none for a table proposed or answered Rebuilt: answering
  "rebuilt" takes it out with SEED, answering "history" adds it, open, as SEED is added
  (`_with_blocks_for_its_kind`), and a write answered beside it is written into it. Proposed
  from the write (`converting.proposed_table_write`, and `proposed_write_of_hive` for
  new_table, which also reads a New-rows write's own Hive back as `new_rows`): `INSERT INTO`
  append; a Partition overwrite, named or dynamic, replace_partition; a Final query's table
  new_rows, its kind History, both "a Final query's rows are stored outside the script, as a
  table that grows"; nothing for an INSERT OVERWRITE of the whole table that reads it.
- **Accepted as 8.5's proposals are**: 8.5's map (Q14) has a proposal "written `# proposed`,
  as a proposed Key is", made, as ticket 05's SEED is. So a proposed write is made, `WRITE =
  "append"  # proposed append: its INSERT INTO adds every row it gives`, which check() lists
  among the lines proposed, blocks nothing, and the Table notebook's write() already does (a
  Final query's is written `INSERT_INTO(..., only_new_rows=True)` from the start, by
  `saved_table_logic(..., only_new_rows=True)`). Only a write with nothing proposed is open,
  `WRITE = None  # TODO: nothing proposed: <why>`, which check() asks and offers in DECISIONS,
  once under all_tables where several tables share it; the step and promote wait on it, as on
  any open Decision. A first build made a proposed write open, as KIND is: 69 tests failed,
  every journey that answers only "kind" waiting on it, the user's extra action this avoids.
- **Answered**, under a table or all_tables, "proposed" accepting the proposal: the WRITE line
  is marked answered, what was proposed kept, and the answer is written into the Table
  notebook's write() (`converting.with_write_answered`, through Python's ast: the one call of
  INSERT_OVERWRITE or INSERT_INTO on the table, its other arguments kept, the name imported
  where it isn't); the report says `wrote INSERT_INTO(t, only_new_rows=True) into write() in
  tables/...`. A write() that doesn't call one of them once for the table, as a write kept as
  Hive, keeps the answer in its Table reference, and the report says what to write by hand.
  Answering again changes both. write_decisions refuses a write that is none of the three nor
  "proposed", "proposed" where nothing was, "replace_partition" for a table with no
  Partition, any for a Rebuilt table (answered, proposed, or answered so beside it), and any
  for a table with no WRITE line.
- **new_table**: `reference_from_logic` writes the WRITE block from write()'s Hive beside the
  kind; the Template's dynamic overwrite proposes replace_partition. Where write() doesn't
  build yet (no location placed), nothing is proposed and the write is open, as the kind is.
- **Texts a beginner sees, changed**: INSERT_INTO's signature and docstring (a New-rows write
  example), the Warning, the WRITE comment block and line in a Table reference, check()'s
  write question and DECISIONS line, write_decisions' docstring, report and refusals, the
  decisions cell's comment (every Workflow notebook), `reference_from_logic`'s docstring
  example, the Key refusal's "only_new_rows=True keeps". How-tos 09, 33 and 34 needed nothing,
  their tables' writes being proposed and made, so how-to 33's DECISIONS showing "write" is
  left to ticket 14, the docs ticket, as the coordinator asked. Copilot file 06's names block grew with
  INSERT_INTO's two keywords, so its source lost three phrases to stay under 9,000.
- **Tests**: `tests/test_new_rows_write.py` (the Hive, a dynamic and a named Partition; the
  Warning and its opt-out; the argument checks; on the Example database's executor, a second
  write adds none, a row differing in one column is added, a row with a NULL isn't added
  twice, a duplicate within one write is stored once, a row held on another day is new; a Key
  of every column, and a narrower one checked); `tests/test_write_decision.py` (each write
  shape's proposal through convert and check(); a Final query's History, new_rows and
  every-column Key; the Hive read back; new_rows, then append, rewriting write(); a named
  Partition kept; the refusals; a Rebuilt table answered History beside its write; all_tables
  offered once and written; promote refusing an open write); `tests/test_refusals.py`'s
  Warning pair; and the journeys on the stand-in warehouse
  `test_new_table_answered_a_new_rows_write_adds_nothing_written_again` and
  `test_convert_proposes_an_append_and_the_user_answers_a_new_rows_write`, the second showing
  the Seed's copy of the Original, then the write adding none of that day's rows again.
  Updated: the answer lists in test_decisions and test_decisions_for_every_table, W2's
  reference end (`tools/usability_scenario_files.py`, `where_each_goes(..., write=)`), the
  Example projects, the pages, the Copilot files, both Hive corpus goldens (still the same)
  and `tests/snapshot/known.txt`.
- **For ticket 11's merge**: the Final query is told by `converting.is_final_query`: a QUERY
  BatchStatement whose `note` is `converting.FINAL_QUERY`. 11's `batch_statements` must set
  that note on the Final query it makes a Saved table (or 11's own marker must replace
  `is_final_query`'s test), and nothing else: the kind, the write, the every-column Key and the
  New-rows write() follow from it. `test_a_final_querys_table_is_proposed_history_new_rows_
  and_every_column_its_key` stands in with a query alone marked so (a monkeypatched
  `batch_statements`); once 11 lands it should convert a real Final query instead. A Final
  query's table has no Partition, so its write() gives the Warning each time it builds, telling
  the user to partition it: ticket 13 or 14 may want to propose one, or say so in how-to 09.
- **Merged with ticket 11** (2026-11-28, on dev): `is_final_query` reads 11's own marker,
  `BatchStatement.final_query`, in place of a note, so `FINAL_QUERY` is gone and a Final
  query's batch.md line keeps 11's words; project.py's `_is_final_querys_write`, the same
  test, gave way to it. Both stand-in tests now convert a real Final query, a script that
  INSERTs into a table and ends in its SELECT: `test_a_final_query_is_proposed_a_history_
  table_with_a_new_rows_write` (with a query alone still Rebuilt beside it) and
  `test_a_final_querys_table_is_proposed_history_new_rows_and_every_column_its_key`, with no
  monkeypatch. Ticket 11's compare test expects the Warning above, and names its count
  `failures`: with every column its Key, the Key check's `fails.fails` (the table named
  fails) is more than the Example database's executor can group by. The decisions cell's
  comment and write_decisions' docstring name both `write` and `keep`. The merge is of 12's
  tip, 027a00f1, its review fixes with it. Both snapshots, `known.txt` and
  `known-30.34.0.txt`, are written again from whole-suite runs of the merged dev, so the
  first "Left" item below is done.
- **Left**: `tests/snapshot/known-30.34.0.txt` must be written again at sqlglot 30.34.0
  (`SNAPSHOT_WRITE=1`, whole suite), as after tickets 07 to 10: this machine has no 30.34.0
  environment, and making one downloads packages. Ticket 14's `to_8_10` gives existing
  History tables their WRITE line (`converting.proposed_write_of_hive` of their write()'s
  Hive, as `proposed_kind_of_logic` reads it), and its docs teach the answer. The Copilot
  evaluation's tasks tied to file 06 re-ask only when a round is run.
- **Found by the whole suite, fixed**: the decisions cell's new comment first named
  `INSERT_INTO(..., only_new_rows=True)`, and an Upgrade reads a cell holding `...` as a step
  cell you write in, so it wrote the run cell in its place: the comment names no `...` now.
  check()'s line on proposed lines said to accept any but a Key by taking off its `# proposed`
  comment, which would make a WRITE line unreadable: it says "write": "proposed" accepts a
  write, as "key" a Key (the README shows the line, written again).

## Review

The code review of the branch against dev (2026-11-28), its two axes on Sonnet, each finding
fixed or answered.

Spec (no requirement missing or wrong):

1. **"Accepted as 8.5's proposals are"**: the made proposal meets it, as 8.5's map Q14 has
   its proposals; the reviewer notes an append or replace_partition proposal may go unread.
   Answered: check() lists it among the lines proposed, as it lists a proposed Key and Seed,
   and the user may answer it at any time; the user may still want it open, which is
   theirs to say.
2. **How-to 33's DECISIONS**: Done-when's "how-to 33's DECISIONS show it" isn't met. Answered:
   left to ticket 14, as the coordinator asked, no docs test needing it.
3. **Behaviour beyond the spec**: `<=>` taught to the executor and written by the dialect,
   `reads_whole_table=`, the WRITE line coming and going with the kind, write() rewritten
   through ast, a New-rows write read back from its Hive. Answered: each follows from a
   Settled line (5, 7, 2 and 6) or makes a test of one possible; none adds a public name the
   ticket didn't settle but the opt-out's keyword, which Settled 7 asks for.
4. **A write outside the three refused**: held by `test_a_write_that_cant_be_written_is_
   refused`. Nothing to fix.
5. **CONTEXT.md** holds New-rows write already. Nothing to fix.

Standards (no hard violation):

1. **`call[:-1]` in the Warning's opt-out**: answered: it is the form the other Warnings
   build their opt-out with (`warning_unchecked_partition_filter`), kept so the Warnings
   read alike.
2. **Names**: fixed: `_no_write_to_decide` is `_why_no_write_to_decide`, and `_matched` is
   `_column_match`.
3. **The proposal as a (write, why) tuple**: answered: it is the shape the kind and the seed
   proposals already travel in (`proposed_table_kind`, `_seed_proposal`, `kind_block(*kind)`),
   one way for the three.
4. **Duplicated shapes**: the WRITE set mirrors KIND's and SEED's, and the two
   `_proposed_..._of_write_hive` share a guard. Answered: `_proposal_on` and `_answer_on` are
   shared by KIND and WRITE already, and `_with_blocks_for_its_kind` writes both blocks; what
   is left differs by the words it says, plainer repeated (standards, "Simple over short").
5. **`_seed_line_number` a Middle Man**: answered: it has three callers, and its name says
   its job.
6. **INSERT_INTO's docstring dense, two booleans**: answered: the interface is the ticket's.
7. **`_new_rows_tree`'s two name fallbacks**: fixed: a comment says why each is there.
8. **project.py and decisions.py grew**: answered: a split of the Table reference's lines out
   of decisions.py is a ticket of its own, not this change's.
9. **`from __future__ import annotations` in the tests**: passes; nothing to fix.

### Code review of the merge with ticket 11 (Sonnet, `review-standards` and `review-spec`, on ef960ec2 against 967a189b)

Standards: no hard breach. Settled:

- **Fixed**: `converting._is_final_query` (is it last in its script) and the public
  `is_final_query` (did batch_statements mark it) differed by an underscore and tested
  different things: the private one is `_ends_its_script`.
- **Fixed**: `batch_statements` assigned `query_table` and then overwrote it for a script's
  name: an if/else now. `final_query` is set only on a query that writes a table, so
  `is_final_query` reads the flag alone, its docstring saying why its kind is QUERY.
- **Fixed**: `_tables_to_make`'s double negative reads `not (left out and a Final query's)`.
- **Answered, not changed** (ticket 11's code, settled in its own review): the string-keyed
  forms in written.json's `final_queries` and their `dict[str, object]` hints, the two loops
  over the batches' records, and `LEFT_OUT` and `LEFT_OUT_FORM` sharing a value (a record's
  key and a form's name, each read in one place). Every batch record is a plain dict from
  json, and the standards' "No abstraction to study first" weighs against a class for one.
- **Answered, not changed**: the "named for its script" rule is worked out in
  `batch_statements` and again in the clash refusal, from the same two inputs; sharing it
  means passing it through `_batch_statements`, a change to 11's refusal path for no
  behaviour, and the clash tests hold both.
- **Answered, not changed**: `_keeps_and_other_answers` rebinding `answers` and `tables`,
  `_swap_final_query_lines`' `shown`/`to_show` (renamed so in 11's review) and the `keep`
  refusal naming the table twice, `<table>: keep: <table> is made by no Final query`, which
  is every per-table refusal's `<table>: <answer>:` prefix; changing it changes a message
  both snapshots hold.

Spec: nothing blocking. Settled:

- **Fixed**: ticket 11's Settled 5 now says 12 landed, and what its kind is.
- **Fixed**: `final_query` set on a query that writes no table (above).
- **Left open, for ticket 13 or 14**: the WholeTableReadWarning a Final query's table gives
  on every build, as it has no Partition (proposing one, or saying so in how-to 09); and no
  test yet promotes a Final query's table (History, new_rows, every column its Key) or writes
  one with a folded Staging table through `only_new_rows`. Ticket 14's journeys are where
  they fit.
- **Answered, not changed**: a trailing ALTER, MSCK or TRUNCATE leaves the query no Final
  query, listed as Hive: Settled 1 names only DROPs and SET lines, and 11's review settled
  that rule.
