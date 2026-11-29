# Final queries taught, and Projects upgraded to the write Decision

Type: task
Status: resolved
Blocked by: 11, 12, 13
Size: M

## Question

Tickets 11 to 13 change what the convert Workflow makes and asks; a Project upgraded to 8.10
holds History tables with no `write` answer, and the docs don't say what a Final query is.
Settled in the map's "Final queries" (round 3, Q17 and Q18; round 4, Q21).

## Settled

1. **The Upgrade**: `to_8_10` proposes each History table's `write` from its Hive (`INSERT INTO`
   append, a Partition overwrite replace_partition) and accepts it, as it gives each table its
   kind, so no Upgrade leaves a Decision open. It never moves, renames or takes out a file in
   `scheduled_runs/<name>/`.
2. **Taught in how-to 09 only** (round 3, Q18): a section on a long script ending in a Final
   query, with a short script, the `keep`, `write` and `original` answers. No new table in the
   intermediate Example project.
3. **The Copilot file** that lists convert's answers learns `keep`, `write` and `original`,
   within 9,000 characters; only the tasks whose docs changed are asked again
   (`docs/copilot-eval.md`).
4. **No version raise**: 8.10 isn't exported yet, and its export waits on 11 to 14.

## Done when

- `tests/test_upgrades.py`: a Project from each frozen version since 8.3 upgrades straight into
  this one, every History table's `write` answered as its Hive proposes.
- How-to 09's section, CHANGES.md's 8.10 entry, the README's convert section if it lists the
  Decisions, and the pages written again.
- The Copilot evaluation's changed tasks re-run, recorded in `.eval-local/`.
- The beginner reader runs over 11 to 14's texts, its report linked here.

## Answer

Built 2026-11-28, on dev at 22a09523, after tickets 11 to 13. No version raise: 8.10 stays.

- **The Upgrade** (Settled 1): `to_8_10` gives each History table its WRITE line after its KIND
  (`upgrades._write_write_line`), proposed from its write()'s Hive as convert proposes it
  (`project.proposed_write_of_logic`, beside `proposed_kind_of_logic`, both through the
  write()'s Hive, then `converting.proposed_write_of_hive`) and written in as answered
  (`decisions.write_block(..., answered=True)`, as `kind_block` writes a kind), since write()
  does it already: an INSERT INTO `"append"`, a Partition overwrite, named or dynamic,
  `"replace_partition"`. A table whose kind was answered History by hand before the Upgrade
  gets one too. Where nothing is proposed (a logic that stops, or a write() that replaces the
  whole table though its kind says History) it is left open, `WRITE = None  # TODO: ...`, and
  the checklist names it, as a kind left open is named. A Rebuilt table, a kind left open, and
  a WRITE line already there get nothing; a kind answered "history" later gets its open WRITE
  line from write_decisions, as ticket 12 built. Nothing under `scheduled_runs/` is touched,
  and the records are rehashed as before. The Example projects' History tables,
  mart.budget_overruns (as the Upgrade writes it) and mart.job_day_facts (answered History by
  hand, in GAINED_BY_HAND), gained their WRITE lines in `tools/example_project_sources/`, and
  the intermediate project was written again by `tools/example_project.py`.
- **Tests** (`tests/test_upgrades.py`): the straight-upgrade test from each frozen version
  since 8.3 compares each upgraded Project with the Example projects, which now hold the
  WRITE lines, so it fails without the step (checked by turning the step off);
  `test_8_10_writes_each_history_tables_write_proposed_from_its_hive_as_answered` (both
  replace_partition proposals, one on a kind answered by hand; KIND, WRITE, SEED in order;
  none open; none for a Rebuilt or open-kind table; the checklist; nothing sent) and
  `test_8_10_writes_an_insert_intos_write_as_append_and_leaves_one_it_cant_propose_open`
  (an INSERT_INTO write appending; a stopping logic's write open and named; a WRITE line
  kept).
- **The promote journey** (what 12 and 13 left open):
  `test_a_final_querys_table_is_promoted_its_prod_seed_copying_its_original`
  (`tests/journeys/test_workflow_journeys.py`) promotes a Final query's table through the
  existing journey helpers: its prod Seed copies its dev copy's Original, its New-rows write
  adds none of today's rows again, and both writes give the Warning.
- **How-to 09** (Settled 2): a section, "A long script ending in a Final query", after "One
  batch per script", run as part of the page: a short script whose temporary table is folded
  into its Final query, converted as batch job_fails; the Key, KIND and WRITE lines printed;
  write()'s Hive, with the WholeTableReadWarning under it on the page; the `keep`, `write` and
  `original` answers, with DECISIONS for them; and what 12 and 13 left open, explained, not
  proposed: no Partition, so the New-rows write reads the whole table and warns, and the Seed
  copies the Original whole; partition the dev table by the Original's column, such as dt,
  before answering "original" (its order rule) and before creating it. A "When you'd use it"
  and a "Check it worked" bullet, and "all_tables, in full" names "write". No new Example
  project table. Beside it: how-to 28 says 8.10's Upgrade writes each History table's WRITE,
  and how-to 33's kind bullet names the "write" answer (ticket 12's review left "how-to 33's
  DECISIONS show it" here; its table is Rebuilt, so its DECISIONS can't hold one).
- **The Copilot file** (Settled 3): file 13, the convert Workflow, the one that lists convert's
  answers, gains P15 and R13 (`keep`, `original`, `write`), 8,824 characters by
  `tools/copilot_files.py`; `all_copilot_files.txt` merged again. Its changed tasks, arm C
  objective 13, dev and held out (T31, T32, T33, T37, T38, T39, T45, T46), were asked again on
  haiku in round 2026-11-28-t14-c13: 8 of 8 pass. Recorded in `.eval-local/`.
- **CHANGES.md's 8.10**: its opening line, "Each History table gets its write" under "To
  update from 8.9", and "A script's Final query is a Saved table" and "How a History table's
  write adds its rows" under "What's new". The README template's convert section gains the
  `"write"` answer and a Final query's `keep` and `original`, and its Upgrade note the WRITE.
- **Generated files** written again by their tools: the intermediate Example project,
  docs/main's how_to.html and example_projects.html, the Copilot files. Both snapshots are
  written again from whole-suite runs, at the pin and at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 22a09523)

Standards: no hard violation. Settled:

- **Fixed**: `_write_table_write` is `_write_write_line`, as `_write_kind` is named;
  `WRITE_OF_A_REBUILT_WRITE_8_10` is `WRITE_REPLACES_WHOLE_TABLE_8_10`, for what it says.
- **Fixed**: a test comment that named the wrong loop.
- **Fixed**: how-to 09's section gained a "Check it worked" bullet.
- **Answered, not changed**: `_write_write_line` and `_write_kind` share a shape, but differ in
  what they propose, where the block goes (after the KIND line, or above SEED or the Aliases)
  and what they say; a shared function's name couldn't say the whole job ("Simple over
  short"). `(kind_at,) = [...]` says there is exactly one KIND line, as the tests'
  `_kind_line` does, and the slice insert is the form decisions.py inserts lines with.
  `why == ""` is `proposed_table_write`'s own "proposed Rebuilt", which
  `proposed_write_of_logic`'s docstring names. `ANSWERED_KIND` marks a WRITE line since
  ticket 12 (`_answered_write`). R13 has no worked pattern: file 13 has 176 characters left.

Spec: nothing blocking. Settled:

- **Answered**: a kind the Upgrade leaves open gets its WRITE line when the user answers
  "history" (ticket 12's `_with_blocks_for_its_kind`), open, as any table answered so.
- **Answered**: the straight-upgrade test holds every History table's write through the
  Example projects' files, compared whole, as it holds every kind; the two 8.10 tests check
  each proposal.
- **Answered**: how-tos 28 and 33's sentences keep them true (28 lists what 8.10's Upgrade
  does; 33's was left here by ticket 12's review); `LOGIC_STOPS_8_10` is one reason the two
  steps share, said once.
- **Answered**: what `keep` False does is ticket 11's, held by `tests/test_final_queries.py`.
- **Done**: the beginner reader and the Copilot round (below and above).

### Beginner reader (newest Opus)

Its report: [reports/14-beginner-reader.md](../reports/14-beginner-reader.md), 20 stops. It
only advises; fixed here only what was clearly wrong: stops 4, 5, 12, 13, 14, 15 and 16 (the
report's last section says how). Left for the user:

- the decisions cell's comment (stops 1 to 3: "a row identical to one it holds left out",
  where "lists that query as Hive" lists it, "None, none"), and its not naming all_tables'
  "write" (stop 4); changing it writes every Workflow notebook again;
- INSERT_INTO's docstring: the claim that the `=` on a partition column reads only the
  Partitions the rows land in (Tez's dynamic partition pruning, the map's round 4, Q19) under
  Hive whose held side has no WHERE (stop 6); `TRUE AS held` unexplained (stop 7); "a day of
  failed runs" in an example of high alerts (stop 8, older than 8.10);
- `keep`'s paragraph in write_decisions' docstring (stop 9);
- the `original` refusal's "has no Original", against the glossary's every converted table
  having one (stop 10);
- the New-rows write's `SELECT DISTINCT` over a GROUP BY, redundant there (stop 17);
- "answered, proposed ..." read as two states (stop 18); mart.budget_overruns' SEED TODO
  naming project.upgrade() in an Example project made with new_table, and no months form for
  a region partition (stop 19); why a table rewriting every region's Partition is History
  (stop 20).

### Left

- The drift review runs before the push; nothing is pushed.
