# Beginner reader: ticket 02, a table written, read, then written again

Run 2026-12-03 on the newest Opus, over the working tree against 5fc32189: convert's
docstring, a converted table's checklist note of a later write, and batch.md's line for it.
Advisory only; it edited nothing. Its report, lightly cleaned:

## Stops

1. **batch.md's colon pointed at the wrong write.** "not its logic, which is the write its
   readers saw: `INSERT OVERWRITE ...`" made the Hive look like the write the readers saw;
   it is the later fill. Stuck until it read `_next_run_hive`.
2. **The docstring's next sentence read as about A.** After the new sentence, "Each is named
   <table>_<its database>" read as "each write of A". Reread.
3. **Nothing said whether to do anything.** The checklist note hands over Hive but doesn't
   say whether to run it, schedule it or leave it. Stuck.
4. **"Its original holds the rows that later write left, so a compare with it shows the
   difference."** Needed CONTEXT.md's Original, whose entry says a History table is seeded
   from the original's rows, which raised whether the Seed loads the fill's rows; and "the
   difference" didn't say it is expected. Reread and a lookup.
5. **"A's write is the one B saw" / "after the last such read".** "Such read" refers back to
   B's write. Reread, walking the test's script line by line.
6. **A view counts as "a table B" and as "writes this table again".** The docstring never
   said a CREATE VIEW counts. A moment.
7. **"mart_dev.owner_staging_ops_reports' checklist"**: the apostrophe after a name ending
   in s looked like a typo beside the backticks. A moment.

Smaller: "the state the next run reads" isn't in CONTEXT.md, though clear once the example
is read. The example note it was shown lacked the test's `WHERE h.dt = '2026-09-24'`: it came
from a trial script without one, not from the note dropping it.

Costliest: 1, 3, then 4.

## What was fixed here

- **1**: batch.md now says "the state the next run reads, left out of <table>'s logic, as
  the tables that read it saw the write before it; a note on its checklist. This write's
  Hive: `...`".
- **2, 5, 6**: the docstring says "A's logic is its writes before B's, the rows B saw. Each
  write of A after the last table that reads it, a view among them, is the state the next
  run reads ... Each Saved table is named ...".
- **3, 4**: the checklist note says "nothing runs it for you: each run writes this table from
  its logic alone. The original, your warehouse's table, holds what that later write left,
  so a compare with it shows differences you should expect. That write's Hive: `...`".

## Left for the user

- **7**: the possessive after a name ending in s is `shared.possessive`'s, which
  docs/agents/standards.md makes the one way; batch.md's older lines write `'s` by hand.
- Whether "the state the next run reads" earns a CONTEXT.md entry, or stays plain words, as
  the Newest-version write's entry has "the state the next write reads".
- The Seed of a History table whose script fills it again: it copies the original, which
  holds what the later fill left, not what the load wrote (stop 4's worry; true, and once
  only).
