# The builder: latest row, running total and rank

Type: task
Status: superseded by 64
Blocked by: 55, and the answer of 57
Size: L

## Question

No shape gives the latest row per job, a running total or a rank within a group.

## Settled

The user, 2026-12-23: "No window shape: there's no running total or 'latest row per job'". By the coordinator:

- **Tried 2026-12-23, and the conversion already writes each of these:**
  - the first rows of each group: `Table.AddIndexColumn` of each group's `Table.Sort`, expanded, then a filter on it: `ROW_NUMBER() OVER
    (PARTITION BY .. ORDER BY ..)`, `WHERE n = 1` around it
  - a running total: `SUMIFS(t[v], t[g], [@g], t[d], "<="&[@d])`: `SUM(..) OVER (PARTITION BY .. ORDER BY .. RANGE ..)`
  - a rank: `COUNTIFS(t[g], [@g], t[d], ">"&[@d])+1`: `RANK() OVER (..)`
  - a group's total on each of its rows: `SUMIFS(t[v], t[g], [@g])`: `SUM(..) OVER (PARTITION BY ..)`
- **Two shapes, in plain words.** "Keep the first rows of each group": the group, the column that orders it, newest or oldest first, how many.
  "Compare with its group": a new column, one of running total, rank, row number or the group's total.
- The row number a Keep makes is taken out of the rows after it, unless the user names it.
- Ties are said, not hidden: where two rows of a group tie in the pasted rows, the panel says Hive may keep either, and to add a second
  column to order by. A running total counts tied rows together, as its Hive does.
- The previous row's value (LAG) isn't offered: the conversion refuses every form tried, so it would come to the conversion first.

## Done when

- Each choice's workbook converts to the Hive above, alone and after each other shape, a Join and a Filter too, and before one.
- The preview's rows equal the Hive's, run on the executor, with ties and blanks.
- A saved drawing opens as the same shapes; so does Copilot file 12's own form of the first row per group.
- A beginner reads the two shapes and draws the latest run per job from the page alone (the beginner reader).

## Files

- `sqlglot_composer/builder_page.py`, `sqlglot_composer/builder_open.py`; `sqlglot_composer/workbooks/` only for a fault this finds
- `tests/test_builder_page.py`, `tests/builder_browser.py`
- the how-to on converting a workbook, `docs/clean-branch-readme.md`, `CHANGES.md`, `docs/adr/0019-*`; what the tools under `tools/` write

## Comments

- Coordinator, 2026-12-23: as 55, the preview waits on 57's answer, so that no window is worked out a second time in JavaScript.
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
