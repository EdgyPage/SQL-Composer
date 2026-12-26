"""The Toolbox's folder, `sqlglot_composer/`, defined once for every tool and test on `dev`.

From 6.0 the Toolbox is this one folder (ADR 0008 and ADR 0009). It holds every function a user
calls, the import self-check, `version.txt`, which names its version, and since
Toolbox 9 a `.gitignore`, `GITIGNORE`, and its subfolders, `SUBFOLDERS`: `CORE`, the engine, and
`SQL_BUILDER`, which holds what the engine stands on too, `writing.py`, which writes a Statement
as Hive with sqlglot, and `engine.py`, which checks sqlglot (toolbox-9-build ticket 65).

The Example database is not in it: since Toolbox 8.7 (ticket 12) it is dev's alone, the package
`EXAMPLE_DATABASE` beside the folder, which no Toolbox file imports.

Nor are the pages (Toolbox 8.7, ticket 13): main's `docs/`, `DOCS`, holds them, written on dev
into `DOCS_ON_DEV`. They are the how-to page, which `tools/how_to_page.py` writes; the Example
gallery, `tools/example_gallery.py`'s; the Workflows overview, `tools/workflows_page.py`'s; and
the Example projects page, `tools/example_projects_page.py`'s, which links each Example
project's lineage pages, shipped beside it at `lineage_pages`' paths.

What a file may import besides the standard library and its own folder is `may_import`'s answer,
and `imports_outside` lists every import that breaks it. One file is loaded from outside the
folder, alone: the workbook reader, `WORKBOOK_READER`, which `WORKBOOK_READER_LOADED_BY` loads
by the folder's path (Toolbox 8.9, ticket 01), so it may import nothing but the standard
library.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

FOLDER = "sqlglot_composer"
PRODUCT = "sqlglot Composer"
LIBRARY = "sqlglot"
# Dev's Example database, beside the folder at the repo's top: never shipped, never imported by
# the Toolbox (Toolbox 8.7, ticket 12).
EXAMPLE_DATABASE = "example_database"
# The only files that may import sqlglot, by their paths in the folder: writing.py writes Hive
# with it, engine.py checks it, core/compared_hive.py compares two queries' trees
# (toolbox-9-build ticket 65), onboarding/converting.py reads someone else's Hive with it, for
# a Conversion (Toolbox 7.2, ticket 05), onboarding/script_events.py what its scripts do to each
# table (toolbox-9-build ticket 63), onboarding/older_conversions.py the write() an older
# convert made of them (ticket 70), and onboarding/pivot_filters.py the Pivot filters Hive
# marks; workbooks/ writes a Formula workbook's Hive as its trees: hive.py, formulas.py,
# power_query.py, totals.py and, for its PivotTables, pivot_hive.py; core/lean_hive.py keeps any
# query's CTEs lean (Toolbox 8.9, tickets 04 to 07); hive_executor.py runs Hive on sqlglot's own
# executor, on this computer, and workbooks/check.py runs a workbook's finals on it, the
# Workbook check (ticket 09); workbooks/builder_answers.py answers SQL Builder with
# both (toolbox-9-build ticket 58); and sql_builder/'s hive_*.py files read someone's SQL as
# shapes, and check them by it (ticket 59).
LIBRARY_FILES = ("core/compared_hive.py", "sql_builder/core/writing.py",
                 "sql_builder/core/engine.py", "sql_builder/core/lean_hive.py",
                 "sql_builder/hive_check.py", "sql_builder/hive_executor.py",
                 "sql_builder/hive_formulas.py", "sql_builder/hive_names.py",
                 "sql_builder/hive_reader.py", "sql_builder/hive_rows.py",
                 "sql_builder/hive_selects.py",
                 "onboarding/converting.py", "onboarding/older_conversions.py",
                 "onboarding/pivot_filters.py", "onboarding/script_events.py",
                 "sql_builder/workbooks/builder_answers.py", "sql_builder/workbooks/check.py",
                 "sql_builder/workbooks/formulas.py", "sql_builder/workbooks/hive.py",
                 "sql_builder/workbooks/pivot_hive.py", "sql_builder/workbooks/power_query.py",
                 "sql_builder/workbooks/totals.py")
# The engine (Toolbox 9, toolbox-9-build ticket 02; planning 08 Q1): the files that turn the
# user's logic into Hive, in the subfolder CORE. What they stand on that SQL Builder stands on
# too is SQL_BUILDER_CORE's. The shell, every other file, stays at the folder's top.
CORE = "core"
CORE_FILES = ("__init__.py", "calculations.py", "clauses.py", "compared_hive.py",
              "conditions.py", "describe.py", "joins.py", "keys.py", "kinds.py", "refusals.py",
              "run_values.py", "script_tags.py", "stacking.py", "tables.py", "windows.py")
# Lineage (toolbox-9-build ticket 18): the Lineage state, the Lineage difference, the Project
# lineage page and the lineage of a Statement, graph.py, in the subfolder LINEAGE.
LINEAGE = "lineage"
LINEAGE_FILES = ("__init__.py", "effective_logic.py", "graph.py", "lineage_difference.py",
                 "lineage_state.py", "project_lineage.py")
# One-time Project actions (toolbox-9-build ticket 10), imported from onboarding alone, with the
# one reader of someone else's Hive, converting.py (ticket 49).
ONBOARDING = "onboarding"
ONBOARDING_FILES = ("__init__.py", "adding.py", "carried.py", "compared_rows.py",
                    "comparison.py", "conversion.py", "converting.py", "files.py",
                    "older_conversions.py", "older_rows.py", "pivot_filters.py",
                    "script_events.py", "scripts.py", "workbook.py",
                    "workbook_conversion.py")
# The one import of onboarding/ from outside it: the Upgrade to 9 and project.check() read
# again the scripts an older convert turned into tables (toolbox-9-build ticket 70), inside a
# function, as onboarding/ imports the Project.
READS_ONBOARDING = ("upgrade_driver.py", ".onboarding.older_conversions")
# A Formula workbook read, written as Hive and checked (toolbox-9-build ticket 49). It is in
# sql_builder/ as SQL Builder reads it too, and it may not import onboarding/.
WORKBOOKS = "sql_builder/workbooks"
WORKBOOKS_FILES = ("__init__.py", "builder_answers.py", "check.py", "formula_reader.py",
                   "formulas.py", "hive.py", "m_reader.py", "pivot_hive.py", "power_query.py",
                   "reader.py", "totals.py")
# A Scheduled run's Run days, Run log and notebook Template.
SCHEDULE = "schedule"
SCHEDULE_FILES = ("__init__.py", "backfill.py", "logs.py", "template.py")
# SQL Builder, in a notebook (toolbox-9-build ticket 64; ADR 0019). `empty.xlsx`, which
# `tools/sql_builder_workbook.py` writes, holds the names of an Excel file's formats.
SQL_BUILDER = "sql_builder"
# The folder works copied out alone too (ticket 65; ADR 0021), so it holds the first page, the
# requirements, the license and the version file such a copy needs, and imports nothing outside.
SQL_BUILDER_FILES = ("LICENSE", "README.md", "__init__.py", "checks.py", "controls.py",
                     "drawing.py", "empty.xlsx", "files.py", "hive_check.py",
                     "hive_executor.py", "hive_formulas.py", "hive_names.py", "hive_panel.py",
                     "hive_reader.py", "hive_rows.py", "hive_selects.py", "hive_taken.py",
                     "html_page.py", "pasted.py", "picture.py", "requirements.txt",
                     "saved_words.py", "steps.py", "version.txt", "workbook_file.py")
SQL_BUILDER_PRODUCT = "SQL Builder"
# What the engine and SQL Builder both stand on (toolbox-9-build ticket 65).
SQL_BUILDER_CORE = "sql_builder/core"
SQL_BUILDER_CORE_FILES = ("__init__.py", "engine.py", "hive_types.py", "lean_hive.py",
                          "shared.py", "trees.py", "writing.py")
# The files that draw a notebook's controls: they may import ipywidgets, which a user may do
# without.
CONTROLS_FILES = ("sql_builder/controls.py", "sql_builder/hive_panel.py")
CONTROLS_LIBRARY = "ipywidgets"
# Each subfolder of the folder, by its path in it, with its files.
SUBFOLDERS = {CORE: CORE_FILES, LINEAGE: LINEAGE_FILES, ONBOARDING: ONBOARDING_FILES,
              SCHEDULE: SCHEDULE_FILES, SQL_BUILDER: SQL_BUILDER_FILES,
              SQL_BUILDER_CORE: SQL_BUILDER_CORE_FILES, WORKBOOKS: WORKBOOKS_FILES}
# The .py files at the folder's top. saved_tables.py and project.py, a table's file and a
# Project in 9 (toolbox-9-build 04, 06; ADR 0018), import what every shell file may. Nothing
# outside onboarding/ may import it, but for READS_ONBOARDING, and the upgrade_*.py files hold
# what only the Upgrade needs of 8.x.
PYTHON_FILES = ("__init__.py", "admin.py", "column_changes.py", "comparisons.py",
                "decision_types.py", "notebooks.py", "older_calls.py", "project.py",
                "project_databases.py",
                "project_files.py", "project_log.py", "project_making.py", "project_shared.py",
                "project_templates.py", "public.py", "python_steps.py", "running.py",
                "saved_tables.py", "scheduled_runs.py", "table_files.py", "table_logic.py",
                "unchecked.py", "upgrade_admin.py", "upgrade_driver.py", "upgrade_files.py",
                "upgrade_notebooks.py", "upgrade_proof.py", "upgrade_runs.py",
                "upgrade_tables.py", "upgrade_templates.py", "upgrade_workflows.py",
                "upgrades.py", "upkeep.py")
# The workbook reader (Toolbox 8.9, ticket 01; ADR 0016), the one reader of an Excel workbook,
# and the one file outside the folder that loads it. That file writes a workbook as text for a
# Copilot chat with nothing but Python, so it loads the reader alone, by its folder's path,
# never through the Toolbox's __init__.py, which checks sqlglot: the reader may import the
# standard library alone, and nothing of its own folder.
WORKBOOK_READER = "sql_builder/workbooks/reader.py"
WORKBOOK_READER_LOADED_BY = "copilot/workbook_text.py"
# The one file that says which Toolbox version the folder is (ADR 0013). On dev it holds the
# version alone; the export adds when it was exported, from which commit, and each file's hash.
VERSION_FILE = "version.txt"
# What keeps a line of a user's own .gitignore, such as *.xlsx, from leaving a file of the
# folder out of their commit (toolbox-9-build ticket 91).
GITIGNORE = ".gitignore"
# Every name one listing of the folder's top shows: its own files and, though not files, its
# subfolders. PATHS, below, names the files inside them as well.
FILES = PYTHON_FILES + (VERSION_FILE, GITIGNORE,
                        *(name for name in SUBFOLDERS if "/" not in name))
# Every file the folder holds, by its path in the folder, such as "core/writing.py": the list
# the export checks the folder against: version.txt and each file it hashes.
PATHS = PYTHON_FILES + (VERSION_FILE, GITIGNORE)
for _folder, _names in SUBFOLDERS.items():
    PATHS += tuple(f"{_folder}/{name}" for name in _names)

# Main's docs/ and where dev writes it: the pages a user reads in place of code (Toolbox 8.7,
# ticket 13). Dev's own docs/ holds its other files, which never ship.
DOCS = "docs"
DOCS_ON_DEV = "docs/main"
PAGES = ("examples.html", "example_projects.html", "how_to.html", "workflows.html")
# Dev's Example projects, which main doesn't hold: the Example projects page shows them, and
# their lineage pages ship beside it, in docs/example_projects/.
EXAMPLE_PROJECTS = "example_projects"


def lineage_pages(root: Path) -> dict[str, Path]:
    """Each Example project's lineage page under `root`, dev's checkout, by the path main's
    docs/ holds it at, such as example_projects/starter/tables/t/lineage/x.html, the same path
    as on dev, below docs/."""
    return {path.relative_to(root).as_posix(): path
            for path in sorted((root / EXAMPLE_PROJECTS).glob("*/**/lineage/*.html"))}

# What every Toolbox file may import, besides the standard library and its own folder.
SHARED_IMPORTS = frozenset({"pandas", "numpy"})


def may_import(file: str) -> frozenset[str]:
    """What a Toolbox file, by its path in the folder, may import besides the standard library
    and its own folder: the workbook reader, nothing, nor its own folder. A file of SQL
    Builder's folder may import neither pandas nor numpy, which a copy of it alone doesn't ask
    for."""
    if file == WORKBOOK_READER:
        return frozenset()
    if file in CONTROLS_FILES:
        return frozenset({CONTROLS_LIBRARY})
    if file.startswith(f"{SQL_BUILDER}/"):
        return frozenset({LIBRARY}) if file in LIBRARY_FILES else frozenset()
    if file in LIBRARY_FILES:
        return SHARED_IMPORTS | {LIBRARY}
    return SHARED_IMPORTS


def imports_outside(folder: Path) -> list[str]:
    """Each import in the Toolbox's folder and every subfolder of it that `may_import`
    refuses, as "<file> imports <name>", such as "core/clauses.py imports sqlglot", and each
    import of its own folder in the workbook reader, which is loaded alone, as
    "sql_builder/workbooks/reader.py imports .<name>". Nothing outside onboarding/ imports it,
    but for READS_ONBOARDING, and SQL Builder's folder imports nothing of the Toolbox outside
    itself."""
    found = []
    for path in sorted(folder.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        named = path.relative_to(folder).as_posix()
        allowed = sys.stdlib_module_names | may_import(named) | {"__future__"}
        found += [f"{named} imports {name}" for name in _imported(path)
                  if name.split(".")[0] not in allowed]
        if path.relative_to(folder).parts[0] != ONBOARDING:
            for name in _imported_relatively(path):
                if (named, name) == READS_ONBOARDING:
                    continue
                if (named == WORKBOOK_READER or name.lstrip(".").split(".")[0] == ONBOARDING
                        or _leaves_sql_builder(path.relative_to(folder), name)):
                    found.append(f"{named} imports {name}")
    return found


def _leaves_sql_builder(file: Path, name: str) -> bool:
    """Whether a relative import, such as "..running", in a file of the Toolbox's folder, by its
    path in it, leads out of SQL Builder's folder. Each dot after the first is a folder up."""
    if file.parts[0] != SQL_BUILDER:
        return False
    dots = len(name) - len(name.lstrip("."))
    return dots >= len(file.parts)


def _imported(path: Path) -> list[str]:
    """Every module a file imports by name; its own folder's, imported relatively, aren't
    listed."""
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.append(node.module or "")
    return names


def _imported_relatively(path: Path) -> list[str]:
    """Every module a file imports from its own folder, relatively, such as ".shared"."""
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level > 0:
            prefix = "." * node.level
            if node.module:
                names.append(prefix + node.module)
            else:
                names += [prefix + alias.name for alias in node.names]
    return names
