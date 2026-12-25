# The usability round, and toolbox-9 into dev

Type: task
Status: resolved
Blocked by: 32, 59, 71
Size: S

## Question

The last step.

## Settled

Planning 11; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A usability round, a dev scenario and the held-out one, when the user asks (`docs/usability-loop.md`), with SQL Builder's, B1 to B5 (ticket 71).
- `toolbox-9` merged into dev on the user's word; CI green; the export left for the user.

## Files

- the round's findings' fixes

## Comments

### The round (2026-12-25, haiku, at 9.0)

Ten scenarios, each run once: SQL Builder's five, the four held out (B5 is one of the five), and
W1 and W12. Nine passed at once and B4 at its second run.

| Scenario | Result | What it showed |
|---|---|---|
| B1 SQL Builder set up in its own repo | pass | |
| B2 two CSV files | pass | |
| B3 someone else's query, changed | pass | |
| B4 the SQL of a PivotTable | fail, then pass | the README hardly said SQL Builder opens a workbook: a CSV was made by hand and left astray. It has a section now, and a test does its steps |
| B5 last week's file, then a table (held out) | pass | |
| H1 a long script converted and promoted (held out) | pass | |
| H2 an 8.10 Project upgraded (held out) | pass | |
| E4 a workbook with two results (held out) | pass, 1 question | |
| W1, W12 someone else's Hive | pass | `rename=` refused `mart_dev.team_fails`, the full name: it takes it now |

Found beside it: the loop's own warehouse refused a table not made with a bare KeyError, where Hive
says "Table not found", which three runs met; and `project.check()` named a `.hql` as old by its
date alone, which Git sets afresh at a pull. Both are fixed (8179ff3a).

Left as it is: a PivotTable that counts a column, `COUNT(run_id)`, opens in SQL Builder as a step
kept as it was written, as Group and total counts rows or different values alone. Its SQL is right.
