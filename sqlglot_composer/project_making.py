"""What a Project action makes in a Project: warehouse.py, a Building block and a Scheduled
run's notebook, each from its Template, and the names and imports checked before one is made or
archived.
"""

from __future__ import annotations

import keyword
import re
from pathlib import Path

from .core.refusals import refuse
from .core.shared import in_words, python_literal, singular_or_plural, with_article
from .notebooks import read_cells_if_readable, template_cells, write_notebook
from .project_files import BUILDING_BLOCK, SCHEDULED_RUN, TABLE_FOLDER
from .project_shared import ProjectReport, filled_template

WAREHOUSE = "warehouse.py"
# The Template a Building block is made from, in admin/templates/.
BLOCK_TEMPLATE = "building_block"
# The Template a Scheduled run's notebook is made from (Toolbox 8.6).
SCHEDULED_RUN_TEMPLATE = "scheduled_run"
WAREHOUSE_TEXT = r'''"""warehouse - connect, which takes your connection, and its two calls.

Why: every notebook in the Project reaches the warehouse through query and execute, so a change
to how you reach it is made here, once.

Each notebook runs on its own, so each gives its connection at its top, in its setup cell, with
connect(your_connection), before it calls query or execute; until it does, they refuse. Your
connection is an object whose query(sql) runs Hive that gives back rows and gives them back as
a pandas DataFrame, and whose execute(sql) runs Hive that changes something: whatever it gives
back, execute drops. You pick which of query and execute sends each Statement, by calling
run_query(s, query) for what gives back rows, as a SELECT does, or run_execute(s, execute)
for what changes something, as a write does; a Scheduled run's Run cell,
built.run(query, execute), picks for each of its Statements the same way. You edit nothing
here, unless your connection names its two calls another way: then change the calls query and
execute make below, and the names connect checks for, ("query", "execute"), to yours. Let your
connection's two calls share one session, so a Session setting sent through execute holds for
what is sent after it; and let each raise when the warehouse reports a failure, since the
Toolbox knows a step failed only when your connection raises. Keep it importing nothing from
references/, building_blocks/ or tables/, so any notebook or script of yours can import it.
"""

from typing import NoReturn

import pandas as pd

# The connection this notebook gave connect(...): None until it connects.
_connection = None


def connect(connection: object) -> None:
    """Set the connection query and execute pass each Hive string to, such as connect(conn),
    where conn is your team's connection: an object with a query(sql) and an execute(sql)."""
    global _connection
    missing = [call for call in ("query", "execute")
               if not callable(getattr(connection, call, None))]
    if missing:
        calls = " or ".join(f"{call}(sql)" for call in missing)
        _refuse(
            what=f"The connection given to connect(...), a {type(connection).__name__}, "
            f"has no {calls} to call.",
            why="query passes each Hive string that gives back rows to your connection's "
            "query(sql), and execute each one that changes something to its execute(sql), "
            "so your connection needs both.",
            fix="Pass connect(...) the connection itself, the object with both, such as "
            "connect(conn), where conn is your team's connection. If yours names them another "
            "way, change the functions in your Project's warehouse.py: the names connect "
            "checks for, (\"query\", \"execute\"), and the calls query and execute make.",
            error=TypeError,
        )
    _connection = connection


def query(hive: str) -> pd.DataFrame:
    """Run a Hive string that gives back rows, and give them back as a pandas DataFrame."""
    _check_connected("query")
    return _connection.query(hive)


def execute(hive: str) -> None:
    """Run a Hive string that changes something, such as a write, and give back nothing."""
    _check_connected("execute")
    _connection.execute(hive)


def _check_connected(call: str) -> None:
    """Refuse a call to query or execute made before this notebook connected."""
    if _connection is None:
        _refuse(
            what=f"No connection: call connect(...) first. {call}(...) was called before this "
            "notebook gave warehouse.py its connection.",
            why="Each notebook runs on its own, in a Python of its own, so each connects at "
            "its top: a connection given in another notebook, or before this one's kernel "
            "restarted, isn't this one's.",
            fix="In this notebook's setup cell, at its top, fill in the line connect(...) "
            "under its from warehouse import line with your connection, such as connect(conn), "
            "where conn is your team's connection, then run that cell again.",
            error=RuntimeError,
        )


def _refuse(what: str, why: str, fix: str, error: type[Exception]) -> NoReturn:
    """Stop, with the four parts every refusal of the Toolbox has."""
    raise error(f"\n  What happened:  {what}"
                f"\n  Why it matters: {why}"
                f"\n  Usual fix:      {fix}"
                "\n  Opt-out:        none - this one can't be switched off.")
'''


def write_building_block(root: Path, name: str, call: str, *,
                         restore_template: str | None = None) -> ProjectReport:
    """Make a Building block from the Project's Template after checking its name."""
    shown = BUILDING_BLOCK.shown(name)
    template = _project_template(root, BLOCK_TEMPLATE, call, "Building block", restore_template)
    # A Template from before 7.0 also has <BLOCK_NAME>, the name in quotes.
    fills = {"<BLOCK>": name, "<BLOCK_NAME>": python_literal(name)}
    try:
        with open(BUILDING_BLOCK.path(root, name), "x", encoding="utf-8") as block:
            block.write(filled_template(template, fills))
    except FileExistsError:
        refuse(what=f"{call} found {shown} already in this Project.",
               why="Making this Building block again would write over your file.",
               fix=f"Open {shown} or give the new Building block a name of its own.",
               error=FileExistsError)
    return ProjectReport([f"Wrote {shown}, from admin/templates/{BLOCK_TEMPLATE}.py:",
                          "fill in its <...> and TODO lines."])


def check_no_block_imports(root: Path, name: str, call: str, *, table_files: bool = False
                           ) -> None:
    """Refuse to archive a Building block while another file imports it."""
    importers = _importers(root, name, table_files)
    if importers:
        fix = f"Take the import of {name} out of each, and what reads it, then remove it."
        if table_files:
            fix = (f"In each file, replace the code that uses {name} and remove its import. "
                   f"Then run {call} again.")
        refuse(
            what=f"{call}: {in_words(importers)} still "
            f"{singular_or_plural(len(importers), 'imports', 'import')} "
            f"{BUILDING_BLOCK.shown(name)}.",
            why="Without the Building block, each would stop at its import.",
            fix=fix,
            error=ValueError,
        )


def check_block_name(name: object, call: str, *, scheduled_run_too: bool = False,
                     table_tip: str = ' A table, such as "ops.jobs", is made with '
                     "project.new_table(...) or project.add_references(...).") -> None:
    """Refuse a Building block's name that Python couldn't import it by: with
    `scheduled_run_too`, as register reads a name with no dot, a Scheduled run's too."""
    shown = "a Building block or a Scheduled run" if scheduled_run_too else "a Building block"
    named_too = (" A Scheduled run's folder and notebook are named by it, as "
                 "scheduled_runs/weekly/weekly.ipynb." if scheduled_run_too else "")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        refuse(
            what=f"{call}: {name!r} isn't a name Python can import {shown} by.",
            why="A notebook imports a Building block by its file's name, as from "
            "building_blocks.runs_per_job import runs_per_job, so the name is letters, digits "
            f"and _, not starting with a digit.{named_too}",
            fix=f'Write it like "runs_per_job".{table_tip}',
            error=ValueError,
        )
    if keyword.iskeyword(name) or (name.startswith("__") and name.endswith("__")):
        refuse(
            what=f"{call}: {name} is a name Python keeps for itself.",
            why="A notebook imports a Building block by its name, and Python can't import "
            f"one named so.{named_too}",
            fix=f'Name it something else, such as "{name.strip("_")}_block".',
            error=ValueError,
        )


def _importers(root: Path, name: str, table_files: bool) -> list[str]:
    """Each file that imports the Building block `name`. In 9, check the table files and
    Scheduled runs in place of the Table notebooks. Check other Building blocks in both."""
    imports = re.compile(rf"\bbuilding_blocks\.{name}\b"
                         rf"|\bfrom\s+building_blocks\s+import\b[^\n]*\b{name}\b")
    if table_files:
        files = sorted((root / TABLE_FOLDER.folder).glob("*/*.py"))
        files += sorted((root / SCHEDULED_RUN.folder).glob("*/*.ipynb"))
    else:
        files = sorted((root / TABLE_FOLDER.folder).glob("*/*.ipynb"))
    files += [block for block in sorted((root / BUILDING_BLOCK.folder).glob("*.py"))
              if block.stem != name]
    found = []
    for path in files:
        if path.suffix == ".ipynb":
            cells = read_cells_if_readable(path) or []
            code = [text for kind, text in cells if kind == "code"]
        else:
            code = [path.read_text(encoding="utf-8")]
        if any(_imports_block(text, name, imports, table_files) for text in code):
            found.append(path.relative_to(root).as_posix())
    return found


def _imports_block(text: str, name: str, imports: re.Pattern[str], table_files: bool) -> bool:
    """Check Python imports in 9, including imports split over lines. Keep the text search
    for 8 and for unfinished files that don't parse yet."""
    if table_files:
        from . import project_9  # project_9.py imports this file

        try:
            return f"{BUILDING_BLOCK.folder}.{name}" in project_9.modules_imported(text)
        except SyntaxError:
            pass
    return bool(imports.search(text))


def write_scheduled_run_notebook(root: Path, name: str, call: str, *,
                                 restore_template: str | None = None) -> None:
    """Make a new folder and notebook from the Project's own Scheduled run Template."""
    folder = SCHEDULED_RUN.path(root, name)
    template = _project_template(root, SCHEDULED_RUN_TEMPLATE, call, "Scheduled run",
                                 restore_template)
    text = filled_template(template, {"<NAME>": name})
    folder.mkdir(parents=True)
    write_notebook(folder / f"{name}.ipynb", template_cells(text))


def _project_template(root: Path, name: str, call: str, kind: str,
                      restore_template: str | None) -> str:
    """Read the Project's own Template, or say how to put it back."""
    template = root / "admin" / "templates" / f"{name}.py"
    if not template.is_file():
        if restore_template is None:
            restore_template = ("Put it back with project.start(), run again in this Project: "
                                "it adds only what start() makes and the Project is missing, "
                                "and writes over nothing.")
        subject = with_article(kind)
        refuse(
            what=f"{call}: there is no admin/templates/{name}.py to make it from.",
            why=f"{subject[0].upper()}{subject[1:]} is made from the Project's own Template, "
            "which start() wrote into admin/templates/.",
            fix=restore_template,
            error=FileNotFoundError,
        )
    return template.read_text(encoding="utf-8")


def check_scheduled_run_name(name: object, call: str) -> None:
    """Refuse a Scheduled run's name that Python couldn't import, as its folder and notebook
    are named by it."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        refuse(
            what=f"{call}: {name!r} isn't a name Python can import, which a Scheduled run's "
            "name is.",
            why="Its folder and its notebook are named by it, as scheduled_runs/weekly/"
            "weekly.ipynb, so the name is letters, digits and _, not starting with a digit, as "
            "a scheduler and Python read a name.",
            fix='Write it like "weekly" or "team_days_weekly".',
            error=ValueError,
        )
    if keyword.iskeyword(name) or (name.startswith("__") and name.endswith("__")):
        refuse(
            what=f"{call}: {name} is a name Python keeps for itself, so it can't name a "
            "Scheduled run.",
            why="Its folder and its notebook are named by it, and Python can't import a name "
            "it keeps for itself.",
            fix=f'Name it something else, such as "{name.strip("_")}_run".',
            error=ValueError,
        )


# The package of Building blocks' prod copies, in building_blocks/ (Toolbox 8.5).
PROD_BLOCKS_PACKAGE = "prod"
