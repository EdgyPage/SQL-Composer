"""SQL Builder, in a notebook (toolbox-9-build tickets 64 and 67; ADRs 0019 and 0020): give a
few rows of each table, from CSVs or pasted, draw your logic as shapes, and save its SQL.

`from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, shows it. Import
nothing from here. `drawing.py` holds what is drawn, and what may follow what, and knows no
controls; `controls.py` draws the notebook's own controls from it. They stand on `steps.py`, the
steps offered and what each writes; `pasted.py`, the rows; `files.py`, the CSVs read and the
files saved; `workbook_file.py`, the Formula workbook's file; and `picture.py`, the steps drawn.
The Hive and the rows are the conversion's, from `workbooks/builder_answers.py`: nothing here
writes Hive. It stands alone: nothing here, nor anything it imports, reaches a warehouse or a
Project.

`core/` and `workbooks/` are the parts the rest of the Toolbox imports from here too, and
`checks.py` the check of the folder an import begins with, with the two functions below.
"""

from __future__ import annotations

from typing import NoReturn


def _four_part_message(what: str, why: str, fix: str, opt_out: str | None) -> str:
    """The one shape every refusal and Warning message has, and every import stop too.

    It lives here, not in refusals.py, because the import self-check needs it before any
    other file in the folder can be trusted, or even found.
    """
    if opt_out is None:
        opt_out = "none - this one can't be switched off."
    return (
        f"\n  What happened:  {what}"
        f"\n  Why it matters: {why}"
        f"\n  Usual fix:      {fix}"
        f"\n  Opt-out:        {opt_out}"
    )


def _stop(what: str, why: str, fix: str, folder: str) -> NoReturn:
    """Stop the import of `folder`, the one you imported, with the four-part message. No import
    stop can be switched off."""
    raise ImportError(f"{folder} stopped on import:"
                      + _four_part_message(what=what, why=why, fix=fix, opt_out=None))
