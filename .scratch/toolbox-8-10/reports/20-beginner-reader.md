## Beginner-reader report, ticket 20: what W12 found

Read at 1779a446 with ticket 20's working tree (2026-11-29), on the newest Opus, read-only: the
README's convert bullets (the Final query bullet), how-to 09's "A long script ending in a Final
query" with step 8 and the Script tag lines, the new refusal lines in project.py,
`need_saved_table` and `_location_answered` in tables.py, write_decisions' docstring, and
CHANGES.md's two 8.10 bullets. 21 stops: 8 moments, 10 rereads, 3 stuck.

## The stops

**README** (`docs/clean-branch-readme.md`)

1. "an Original partitioned so proposes it, and "proposed" accepts it, in the same cell or
   after": "so" means "on a column the query gives"; "the same cell" as what? (reread)
2. "None of the three is open": counting back to keep, original, partition; "open" is jargon
   (moment).

**How-to 09**

3. "as when a query gives a row for each event of a job's day": would this page's own query,
   with its GROUP BY, be refused? No refused query is shown (reread).
4. "here `equals(r.dt, "2026-09-24")`": the page showed this table's Hive, never its logic's
   Python (reread).
5. "`last_n_days(r.dt, 1)` reads the day before the day it is written": does yesterday match
   what the script did at work, and does `last_n_days(r.dt, 3)` give `BETWEEN '2026-09-22' AND
   '2026-09-24'`? "The cell's import": which line? (reread)
6. "put a Script tag in the script in place of the day, '<PARM="RUN_DAY"/>'": the quotes
   contradict the bare tag of step 2's script, `a.dt = <PARM="RUN_DAY"/>` (stuck).
7. "beside "original" in the same cell or after it": "after" first read as after the key in
   the dict (reread).
8. Once the day moves, does "no Seed: its write reads no today" go away, and does the compare
   still match the Original? (moment)

**Refusal lines**

9. The header "each an answer that matches no Decision" above `write: "append"`, which is a
   valid answer (reread).
10. "nothing in it makes its rows one for each job_id, team and dt, its Key": what makes rows
    one for each? No way out when the rows are known not to repeat; does "new_rows" drop
    identical rows the original kept? (stuck)
11. "is created in dev already, so none is proposed: Hive can't partition a table again in
    place": no fix, unlike its siblings (reread).
12. "ops.job_history_whole, its Original, has no Partition: ... or leave "partition" out"
    (moment).
13. "is answered already, and an answer is kept over any proposal" (moment).

**Location refusal** (tables.py)

14. "then run its step that writes each answer in, which writes none of the cell's answers
    while it refuses one of them": indirect; what was needed is "your location wasn't written:
    mend the other answer first" (reread, close to stuck).
15. The why's "A Table reference with no location= is a table someone else owns", of the
    reader's own converted table (moment).
16. "its step that writes each answer in": step 7, or "Run the rest"? (moment)

**write_decisions' docstring**

17. "save every row it gives": "it" is write() or the answer? (moment)
18. "the one an "original" in the same answer proposes too, refused, saying why, where it
    proposes none": a garden path (reread).
19. ""replace_partition" for a table with no Partition, with the one a "partition" or
    "original" beside it gives": understood only from the code (stuck).

**CHANGES.md**

20. "a "replace_partition" beside the "partition" or "original" that gives the Partition is
    accepted" (reread).
21. "A day typed into the script stays as typed, each write reading it again" (moment).

## The three costliest

1. The append refusal's Key line: no query shape that satisfies it, no way out for rows known
   not to repeat, and no word on what "new_rows" leaves out.
2. The Script tag's quotes in how-to 09, against the bare tag of step 2's script.
3. The location refusal's "which writes none of the cell's answers while it refuses one of
   them".

## What ticket 20 fixed of it

Only what was clearly wrong: 6 (the tag written bare, quotes and all, as step 2's daily.hql
has it); 10 (the refusal names a GROUP BY or a DISTINCT, and the way out: unproven_key=True in
write() by hand, then answer again); 14 (now "If that step refused another answer, it wrote
none of the cell's answers, your location too: mend that answer first"); 11 (it says to drop
the table with admin.drop_table first); 3 (this page's GROUP BY query isn't refused, one row
per event is); 5 (the `from sqlglot_composer import ...` line, and "pick the one that reads the
days the script read on the day it ran at work"); 7 ("in the same cell or in an earlier run of
the step"); 1 and 2 (the README names the column and the three answers); 17, 18 and 19
(write_decisions' sentences rewritten); 20 (CHANGES.md: "answered with the ... that gives the
table its Partition, in the same cell"). Left for the user: 8, 9, 12, 13, 15, 16, 21.
