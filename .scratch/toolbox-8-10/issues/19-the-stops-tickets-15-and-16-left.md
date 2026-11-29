# The stops tickets 15 and 16 left

Type: task
Status: resolved
Blocked by: 18
Size: S

## Question

Tickets 15 and 16's beginner readers ([reports/15-beginner-reader.md](../reports/15-beginner-reader.md),
[reports/16-beginner-reader.md](../reports/16-beginner-reader.md)) left stops for the user. The
user, 2026-11-29, took each recommendation ("All as you said", Q3 to Q15). Blocked by 18 only
as both write the same texts and snapshots.

## Settled

From ticket 15's report:

1. **`"partition"` under `"all_tables"`** (Q3): stays refused; each table's Partition is its own.
2. **"(ticket 12)", "(ticket 13)", "(ticket 15)"** (Q4): taken out of write_decisions'
   docstring, and out of any other text a user reads.
3. **"replace_partition", "partition" and PARTITIONS** (Q5): names kept; one line in the
   decisions cell's comment says which is which.
4. **The SEED proposed from a date column of a table its write reads** (Q6): the rule kept;
   the texts say "a partition column holding dates, whatever its name".
5. **What a month's Seed loads for a Final query reading a typed-in day** (Q7): find out what
   the code does, with an Original and without one, and say it in one sentence of how-to 09.
6. **Two refusals** (Q8): "as its Original or Partition changed" reads "since its "original"
   or "partition" answer changed"; "partitioned by no column its Final query gives" reads
   "partitioned only by columns its Final query doesn't give".
7. **A History table that isn't a Final query's** (Q9): has no "partition" answer, as its
   Partition comes from its script; one clause of write_decisions' docstring says so.

From ticket 16's report:

8. **mart.budget_overruns' Seed** (Q10, stop I): its kind stays History; its docstring says
   its Seed adds nothing its first write() won't replace, as REGIONS names every region.
9. **Its docstring and SEED TODO** (Q11, stop J): the docstring adds that the Upgrade to 8.10
   added its SEED; the TODO says "keep {} to load every Partition, then delete this TODO".
10. **KIND and WRITE reasons** (Q12, stop K): both proposals say "replaces each Partition it
    writes" (the Toolbox's proposal texts, so every file they're written in is written again).
11. **The SEED comment** (Q13, stop L): "a date: that day or later; any other value: that value
    alone", where it said "that value or later".
12. **"proposed" in every KIND line state** (Q14, stop M): left as it is.
13. **CHANGES.md's "as for a logic that stops"** (Q15, stop N): "a logic that raises an error
    when it's built".

## Done when

- Each text reads as Settled; tests hold any refusal or proposal text changed; the generated
  notebooks, how-tos, pages, Example projects (and their sources in
  `tools/example_project_sources/`) and both snapshots written again by their tools; the
  Upgrade tests' frozen comparisons still pass.
- The code-review skill, and the beginner reader over the changed texts, its report linked
  here.

## Answer

Built 2026-11-29, on dev at 15df7ddf, after ticket 18. No version raise: 8.10 stays.

- **Settled 1**, "partition" under "all_tables": still refused, unchanged.
- **Settled 2**: "(ticket 12)", "(ticket 13)" and "(ticket 15)" out of write_decisions'
  docstring. Of every public name's docstring (each name `sqlglot_composer` and `project`
  export), write_decisions' was the only one naming a ticket; no refusal or report text, how-to,
  Copilot file or the README names one. Private functions' docstrings keep theirs, for
  maintainers.
- **Settled 3**: the decisions cell's comment gains "Three names alike: "replace_partition" is
  a "write" answer, "partition" the columns a table is partitioned on, and PARTITIONS, in
  convert's names cell, the Partitions its compare step compares." Every Workflow notebook, both
  Example projects, how-to 29 (`tools/workflow_graph.py`) and the pages are written again.
- **Settled 4**: write_decisions' "partition" paragraph and how-to 09 say "a partition column
  holding dates, whatever its name"; no other text a user reads says where the months form is
  proposed from.
- **Settled 5, found from the code** (`seeding.seed_lines`, `_run_as_of_each_day`,
  `_reads_today`, `_with_months_worked_out`): a Final query reading a day typed into it,
  partitioned by dt with `{"months": 1}`, gets **with an Original partitioned by dt** a copy of
  the Original's last month by dt, counted back from its newest Partition (the journey test
  `test_a_final_querys_table_partitioned_as_its_original_is_seeded_its_last_month`); an Original
  with no Partition is copied whole, as the months form needs a partition column, and the order
  check keeps such an Original from going with a dt Partition. **With no Original**, its Seed
  loads nothing: its write's Hive as of today equals its Hive as of yesterday, as nothing in it
  counts from today, so the Seed reports "no Seed: its write reads no today, ..." and the first
  write loads that day (new journey test
  `test_a_final_query_reading_a_typed_in_day_with_no_original_has_no_seed`). How-to 09 says it,
  in three short sentences after the beginner reader's stop on one.
- **Settled 6**: "since its "original" or "partition" answer changed" in place of "as its
  Original or Partition changed". The second, "partitioned only by columns its Final query
  doesn't give", is untrue of two other cases that reach the same line, an Original with no
  Partition and one partitioned by a column the query gives and another it doesn't, so the
  nearest true thing is `project._partition_not_given`, one of four reasons: "has no
  Partition"; the Settled words where no partition column is one the query gives; "is
  partitioned by X too, which its Final query doesn't give"; and "is partitioned by every
  column its Final query gives". A test holds the first (`test_final_queries.py`).
- **Settled 7**: write_decisions' "partition" paragraph ends "Only a Final query's table has a
  "partition" answer: any other History table's Partition comes from its script, as its
  INSERT's PARTITION (...) names it, or, for one new_table made, from partitioned_by= in its
  Table reference, as you write it." The last clause is past the Settled words, as a
  new_table table has no script.
- **Settled 8 and 9**: mart.budget_overruns' docstring says "Its Seed adds nothing its first
  write() won't replace, as REGIONS names every region." and "The Upgrade to 8.10 added its
  KIND, WRITE and SEED lines." (in `tools/example_project_sources/`, the Example project
  written again). The SEED TODO is the Upgrade's text, `upgrades.SEED_ASKED_WHY_8_10`, so every
  file it is written in changes: "... a partition column of other values, such as a region, is
  answered with the values to load, or kept empty to load every Partition: then delete this
  TODO". **Not "keep {}"**: `decisions.SEED_LINE` reads a SEED line's reason as text with no
  braces, `(?P<why>[^{}]+)`, so a TODO holding `{}` stops being read as a Decision at all, and
  how-to 10's `project.check()` lost the table's open seed; "kept empty" says the same with no
  braces. Deleting the TODO answers it (`decisions.is_open` reads the TODO). CHANGES.md's Seed
  bullet says so too. how-to 34 and `tests/test_upgrades.py` hold the new text.
- **Settled 10**: the KIND proposal for a Partition overwrite says "its INSERT OVERWRITE
  replaces each Partition it writes, keeping the others", as WRITE's does
  (`converting.proposed_table_kind`): both Example projects, how-to 34, the pages, and the
  tests that quote it (`test_decisions.py`, `test_upgrades.py`, the journeys).
- **Settled 11, with a code change.** The SEED comment says "a date: that day or later; any
  other value: that value alone". The code loaded `>=` for every single value, a region or a
  number too, so the comment alone would have been untrue: `unchecked._seed_conditions` now
  writes `>=` for a date and `=` for any other single value, and `seeding._is_kept_by`, which
  check_project's missing-days Warning reads, keeps them the same way, both through
  `unchecked.is_a_day` (a `datetime.date`, or text that writes a day, "2026-09-01" or
  "20260901"; a number such as 20260901 is no date). `day_written` moved from converting.py to
  shared.py, which unchecked.py may import, with a row in `docs/agents/standards.md`'s "One way
  per job". Every text that said "a value, that value or later" says the same: decisions.py's
  open-seed question, `project.seed_tables`, seed_copy, how-to 09 (its "seed" bullet, its
  "Seed limits, in full", where `"batch_no": 400` is now `{"from": 400}` to keep "from batch 400
  on" true), the README template, and Copilot file 17's R9 (8,999 characters with Windows line breaks; its "either end
  left out" kept, its bold dropped to fit). CHANGES.md's "To update from 8.9" gains "A single
  seed limit that isn't a date is that value alone", as a SEED answered before 8.10 now loads
  less; it matters only to a table not seeded yet.
- **Settled 12**: "proposed" in every KIND state left as it is.
- **Settled 13**: CHANGES.md says "a logic that raises an error when it's built".
- **Found in passing and fixed**: a Run value's function given as a single seed limit is
  called once, where `is_a_day` would have called it a second time (code review).
- **Tests**: `test_seed_limits.py` (a number and a text alone, a date-like number, a Run
  value's function called once), the journey above, `test_final_queries.py` (the "has no
  Partition" reason), and the texts in `test_decisions.py`, `test_upgrades.py` and the
  journeys. Written again by their tools: both Example projects
  (`tools/example_project.py`), how-to 29 (`tools/workflow_graph.py`), the Copilot files
  (`tools/copilot_files.py`, `tools/merge_copilot_files.py`), the pages
  (`example_projects_page`, `how_to_page`, `example_gallery`), both Hive corpora, and both
  snapshots from whole-suite runs with `SNAPSHOT_WRITE=1`, every test passing, at the pin and
  at 30.34.0. The Upgrade tests' frozen comparisons pass.
- **Copilot file 17's changed tasks**, arm C, every split: objective 17 (T47, T48, T49) and
  objective 22, which loads file 17 (T51, T52, T54), on haiku, rounds 2026-11-29-t19-c17 and
  -c22: 5 of 6 pass. T48 failed twice on haiku and once on sonnet, the ladder's next rung
  (rounds -c17-again and -c17-sonnet): each reply answers `"key"`, `"location"` and `"seed"`
  rightly but not `"kind": "proposed"`, which T48's key has needed since ticket 07 (8bf86a13)
  and file 17 never teaches (it names "kind" only under "all_tables"). The reply that passed
  before answered the same, under T48's older key. Not this ticket's: file 17 has a character
  left, so teaching it needs a line cut elsewhere. Recorded in `.eval-local/`.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 15df7ddf)

Standards, settled:

- **Fixed**: `day_written`, now shared by converting.py and unchecked.py, has its row in
  `docs/agents/standards.md`'s "One way per job".
- **Fixed**: a Run value's function was called once by `is_a_day` and again for the value
  written: `_seed_conditions` and `_is_kept_by` call it once and pass the value on, and
  `is_a_day` takes a value. A test holds it.
- **Fixed**: seed_copy's docstring wrap.
- **Answered, not changed**: `is_a_day` has no underscore as seeding.py imports it, as it does
  `seed_copy`; `sqlglot_composer` doesn't export it. The date-or-other test in
  `_seed_conditions` and `_is_kept_by` is the one rule, `is_a_day`, read in the two places that
  must agree, the copy's WHERE and the check of what it loaded, as `_is_kept_by`'s docstring
  says. `_partition_not_given` is named for what it says, like its neighbours'
  `_..._problems`; the dict, list and value branches are the three seed forms, older than this
  ticket.

Spec, settled:

- **Recorded above**: Settled 11's code change (the comment alone would be untrue), Settled
  6's four reasons, Settled 9's TODO without braces, and Settled 7's clause for new_table.
- **Answered**: Settled 2 covers what a user reads: private docstrings and code comments keep
  their tickets. Settled 4: only the two texts said where the months form comes from.
- **Answered, not settled**: `_partition_not_given`'s last case, an Original partitioned by
  every column the query gives, is what the line would meet if such an Original got past the
  checks before it; no test builds one, so whether any does isn't shown. It is kept so the
  line never says something untrue.
- **Answered**: an 8-digit text such as "20260924" is a date for a single seed limit, as
  SHOW PARTITIONS writes dates that way and the months form reads them so; a number isn't.
- **Fixed**: the seed_copy docstring wrap.

### Beginner reader (newest Opus)

Its report: [reports/19-beginner-reader.md](../reports/19-beginner-reader.md), 9 stops. Of the
earlier readers' stops this ticket answers, ticket 15's are gone or eased, and ticket 16's I,
J, K, L and N are gone or eased (M wasn't read). Fixed here only what was clearly wrong (its
last section says how): how-to 09's one sentence on what a month's Seed loads, now three; the
TODO's colon, where `{}` read as the values to load; and what counts as a date in a single
seed limit. Both snapshots were written again after these fixes. Left for the user:

- why mart.budget_overruns, whose Seed adds nothing its first write() won't replace, is a
  History table with a Seed at all (Settled 8 keeps its kind);
- "since its "original" or "partition" answer changed", where only one was answered: one
  report line serves both;
- "Three names alike", "as you write it" (by hand, and when), "copied whole" beside a proposed
  month, "when it's built", and the README showing both `{"dt": {"from": ...}}` and a single
  date: each a moment;
- Copilot file 17 never teaching `"kind": "proposed"`, which T48 fails on (above), with one
  character to spare.
