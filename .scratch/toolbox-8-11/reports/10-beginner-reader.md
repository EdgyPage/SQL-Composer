# Beginner reader: Toolbox 8.11, ticket 10, "8.11: the Upgrade step and the raise"

Run 2026-12-03 on the newest Opus, over the uncommitted diff against 7fb23112, reading as a
user whose Project is on 8.10 and is about to upgrade. It ran the Upgrade on a scratch copy of
`tests/upgrade_from/8.10/intermediate` and read the real `admin/upgrade_8.11.md`, then deleted
the copy. Advisory only. The last section says what the ticket changed.

## Scope

CHANGES.md's "To update from 8.10"; the README's Update bullet for 8.10 to 8.11; how-to 28's
step 3; `admin/check_project.ipynb`'s new text cell; and each line `to_8_11` writes in the
checklist.

## Stops

1. **CHANGES.md**
   - "the notebook as it was kept in `admin/removed/`" read as one noun phrase: "is kept".
   - "Your tables don't change, nor your Table references' answers", then a comment in each
     Table reference rewritten: a moment's contradiction until "answers" read as Decisions.
   - "fresh copies, in its `fresh/`": the term isn't in CONTEXT.md, and the README explains
     it nowhere else. Can't tell whether I have any, or whether losing them matters.
   - "records the Lineage state as `project.upgrade()`": "recorded by" reads straight off.
2. **README, the 8.11 bullet**
   - "names its new answer, `"newest_version"`" reads as if my WRITE had been changed.
   - The same "fresh copies" stop.
   - One long sentence carrying "writes" across three objects; matches 8.10's style.
   - Missing: the decisions cells' comment, and "nothing to change by hand".
3. **How-to 28**: the new sentence reads cleanly, "twelve" is right; "fresh copies" again;
   it leaves out the WRITE-comment rewrite, which the real checklist lists first.
4. **check_project's text**
   - "(one made by hand, or left behind)": left behind by what?
   - "a fresh copy a convert run left": the same stop.
   - "with the call that adopts it", then "Adopt one made by hand with `project.register`"
     again: two different calls?
5. **admin/upgrade_8.11.md** (real run)
   - "a table created in your Dev Database is named with its admin.drop_table, for you to
     send": against "For you to do: Nothing", did I owe a DROP?
   - "rewrote admin/workflows/convert/convert.ipynb", seven times, with no reason after a
     colon as every other line has: did my step cells survive?
   - "recorded the Lineage state: Lineage state: no change since the last recording.": the
     doubled words.
   - The new WRITE comment's "..., which a VERSION line names under it": what "which" points
     to.
   - FINISHED_FRESH_8_11: "which" could be the copy or the batch.

## What worked

The version is the same everywhere, and the how-to's report matches a real run. "Nothing:
8.11 needs nothing changed by hand" and the `admin/removed/<stamp>/` folder reassured. The
WRITE-comment checklist line is the clearest line of the change, and the WRITE line was kept,
as promised. The `scheduled_runs/` promise is plain. The 8.11 bullet beside 8.10's made the
difference easy to see. change_a_saved_table's new step 1 is readable.

Costliest: "fresh copies" undefined in all four places; the remove line's "for you to send";
the README's "names its new answer".

## What the ticket changed

- CHANGES.md: "each notebook as it was is kept"; "Your tables don't change, and nor does any
  answer in your Table references. Only a comment does"; a fresh copy said in one clause
  (convert wrote it beside each file of the batch's you had changed, for you to compare, and
  nothing reads it); "It needs nothing changed by hand"; "recorded by `project.upgrade()`".
- README: "with nothing for you to change by hand"; split into sentences; the decisions cells'
  comment; "now names `"newest_version"`, an answer it can take; your `WRITE` line is kept";
  the fresh copies said as in CHANGES.
- How-to 28: the WRITE comment named, and the fresh copies said.
- check_project's text: "(one made by hand, or left by a start you gave up), with the call
  that archives it" (register is named once, at the end); "a fresh copy, which convert writes
  into a batch's `fresh/` where you had changed a file it writes, for you to compare".
- The checklist: remove's line says each remover "prints its admin.drop_table Hive, for you
  to send then", when it removes a table; each Workflow notebook's line says what was kept
  and what changed; FINISHED_FRESH_8_11 says "a fresh copy that a batch finished before 8.11
  kept, which nothing reads: since 8.11, finishing a batch archives its fresh copies".
- Left, answered in the ticket: the doubled "Lineage state:" is 8.8's
  `_record_the_lineage_state` line joined to the recorder's own first words, shared by every
  step since 8.8; and the WRITE comment's "which a VERSION line names" is ticket 03's Table
  reference text. Both are follow-ups outside this raise.
