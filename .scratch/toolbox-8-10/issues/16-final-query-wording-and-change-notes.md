# Final queries' wording, and two change notes

Type: task
Status: open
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
