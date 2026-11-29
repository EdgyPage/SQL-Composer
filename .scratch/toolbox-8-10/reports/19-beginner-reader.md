## Beginner-reader report, ticket 19: the stops tickets 15 and 16 left

Read at 15df7ddf with ticket 19's working tree (2026-11-29), on the newest Opus, read-only:
write_decisions' "write", "original" and "partition" paragraphs; the decisions cell's new line
on "replace_partition", "partition" and PARTITIONS; the SEED comment (mart.job_day_facts) and
how-to 09's "seed" bullet and "Seed limits, in full"; mart.budget_overruns' docstring and its
KIND, WRITE and SEED lines; how-to 09's paragraph after the "partition" answer; CHANGES.md's
"To update from 8.9" bullets; the README template's Seed lines. 9 stops: 1 stuck, 2 rereads, 6
moments.

## The stops

1. **How-to 09**, "As its query reads a day typed into it, '2026-09-24', not today, that
   month's Seed copies the Original's last month by dt once you name an Original partitioned
   by dt, and with none loads nothing, saying its write reads no today, ...": one 60-word
   sentence with two cases; "with none" could be no Original or an Original with no
   Partition; "saying" says nothing of who says it, or where; and the month proposed just
   above seems to promise rows (stuck).
2. **mart.budget_overruns**, "Its Seed adds nothing its first write() won't replace" beside
   the TODO "is answered with the values to load: keep {} to load every Partition": the colon
   read as if `{}` were the values to load; and if the Seed adds nothing, why load every
   Partition, and is there an answer for "no Seed"? (reread).
3. **How-to 09**, "a date, that day or later" and "a number as it is, text and dates in
   quotes": is an unquoted 20260924 a date? It isn't (`is_a_day`), and no text said so
   (moment).
4. **How-to 09**, "since its "original" or "partition" answer changed", where only
   "partition" was answered (moment).
5. **The decisions cell**, "Three names alike": "alike" read as "the same" at first (moment).
6. **write_decisions**, "from partitioned_by= in its Table reference, as you write it": by
   hand? And after the table is created? (moment).
7. **write_decisions** (unchanged), "A SEED still as proposed is proposed again, as its
   Original is copied whole", beside a proposed month (moment).
8. **CHANGES.md**, "a logic that raises an error when it's built": made or run? (moment).
9. **The README template**: `{"dt": {"from": "2026-01-01"}}` and `{"dt": "2026-01-01"}` do
   the same now; why both, and which to pick? (moment).

## The three costliest

1. Stop 1: what a month's Seed loads for a write reading a typed-in day, in one overloaded
   sentence.
2. Stop 2: mart.budget_overruns' Seed "adds nothing", yet the TODO says to load every
   Partition.
3. Stop 3: what counts as a date in a single seed limit.

## The earlier stops

From ticket 15's report: "(ticket 15)" and its neighbours, gone; "replace_partition",
"partition" and PARTITIONS, eased (stop 5); "need it be called dt?", gone; what a month's Seed
loads for a write reading a typed day, eased but hard to read (stop 1); "as its Original or
Partition changed", eased (stop 4); "partitioned by no column its Final query gives", gone;
a History table that isn't a Final query's having no "partition", gone (stop 6).

From ticket 16's report: I, eased (stop 2); J, gone (the docstring credits the Upgrade, and
both CHANGES.md and the TODO say how to close it); K, gone; L, gone; M, not read (how-to 34
wasn't in this reading); N, gone (stop 8).

## What ticket 19 changed on it (clear errors only)

- Stop 1: three sentences in place of one: "Its query reads a day typed into it,
  '2026-09-24', not today. So with an Original partitioned by dt, that month's Seed copies the
  Original's last month by dt. With no Original, it loads nothing, and the write step's report
  says "no Seed: its write reads no today": running the write as of each past day would write
  that same day each time, and its first write loads it."
- Stop 2, its colon: the TODO reads "is answered with the values to load, or kept empty to
  load every Partition: then delete this TODO". (The SEED line's reader takes no braces in
  its comment, so `{}` couldn't stay in the TODO anyway; see the ticket's Answer.)
- Stop 3: how-to 09's list says a date is text, "2026-09-01" or "20260901", or a
  `datetime.date`, and that a number such as 20260901 is loaded alone; `is_a_day`'s docstring
  says so too.

Left for the user: stop 2's question, why a table whose Seed adds nothing is a History table
with a Seed at all (Settled 8 keeps its kind); stop 4's "or", as one report line serves both
answers; stops 5 to 9, moments each.
