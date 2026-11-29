# Final queries' wording, and two change notes

Type: task
Status: resolved
Blocked by: -
Size: S

## Question

Ticket 14's beginner reader ([reports/14-beginner-reader.md](../reports/14-beginner-reader.md))
left stops for the user, and the drift review of the push to b13bb10b noted two lines
CHANGES.md lacks. The user, 2026-11-29, took each recommendation (Q3a, Q5, Q6), and declined
Q4: "no, there may be some business logic I can't infer from perfect case scenarios. assume
the weirdness is intentional design."

## Settled

1. **INSERT_INTO's pruning claim** (stop 6, Q3a): its docstring says only what is certain: with
   `partition={...}` the held side reads that Partition; with a dynamic Partition, whether Hive
   reads only the Partitions the rows land in is the Plan's to say, so it says to check the
   Plan (Toolbox's own explain). Ticket 17 researches whether Hive 3 on Tez prunes there.
2. **Wording only, no behaviour** (Q5):
   - the decisions cell's comment (stops 1 to 4): the participle phrase on new_rows, where
     "lists that query as Hive" lists it (batch.md), "None, none" said in words, and
     all_tables taking `"write"`; every Workflow notebook written again by its tool;
   - INSERT_INTO's docstring: `TRUE AS held` and the WHERE named as what leaves held rows out
     (stop 7); the old "a day of failed runs" sentence made true of its high-alerts example
     (stop 8);
   - write_decisions' `keep` paragraph (stop 9): that the step runs once, after "keep": True;
   - the `original` refusal (stop 10): no "has no Original" against the glossary's Original;
     say the table is compared with what its script writes;
   - mart.budget_overruns' Table reference (stops 18 to 20): "answered, proposed history" read
     as one state (answered, accepting what was proposed); its SEED note not naming
     project.upgrade() for a table new_table made, and saying what to write for a region
     Partition; a sentence on why a table each write rewrites a region's Partition of is
     History. Its kind is left as it is.
3. **CHANGES.md's 8.10** (Q6): the `reads_whole_table=True` opt-out of the WholeTableReadWarning,
   and that the Upgrade leaves a History table's write open where its write() replaces the
   whole table, as well as where its logic stops.
4. **Not changed** (Q4, declined): the New-rows write's `SELECT DISTINCT` stays even over a
   GROUP BY; a query's odd shape is taken as meant.

## Done when

- Each text above reads as Settled; the generated notebooks, pages, how-tos and snapshots
  written again by their tools; `tests/` hold any refusal text changed.
- The beginner reader runs over the changed texts, its report linked here.

## Answer

Built 2026-11-29, on dev at 6882dd2e. Wording only: no answer, Hive or refusal changes what
it does, but for the answered KIND and WRITE comment below.

- **INSERT_INTO's pruning claim** (Settled 1): its docstring says the held side reads the
  Partition `partition={...}` names, "as its WHERE says"; without one, "whether Hive reads only
  the Partitions the new rows land in, from the = on dt, or the whole table, is for its Plan to
  say", checked with `run_query(explain(statement(...)), query)`. The beginner reader found
  three texts still promising it (its stop A, the costliest), so they say the same now: the
  WholeTableReadWarning's fix, CONTEXT.md's **New-rows write**, how-to 09's paragraph,
  CHANGES.md's bullet and `tests/test_new_rows_write.py`'s docstring. Ticket 17 researches it.
- **The decisions cell's comment** (Settled 2, stops 1 to 4): "new_rows" said in two
  sentences, the row left out and the answer rewriting write() "to call INSERT_INTO with
  only_new_rows=True" (no `...`, which an Upgrade reads as a cell to write in); "the batch's
  batch.md lists that query as Hive instead"; `"original": None takes away the one you named`;
  and "write" "under "all_tables" each table's, as "kind" does". Every Workflow notebook, how-to
  29, the Example projects and the pages written again by their tools.
- **INSERT_INTO's docstring** (stops 7, 8): TRUE AS held and the WHERE named as what keeps the
  new rows alone; the high-alerts example's sentence now says what it does, "the runs to review
  of 2026-09-24 get each run with a high alert that day added, each run once, as
  SELECT_DISTINCT keeps it; its Key, run_id, is checked as above".
- **write_decisions' "keep" paragraph** (stop 9): its other answers are set aside, not
  written: "run the convert notebook's step that writes the answers once with "keep": True,
  which makes the table again, then once more, which writes them". That is what the code does
  (`_final_queries_set_aside` sets aside every table left out when the step starts).
- **The "original" refusal** (stop 10): "{table} is made by no Final query, and only a Final
  query's table takes an Original you name: any other table is compared with the table its
  statement writes, or, for a query alone, with its query's rows, so take "original" out of its
  answer". `test_an_original_for_a_table_no_final_query_made_is_refused` holds it, and that it
  never says "has no Original".
- **mart.budget_overruns' Table reference** (stops 18 to 20):
  - "answered, proposed history" is one state now. The comment is the Toolbox's own
    (`decisions._answered_comment`), the same for every answered KIND and WRITE line: `answered,
    accepting the proposed history: ...` where the answer is what was proposed, `answered, in
    place of the proposed history: ...` where it isn't, `answered, nothing proposed: ...` as
    before. Its line is written by the Upgrade (`kind_block(..., answered=True)`), and the
    straight-upgrade test compares it with the Example project, so a hand-edit of that one file
    could not hold. KIND_LINE and WRITE_LINE still read the older "answered, proposed X".
    How-to 34's "What each line says" explains the three.
  - Its SEED's reason (`upgrades.SEED_ASKED_WHY_8_10`): "the Upgrade to 8.10 added this SEED,
    reading no Partitions, so nothing says which partition column, if any, holds dates, as the
    months form needs; a partition column of other values, such as a region, is answered with
    the values to load, or every Partition". It names the Upgrade, not project.upgrade(), and
    reads after check()'s and the checklist's "nothing proposed, as".
  - Its docstring says why it is History: "each INSERT OVERWRITE its write() gives replaces one
    region's Partition and keeps the other regions', so a write() of one region alone, with
    REGIONS naming only it, leaves the others' rows as they were". Its kind is kept.
    `tests/test_upgrades.py`'s GAINED_BY_HAND names the file for 8.10, as this sentence is
    hand-written; the 8.10 Upgrade tests still check its KIND, WRITE and SEED lines.
- **CHANGES.md's 8.10** (Settled 3): `reads_whole_table=True` named as the Warning's opt-out,
  and the Upgrade leaving a History table's write open "for a logic that stops, or a `write()`
  that replaces the whole table though its kind says History". Two of the beginner reader's
  stops on its bullets fixed too (N, O below).
- **Not changed** (Settled 4): the New-rows write's `SELECT DISTINCT`, over a GROUP BY too.
- **Tests**: `test_final_queries.py` (the refusal), `test_decisions.py` (accepting, then
  answering in place of the proposal), `test_upgrades.py` and `test_write_decision.py` (the
  answered forms, the SEED's reason). Both snapshots written again from whole-suite runs, at
  the pin and at sqlglot 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 6882dd2e)

Standards: no hard breach. Settled:

- **Fixed**: CONTEXT.md's **New-rows write** claimed the pruning INSERT_INTO no longer
  claims (with the Warning's fix, as the beginner reader found).
- **Fixed**: the SEED's reason ("asked it", "one of other values"), the "original" refusal's
  list of three that is two, and the "keep" paragraph's "its next run, once".
- **Fixed**: decisions.py's comment says the regexes still read the older form.
- **Answered, not changed**: `kind_block` and `write_block` each write the accepted form with
  the same f-string, as each wrote the old one; a shared helper's name couldn't say both jobs
  ("Simple over short"). `ANSWERED_KIND`, `ACCEPTING` and `IN_PLACE_OF` joined by
  concatenation are the shape ANSWERED_KIND had, and the tests hold each form.

Spec: nothing missing. Settled:

- **Fixed**: the "keep" paragraph (above).
- **Answered, not changed**: the answered comment's wider reach, every KIND and WRITE answer
  and mart.job_notes' and mart.job_day_facts' lines, and its "in place of" branch: Settled 2
  asks the comment to read as one state, and the comment is written by the Toolbox, not by
  hand, so the one way to that is the Toolbox's; an answer that isn't the proposal needs a form
  of its own, or it would read "accepting". No Project outside dev holds a KIND line yet (8.10
  isn't exported), and the old form still reads.
- **Answered**: "a region written alone" holds: REGIONS names the Partitions write() writes,
  one INSERT OVERWRITE each, as `tools/example_project_sources/intermediate/tables/
  mart__budget_overruns.py` shows; the sentence now names REGIONS.

### Beginner reader (newest Opus)

Its report: [reports/16-beginner-reader.md](../reports/16-beginner-reader.md), 15 stops; of
ticket 14's, 1 to 4, 6 to 8, 10 and 18 are gone. Fixed here only what was clearly wrong: A to H,
the first half of I, J's clause, N's first half and O (the report's last section says how).
Left for the user:

- I: what a region-partitioned History table's Seed loads that its first write() won't
  replace (mart.budget_overruns writes every region each time);
- J: the docstring's "project.new_table wrote this file" beside the Upgrade's SEED; closing a
  TODO whose value is already `{}`;
- K: its KIND reason "replaces one Partition" and its WRITE reason "replaces each Partition it
  writes", both the Toolbox's proposals;
- L: the SEED comment's "that value or later" for a value that isn't a date;
- M: "proposed" in every state of a KIND line's comment;
- N: CHANGES.md's "as for a logic that stops".
