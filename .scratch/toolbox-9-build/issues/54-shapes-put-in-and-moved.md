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
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
