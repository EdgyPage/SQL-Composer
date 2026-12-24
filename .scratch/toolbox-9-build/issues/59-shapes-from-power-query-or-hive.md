# The builder both ways: shapes from Power Query or Hive

Type: task
Status: open
Blocked by: 65
Size: L

## Question

The builder turns shapes into Hive. Can it take Power Query or Hive and give back the shapes that would have built it?

## Settled

The user, 2026-12-23: "I would love if the builder was bi-directional ie you can input sql (if possible) or power query and it returns a
shape that would have built it".

What there is:

- A saved workbook's Power Queries open as editable shapes, read in JavaScript, when they hold the page's own steps written its own way.
- A converted table's `.drawing.json` opens as shapes to read, not to change.
- Planning 10 put editable Hive off: 2,000 to 2,700 lines, as the page ran no Python and Excel can't say all Hive can. 54 to 56 give the
  builder most of the missing steps, and 57 tries the Python.

By the coordinator:

- **Paste, or open a file.** A box takes a Power Query's M, or a Hive SELECT, or a `.hql`, and the drawing appears beside the user's own, which
  stays until they take the new one.
- **One reader for each language:** the Toolbox's `m_reader.py` and its Hive reader, by way 1 of 57. If 57 chooses the other way, a call in
  the notebook writes the drawing and the page opens it. No SQL reader is written in JavaScript.
- **Power Query first, then Hive,** as the shapes are already Power Query's steps.
- **Checked before it is shown.** The shapes' own Hive is written and compared with the Hive given, or with the M's conversion: the same query
  once both are normalized, or the same rows on the executor. If neither holds, the page says so and shows the shapes as unproven.
- **Nothing guessed.** A part no shape says (LATERAL VIEW, a regex, a subquery in a filter) becomes one shape, "as written", holding its code
  and why. The rest stays editable, and the Hive keeps that code.
- **Rows:** pasted code has none, so the page lists each table it reads with its columns, and asks for rows; until then a preview shows ?.
- **More than one chain:** Hive with several CTEs may need branches, which the builder doesn't draw. The first thing this ticket does is count
  how many of the Hive corpus's and the Example projects' queries are one chain, and bring the user that number and a choice: branches, or
  the extra chains as "as written" shapes.

## Done when

- Every drawing the builder can save comes back as the same shapes, from its M and from its Hive.
- Each Hive corpus query gives shapes that pass the check, or shapes with "as written" parts named; none is silently different.
- A beginner pastes a query of theirs, changes one filter and copies the new Hive (the beginner reader).

## Comments
- 2026-12-24: it is the notebook's now (64), where Python reads M and Hive itself; the words on the page are out of date.
