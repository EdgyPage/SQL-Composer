"""SQL Builder, in a notebook (toolbox-9-build tickets 64 and 67; ADRs 0019 and 0020): give a
few rows of each table, from CSVs or pasted, draw your logic as shapes, and save its SQL.

`from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, shows it. This folder,
copied out alone as `sql_builder/`, works without the rest of the Toolbox (ticket 65; ADR 0021):
there, `from sql_builder import SQLBuilder` gives the same, and README.md, beside this file,
says how to set that up. In the Toolbox, import nothing from here.

`drawing.py` holds what is drawn, and what may follow what, and knows no controls; `controls.py`
draws the notebook's own controls from it. They stand on `steps.py`, the steps offered and what
each writes; `pasted.py`, the rows; `files.py`, the CSVs read and the files saved;
`workbook_file.py`, the Formula workbook's file; `saved_words.py`, what a file saved says of
itself; and `picture.py`, the steps drawn. The other
way, someone's SQL as shapes, is `hive_reader.py`'s `read_drawing` (ticket 59): it stands on
`hive_names.py`, `hive_selects.py`, `hive_rows.py` and `hive_formulas.py`, which draw the SQL,
and `hive_check.py`, which holds the drawing to it; `hive_taken.py` puts one in place of the
work here, and `hive_panel.py` shows it. The Hive and the rows are the conversion's, from
`workbooks/builder_answers.py`: nothing here writes Hive. It stands alone: nothing here, nor
anything it imports, reaches a warehouse or a Project.

`core/` and `workbooks/` are the parts the rest of the Toolbox imports from here too, and
`checks.py` the check of the folder an import begins with, with the two functions below.
"""

from __future__ import annotations

import os
import sys
from typing import NoReturn

_PRODUCT = "SQL Builder"
_HERE = os.path.dirname(os.path.abspath(__file__))
# Inside the Toolbox, its own __init__.py, running now, holds a _PRODUCT, and checks every file
# of its folder, these among them. Anywhere else this folder stands alone, and checks itself.
# controls.py asks it too, as what it says of a file saved then names nothing outside.
IS_ALONE = not hasattr(sys.modules.get(__name__.rpartition(".")[0]), "_PRODUCT")
# The folder to copy in again when something is missing, which an import stop is headed by.
_COPIED_WHOLE = os.path.basename(_HERE) if IS_ALONE else __name__.split(".")[0]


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


if not os.path.isfile(os.path.join(_HERE, "checks.py")):
    _stop(
        what=f"{'' if IS_ALONE else 'sql_builder/'}checks.py is missing from the "
        f"{_COPIED_WHOLE} folder.",
        why="The folder checks itself when it is imported, and can't without that file.",
        fix=f"Delete the {_COPIED_WHOLE} folder, then copy the whole folder in again from the "
        "download.",
        folder=_COPIED_WHOLE,
    )

if IS_ALONE:
    from . import checks

    checks.check_python(_PRODUCT, _COPIED_WHOLE)
    _VERSION_FILE = checks.read_version_file(_HERE, _PRODUCT, _COPIED_WHOLE)
    checks.check_folder(_HERE, _PRODUCT, _VERSION_FILE, _COPIED_WHOLE)
    # Which SQL Builder this is: the Toolbox's version it came with.
    VERSION = f"{_PRODUCT} {_VERSION_FILE.version}"

    # Imported only once the folder is known to be whole, and sqlglot to be the one it needs.
    from .core import engine

    engine.check_installed(_PRODUCT)

    from .controls import SQLBuilder

    __all__ = ["SQLBuilder", "VERSION"]
