# The builder: fuller filters and groups

Type: task
Status: superseded by 64
Blocked by: 54, and the answer of 57
Size: M

## Question

A Filter compares one column with one typed value. A Group gives one total, and can't count.

## Settled

The user, 2026-12-23: "no AND/OR in one filter, no comparing two columns, and no count or second total in one group". By the coordinator:

- **Tried 2026-12-23, and the conversion already writes each of these**, so this is the page's work: `Table.SelectRows` with `and`, `or` and
  brackets, with a column on each side, and with `= null` and `<> null`; `Table.Group` with several aggregates, `Table.RowCount(_)`,
  `List.Count(List.Distinct([c]))` and no keys.
- **Filter:** rows of conditions, "all of these" or "any of these", and one level of groups inside, so `a and (b or c)` can be drawn. Each
  condition's right side is a typed value or a column. Two comparisons more: is blank, is not blank.
- **Group:** any number of totals, each its name, its kind and its column; Count rows, which asks no column, and Count different values. No
  key chosen gives one row for the whole table.
- The conversion refuses `List.Count([c])`, so a count of a column's filled cells is not offered.
- The preview works each out as Hive would: a comparison with a blank keeps no row, except where M's `<>` converts to one that does; read
  what the conversion writes and match it.

## Done when

- Each form is in `STEPS`' tests: its M, its Hive, and the preview's rows equal to the Hive's, run on the executor, blanks included.
- A workbook with these forms opens as editable shapes, one Copilot drafted from file 12's wording too, and saves the same Hive.
- A drawing saved before this ticket opens, and saves, the same Hive as before.

## Files

- `sqlglot_composer/builder_page.py`, `sqlglot_composer/builder_open.py`
- `tests/test_builder_page.py`, `tests/builder_browser.py`
- the how-to on converting a workbook, `docs/clean-branch-readme.md`, `CHANGES.md`, `docs/adr/0019-*`, whose group step says a row count
  waits; what the tools under `tools/` write

## Comments

- Coordinator, 2026-12-23: 57 is answered first. If the Toolbox runs in the page, the preview of these forms is their Hive run on the pasted rows, and
  no JavaScript is written for it, as the user wants one version of the converter's rules.
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
