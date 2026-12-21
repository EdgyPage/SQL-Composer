# Ticket 21 beginner read

I read the changed public guidance and `worked_examples/statements/step_by_step.py`.
Paths below start at `sqlglot_composer/`.

1. **A moment** — `project_9.py:206,212` “fill in connect(...) with your connection” and
   “builder.html”. I expected to open the page immediately. I wondered whether I needed
   a warehouse connection first.
2. **A reread** — `builder_page.py:194` “Choose a Formula workbook (.xlsx)”. I expected
   a normal Excel file. I looked up “Formula workbook” in `CONTEXT.md:748–753`. It includes
   PivotTables, which this page refuses.
3. **Stuck** — `builder_page.py:195` “(.drawing.json) to see its code.” I understood
   read-only and “Back to my work”. I had to find `lineage/__init__.py:80–85` to learn
   how to make the file and where it goes.
4. **A reread** — `builder_page.py:198–199` “previous query or the Table it fills.”
   I expected both to supply the same rows. Only the selected step’s explanation at
   `builder_page.py:1427–1428` clarified that reading the query skips formulas added to its Table.
5. **Stuck** — `builder_open.py:26` “Saving writes a new workbook with the Tables these
   steps use.” I expected an edited copy. I couldn’t tell whether notes, formatting and
   unused sheets would survive. The writer rebuilds the sheets.
6. **Stuck** — `builder_page.py:1259` “Its rows, as CSV”. I expected editing one cell
   to leave other values alone. Reading `builder_page.py:1268–1271,300–301` showed that
   editing can turn a text ID like `001` into `1`.
7. **A reread** — `builder_open.py:706,733` “stay on their rows” and “Keep the original rows”.
   I thought preserving row order was enough. Changing even an unrelated source value can
   block saving.
8. **A reread** — `builder_open.py:749` “the columns listed for it in Keys.” I expected
   to see those columns in the editor. I’d need the original workbook to check them.

## Most costly, in order

1. Unexpected ID changes.
2. Uncertainty over what survives saving.
3. Finding the drawing.
