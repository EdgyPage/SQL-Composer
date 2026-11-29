# A Final query becomes a Saved table

Type: task
Status: open
Blocked by: -
Size: M

## Question

The user, 2026-11-28: "It's often the case that I'm converting mega script of 1k lines of sql
that end in a final slect statement. [...] I have to take the select statment as a New Table."
convert today makes a query a Saved table only when it is a script's one statement: "a query
among other statements writes nothing, and is listed as Hive" (`converting.batch_statements`).
Settled in the map's "Final queries" (rounds 1 to 4, 2026-11-28); CONTEXT.md's **Final query**.

## Settled

1. **Which query**: a script's last query, even when only DROPs of its Staging tables or SET
   lines follow it (round 3, Q16). An earlier query among other statements is still listed as
   Hive, as today.
2. **It becomes a Saved table** (round 1, Q2), named as a query alone is: for the batch when the
   batch is one script, for its file otherwise, `mart_dev.<name>` (round 3, Q13). A name that
   clashes with a table the batch reads or writes is refused by the refusal a query alone
   gets today, one rule for both.
3. **Leaving it out** is a Decision of its table, `{"mart_dev.x": {"keep": False}}`, in the
   convert notebook's decisions cell (round 3, Q14): it takes the Table folder out as
   `remove_table` does, and the batch's index lists the query as Hive again. Not open: a table
   with no answer is kept, so it blocks nothing.
4. **The Staging rules are unchanged**: a Staging table the Final query reads is folded into it,
   or kept a Saved table of its own, as the batch proposes and the user answers today.
5. **Its kind** is proposed by ticket 12 (History, with a New-rows write); until 12 lands, the
   query-alone rule (Rebuilt) proposes it.

## Done when

- A batch of one script of CREATE / INSERT statements ending in a SELECT makes that SELECT a
  Saved table named for the batch; of several scripts, each script's Final query a Saved table
  named for its file. Its Table notebook's Statement gives the same rows, and the compare step
  compares it with its query, as a query alone's is compared.
- A SELECT followed by DROPs of its Staging tables and SET lines is still the Final query; one
  followed by a CREATE or an INSERT is not, and is listed as Hive.
- `{"keep": False}` takes the table out and lists the query as Hive; answering again with
  `True`, or leaving it unanswered, keeps it. write_decisions refuses `keep` for a table that
  isn't a Final query's, saying why.
- **Tests**: through the convert Workflow's journey on its stand-in warehouse (as
  `tests/test_batches.py` and the convert journeys do): the one-script and several-script
  names, the DROP-after rule, the clash refusal, `keep: False` and answering again.
- CONTEXT.md's **Conversion** names the Final query (with **Final query** already added,
  2026-11-28). The decisions cell's comment and `write_decisions`' docstring name `keep`; the
  beginner reader runs in ticket 14.
