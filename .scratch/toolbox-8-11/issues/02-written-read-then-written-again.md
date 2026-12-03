# A table written, read, then written again

Type: task
Status: open
Blocked by: -
Size: M

## Question

In one script, convert keeps each table's last write only (`_pieces_of`,
`project.py:4937-4954`). When something reads the table between its writes, the last write
is the state the next run reads, not what the reader saw: the user's staging table becomes
its repopulate from main, and staging and main read each other, which `run_tables` refuses.

## Settled

The map's Q18 and Q13: convert keeps, as the table's logic, the write its readers in the
script saw (the last write before the last read of it, where a write replaces; with INSERT
INTO, the writes stacked up to that read), and notes each later write in the Conversion's
`batch.md` and the table's checklist as "the state the next run reads", not logic. A table no
one reads between its writes keeps today's rule. Tables reading each other across scripts
were not grilled: `in_batch_order` refuses them as today, and changing that is the user's
call, asked before this ticket goes past one script.

## Done when

- The user's shape (map Q13), both staging loads, converts with no loop refused: staging's
  logic is its load, main's reads staging, the snapshot and itself (ticket 01).
- `batch.md` and the checklist name each later write kept as a note, with its Hive.
- **Tests**: through the convert Workflow's journey on the stand-in warehouse
  (`tests/test_batches.py`'s neighbours): written-read-written in one script, both loads;
  one table written twice with no read between keeps today's rule; `in_batch_order`'s "each
  read the other" refusal, still given where the reads really are each other's (it has no
  test today).
