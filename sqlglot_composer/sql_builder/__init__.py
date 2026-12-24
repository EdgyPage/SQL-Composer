"""SQL Builder, in a notebook (toolbox-9-build ticket 64; ADR 0019): paste a few rows of each
table, or read them through your `query`, draw your logic as shapes, and copy the Hive.

`from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, shows it. Import
nothing from here. `drawing.py` holds what is drawn, and what may follow what, and knows no
controls; `controls.py` draws the notebook's own controls from it. They stand on `steps.py`, the
steps offered and what each writes; `pasted.py`, the rows; `workbook_file.py`, the Formula
workbook's file; and `picture.py`, the steps drawn. The Hive and the rows are the conversion's,
from `workbooks/builder_answers.py`: nothing here writes Hive.
"""
