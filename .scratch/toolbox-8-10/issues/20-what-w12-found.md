# What W12 found

Type: task
Status: resolved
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

## Answer

Built 2026-11-29, on dev at 1779a446. No version raise: 8.10 stays. Each point was reproduced
first on W12's own script and warehouse, then through convert and write_decisions on the
stand-in warehouse, as `tests/test_final_queries.py` does (its "What usability scenario W12
found" tests).

- **1, wording**: the README's convert section (`docs/clean-branch-readme.md`, the Final query
  bullet) names `{"partition": "dt"}`, the proposal from a partitioned Original and
  `"proposed"`, "in the same cell or after", and "None of the three is open".
- **2, a bug, fixed**: `_answers_checked` worked the Partitions out after the Originals were
  set aside, and `_unmatched_partition` read the Table reference as it was before the cell, so
  `"partition": "proposed"` beside `"original"` met no proposal. Now
  `_accepts_the_originals_proposal` lets it through the first check, and
  `_partitions_to_write` works out the proposal from the Original's DESCRIBE and accepts it as
  if typed (`_proposal_accepted`), as `"proposed"` after it is. Where that Original proposes
  none, it is refused saying why: the Original "has no Partition" (or the other reasons of
  `_partition_not_given`), its Partition is answered already, or it is created in dev.
- **3, the refusal is right; its words were wrong.** W12's Final query gives a row for each
  event, so a job's day comes as often as it had events: its Key, every column, isn't one of
  each, and "append" (or "replace_partition") would save the repeats. The Key's Guard said so
  only at the write step, of `INSERT_INTO(job_days)`, naming the folded staging table
  ("the Derived table recent_events has no Key"). write_decisions now refuses the answer
  first (`_writes_saving_a_row_twice`, through `_key_its_rows_may_repeat`, which builds the
  table's preview() and asks `keys.is_one_row_for_each`, the test `why_key_unproven` now
  shares, renamed `has_a_key_within` in review): `mart_dev.job_days: write: "append" saves
  every row its Final query gives, and the Toolbox can't see that no row comes twice: nothing
  in it, such as a GROUP BY or a DISTINCT on them, makes its rows one for each job_id, team and
  dt, its Key, so a row it gives twice would be saved twice. Answer "new_rows", which saves
  each row once, leaving out a row the table holds already; or, if no row can come twice for a
  reason the Toolbox can't see, add unproven_key=True to the INSERT_INTO in write(), in its
  Table notebook's logic cell, then answer again` (the way out after the beginner reader; a
  test holds it). It reads "write" under "all_tables" too, for a table with a WRITE line, and
  skips a write() with unproven_key=True, a table with no Key (or "key": None beside it), and a
  logic that doesn't build, which the write step still names. A Final query whose rows have a Key of their
  own, such as one with a GROUP BY, still takes "append" (test). How-to 09's "write" bullet
  and CHANGES.md say it. `test_write_decision.py`'s Final query test, which answered "append"
  for rows that repeat, now meets the refusal, then answers it with `"key": None`.
- **4, a bug, fixed, and a refusal's words.** The "no location=" was never replace_partition's
  own: `"write": "replace_partition"` beside `"original"` was refused "has no Partition to
  replace", the same ordering as point 2 (`_unmatched_write` read the reference before the
  Original's proposal, and before a `"partition"` beside it too). A refused cell writes none
  of its answers, so "location" was never written, and the next step's write() met
  `INSERT_INTO(job_days)` with no location= (reproduced: W12's flow with replace_partition,
  then `project.run_tables`). Now `_unmatched_write` leaves "replace_partition" beside a
  "partition" or "original" to `_refuse_replace_partition_with_none`, which reads the
  Partition once worked out; on W12 it then meets point 3's refusal, as its rows repeat, and
  where they don't it is written (tests, both shapes). And the write's "no location=" refusal
  (`tables.need_saved_table`) says what is really missing, in create_table's words, now one
  function (`tables._location_answered`): answer its location in the decisions cell, "then
  run its step that writes each answer in. If that step refused another answer, it wrote none
  of the cell's answers, your location too: mend that answer first. Or add location=... to its
  Table(...) call, its own folder, yourself."
  The test for those words was written after the change; the reproduction came first.
- **5, found from the code; no new feature.** A typed-in day is kept as text in the logic,
  `equals(r.dt, "2026-09-24")` or `between(...)`, so every write reads it again. The Toolbox
  has three ways to make it move: `last_n_days(column, n)` in the logic, the n days before
  the day it is written (`conditions.last_n_days`, counting from `today()`, which the Seed
  moves as of each past day); `run_value(function, ...)` in the logic, a function of the
  user's called each time the Statement is built; and a Script tag put in the script in place
  of the day, answered with a Run value, as how-to 09's step 8 does. How-to 09's Final query
  section says, in one paragraph after the Seed's, that a typed-in day or window stays as
  typed and nothing warns, then the three ways, with this page's own `equals(r.dt,
  "2026-09-24")` (checked in its converted logic), and the tag written bare, as step 2's
  daily.hql has it. CHANGES.md's Final query bullet points there.
- **Docstring**: write_decisions' says "proposed" beside an "original", the refusal of
  "append" and "replace_partition" for rows that may come twice, and "replace_partition" with
  the Partition beside it.
- **Copilot files**: none changed. Only file 13 (R13) names a Final query, and it says nothing
  of "partition", "write" or a typed-in day; `tools/copilot_files.py` and
  `tools/merge_copilot_files.py` write them unchanged, so no task is asked again.
- **Written again by their tools**: how-to 09's page and the gallery (`how_to_page`,
  `example_gallery`, `example_projects_page`), both Example projects (unchanged), how-to 29
  (unchanged), both Hive corpora (the location fix's words), and both snapshots from
  whole-suite runs with `SNAPSHOT_WRITE=1` at the pin and at sqlglot 30.34.0 (a `pip install
  --target` copy on PYTHONPATH, as ticket 18's).

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 1779a446)

Standards, no hard breach; judgement calls:

- **Fixed**: the bool helpers named with `is_`/`has_` (`_is_accepting_the_originals_proposal`,
  `_is_proposable`, `keys.has_a_key_within`, which "is_one_row_for_each" read without an
  object); `accepting` named `tables_accepting`; `_key_its_rows_may_repeat`'s tuples unpacked
  and its docstring split into sentences; the repeated `"partition" or "original" in the
  answer` made `_has_a_partition_beside`, and the lowered columns `_columns_given`.
- **Fixed, and a gap with it**: `_writes_saving_a_row_twice` skipped a table by reading
  another function's message text; it now asks `_unmatched_write` itself, and takes "write"
  under "all_tables" only for a table with a WRITE line, as "all_tables" writes it (before,
  a Rebuilt table in the batch would have been checked).
- **Answered, not changed**: `"unproven_key=True" in written_call` reads the call as written,
  the documented opt-out, as `converting.with_write_answered` keeps it; the 3-tuple of
  `_partitions_and_other_answers` and the order comment in `_answers_checked` stay, the order
  being what point 2 is; the validation layer's growth is the existing `_unmatched_*` pattern.

Spec:

- **Done when items** (suite, beginner reader, usability, Copilot, snapshots) were still to
  run when it read; each is answered in this Answer.
- **Scope**: the check of "append"/"replace_partition" covers every History table, not only a
  Final query's: the same refusal at the write step meets any of them, and a table converted
  from an INSERT keeps its unproven_key=True opt-out, which the check reads. `_refuse_mistakes`,
  `_can_be_proposed` (now `_is_proposable`) and `_location_answered` are each one function for
  a job now done twice.
- **Settled 5's `last_n_days(r.dt, 1)`**: not a drop-in for a typed day; how-to 09 now says to
  pick the one that reads the days the script read on the day it ran.
- **Settled 4, test first**: the reproduction came first; the test of the new words after.
- **A logic that doesn't build passes the new check**: kept, as its notebook and the write step
  say why; refusing an answer for a logic the user is still mending would block the cell.

### Beginner reader (newest Opus)

Its report: [reports/20-beginner-reader.md](../reports/20-beginner-reader.md), 21 stops: 3
stuck, 10 rereads, 8 moments. Fixed what was clearly wrong (its last section says which): the
Script tag's quotes in how-to 09, the append refusal's way out and what makes rows one of each,
the location refusal's clause, the "created in dev" line's fix, and the garden-path sentences in
write_decisions, the README and CHANGES.md. Left for the user:

- the refusal frame's "each an answer that matches no Decision" over a valid answer refused,
  as "append" now is (the frame is older than this ticket, shared by every such line);
- whether "no Seed: its write reads no today" goes once the day moves (it does: the Seed then
  runs the write as of each past day), and whether the compare still matches the Original;
- the why of the no-location refusal, "a table someone else owns", read of one's own converted
  table; and "its step that writes each answer in", which a convert user knows as "Run the
  rest";
- two clear lines it still stopped on a moment, and CHANGES.md's "each write reading it again".

### Usability

`tools/usability_loop.py plan W12` said "run it", as the Toolbox folder, the README's section 9
and how-to 09 changed since 2026-11-29-W12-1. Run 2026-11-29-W12-2, prepared from this commit
before its Answer gained this section, a `zero-context-user` on haiku (92,044 tokens, 143 s):
**pass, 0 questions, 9 actions** (W12-1: 13), cells edited in the convert notebook 2. It
answered "original" and `"partition": "dt"` in one cell, the Seed copied the Original's month
(dt 2026-09-20 to 09-23), compare passed on each Partition, and a second write left each row
once. Its notes, for the user, not fixed here: it tried `"seed": "proposed"`, which a seed
doesn't take (it answered `{"months": 1}`); it wrote the next day's write through a script of
its own, as `admin/run_tables.ipynb`'s connection cell was empty; and the table holds
2026-09-24's rows, which reports.job_days doesn't yet, as its script's typed-in window reads
that day. Recorded in `.eval-local/`.
