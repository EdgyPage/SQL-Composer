# The builder: shapes put in and moved

Type: task
Status: superseded by 64
Blocked by: 53
Size: M

## Question

A new shape goes on the end of the drawing, and a shape can be taken out but not moved, so a step forgotten early means drawing the rest again.

## Settled

The user, 2026-12-23: "Add these features ... No inserting or reordering: new shapes go on the end." By the coordinator:

- Each arrow of the chain holds a + that adds a shape there; the buttons above still add on the end.
- A chosen shape's panel has Move up and Move down, as buttons, so the keyboard reaches them. No dragging.
- A shape put in, moved or taken out never changes another shape's answers. A shape whose column is gone from the rows before it keeps its
  answer, is marked on the drawing, and its panel names the column and the shape that last had it. Move it back and it works again.
- Undo and Redo, for every change to the shapes and the pasted rows, as a wrong move is easy to make. Held in the page, not saved.
- The one chain stays: a branch of its own steps is not in this ticket.

## Done when

- Shapes are put in at each place, and moved up and down, first and last too, and the saved workbook converts to the Hive of the new order.
- A Filter moved before the New column it reads is refused by its panel, in words that name the column, and saving says which shape.
- Undo and Redo give back the same saved workbook, byte for byte.
- An opened workbook takes all of it. `tests/test_builder_page.py` runs each through the page's own script.

## Files

- `sqlglot_composer/builder_page.py`, `sqlglot_composer/builder_open.py`, `sqlglot_composer/html_page.py` if a box needs it
- `tests/test_builder_page.py`, `tests/builder_browser.py`
- the how-to on converting a workbook, `docs/clean-branch-readme.md`, `CHANGES.md`, `docs/adr/0019-*`; what the tools under `tools/` write

## Comments

- **Built, 2026-12-24,** on ticket 58's branch. Every Done when line holds; the beginner reader comes after, so the ticket stays open.
  - **Put in and moved.** Each arrow of the line holds a +, which opens a panel with the six shapes; a shape's panel has Move up, Move down and Take this shape out, all
    reached by the keyboard. Boxes are numbered, as every message names "Shape 3, Filter".
  - **A column that is gone.** The shape keeps its answer, has a dashed edge, and its panel, the Hive's place and Save name the column, the shape that had it last or makes it
    later, and what to click. A choice no longer there is shown as "(not there now)", so it can be unticked. No formula is worked out for this: the page reads the `[@column]`
    names, as it did to save them.
  - **Two New columns on the same rows** work in either order, as Excel reads a Table's formulas in any order, so that move isn't refused: the Hive has both, and the panel says
    why the earlier one can't show its rows yet. A column no shape has, most often a slip, is still the Toolbox's to name.
  - **Undo and Redo** cover every change: shapes, rows, tables added, renamed or taken off, the names typed, and a workbook opened. Text typed in one field is one change. Ctrl+Z
    and Ctrl+Y do the same outside a field.
  - **Opened workbooks.** A query's name, and what it reads, stay at their place in the line when shapes move, so Keys and Total Rows still find it. New columns a later query
    skips stay drawn below the line; a move, a New column or a removal that would need a branch of its own steps is refused, with why, as the one line stays.
  - **Checked.** 80 chains of random changes on the three Copilot examples, a workbook with a column below the line, and a drawing: each saved workbook opened again with the
    Hive shown, and Undo and Redo gave the same bytes. In Edge and Chrome, headless, from disk: 114 works (12 of them changed, or changed and undone) give this Python's Hive
    and answers, first Hive in 5.8 and 6.1 s, a change 0.07 and 0.10 at the median, and nothing asked of the network. Firefox wasn't run.
  - **Fails still, for ticket 58's findings alone,** the same 8 a page: the two `test_the_repo_reads_clean` and
    `test_the_page_comes_from_the_page_module_and_keeps_the_html_standard`. `test_export_clean.py` wasn't run, as they stop it too. `tests/snapshot/` doesn't know the new Hive
    and messages: the whole-suite run writes it.
  - `example_projects/*/admin/builder.html`, `docs/main/example_projects.html` and `docs/main/how_to.html` were written again by their tools.
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
