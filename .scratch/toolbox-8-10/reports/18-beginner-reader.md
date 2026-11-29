## Beginner-reader report, ticket 18: a New-rows write Hive 3 prunes

Read at a1fb1daf with ticket 18's working tree (2026-11-29), on the newest Opus, read-only. It
read `help(INSERT_INTO)`'s only_new_rows=True part and its example; the new refusal of a column
with no `v` (`clauses._check_each_column_matched`), triggered with a column of no type and an
`array<string>`; the WholeTableReadWarning (`refusals.warning_whole_table_read`), triggered
with a Saved table with no Partition; CONTEXT.md's **New-rows write**; how-to 09's section on a
long script ending in a Final query; and CHANGES.md's bullet "How a History table's write adds
its rows". It ran a `partition={...}` case of its own. 11 stops.

## The stops

1. **INSERT_INTO**, "(new_rows.a IS NULL) = (held.a IS NULL)": the Hive below calls the held
   side `job_statuses`, `held` is also the marker column (`TRUE AS held`), and the refusal
   calls it by the table's alias: three names for one side (reread).
2. **INSERT_INTO**, the two `=`: no text says why COALESCE alone isn't enough (a real 0 or ''
   would match a NULL); `v` for a date, a boolean or a decimal not said (reread).
3. **INSERT_INTO**, "where the join isn't made a map join, as it is when the rows held are few
   enough for Hive to keep in memory, and then are read whole but are small": "as it is" and
   "then are read whole" point at different subjects; and what a map join is. The same
   sentence in the Warning, CONTEXT.md, how-to 09 and CHANGES.md cost a reread each (stuck).
4. **INSERT_INTO**, "A row whose partition column is NULL never matches with =, so each write
   adds it again" beside "a Key of every column always holds" and "sending it twice adds
   nothing the second time": they read as contradicting each other, and nothing says what to
   do (reread, still unsure).
5. **INSERT_INTO**, "Hive's <=> would match the same rows": `<=>` unknown (moment).
6. **INSERT_INTO**, "a Dynamic Partitioning Event Operator on dt: check it by sending explain
   ...": where `explain` comes from, and what the Plan looks like with and without it
   (moment).
7. **The refusal**, "For tags, an array, a map or a struct, write ... or leave the column out
   of the table": reads as if tags were all three; out of the Table reference or the real
   table? (reread).
8. **How-to 09**, "and the Warning under the step above says so": the step above shows only
   "Converted job_fails: ...", no Warning (moment).
9. **How-to 09**, "Its write() then matches dt with a plain =": the page shows no Hive after
   the "partition" answer (moment).
10. **CHANGES.md and CONTEXT.md**, "It matches each column with plain =, a NULL with a NULL by
    two of them": "it" and "them" unclear, and "each column" against the docstring's partition
    column with one `=` (reread).
11. **How-to 09**, "one says both are NULL or neither is, and one compares the values": the
    clearest wording of the two `=`, met fourth (moment, which helped).

## The three costliest

1. Stop 3: the map-join sentence, in five texts.
2. Stop 4: a NULL partition value added again, beside "a Key of every column always holds".
3. Stops 1 and 2: `held` as an alias and a column, and no reason given for the `IS NULL` half.

Its three questions: (a) why two `=` and what `v` is: mostly, but not why the IS NULL half is
needed, nor `v` for a date or a boolean; (b) when Hive reads only some Partitions and how to
check: yes, once stop 3 was parsed, though not what a map join is or what a Plan looks like;
(c) a NULL partition value: yes, but not squared with the every-column Key.

## What ticket 18 changed on it (clear errors only)

- Stop 1: INSERT_INTO names the example's own sides, `(new_rows.status IS NULL) =
  (job_statuses.status IS NULL)` and `COALESCE(job_statuses.status, v)`.
- Stop 2: "so a NULL matches only a NULL, never a real '' or 0", and each `v`: '' for text, 0
  for a number, FALSE for True or False, 1970-01-01 for a date or a timestamp.
- Stop 3: in all five texts, "unless it makes the join a map join, which it does when the rows
  held are few enough to keep in memory: those few are then read whole".
- Stop 4: "sending it twice adds nothing the second time (but see a NULL partition value,
  below)"; "leave such rows out with WHERE(is_not_null(...)) where you don't want them. Other
  than those, each row it adds is one of a kind, so a Key of every column holds"; CONTEXT.md
  says a NULL partition value is added again too.
- Stop 5: "Hive's <=>, an = that matches NULL with NULL".
- Stop 7: "For tags, whose type is an array, a map or a struct, write INSERT_INTO(x) without
  only_new_rows=True, which adds every row": the unclear second fix taken out.
- Stop 10: CONTEXT.md and CHANGES.md say "Its Hive matches a partition column with one plain
  =, and each other column with two".

Left for the user: what a map join is (stop 3), which no text defines, as it is Hive's word for
a Plan the user reads; what a Plan with and without the pruning looks like (stop 6), which
ticket 18's Answer gives for a real Hive 3.1 and no text does; "the Warning under the step
above" in how-to 09 (stop 8), older than this ticket; no Hive shown after the "partition"
answer (stop 9); and the order of how-to 09's explanations (stop 11).
