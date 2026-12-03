# Beginner reader: ticket 05, the change_a_saved_table notebook

Run 2026-12-03 on the newest Opus (`beginner-reader`), over the notebook's changed text at
9e722aa9 (the starter Example project's `admin/workflows/change_a_saved_table/` notebook, whose
text comes from `sqlglot_composer/workflows.py`), the `run_workflow` docstring's last paragraph
and the `unchecked_hive` docstring. It walked the move's two halves with `show_hive` on a stand-in
query. Edited nothing. 11 stops. Paths below are relative to the repo.

## Stops

1. **Terms, "Session setting": "a `SET` line sent before a Statement, which it needs to run."**
   Step 1 never uses it; it only makes sense at step 3. A moment.
2. **Step 1's Goal: "... or a list of steps".** "Step" in the Terms is each numbered heading, so
   "a list of steps" reads as the notebook's steps 1 to 3. "Unchecked statement" isn't in Terms,
   though steps 1 to 3 and the Self-check use it, and Step 1's Action explains it only after the
   Goal used it. A reread.
3. **Step 1's Action: "A change of several steps, such as `admin.move_to_own_folder`'s two,
   gives a list, which `change` may hold as it is."** The notebook never shows the move's call
   or that it needs `query=`; "as it is" is unclear; nothing at step 1 says the move is a
   two-round trip through steps 1 to 3. Stuck until step 3 and `help(admin.move_to_own_folder)`.
4. **Step 1's Action: "the Hive of one command".** What if the change is two commands? The
   `unchecked_hive` docstring says several `unchecked_hive(...)`; the notebook doesn't say they
   go in a list. A reread.
5. **Step 1's code comment `# or another: help(admin); unchecked_hive(...)`.** The semicolon
   reads as Python. `unchecked_hive` sits on an import line commented "where= takes a
   Condition". A moment.
6. **Step 2: "For a list, it prints each step" and "run the check its Check first line names".**
   Neither half of the move prints a `Check first` line, and an Unchecked statement has none.
   The step covers the Unchecked statement but says nothing of the move; the Self-check line
   "You ran the check its `Check first` line names" is unclear for a move. Stuck.
7. **Step 3's Action: "send it before, as `run_execute(hive_settings("dynamic_partitions"),
   execute)`, as the two steps of a move need."** Only the INSERT OVERWRITE needs the setting,
   not "both steps"; "send it before" doesn't say where (the cell has no line for it). A reread.
8. **Step 3's Action, the move's second half** (write `admin.check_the_copy(...)` in step 1's
   cell, run steps 2 and 3 again). Walked through: (a) the cell now reads through `query`
   though step 1 is "a decision"; (b) if `check_the_copy` refuses on a Partition that differs,
   the notebook gives no way back; (c) after the first half `admin/sent.csv` already records a
   statement on `TABLE`, so the Done-when holds and `project.check()` may say the Workflow is
   done halfway through a move; (d) "in place of `admin.move_to_own_folder`" assumes the user
   remembers writing it, and telling the user what to put back in step 1 inside step 3 reverses
   the top-to-bottom reading. Stuck.
9. **Step 3's cell: `for step in change if isinstance(change, list) else [change]:`.** Reread to
   be sure of how it parses; `step` collides with the notebook's "Step". A moment.
10. **`run_workflow`'s docstring: "a list of steps, such as admin.move_to_own_folder's, which
    step 3 sends in turn."** "steps" means Statements and "step 3" the notebook step in one
    sentence; it doesn't say the run stops after step 2 and never sends the change, nor what to
    do for the move's second half. A reread.
11. **`unchecked_hive`'s docstring sends a SELECT or SHOW with `run_query`; step 3 always uses
    `run_execute`.** Nothing says a SELECT here is wrong. A moment.

## The three costliest

1. Stop 8, the move's second half.
2. Stop 6, the `Check first` line the move doesn't print.
3. Stop 3, with stop 2: the move's call isn't shown, and "a list of steps" clashes with Terms'
   "Step".

## What was fixed in this ticket, and what is left for the user

Fixed (clearly wrong, or a plain wording gap), in the next commit:

- Stop 2: step 1's Goal says "a list of Statements", and "Unchecked statement" is now a Term.
- Stops 3 and 4: step 1's Action shows `[unchecked_hive(...), unchecked_hive(...)]` and
  `admin.move_to_own_folder(table, query=query)`, and says step 3 says how to finish the move.
- Stop 5: the comment reads `# or another, or unchecked_hive(...)`.
- Stop 6: step 2's Action says an Unchecked statement and the move print no `Check first` line,
  and to write the check that suits the change.
- Stop 7: step 3's Action says to write the setting's line above the `for` in step 3's cell,
  once, as the move's copy of the rows needs it.
- Stop 8: step 3's Action says the check's cell reads through the user's query though step 1 is a
  decision, how to go back when the check names a Partition that differs, and that the move is
  done once the last Statements are sent.
- Stop 9: the loop variable is `each`.
- Stop 10: `run_workflow`'s docstring says "a list of Statements", that the run stops after
  step 2 and never sends the change.

Left for the user:

- Stop 8 (c): the done-check reads `admin/sent.csv`, so `project.check()` counts the Workflow
  done once any Admin statement on `TABLE` was sent, halfway through a move. Telling a move's
  halves apart is a design choice (a record of which step of the move was sent).
- Stop 8 (d): the move's second half is taught in step 3, a step after the cell it changes.
- Stop 1: the "Session setting" Term is read first and used at step 3.
- Stop 9: the cell's `change if isinstance(change, list) else [change]`, which a beginner with
  less Python would stop at; a public one-line helper would need a ticket ("No new public name
  without a ticket").
- Stop 11: whether `run_execute` of an `unchecked_hive` SELECT should be refused here.
- The Self-check's "You ran the check its `Check first` line names" still reads for an Admin
  statement alone.
