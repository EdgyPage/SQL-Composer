## Beginner-reader report, ticket 15: a Partition picked for a Final query's table

Read at 6f6675fb with ticket 15's working tree (2026-11-29), on the newest Opus, read-only: the
decisions cell's comment; write_decisions' "partition" paragraph and its refusals; the
refusal and report texts of `_unmatched_partition`, `_partition_columns_problems`,
`_partition_written_line`, `_partition_proposed` and `_write_seed_proposed_again`, and
`PARTITION_PROPOSED`; how-to 09's "A long script ending in a Final query" and its "Check it
worked" bullet; Copilot file 13's P15 and R13; CHANGES.md's two 8.10 bullets. 27 stops.

## The three costliest

1. **How "partition" and "original" go together** (stuck): the how-to's "At work" Original,
   ops_reports.job_fails, has no Partition, then the page says to answer "partition"; with
   both, the column-order check refuses "original". None beside a dt-partitioned Original is
   refused too, though the page offered None. No text said which pairs work. And, from the
   code: the order check ran only with "original" in the same cell, so a Partition answered
   later, after an Original was recorded, wasn't checked against the order its Seed copies by.
2. **"The Warning goes", but does the whole read?** (stuck): the texts say the Warning ends,
   then that whether Hive reads less is for its Plan to say, and the how-to shows no Hive
   after the answer.
3. **No `"partition": "proposed"`** (dead end): "key", "kind" and "write" accept "proposed",
   and "Check it worked" said "picked or accepted"; "proposed" was read as a column, and the
   refusal said to add a column called proposed to the SELECT.

It also checked the code: admin/sent.csv only grows, so after admin.drop_table the "created
in dev" refusal would stay, though it says to drop the table, then answer. The older "name"
and "pivot_filters" refusals give the same advice.

## The other stops, by text

- **The decisions cell**: "before it is created in dev", a time or an order? (reread);
  "partitioned so" (reread); "replace_partition", "partition", PARTITIONS and Partition side by
  side (moment); whether "partition" works under "all_tables" (moment).
- **write_decisions' docstring**: "(ticket 15)" means nothing to a user, as "(ticket 12)" and
  "(ticket 13)" nearby (moment); "partitions it: any column the Final query gives, as its
  Table reference lists them, one you added to its logic and its columns too" (reread twice);
  "where Hive keeps one" (reread); a date column "of a table its write reads": need it be
  called dt? (stuck briefly); "made", and "the order check" (reread); "its columns kept in
  their order": which order? (moment); "one that names no column", which reads as refusing
  None (reread); the 17-line "Nothing is written if" sentence (reread).
- **The refusals and reports**: "partitioned as the script it was converted from makes it",
  for a table new_table made or add_references wrote (reread); "is every column" after a list
  (moment); "as admin/sent.csv records", "then answer it", and whether a drop clears it
  (reread); "partitioned by no column its Final query gives": unpartitioned, or by others?
  (moment); "as its Original or Partition changed", where no Original was named (moment).
- **How-to 09**: "Three answers are a Final query's own", with "write", not one, listed between
  them (moment); the "At work" cell with "Answer partition" (costliest 1); "the query's
  SELECT": the .hql or the logic? (moment); "the Warning under the step above", a code block,
  not a Workflow step (reread); "answered in place of the decisions cell" (reread); "seed:
  proposed again": what was it before, and what does a month's Seed of a write reading a typed
  day load? (stuck briefly); no Hive after the answer (costliest 2); "None for none" beside the
  order rule (costliest 1); "picked or accepted" (costliest 3).
- **Copilot file 13, R13**: no "before it is created in dev", "a column the query gives" or
  the order rule (moment).
- **CHANGES.md**: "before it is created in dev"; "so its column order matches": whose?
  (moment); a History table that isn't a Final query's can't use the answer (reread).

## What ticket 15 changed on it (clear errors only)

- Costliest 1: the order check now reads an Original named before as well, where only
  "partition" is answered (`_originals_to_check`), so the Seed's copy by place is always
  checked; the refusal says so, and its fix names answering "partition" with the Original's
  Partition, or None. How-to 09's last paragraph and write_decisions' docstring say to pick
  the Partition the Original has, or none where it has none, and why.
- Costliest 3: `"partition": "proposed"` accepts a proposed Partition, as if typed; refused,
  saying so, where none is proposed. The decisions cell, write_decisions, the how-to and
  CHANGES.md name it.
- The drop: the check asks the warehouse, by DESCRIBE through the given query, whether the
  dev table is still there (`_is_created_in_dev`), so a dropped table takes the answer; the
  refusal says "drop it with admin.drop_table first, then answer "partition" again, and the
  step that creates it creates it partitioned".
- The decisions cell: "answer it before the table is created in dev, as Hive can't partition
  it again"; "An Original partitioned on columns its query gives proposes them".
- write_decisions: "the write warns"; "Any column the Final query gives may be one, as its
  Table reference lists them, including one you add to its logic's SELECT and to its Table
  reference's columns"; "as Hive lists a partition column after the others"; "the columns
  left as they are, a partition column still last"; the "Nothing is written if" list says
  what a refused answer is ("no column's name, list of them, None or "proposed"").
- The refusals: "is every column" is "are every column"; a table no Final query made "keeps
  the Partitions its Table reference's partitioned_by= names".
- How-to 09: "write" listed last, as "not a Final query's own".
- Copilot file 13, R13: "before it is created".
- CHANGES.md: "so the dev table's columns come in the Original's order".

Left for the user: costliest 2 (whether the held side reads less once partitioned, ticket
17's research; the how-to shows no Hive after the answer); "partition" under "all_tables"
(refused, as each table's Partition is its own); "(ticket 15)" in the docstring, as its
neighbours; "replace_partition" beside "partition"; a date column of a table its write reads
(ticket 05's rule, which reads any of their partition columns of dates); what a month's Seed
loads for a write reading a typed day; "as its Original or Partition changed"; "partitioned by
no column its Final query gives"; and a non-Final-query History table having no "partition"
answer (its partitioned_by= is its own to change by hand, or its script's).
