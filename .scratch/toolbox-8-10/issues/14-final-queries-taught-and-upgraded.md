# Final queries taught, and Projects upgraded to the write Decision

Type: task
Status: open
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
