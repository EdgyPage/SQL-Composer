# A Final query becomes a Saved table

Type: task
Status: resolved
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
   query-alone rule (Rebuilt) proposes it. (12 landed on dev with this ticket, 2026-11-28:
   History, its write new_rows, as the Answer's "Its kind" says.)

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

## Answer

Built 2026-11-28, on `claude/t11-final-query-37e96e` off dev at 967a189b, beside ticket 12.

- **Which query** (`converting.batch_statements`): a script's Final query is its last statement
  but SET lines and DROPs (`_is_final_query`, `_ends_its_script` since the merge with 12),
  when the script holds more than that query. It
  keeps the kind `QUERY`, so it is named, compared and proposed as a query alone is, and is
  marked `BatchStatement.final_query`, which ticket 12's proposal can read. Named for the batch
  when the batch is that one script, else for its file (`_named_for_its_script`, shared with
  the query alone's rule). Any other query among other statements is still listed as Hive.
- **Staging tables** (Settled 4): a Staging table it reads folds into it, as into an INSERT
  (`_is_foldable_into` and `_fold_into` take a query). As its script drops a folded table, its
  `conversion/statement.hql`, which the compare step sends for a table with no Original, holds
  its query with each folded table's query in its WITH, tables named as the scripts name them
  (`_write_conversion_folder`); a kept Staging table is read by its name, as at work it is
  there. Without that, the compare read a table the script had dropped.
- **The clash refusal** is the query alone's (`_refuse_a_query_named_like_another`). It says
  "Final query" for one, and names the batch or the file by whether the batch is one script;
  it went by "the query is the only statement", which a Final query never is.
- **Leaving it out**: `{"keep": False}` (`decisions.KEEP`) in the convert notebook's decisions
  cell, for a table a Final query made. `write_decisions` moves its Table folder and Table
  reference to admin/removed/ and marks their registry rows, as remove_table and
  remove_reference do. It moves both, as a Pivot filter's table taken away is moved, so no
  Table reference is left without its table. It takes the table off the batch's `tables`,
  `seeded` and `originals`, and records it under `left_out` in written.json, with where each
  file went. batch.md's two lines for it (under Tables, and its statement's) are swapped for
  its left-out form. Convert keeps both forms in written.json under `final_queries` when it
  writes batch.md, and the record's hash of batch.md follows when batch.md was still as the
  batch wrote it. `True` moves both back and swaps the lines again. Unanswered, the table is
  kept: no open Decision, nothing in check(). write_decisions refuses `keep` for a table no
  Final query made, and one that is neither True nor False.
- **What the spec left open, and why it is built** (the Spec review asked for these to be
  recorded):
  - Converting again leaves a left-out table out (`_tables_to_make`), and the report says so.
    Without it, the convert step's next run would make the table again, undoing the answer.
  - "Answering again with True" after False makes the table again from the files moved to
    admin/removed/. Where those files are gone, the answer forgets the left-out entry and
    says to convert the batch again, which then makes it.
  - While a table is left out, its other answers in the decisions cell are set aside, not
    refused. The DECISIONS check() printed for it still holds them, and it has no Table
    reference to write into.
  - Each leave-out and make-again is in the Admin log, as every action write_decisions takes
    is.
- **Its kind**: built here as Rebuilt, by the query-alone rule, its reason still "it is a query
  alone", until ticket 12 replaced that proposal. Since 12's merge into dev (2026-11-28) it is
  History with a New-rows write and every column its Key, as Settled 5 says: 12's
  `converting.is_final_query` reads `BatchStatement.final_query`, and project.py's own
  `_is_final_querys_write` gave way to it. Its write() is `INSERT_INTO(..., only_new_rows=True)`,
  which, as the table has no Partition, gives the WholeTableReadWarning each time it builds:
  `test_its_statement_gives_the_same_rows_and_is_compared_with_its_query` expects it, and its
  count is named `failures`, as the Example database's executor can't check the every-column
  Key's `fails.fails`.
- **Words**: CONTEXT.md's Conversion names the Final query. `convert`'s and
  `write_decisions`' docstrings, the decisions cell's comment (every Workflow notebook, so the
  Example projects, how-to 29 and the pages are written again) and the clash refusal name it
  and `keep`. The beginner reader runs in ticket 14.
- **Tests**: `tests/test_final_queries.py`, through convert, write_decisions, run_tables and
  compare_batch on the Example database, as `tests/test_batches.py` does. It covers:
  - the one-script and several-script names;
  - DROPs and SETs after the query, and a CREATE or an INSERT after it (listed as Hive);
  - a Staging table folded into it;
  - both clash refusals;
  - its Statement written and compared with its query;
  - `keep` False, True after False, True or no answer, converting again while left out, and
    the moved files gone;
  - both refusals.

  `tests/test_decisions.py`'s list of answer kinds names `keep`. Both snapshots are written
  again from whole-suite runs, on 30.23.0 and 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, on 7a98c752)

Standards: no hard breach. Settled:

- **Fixed**: `_swap_final_query_lines` held a conditional expression inside a subscript. It
  now takes the form shown and the form to show.
- **Fixed**: `_keep_answered` acts, so it is `_write_keeps`. It returns the Admin log's
  entries itself, where `_keep_logged` had picked them out of the report by the words its
  lines start with. `_keeps_set_apart` is now `_keeps_and_other_answers`, for what it
  returns.
- **Fixed**: `len(scripts) > 1 or named_for_files` is worked out once in `batch_statements`.
- **Answered, not changed**:
  - A record type for written.json's entries: every batch record is a plain dict read with
    `.get`, from json, and the standards' "No abstraction to study first" weighs against a
    class for one.
  - The three loops over the batches' records: each reads one key for one job, and sharing
    them would hide which key.
  - Moving the section out of project.py: every batch function lives there today.
  - The glossary: **Final query** has its entry (2026-11-28).

Spec: nothing missing. Settled:

- **Answered, not changed**: `keep` for a query alone is refused, as the glossary's Final
  query comes "after the statements that write the tables it reads". A query alone has
  none, and leaving it out would leave its batch with no table.
- **Recorded above**: the behaviour not named in the spec (converting again, True after
  False, set-aside answers, statement.hql with its folded tables).
- **Answered, not changed**: any DROP after the query, not only a Staging table's, leaves
  it the Final query. A DROP after the last query can't change the rows it gives, and
  telling a Staging table's DROP apart would refuse the scripts the user describes no
  better.
- **Answered, not changed**: check() asks nothing of an unanswered `keep`, which
  `test_keep_true_or_no_answer_keeps_it_and_blocks_nothing` holds.
- **Answered, not changed**: a hand-deleted written.json forgets what was left out. The
  record is the batch's own, and deleting it forgets every answer it holds, as it does today.
