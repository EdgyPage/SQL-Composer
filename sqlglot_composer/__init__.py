"""Write Hive SQL as Python, one clause function per SQL clause.

Import everything from here, never from a file inside the folder:

    from sqlglot_composer import statement, SELECT, AS, FROM, WHERE, GROUP_BY, to_hive, run_query

A Project keeps each table in a file of its own. Its files and notebooks import three more:

    from sqlglot_composer import Project, SavedTable, Table

Project.start() starts a Project in the folder you're working in, and help(Project) says how to
open one. Table(...) describes a table you read, and SavedTable(...) one you write.

The Toolbox is this one folder. To update, delete it, copy it in again from the download and
restart the kernel. It checks itself when imported. If a file is missing or extra, if its
version.txt is missing or unreadable, or if this Python can't run the Toolbox, it stops and
says what happened, why it matters and the usual fix. A file that differs from the download,
edited by hand or pasted from another download, only warns.

In the examples help() shows, jobs, job_runs, run_alerts and the other ops tables are the
Example database's Table references, made-up tables the examples were run on, and query and
execute stand in for your Project's, connected. In your own notebook, your Table references,
such as from references import ops, and from warehouse import query, execute take their place.

TOOLBOX_VERSION is the feature number, raised only when a big feature lands. VERSION is the
full text, which also says when this copy was exported. Both are read from the folder's
version.txt, the one place the version is written.

>>> TOOLBOX_VERSION
'8.13'
>>> VERSION
'sqlglot Composer 8.13, ...'
"""  # noqa: E501 - the import line is one line, to copy as it is

from __future__ import annotations

import importlib
import os
from types import ModuleType
from typing import NoReturn

# The folder this file belongs in, and the name its version.txt gives the Toolbox.
_FOLDER = "sqlglot_composer"
_PRODUCT = "sqlglot Composer"

_HERE = os.path.dirname(os.path.abspath(__file__))
# The folder the import found, which a stop is headed by, even if you renamed it.
_IMPORTING = os.path.basename(_HERE)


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
        what=f"checks.py is missing from the {_IMPORTING} folder.",
        why="The folder checks itself when it is imported, and can't without that file.",
        fix=f"Delete the {_IMPORTING} folder, then copy the whole folder in again from the "
        "download.",
        folder=_IMPORTING,
    )

from . import checks  # noqa: E402

checks.check_python(_PRODUCT, _IMPORTING)
_VERSION_FILE = checks.read_version_file(_HERE, _PRODUCT, _IMPORTING)
checks.check_folder(_HERE, _PRODUCT, _VERSION_FILE, _IMPORTING)
TOOLBOX_VERSION = _VERSION_FILE.version

# engine.py checks that sqlglot is installed. It is imported only once the folder is known to
# be whole, and before writing.py, which needs sqlglot.
from .core import engine  # noqa: E402

engine.check_installed()

VERSION = checks.version_text(_PRODUCT, _VERSION_FILE)

from .core import writing  # noqa: E402, F401
from .public import *  # noqa: E402, F403
from .public import __all__ as _PUBLIC_NAMES  # noqa: E402

__all__ = ["TOOLBOX_VERSION", "VERSION", *_PUBLIC_NAMES]

# The admin module, imported by name, as `from sqlglot_composer import admin`: the star import
# leaves it out, since its functions change your own Saved tables.
from . import admin  # noqa: E402, F401


# The project module is imported by name too, as `from sqlglot_composer import project`: its
# functions make and archive a Project's folders and files.
def __getattr__(name: str) -> ModuleType:
    """The project module, imported the first time something asks for it, so the rest of the
    Toolbox works without it. Python calls this for a name the Toolbox doesn't have."""
    if name == "project":
        return importlib.import_module("sqlglot_composer.project")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Imported inside a Project that an older Toolbox last wrote, it warns: run project.upgrade().
from .upgrade_driver import warn_if_behind  # noqa: E402

warn_if_behind()
