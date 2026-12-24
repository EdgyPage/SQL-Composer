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
- **Built, 2026-12-24,** on ticket 58's branch. Every Done when line holds; the beginner reader comes after, so the ticket stays open.
  - **Filter.** Conditions, all or any of them, with groups inside joined the other way, so "all" outside is "any" inside: a group joined the same way would say nothing more.
    Each compares a column with a value or a column, or is blank, or is not blank. The panel says that `<>` keeps a blank too.
  - **Group.** Any number of totals, Count rows and Count different values among them, and no key for the whole table. Hive's count of different values leaves out a blank, and
    the page says so beside it.
  - **The page works none of it out.** It writes the M; the Hive and the rows are `builder_answers.py`'s. `STEPS`' rows of the two changed: a Filter's slot is `conditions`, a
    Group's is `totals`, each written by the template beside them.
  - **Opened.** Also what file 12's wording gives: a total with no type or `Int64.Type`, one total or key without its list, `_[c]`, `and` before `or`, and `[c] <> ""`. A group
    in a group, and `List.Count([c])`, are named as steps the page can't draw.
  - **Drawings saved before.** 67 workbooks the page wrote before this ticket, opened and saved by the new one: the same M and Hive in each. Drawn again, the same bytes.
  - **Tests.** Each form's M, Hive and rows, the rows worked out by hand, blanks included; and the forms are in `test_one_copy.py`'s cases too.
  - **In real browsers.** Edge and Chrome, headless, from disk: 144 works each give this Python's Hive and answers; first Hive in 5.8 and 6.6 s, a change 0.07 and 0.06 at the
    median; nothing asked of the network. Firefox wasn't run. The first Edge run of the panel stopped at a screenshot and was ended; the same steps ran to the end after that.
  - **Outside Files.** `workbooks/builder_answers.py`, where ticket 58 moved the reading of a workbook's steps; `tests/test_builder_answers.py` and `tests/test_one_copy.py`, whose
    shapes hold the new answers; `example_projects/*/admin/builder.html`, `docs/main/example_projects.html` and `docs/main/how_to.html`, by their tools.
  - **For the user, not done, in `power_query.py`:** a Filter right after a Group with no key converts to `SELECT COUNT(*) .. HAVING ..` with no `GROUP BY`. The page's rows are
    right, but as far as I know Hive 3 can refuse it ("HAVING specified without GROUP BY"). No Hive was here to try it on. If it does, the converter should put the Group in a sub-query.
  - **Fails still, for ticket 58's findings alone,** the same 8 a page and 2 of `tools/builder_files.py`: the two `test_the_repo_reads_clean` and
    `test_the_page_comes_from_the_page_module_and_keeps_the_html_standard`. `test_export_clean.py` wasn't run. `tests/snapshot/` doesn't know the new Hive and messages: the
    whole-suite run writes it.
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
