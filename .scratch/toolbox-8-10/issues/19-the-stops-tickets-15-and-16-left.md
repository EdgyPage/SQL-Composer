# The stops tickets 15 and 16 left

Type: task
Status: open
Blocked by: 18
Size: S

## Question

Tickets 15 and 16's beginner readers ([reports/15-beginner-reader.md](../reports/15-beginner-reader.md),
[reports/16-beginner-reader.md](../reports/16-beginner-reader.md)) left stops for the user. The
user, 2026-11-29, took each recommendation ("All as you said", Q3 to Q15). Blocked by 18 only
as both write the same texts and snapshots.

## Settled

From ticket 15's report:

1. **`"partition"` under `"all_tables"`** (Q3): stays refused; each table's Partition is its own.
2. **"(ticket 12)", "(ticket 13)", "(ticket 15)"** (Q4): taken out of write_decisions'
   docstring, and out of any other text a user reads.
3. **"replace_partition", "partition" and PARTITIONS** (Q5): names kept; one line in the
   decisions cell's comment says which is which.
4. **The SEED proposed from a date column of a table its write reads** (Q6): the rule kept;
   the texts say "a partition column holding dates, whatever its name".
5. **What a month's Seed loads for a Final query reading a typed-in day** (Q7): find out what
   the code does, with an Original and without one, and say it in one sentence of how-to 09.
6. **Two refusals** (Q8): "as its Original or Partition changed" reads "since its "original"
   or "partition" answer changed"; "partitioned by no column its Final query gives" reads
   "partitioned only by columns its Final query doesn't give".
7. **A History table that isn't a Final query's** (Q9): has no "partition" answer, as its
   Partition comes from its script; one clause of write_decisions' docstring says so.

From ticket 16's report:

8. **mart.budget_overruns' Seed** (Q10, stop I): its kind stays History; its docstring says
   its Seed adds nothing its first write() won't replace, as REGIONS names every region.
9. **Its docstring and SEED TODO** (Q11, stop J): the docstring adds that the Upgrade to 8.10
   added its SEED; the TODO says "keep {} to load every Partition, then delete this TODO".
10. **KIND and WRITE reasons** (Q12, stop K): both proposals say "replaces each Partition it
    writes" (the Toolbox's proposal texts, so every file they're written in is written again).
11. **The SEED comment** (Q13, stop L): "a date: that day or later; any other value: that value
    alone", where it said "that value or later".
12. **"proposed" in every KIND line state** (Q14, stop M): left as it is.
13. **CHANGES.md's "as for a logic that stops"** (Q15, stop N): "a logic that raises an error
    when it's built".

## Done when

- Each text reads as Settled; tests hold any refusal or proposal text changed; the generated
  notebooks, how-tos, pages, Example projects (and their sources in
  `tools/example_project_sources/`) and both snapshots written again by their tools; the
  Upgrade tests' frozen comparisons still pass.
- The code-review skill, and the beginner reader over the changed texts, its report linked
  here.
