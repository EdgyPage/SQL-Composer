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
