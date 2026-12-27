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
such as from tables.ops.jobs import jobs, and from warehouse import query, execute take their
place.

TOOLBOX_VERSION is the feature number, raised only when a big feature lands. VERSION is the
full text, which also says when this copy was exported. Both are read from the folder's
version.txt, the one place the version is written.

>>> TOOLBOX_VERSION
'9.0'
>>> VERSION
'sqlglot Composer 9.0, ...'
"""  # noqa: E501 - the import line is one line, to copy as it is

from __future__ import annotations

import os

# The folder this file belongs in, and the name its version.txt gives the Toolbox.
_FOLDER = "sqlglot_composer"
_PRODUCT = "sqlglot Composer"

_HERE = os.path.dirname(os.path.abspath(__file__))
# The folder the import found, which a stop is headed by, even if you renamed it.
_IMPORTING = os.path.basename(_HERE)


# sql_builder/ also works copied out alone, so it holds the check of the folder and the message
# every other stop is written with. Where someone moved it out, this one is written here.
if not os.path.isfile(os.path.join(_HERE, "sql_builder", "__init__.py")):
    raise ImportError(
        f"{_IMPORTING} stopped on import:"
        f"\n  What happened:  sql_builder/ is missing from the {_IMPORTING} folder."
        "\n  Why it matters: The rest of the Toolbox is built on the files in it. To use SQL "
        "Builder in a place of its own, copy that folder, and leave it here too."
        f"\n  Usual fix:      Delete the {_IMPORTING} folder, then copy the whole folder in "
        "again from the download."
        "\n  Opt-out:        none - this one can't be switched off.")

from .sql_builder import checks  # noqa: E402

checks.check_python(_PRODUCT, _IMPORTING)
_VERSION_FILE = checks.read_version_file(_HERE, _PRODUCT, _IMPORTING)
checks.check_folder(_HERE, _PRODUCT, _VERSION_FILE, _IMPORTING)
TOOLBOX_VERSION = _VERSION_FILE.version

# engine.py checks that sqlglot is installed. It is imported only once the folder is known to
# be whole, and before writing.py, which needs sqlglot.
from .sql_builder.core import engine  # noqa: E402

engine.check_installed(_PRODUCT)

VERSION = checks.version_text(_PRODUCT, _VERSION_FILE)

from .sql_builder.core import writing  # noqa: E402, F401
from .public import *  # noqa: E402, F403
from .public import __all__ as _PUBLIC_NAMES  # noqa: E402

__all__ = ["TOOLBOX_VERSION", "VERSION", *_PUBLIC_NAMES]

# The admin module, imported by name, as `from sqlglot_composer import admin`: the star import
# leaves it out, since its functions change your own Saved tables.
from . import admin  # noqa: E402, F401
# The project module too: an 8.10 Project's own upgrade.ipynb, and the Scheduled runs and
# scripts made before 9, import it and call its functions. In new code everything a Project does
# is a method of Project, above.
from . import project  # noqa: E402, F401
# Three names they may import from here too. The star import leaves them out.
from .older_calls import (  # noqa: E402, F401
    export_hive, seed_copy, write_table_reference,
)

# Imported inside a Project that an older Toolbox last wrote, it warns: run project.upgrade().
# After a newer one did, it warns too: copy that one in.
from .upgrade_driver import warn_if_another_version_wrote_it  # noqa: E402

warn_if_another_version_wrote_it()
