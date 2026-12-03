# A table written, read, then written again

Type: task
Status: resolved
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

## Answer

Built 2026-12-03, on its own branch from dev at 5fc32189, beside tickets 01, 04 and 05. No
version raise: 8.10 stays until ticket 10.

- **The rule** (Q18): `converting.writes_after_their_readers(statements, table)` gives each
  write of a table that comes, in its script, after the last write there of another table
  (a view, a CREATE ... AS, an INSERT, or a query alone, each a kind in `WRITES`) that reads
  it after one of its own writes. Those writes are left out of the table's logic
  (`project._without_next_run_writes`), so `_pieces_of` stacks or replaces only the writes
  its readers saw: INSERT INTOs stacked up to the read, or the last INSERT OVERWRITE before
  it, as today. The kind and write proposals, the Seed's Original, the columns and the
  conversion/ folder are all taken from those writes alone (`logic_order` in
  `_convert_one_table`), so staging's kind is proposed from its load, History for INSERT
  INTO and Rebuilt for INSERT OVERWRITE.
- **Today's rule kept**: a table no write reads between its writes, a read before its first
  write (read as it was), a write's read of its own table (its `reads` never names it), and
  a read in another script, which runs after every write of the table there, split nothing.
- **The notes**: batch.md's line for each later write says "the state the next run reads,
  left out of <table>'s logic, as the tables that read it saw the write before it; a note on
  its checklist. This write's Hive: `...`", its Hive on one line with each table it reads
  named as it is by then in dev (`_next_run_hive`, through `_hive_in_dev`, which
  `_kept_hive` shares). The table's checklist notes it, saying nothing runs it, each run
  writes the table from its logic alone, and a compare with the original shows differences
  to expect, as the original holds what that later write left. convert's docstring says the
  rule, and `docs/main/examples.html` is written again from it.
- **The user's shape** (Q13), both loads: staging's logic is its load from ops.job_owners;
  the snapshot view's is its first CREATE VIEW, reading staging's dev copy and main as it
  was; main's reads staging, the snapshot and itself. Staging's fill from main and the
  snapshot's second CREATE VIEW are the notes. Staging and main no longer read each other.
- **Stopped at convert's output** (instruction 5): main reads itself, which `run_tables`
  refuses until ticket 01 lands, so the journeys check the files, batch.md, the checklists,
  the Table references' proposals and each table's reads, not `run_tables`. "Converts with
  no loop refused" holds for convert; `run_tables` taking it is ticket 01's to show once both
  are merged.
- **Across scripts** nothing changes: `in_batch_order` refuses "x and y each read the other,
  so neither can be written first" as before; the test it lacked now asserts the message and
  that nothing is written.
- **Left out, for the user or ticket 03**:
  - A CREATE TABLE of main at the top of the script, before the snapshot view, makes the
    view read main's dev copy (`names_by_then` counts a CREATE), so the snapshot and main
    read each other in dev and both are skipped, each "reads ..., which has no Table
    reference". Q13's shape has no such CREATE, and ticket 03's fold of the view into main
    (Q27) ends the pair; until then, a script with one converts the two tables only without
    that CREATE.
  - Two older quirks this hit, not changed: tables convert in the order of their first
    statement, a CREATE included, so a CREATE at a script's top can put a table before what
    its write reads (the "no Table reference" skip above, for any two tables); and a CREATE's
    reads, which it holds only to be ordered, are described as tables read as they were,
    adding Table references for tables nothing reads.
  - A table read between its writes in one script and also read in another: the other
    script's reader saw the last write, but reads the logic, the write the first script's
    reader saw. Not grilled; "across scripts" stays the user's call.
- **Tests**: `tests/test_written_read_written.py`, through `project.convert` on the stand-in
  warehouse (the Example database, with a StandIn answering DESCRIBE of the three originals):
  the user's shape with each load (reads and proposals), batch.md's lines and the checklist
  note with their Hive, only the tables read as they were described; INSERT INTOs stacked up
  to the read with the write after it a note; a self-read splitting nothing; written twice
  with no read between, and with a read before the first write, keeping today's rule; a read
  in another script splitting nothing; and the across-scripts refusal. Both snapshots
  written again from whole-suite runs, at the pin and at 30.34.0 (a `pip install --target`
  copy on PYTHONPATH).

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 5fc32189)

Standards: no hard breach. Settled:

- **Fixed**: `_next_run_hive` repeated `_kept_hive`'s first two lines: both call
  `_hive_in_dev`.
- **Fixed**: `writes_for_the_next_run` named the purpose, not what they are:
  `writes_after_their_readers`, beside `readers_after`; `later` is `after_readers` and
  `next_run_writes`.
- **Fixed**: the checklist note's one long sentence is three; the docstring names tables A
  and B.
- **Answered, not changed**: "the state the next run reads" is plain words, not a new domain
  term, as CONTEXT.md's Newest-version write already says "the state the next write reads";
  the phrase is the user's (Q18).

Spec: nothing missing. Settled:

- **Fixed**: the stacking half of Q18 had no test: INSERT INTOs stacked up to the read, the
  write after it a note. A self-read followed by a later write, splitting nothing, has one
  too, and the docstring says `reads` never names the table written.
- **Fixed**: the docstring said "None" for an empty list.
- **Recorded above**: `run_tables` taking the result is ticket 01's.
- **Answered, not changed**: a query alone read between a table's writes splits them: it is
  a table of its own, named for the batch, and its readers' rule is the same.
  `writes_after_their_readers` is public within `converting.py` as its neighbours are, never
  exported. The compare note's claim follows from what the original holds after the script.

### Beginner reader (newest Opus)

Its report: [reports/02-beginner-reader.md](../reports/02-beginner-reader.md), 7 stops.
Fixed here what was clearly wrong: batch.md's colon pointing at the wrong write, the
docstring's "Each" and "such read", and the checklist note now saying nothing runs the
later write and the compare's differences are expected. Left for the user: the possessive
after a name ending in s (`shared.possessive`'s); whether "the state the next run reads"
earns a CONTEXT.md entry; and that a History table's Seed copies what the later fill left.
