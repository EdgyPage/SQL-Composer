# SQL in, shapes out

Type: task
Status: open
Blocked by: 65, 68
Size: L

## Question

The user, 2026-12-23: "I would love if the builder was bi-directional ie you can input sql (if possible) or power query and it returns a shape that would have built it." And on
2026-12-24, of this and 9.0: "comes first. I want 9.0 to be massive."

## Settled

- **In 9.0.** It is also how a saved drawing opens again, as SQL Builder saves Hive alone (67).
- **Paste SQL, or open a `.hql`, a `.txt` or a workbook.** The drawing appears beside the person's own, which stays until they take the new one.
- **Read by the Toolbox's own reader of Hive** (`read_hive`, sqlglot), in `sql_builder/`. A script of several statements, or an INSERT, gives its SELECT when there is one, and says what it left out.
- **Checked before it is shown.** The shapes' own Hive is compared with the Hive given: the same query once both are normalized, or the same rows on the executor over sample rows, made up where
  there are none. If neither holds, the page says so and marks the drawing unproven.
- **Nothing guessed.** A part no shape says (LATERAL VIEW, a regex, a subquery in a filter, LAG) is one shape, "as written", which holds its code and why. The rest stays editable, and the Hive keeps that
  code. A comment in the SQL that can't be kept is said.
- **No sample rows needed:** the tables and columns the SQL names are enough to draw. The rows stay empty and name the CSV that would fill them. A `SELECT *` or a column that
  could be of two tables asks for the CSV's header.
- **Counted, 2026-12-24,** over 300 queries of the evaluations, the tests and the last attack, all written here: 269 fit one line, and 11 more fit several (68).

## Done when

- Every drawing of the builder's tests, saved as `.hql` and opened, gives the same shapes, in the same order, with the same names, and saves the same bytes.
- Each of the 300 queries, and the Hive corpus's, gives shapes that pass the check, or "as written" parts that are named; none is silently different. The test says how many of each.
- A workbook's Power Query opens as before.
- A beginner pastes a query of theirs, changes one filter and saves the new Hive (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, `tests/`, docs, `CHANGES.md`; what the tools write

## Comments
