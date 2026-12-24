"""SQL Builder, in a notebook (toolbox-9-build tickets 64 and 67; ADRs 0019 and 0020): give a
few rows of each table, from CSVs or pasted, draw your logic as shapes, and save its SQL.

`from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, shows it. Import
nothing from here. `drawing.py` holds what is drawn, and what may follow what, and knows no
controls; `controls.py` draws the notebook's own controls from it. They stand on `steps.py`, the
steps offered and what each writes; `pasted.py`, the rows; `files.py`, the CSVs read and the
files saved; `workbook_file.py`, the Formula workbook's file; and `picture.py`, the steps drawn.
The other way, someone's SQL as shapes, is `hive_reader.py`'s `read_drawing` (ticket 59): it
stands on `hive_names.py`, `hive_selects.py`, `hive_rows.py` and `hive_formulas.py`, which draw
the SQL, and `hive_check.py`, which holds the drawing to it; `hive_taken.py` puts one in place
of the work here, and `hive_panel.py` shows it.
The Hive and the rows are the conversion's, from `workbooks/builder_answers.py`: nothing here
writes Hive. It stands alone: nothing here, nor anything it imports, reaches a warehouse or a
Project.
"""
