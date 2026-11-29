# A Final query's Original, named by the user

Type: task
Status: open
Blocked by: 11, 12
Size: M

## Question

A Final query's rows are stored outside its script, in a table the warehouse holds already,
which no statement of the script names, so its Saved table has no Original to be seeded from
or compared with. Settled in the map's "Final queries" (round 1, Q4; round 3, Q15); CONTEXT.md's
**Original**.

## Settled

1. **A Decision of the Final query's table**, `"original": "ops.job_history"`, in the convert
   notebook's decisions cell: optional, so it blocks nothing; none is proposed.
2. **Checked when answered**: the step reads its DESCRIBE and refuses a table that doesn't exist
   or whose columns differ from the Final query's, naming each difference.
3. **What it changes**: the Seed copies it, within the table's Seed limit, in place of running
   the write as of each past day (ticket 05's rule for a table with no Original); the compare
   step compares the dev table with it, as with any Original. Answered before the Seed runs.
   A prod copy's original is its dev copy's, as today.

## Done when

- Answering `original` writes it into the Table reference; the Seed copies from it and the
  compare reads it. Answering again changes it; no answer keeps today's Seed and compare.
- The refusals for a missing table and for differing columns, each naming what differs.
- **Tests**: the convert journey on the stand-in warehouse: a Final query with an Original
  seeded and compared, one without, and each refusal.
- The decisions cell's comment and `write_decisions`' docstring name `original`.

## Answer

Built 2026-11-28, on dev at a816a4fd, after tickets 11 and 12 merged.

- **The answer**: `{"mart_dev.fails": {"original": "ops.job_history"}}` in the convert
  notebook's decisions cell (`decisions.ORIGINAL`), for a table a Final query made; `None`
  takes a named Original away. Optional and never proposed: no line of the Table reference is
  open for it, check() asks nothing, and a table with no answer is compared with its query, as
  ticket 11 left it.
- **Where it is written**: into the batch's record, written.json's `originals`, the one place
  every Original is kept, which the Seed (`seeding.source_to_copy`), the compare step
  (`compare_batch`, `_compare_one`), its dry run (`queries_alone_as_sent`), check()'s Seed
  checks and a prod copy's Seed (its dev copy's Original, as today) already read. Done-when's
  "writes it into the Table reference" is met by the record, not a new line: a second record
  of the Original would be a second way to the same job, and every reader would need to learn
  it. The Table reference names the Original all the same where its SEED is still the
  proposal (below).
- **Checked when answered** (Settled 2), before anything is written: the Original's DESCRIBE,
  through the step's query, sent by `_check_originals`. A DESCRIBE that fails, and columns
  that differ, are refused in one refusal that names each difference, by table: a column the
  Original lacks, one it has that the Final query doesn't give, a type of another family
  (bigint and string; bigint and int are both numbers, so no difference; types with no family,
  such as array<string>, by name), and, with the same columns, another order, as the Seed's
  `SELECT *` copies by place. A column whose type was guessed, still open, is no difference.
  A table no Final query made, and an answer that is no `database.table` name nor None, are
  refused with the decisions cell's other mismatches ("matches no Decision").
- **What it changes** (Settled 3): with the record naming it, the Seed copies it, `INSERT
  OVERWRITE TABLE mart_dev.fails SELECT * FROM ops.job_history`, in place of running the
  write as of each past day, and the compare step compares the dev table with it on every row,
  as the table has no Partition. A SEED line still as proposed (made, `# proposed`, not
  answered) is proposed again from the Original, `SEED = {}  # proposed: no Partitions: its
  Seed copies every row of ops.job_history`, or, answered None, back to the one month with no
  Original; an answered SEED is kept. The report says its Seed copies it "while the table
  holds no rows": an Original answered after the Seed ran leaves the rows the Seed wrote.
- **Kept, as an answer is**: converting the batch again keeps the answered Original
  (`_BatchFiles.originals_answered`, `_batch_original`), and proposes the SEED from it; a
  `"keep": False` that leaves the table out keeps it with the left-out record, and
  `"keep": True` brings it back. Each answer that changes the record is in the Admin log.
- **Words**: write_decisions' docstring and the decisions cell's comment (every Workflow
  notebook, so the Example projects, how-to 29 and the pages are written again by their
  tools) name `original`. CONTEXT.md's **Original** already says a Final query's may be named
  by the user. The beginner reader runs in ticket 14.
- **Tests**: the convert journey on the stand-in warehouse
  (`tests/journeys/test_workflow_journeys.py`):
  `test_a_final_query_with_its_original_is_seeded_from_it_and_compared_with_it` (the Seed's
  copy holding an earlier run's row, the New-rows write adding none of today's again,
  compare.md against the Original, the SEED proposed again) and
  `test_a_final_query_with_no_original_is_compared_with_its_query`.
  `tests/test_final_queries.py`, on the same stand-in, through convert and write_decisions:
  the answer recorded and read by the Seed's `source_to_copy`; answering again and None;
  converting again; keep False then True; an answered SEED kept; and the refusals, a missing
  table, differing columns (an extra column and a type), another order, a lacking column, a
  table no Final query made, and an answer that is no table's name. `tests/test_decisions.py`'s
  answer list names `original`.
- **For ticket 14, and the Warning left open**: a Final query's table has no Partition, so
  its New-rows write reads the whole table each build and gives the WholeTableReadWarning, and
  its Seed copies the Original whole, as the SEED's limit has no Partition to limit. Where the
  Original is partitioned by a column the Final query gives, such as dt, partitioning the dev
  table by it would end both: the Warning, and the Seed's copy of every year the Original
  holds. Nothing here proposes it; how-to 09's section may say so. The checks read the
  Original's DESCRIBE, not its Partitions, so a partitioned Original with the same columns is
  accepted today.
