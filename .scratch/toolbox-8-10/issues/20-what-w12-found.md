# What W12 found

Type: task
Status: open
Blocked by: -
Size: M

## Question

Writing usability scenario W12 (a Final query kept as a New-rows write, commit 7666508a) and
its first run, 2026-11-29-W12-1 (passed, 0 questions), found five places a user could stop.
The user, 2026-11-29: "Fix the issues you found."

## Settled

1. **The README's convert section names `"partition"`** (`docs/clean-branch-readme.md`, section
   9's Final query bullet): beside `keep` and `original`, one clause on `"partition"`, the
   Partition a Final query's table is made with, proposed from a partitioned Original. The run
   found it only in how-to 09.
2. **`"partition": "proposed"` in the same answer as `"original"`** is refused today ("none is
   proposed for it"), as the proposal is made only once `"original"` is written in; how-to 09
   invites exactly this. It is accepted: the proposal is worked out from the Original being
   answered in the same cell, as if `"original"` had been written first. Still refused where
   that Original gives no Partition to propose, saying why.
3. **The refusal of `"write": "append"` for a Final query's table** names a folded staging
   table the user never named ("the Derived table recent_events has no Key ... declares no
   Key"), from INSERT_INTO's Key guard. Find out, test first, whether the refusal is right:
   - if append should work for that table (its Key is the Saved table's, not a folded Derived
     table's), it is a bug: fix it so "append" is accepted and written;
   - if it is right, the refusal names the user's answer and table, and says what to answer
     instead, in words a beginner reads once.
4. **`"write": "replace_partition"` with `"location"` answered** still refuses "its Table
   reference has no location=". Find the cause, test first. A bug is fixed; a refusal that is
   right says what is really missing.
5. **A fixed date window typed into a Final query** (`BETWEEN '2026-09-22' AND '2026-09-24'`):
   each scheduled write keeps the same window, and nothing says so or what to do. How-to 09's
   Final query section says, in a few sentences, that a typed-in day stays as typed, and how to
   make it move each run, by the way the Toolbox already has (found from the code: a Script
   tag answered by a Run value, the logic reading the run's day, or whatever is true). No new
   feature unless no way exists; then say so in the Answer and stop for the user.

## Done when

- Each point as Settled; tests through convert and write_decisions on the stand-in warehouse,
  as `tests/test_final_queries.py` does, for 2 to 4; the generated how-tos, pages, Example
  projects, Copilot files (within 9,000 characters, their changed tasks asked again as
  `docs/copilot-eval.md` says) and both snapshots written again by their tools.
- The whole suite, the code-review skill, and the beginner reader over the changed texts, its
  report linked here.
- Usability: W12 planned again (`tools/usability_loop.py plan W12`) and, if it says to run it,
  run once more as `docs/usability-loop.md` says; its result in the Answer.
