"""The project module: a Project's folders and files, made and archived for you, and logged.

It isn't brought by `from sqlglot_composer import *`. Import it by name:

    from sqlglot_composer import project

A Project is the folder you work in, laid out the same way every time:

    your_project/
    ├── sqlglot_composer/    the Toolbox, copied in
    ├── warehouse.py         connect, query and execute: each notebook imports them, and
    │                        gives connect(...) your connection at its top
    ├── admin/               the notebooks you run each time you need one
    │   ├── workflows/       a folder per Workflow, such as new_table/, holding its notebook:
    │   │                    name what it works on in its names cell, and run each step;
    │   │                    convert/ holds a Conversion folder per batch you convert
    │   ├── databases.py     DEV's and PROD's settings, the two Databases you own: each
    │   │                    one's name and the folder its tables go under, set once
    │   ├── sent.csv         each send to the warehouse a notebook of the Project made
    │   ├── admin_log.md     every Project action and Admin statement, oldest first
    │   ├── registry.csv     every Table folder, Table reference, Building block, Scheduled run
    │   │                    and Conversion folder a Project action made
    │   ├── project_version.txt  the Toolbox version that last wrote the Project
    │   ├── upgrade_8.13.md   what an Upgrade did, and a box for each change it left you
    │   ├── lineage.ipynb    record the Lineage state by hand, and write what changed in it
    │   ├── lineage/         the Project's lineage, which export_project_lineage writes;
    │   │                    lineage_state.csv, which record_lineage_state adds to; and what
    │   │                    changed in it, which export_lineage_difference writes
    │   ├── templates/       the Templates new_table, new_block and new_scheduled_run make
    │   │                    files from: yours to edit
    │   └── removed/         what remove_table, remove_reference, remove_block,
    │                        remove_scheduled_run and remove_conversion archived, and each
    │                        file as it was before upgrade or convert changed it
    ├── references/          a Table reference per table, such as ops__job_runs.py, and a
    │                        Database module per Database, such as ops.py: from references
    │                        import ops gives ops.job_runs, and ops.job_runs.status a column
    ├── building_blocks/     a Building block per file, such as runs_per_job.py: a piece
    │   │                    several tables' notebooks share
    │   └── prod/            the prod copy of each one a promoted table uses, which
    │                        project.promote writes
    ├── tables/              a Table folder per Saved table you build
    │   └── mart__daily_job_runs/
    │       ├── mart__daily_job_runs.ipynb
    │       ├── mart__daily_job_runs.hql    its Hive, which the notebook's export_hive()
    │       │                               writes
    │       └── lineage/
    └── scheduled_runs/      a folder per Scheduled run, a notebook an outside scheduler runs
        └── weekly/          top to bottom, which new_scheduled_run makes
            ├── weekly.ipynb
            ├── weekly.hql   its built Hive, to read, which export_run_hive writes
            └── lineage/     its lineage, which export_run_lineage writes

You make three things by hand: the Project's folder, the copy of sqlglot_composer in it, and
the notebook you run start() from.
start() makes the rest of the layout, once, and the Project actions make every file in it.
new_table makes a Table folder and remove_table archives one; new_block makes a Building block
and remove_block archives one; new_run_value writes a Run value's function, a table's latest
Partition, into building_blocks/run_values.py; new_scheduled_run makes a Scheduled run's
folder and notebook, and remove_scheduled_run archives one; add_references writes Table
references in bulk,
remove_reference archives one, register adopts a Table folder, Table reference, Building
block or Scheduled run made by hand, and check reports any made or deleted by hand.
refresh_reference_sheet rebuilds references/reference_sheet.csv, a row per column of every
Table reference. load gives
a Table notebook's logic from anywhere in the Project, and run_tables writes every table, each
before the tables that read it; build_run, in a Scheduled run's notebook, builds the
Statements it names with the writes of each table they read, in that order, and prints their
Hive; export_project_lineage, run by hand from admin/scheduled_runs.ipynb, draws every Saved
table, what reads it and which Scheduled runs write it, export_run_lineage and export_run_hive
write one run's lineage and its built Hive into its folder, and describe_logic lists a table's
logic functions, to paste into Copilot. record_lineage_state adds to
admin/lineage/lineage_state.csv a row for each column whose logic, or Effective logic, changed
since it last ran, and export_lineage_difference writes what changed in it as a page, both
run by hand from admin/lineage.ipynb.
upgrade carries the Project's files
to a newer Toolbox you copied in, marking with `# UPGRADE` what it leaves you to change.
scan_hive reads Hive someone else wrote and says what a Conversion would make; convert makes
each table the Hive writes a Saved table in your Dev Database, its Table folder and Table
reference, marking with `# CONVERSION` each chance the original took, and remove_conversion
archives a batch's folder. Each runs from a notebook
start() writes in admin/, such as
admin/new_block.ipynb; admin/check_references.ipynb checks every Table reference against its
table in the warehouse.

Each of add_references, new_table, register, remove_reference and refresh_reference_sheet
writes the Database modules again from the Table references in references/: one file per
Database, such as references/ops.py, never written by hand. A Table reference with a <...>
still in it, as new_table writes one, is left out until it is filled in.

None of them deletes a file of yours: what they remove moves into admin/removed/, and only a
Database module, which they write, is deleted, once no Table reference names its Database.
add_references sends DESCRIBE through your query, and run_tables, given your execute, writes
your tables; build_run, export_project_lineage, export_run_lineage, export_run_hive and check
send nothing, and read the warehouse only through a Run value's function that reads it, such
as a table's latest Partition, worked out as they build each write, through the connection of
the notebook they run in; the rest never touch the warehouse. start, new_table, new_block,
new_run_value, new_scheduled_run, remove_table, remove_reference, remove_block,
remove_scheduled_run, rename_table, register, add_references, upgrade, record_lineage_state and
export_lineage_difference, the Project actions, each add an entry to admin/admin_log.md, the
log that also keeps every Admin statement run inside the Project. The rest add no entry of
their own: check and load change no file, nor does describe_logic; export_project_lineage
writes only its two files in admin/lineage/, export_run_lineage only its two in the run's
lineage/, and export_run_hive only <name>.hql, and <name>.hivevars beside it while the run's
Hive holds a Hivevar; refresh_reference_sheet writes the Reference sheet and the Database
modules, and no other file; run_tables writes only your tables in the warehouse, though an
Admin or Unchecked statement it sends is logged, as run_execute logs one anywhere.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import dataclasses
import datetime
import difflib
import functools
import hashlib
import importlib
import inspect
import json
import keyword
import re
import shutil
import sys
import textwrap
import warnings
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from types import FrameType
from typing import TYPE_CHECKING, NamedTuple, NoReturn

import pandas as pd

# unchecked.now is read through its module, never imported, so patching it pins every clock.
from . import (converting, decisions, pivot_filters, seeding, unchecked,
               upgrade_tables, upgrades, workbook_conversion, workflows)
from .core import describe, keys, kinds
from .pivot_filters import (PIVOT_FILTERS, pivot_filter_record, pivot_filters_in,
                            with_field_values_of)
from .workbook_conversion import (WORKBOOK_FINALS, BatchWorkbooks, ConvertedWorkbook,
                                  FinalOrigin, WorkbookFinal)
from .workbook_pivot_hive import ConvertedPivotFilter, pivot_filter_text
from .workflows import (BATCH_LIST, BATCH_RECORD, BATCHES, CHECKED_AT, CHECKLIST, COMPARED,
                        COMPARED_AT, CONVERSION, FAILED, FINISHED, NOT_COMPARED, PASSED,
                        REFERENCE_SHEET)
from .admin import drop_table, rename_statement
from .core.clauses import FROM, SELECT, Statement, statement
from .comparisons import compare_hive, compare_with_original
from .notebooks import (LOGIC, cell_as_written, logic_cell, notebook_bytes, read_cells,
                        read_cells_if_readable, template_cells, write_cell_text,
                        write_notebook)
from .project_files import (
    BUILDING_BLOCK,
    CONVERSION_FOLDER,
    DATABASE_TITLE,
    KINDS,
    PROD_BLOCK,
    REFERENCE,
    REGISTRY,
    REMOVED,
    SCHEDULED_RUN,
    TABLE_FOLDER,
    FileKind,
    FilesBefore,
    Registry,
    is_database_module,
    kinds_named_by,
    put_back_if_refused,
    start_registry,
    table_notebook,
    table_references,
    table_stem,
)
from .project_templates import CONNECT_LINES, TEMPLATES
from .schedule import logs
from .python_steps import PythonStep
from .core.hive_types import hive_type_name, is_ordered
from .core.refusals import (AS_IT_WROTE, CHANGED_SINCE, FINISHED_FOLDER, NOT_THE_BATCHS,
                            ConvertStopped, GuardRefused, LoadRefused, RepeatedRowsWarning,
                            callers_frame, four_part_message, need_warehouse_call,
                            overwrite_block, refuse, refuse_overwrite_true,
                            refuse_removed_arguments,
                            stop_before_overwriting, text_version_said,
                            warn_at_callers_line)
from .core.run_values import Hivevar, filled_query
from .running import statement_text, tables_read_by, to_hive, warehouse_closed_for_upgrade
from .core.script_tags import FoundTag, tag_name, tags_in
from .core.shared import (counted, escaped_literal, in_words, items_of, possessive,
                          python_literal, singular_or_plural, split_table_name, with_article)
from .core.conditions import all_of, equals
from .core.tables import (ALIASES_HEADING, TABLE_NAME, Table, Verdict, all_columns, check_key,
                          give_back_folder, need_saved_table, proposed_key_from_rows,
                          table_reference_text, type_family, write_table_reference)
from .unchecked import (
    SessionSettings,
    UncheckedStatement,
    hive_settings,
    inline_code,
    run_values_written,
    script_line,
    write_entry,
)
from .workbook_check import (
    FinalHive,
    WorkbookCheck,
    batch_md_lines,
    check_workbook,
    report_lines,
)
from .workbook_reader import read_workbook

if TYPE_CHECKING:
    # Only a hint names it, and scheduled_runs.py imports this file: imported here, it would
    # make an import cycle.
    from .scheduled_runs import BuiltRun
    from . import project_9, tables_9

__all__ = ["start", "new_table", "remove_table", "new_block", "remove_block", "add_references",
           "remove_reference", "register", "check", "refresh_reference_sheet", "load",
           "run_tables", "upgrade", "scan_hive", "convert",
           "remove_conversion", "do_next", "batch_tables", "compare_batch", "promote",
           "promoted_tables", "table_reference", "write_decisions", "run_workflow",
           "reference_from_logic", "new_run_value", "new_scheduled_run",
           "remove_scheduled_run", "build_run", "export_project_lineage",
           "export_run_lineage", "export_run_hive", "describe_logic",
           "record_lineage_state", "export_lineage_difference", "seed_tables",
           "rename_table", "collate_run_logs"]

# The folders and the file start() makes, which a Project has and a folder about to be one
# can't.
FOLDERS = ("admin", "references", "building_blocks", "tables", "scheduled_runs")
WAREHOUSE = "warehouse.py"
# The admin notebook that records the Lineage state by hand and exports its difference
# (Toolbox 8.8, ticket 07): check() asks for a first recording only where it is there.
LINEAGE_NOTEBOOK = Path("admin") / "lineage.ipynb"
# The one file a Project held before 7.0, in warehouse.py's place: check() reports it.
OLD_SEND = "send.py"
# A converted table's checklist.md's heading, before the table's name.
CHECKLIST_HEADING = "# Checklist: "
# The Workflow a batch of one is made for, when new_table makes a table from its query.
NEW_TABLE_WORKFLOW = "new_table"
# The Template a Building block is made from, in admin/templates/.
BLOCK_TEMPLATE = "building_block"
# The Template a Saved table's Table reference is made from.
REFERENCE_TEMPLATE = "saved_table_reference"
# The Template a Scheduled run's notebook is made from (Toolbox 8.6).
SCHEDULED_RUN_TEMPLATE = "scheduled_run"
# The Reference sheet's columns, the sheet being workflows.REFERENCE_SHEET: one row per column
# of every Table reference, "yes" in partition and in_key for its partition columns and the
# Key's columns, and the column's Aliases and description.
SHEET_COLUMNS = ["table", "column", "type", "partition", "in_key", "aliases",
                 "description", "exported_at"]

# What warehouse.py's query and execute say first, as a RuntimeError, when called before the
# notebook connected (Toolbox 8.6): a Project action that adds a Table reference for you reads
# it as no connection given, and stops before it writes anything.
NO_CONNECTION = "No connection: call connect(...) first."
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

# The first code cell of every admin notebook: the Project folder, one up, on Python's path.
ADMIN_PATH_LINES = [
    "import pathlib",
    "import sys",
    "sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project: one up from admin/",
    "",
    "from sqlglot_composer import project",
]
# The first code cell of every Workflow's notebook: the Project folder, three up from
# admin/workflows/<name>/, on Python's path, the warehouse's two calls, and the line that
# connects them to the user's connection.
WORKFLOW_PATH_LINES = [
    "import pathlib",
    "import sys",
    "sys.path.insert(0, str(pathlib.Path.cwd().parents[2]))  # the Project: three up",
    "",
    "from sqlglot_composer import admin, hive_settings, project, run_execute, run_query, "
    "show_hive",
    "from warehouse import connect, query, execute",
    *CONNECT_LINES.split("\n"),
]
# admin/databases.py: the two Databases the user owns, set once (help(project)).
DATABASES = Path("admin") / "databases.py"
DATABASES_TEXT = '''"""databases - the settings of the two Databases you own: DEV, where
you build and check tables, and PROD, where tables other people rely on are written. Set each
once; the Workflows read them.

"database" is the Database's name, such as "mart_dev". "location_root" is the folder its
tables' files go under: a table with no folder of its own goes in
<location_root>/<database>.db/<table>, such as /data/your_team/dev/mart_dev.db/daily_runs.
Any other setting is yours, such as "run_as", the account your connection runs as: give it
in both, each its own value, and database_settings("mart_dev") gives DEV's to your code.
"""

DEV = {"database": "<DEV_DATABASE>", "location_root": "<DEV_LOCATION_ROOT>"}
PROD = {"database": "<PROD_DATABASE>", "location_root": "<PROD_LOCATION_ROOT>"}
'''
# admin/sent.csv: one row for each send to the Warehouse of a Project's notebook or script.
SENT_HEADER = "time,kind,tables,script\n"
# The code cells of admin/check_references.ipynb, after the path: the Reference sheet read,
# each table it lists checked, and a last cell for a check on a table's own Table reference.
CHECK_REFERENCES_CELLS = [
    f'''import csv

from sqlglot_composer import Table, all_of, check_key, check_table_reference, equals
from warehouse import connect, query
{CONNECT_LINES}

# The Reference sheet: a row per column of every Table reference in references/, with its
# type, and "yes" for a partition column and for a column in the Key.
print(project.refresh_reference_sheet())
sheet = pathlib.Path.cwd().parent / "references" / "reference_sheet.csv"
with open(sheet, encoding="utf-8", newline="") as file:
    rows = list(csv.DictReader(file))''',
    r'''# Each table, as the Reference sheet holds it, compared with the table in the warehouse;
# then its Key, where it has one.
for name in sorted({row["table"] for row in rows}):
    columns = [row for row in rows if row["table"] == name]
    partitions = [row["column"] for row in columns if row["partition"] == "yes"]
    key = [row["column"] for row in columns if row["in_key"] == "yes"]
    table = Table(name, columns={row["column"]: row["type"] or None for row in columns},
                  partitioned_by=partitions, key=key or None)
    found = check_table_reference(table, query=query)
    print(found)
    database, _, short = name.rpartition(".")
    if not key:
        print(f"{name} has no Key, so there is no Key to check.")
    elif not found.ok:
        print(f"{name}: its Key is checked once the problems above are fixed.")
    elif partitions:
        # Its Key on its latest Partition, of those SHOW PARTITIONS lists, such as
        # dt=2026-09-24: checking every one would read the whole table.
        shown = query(f"SHOW PARTITIONS {name}")
        partition_names = sorted(str(each) for each in shown.iloc[:, 0])
        if not partition_names:
            print(f"{name} holds no Partition yet, so there are no rows to check its Key on.")
        else:
            print(f"{name} is partitioned by {' and '.join(partitions)}, so its Key is checked "
                  f"on its latest Partition, the last of {len(partition_names)} that SHOW "
                  "PARTITIONS lists: checking every one would read the whole table.")
            on_the_latest = []
            for pair in partition_names[-1].split("/"):
                column, value = pair.split("=", 1)
                on_the_latest.append(equals(getattr(table, column), value))
            print(check_key(table, query=query, where=all_of(*on_the_latest)))
        if len(partition_names) > 1:
            column, value = partition_names[0].split("/")[0].split("=", 1)
            print("To check it on another, in the last cell:\n"
                  f"    from references.{database}__{short} import {short}\n"
                  f"    print(check_key({short}, query=query, "
                  f'where=equals({short}.{column}, "{value}")))')
    else:
        print(check_key(table, query=query))
    print()''',
    '''\
# A table checked on its own Table reference: a Saved table's storage, its folder and file
# format, which the Reference sheet doesn't hold, and a partitioned table's Key on another
# Partition than the latest, the one where= picks. Uncomment, and write your table, and a
# value of its partition column, as the cell above printed:
# from sqlglot_composer import equals
# from references.ops__job_runs import job_runs
# print(check_table_reference(job_runs, query=query))
# print(check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24")))''',
]
# The admin notebooks start() writes: each one's text cell, then its code cells after the path.
ADMIN_NOTEBOOKS = {
    "new_block": (
        "# New Building block\n\nWrites a Building block, a piece several Table notebooks "
        "share, into `building_blocks/<name>.py`, from `templates/building_block.py`, and "
        "registers it. Its name is a Python name, such as `runs_per_job`, and a notebook's "
        "logic cell imports it by that name: `from building_blocks.runs_per_job import "
        "runs_per_job`. Refuses a name already taken. Never touches the warehouse. Name each "
        "in `BLOCKS`, run the cells, then fill in each new file's `<...>` and TODO lines. "
        "`remove.ipynb` archives one once no notebook imports it.",
        ['BLOCKS = []  # each Building block to make, by its Python name, such as '
         '["runs_per_job"]',
         "if BLOCKS:\n    print(project.new_block(BLOCKS))"],
    ),
    "remove": (
        "# Remove\n\nA fresh start: moves Table folders, Table references, Building blocks, "
        "Conversion folders and Scheduled runs into `admin/removed/`, each named by the time, "
        "and logs it. Nothing you wrote is deleted, so it can be undone. A table goes with its "
        "Table reference, and a Conversion with each Table folder and Table reference it made; "
        "one something else still reads is kept, and named. Each name removed is taken out of "
        "the Workflow notebooks, so `project.check()` names none of it: reload a notebook you "
        "have open before you save it. A table stays in the warehouse: for each created in "
        "your Dev Database, the report prints its `admin.drop_table` Hive, for you to send. "
        "Name one or many in each list below, then run the rest: each list left empty is "
        "passed over.",
        ['TABLES = []  # tables to archive, each with its Table reference, such as '
         '["mart.daily_job_runs"]\n'
         "REFERENCES = []  # Table references alone, by their tables' names, such as "
         '["ops.jobs"]\n'
         'BLOCKS = []  # Building blocks to archive, such as ["runs_per_job"]\n'
         "CONVERSIONS = []  # batches to archive, by the name you gave convert, each with what "
         'it made, such as ["weekly"]\n'
         'SCHEDULED_RUNS = []  # Scheduled runs to archive, such as ["weekly"]',
         "if TABLES:\n    print(project.remove_table(TABLES))",
         "if REFERENCES:\n    print(project.remove_reference(REFERENCES))",
         "if BLOCKS:\n    print(project.remove_block(BLOCKS))",
         "if CONVERSIONS:\n    print(project.remove_conversion(CONVERSIONS))",
         "if SCHEDULED_RUNS:\n    print(project.remove_scheduled_run(SCHEDULED_RUNS))"],
    ),
    "refresh_reference_sheet": (
        "# Refresh the Reference sheet\n\nRebuilds `references/reference_sheet.csv` from "
        "every file in `references/`: one row per column, with its type, whether it is a "
        "partition column or in the Key, its Aliases and its description. A Table notebook's "
        "last cell refreshes only its own table's rows. It also writes each Database's file "
        "again, such as `references/ops.py`, so that `from references import ops` gives "
        "`ops.jobs`: run it once a Table reference is filled in.",
        ["project.refresh_reference_sheet()"],
    ),
    "run_tables": (
        "# Run the tables\n\nWrites every table: each Table notebook's `write()`, read from "
        "its logic cell with `project.load`, each before the tables that read it. First, with "
        "no `execute`, it prints each Hive in that order and sends nothing; then, with your "
        "query and execute, it sends them. `tables=` picks some; leave it out for every Table "
        "folder the registry lists. The cell under the Project's path connects to the "
        "warehouse, as every notebook that reaches it does: a Run value that reads the "
        "warehouse needs it even to print.",
        [f"from warehouse import connect, execute\n{CONNECT_LINES}",
         "project.run_tables()  # first, with no execute: prints each Hive, sends nothing",
         "# project.run_tables(execute=execute)"],
    ),
    "scheduled_runs": (
        "# Scheduled runs, by hand\n\nWhat no Scheduled run does each time it runs, since it "
        "would be work for nothing each time: run these cells by hand, when you want them. "
        "To make a Scheduled run, use the schedule Workflow, "
        "`workflows/schedule/schedule.ipynb`. `project.check()` reports a loop "
        "among your tables, two or more each waiting on another so that none can be written "
        "first, naming the logic cell to mend, and changes nothing. "
        "`project.export_project_lineage()` writes `lineage/<time>-project.html` and its "
        "Markdown twin: every Saved table, what reads it, and which Scheduled runs write it, "
        "a table more than one writes marked and a loop drawn red. It builds each Scheduled "
        "run as its project.build_run(...) call does, as of today, with its parameters' "
        "defaults, and sends nothing. Name "
        "Scheduled runs in `RUNS` for each one's own: `project.export_run_lineage(RUNS)` "
        "writes its lineage into its folder's `lineage/`, and `project.export_run_hive(RUNS)` "
        "its built Hive, in order, into `<name>.hql` beside its notebook, to read, never to "
        "edit. Name tables in `TABLES` for `project.describe_logic(TABLES)`: each logic "
        "function of their Table notebooks, its hints and its docstring's first sentence, to "
        "paste under Copilot file 18. Each list left empty is passed over. The cell under the "
        "Project's path connects to the warehouse: a Run value that reads the warehouse needs "
        "it even to build.",
        [f"from warehouse import connect\n{CONNECT_LINES}",
         "project.check()  # a loop among your tables, and what else needs you",
         "project.export_project_lineage()  # every Saved table, and the runs that write each",
         'RUNS = []  # Scheduled runs, for each one\'s lineage and Hive, such as ["weekly"]\n'
         'TABLES = []  # tables whose logic to describe, such as ["mart.team_days"]',
         "if RUNS:\n    print(project.export_run_lineage(RUNS))  # in each one's lineage/",
         "if RUNS:\n    print(project.export_run_hive(RUNS))  # <name>.hql, to read",
         "if TABLES:\n    print(project.describe_logic(TABLES))  # to paste into Copilot"],
    ),
    "check_project": (
        "# Check the Project\n\nReports, and changes nothing: a Table folder, Table "
        "reference, Building block or Scheduled run the registry doesn't list (one made by "
        "hand, or left by a start you gave up), with the call that archives it; one the "
        "registry lists that isn't there; a Conversion folder no batch lists; a batch whose "
        "convert stopped before writing over files, with the `OVERWRITE` to answer them; "
        "and the next step of each Workflow you have started, in "
        "`workflows/`. Through your query, from the cell that connects, it also warns of each "
        "History table that lacks days its Seed loads, or holds one with no rows, naming "
        "them; a Warning stops nothing. `project.do_next()` runs the steps it can for you. "
        "Adopt one made by hand with `project.register(...)`, given its table's name, or the "
        "Building block's or Scheduled run's.",
        [f"from warehouse import connect, query\n{CONNECT_LINES}",
         "project.check(query=query)  # and a History table lacking days its Seed loads",
         "project.do_next()  # runs the next steps it can of each Workflow you have started",
         '# project.register("mart.your_table")\n# project.register("your_block")'],
    ),
    "lineage": (
        "# The Lineage state and the Lineage difference\n\n"
        "`admin/lineage/lineage_state.csv`, the Lineage state, records the logic of each "
        "column of your Project: its own logic and the rows that count for it, and its "
        "Effective logic, the same traced through every Saved table it reads, down to the "
        "tables the Project doesn't write. A row is added each time one changes, saying when, "
        "at which commit and from which call. Each Project action that changes a table or a "
        "Table reference records it already, and so does each Table notebook's cell 5, "
        "`export_hive()`: run the record cell below, `project.record_lineage_state()`, after a "
        "change made any other way, such as a Table reference edited by hand. "
        "`project.check()` says when the state is behind.\n\n"
        "The difference cell after it writes the Lineage difference, "
        "`admin/lineage/<time>-difference.html`, and its Markdown twin: each column with an "
        "Own change, its own logic changed, and each with an Inherited change, its own logic "
        "the same but something it reads, up its chain, changed, with that chain down to the "
        "change it comes from, and when `admin/sent.csv` shows each changed table was next "
        "written. `SINCE` takes a time, such as `\"2026-11-20\"`, or a commit, such as "
        "`\"1a2b3c4\"`: left `None`, it compares the newest recording with the one before. "
        "`TABLES` takes a table's name, such as `\"mart.team_days\"`, or a list of them, to "
        "show only those and the chains that reach them. Neither cell reaches the warehouse, "
        "so this notebook needs no `connect(...)`.",
        ["project.record_lineage_state()  # after a change no Project action or cell 5 made",
         "SINCE = None  # a time or a commit, such as \"2026-11-20\"; None: the one before\n"
         "TABLES = None  # a table's name or a list, such as \"mart.team_days\"; None: all\n"
         "project.export_lineage_difference(since=SINCE, tables=TABLES)"],
    ),
    "run_logs": (
        "# The Run logs, collated\n\nEach Scheduled run writes its Run log, `run_log.csv` "
        "beside its notebook, as its Loop cell runs: a line for each Run day, ok or failed, "
        "and the error of a day that failed. The cell below reads every "
        "`scheduled_runs/*/run_log.csv` and writes them into one, `admin/run_log.csv`, each "
        "line naming its Scheduled run, sorted by Run day, then by Scheduled run. It prints "
        "the lines that failed: to run a day again, find the `days = [...]` line in the output "
        "of the run that failed, and paste it into that run's Days cell. It reads no "
        "warehouse, so this notebook needs no `connect(...)`.",
        ["# writes admin/run_log.csv, and prints the failed lines\nproject.collate_run_logs()"],
    ),
    "check_references": (
        "# Check the Table references\n\nCompares every Table reference in `references/` "
        "with its table in the warehouse, through your query, and prints what differs, with "
        "the line to change. Then it checks the Key of each table that has one: that no two "
        "rows share it. It changes nothing in the warehouse; its first cell refreshes the "
        "Reference sheet, so it writes `references/reference_sheet.csv` and the Database "
        "modules again and records the Project's Lineage state, and no other file. A Saved "
        "table you haven't created yet reports that DESCRIBE failed, as each of the Example "
        "projects' does: that is expected. It "
        "reads each table from the Reference sheet: its columns, "
        "their types, its partition columns and its Key. A partitioned table's Key is checked "
        "on its latest Partition, the last SHOW PARTITIONS lists, since checking every one "
        "would read the whole table; the last cell checks it on another you name. A Saved "
        "table's storage, its folder and file format, isn't in the sheet: the last cell "
        "checks it on the table's own Table reference, and the check prints the lines to "
        "write there.",
        CHECK_REFERENCES_CELLS,
    ),
}


class ProjectReport:
    """What a Project action did, or what check() found: a line each, printed as it reads."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def __repr__(self) -> str:
        return "\n".join(self.lines)


# --- start ------------------------------------------------------------------------------------


def start() -> ProjectReport:
    """Make a Project in the folder you're working in, once, from a notebook there.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.

    The folder holds the Toolbox's folder, sqlglot_composer, and the notebook you run this
    from. start() makes admin/, references/, building_blocks/, tables/, scheduled_runs/ and
    warehouse.py beside them:
    admin/ gets its notebooks, a notebook per Workflow in admin/workflows/, the Templates in
    admin/templates/, admin/databases.py, admin/sent.csv, an empty registry, the Admin log,
    whose first entry is this one, and project_version.txt, the Toolbox version that made the
    Project, which project.upgrade() reads. It refuses a folder that isn't a Project but has
    any of them already, and a folder inside a Project. Each notebook it writes that reaches
    the warehouse has a line connect(...) at its top, under its from warehouse import line,
    for you to fill in with your connection: each notebook runs on its own, so each connects,
    and until it does, query and execute refuse. Then make your first Table folder from
    admin/workflows/new_table/new_table.ipynb.

    Run again in a Project's own folder, from a notebook there, it completes the Project: it
    adds only what start() makes and the Project is missing, and writes over nothing. That is
    a folder, an admin notebook or a Template this Toolbox ships that isn't there, as after you
    copy in a newer sqlglot_composer, or one deleted by mistake, and warehouse.py if there is
    none; a Project from before 7.0, which holds send.py, gets no warehouse.py, but a line
    saying how to write it. It logs what it added:

    >>> import os
    >>> os.remove("admin/new_block.ipynb")
    >>> project.start()
    This folder is a Project already. Added what it lacked: admin/new_block.ipynb.
    """
    frame = callers_frame()
    here = _working_folder()
    inside = project_folder(here)
    if inside == here:
        return _complete_project(here, frame)
    if inside is not None:
        refuse(
            what="project.start() was run inside a Project: the folder "
            f"{inside.name!r}, {len(here.relative_to(inside).parts)} up, is one.",
            why="A Project is made once, and one inside another would split its tables "
            "between two registries and two Admin logs.",
            fix="Use the Project there is. To start another, run project.start() from a "
            "notebook in a folder of its own, beside a copy of sqlglot_composer.",
            error=FileExistsError,
        )
    there = [f"{name}/" for name in FOLDERS if (here / name).exists()]
    there += [name for name in (WAREHOUSE, OLD_SEND) if (here / name).exists()]
    if there:
        refuse(
            what=f"project.start(): {', '.join(there)} "
            f"{singular_or_plural(len(there), 'is', 'are')} "
            "already in the folder you're working in, so nothing was made.",
            why="start() makes each of them new, and never writes over a file or folder of "
            "yours.",
            fix="Run it from a folder holding only sqlglot_composer and this notebook, or move "
            "those out first.",
            error=FileExistsError,
        )
    for name in FOLDERS:
        (here / name).mkdir()
    _add_admin_files(here)
    start_registry(here)
    upgrades.write_project_version(here, _toolbox_version())
    (here / WAREHOUSE).write_text(WAREHOUSE_TEXT, encoding="utf-8")
    _log(here, "project.start()", [],
         [f"created {', '.join(f'{name}/' for name in FOLDERS)}, {WAREHOUSE}"], frame)
    return ProjectReport([
        "Started a Project in the folder you're working in: admin/, references/, "
        "building_blocks/,",
        "tables/, scheduled_runs/ and warehouse.py.",
        "Next: at the top of each notebook, fill in connect(...) with your connection.",
    ])


def _complete_project(root: Path, frame: FrameType) -> ProjectReport:
    """Add to a Project what start() makes and it lacks, writing over nothing."""
    added = _add_what_start_lacks(root)
    # A Project from before 7.0 holds send.py: its calls go into warehouse.py by hand.
    before_7 = (root / OLD_SEND).exists() and not (root / WAREHOUSE).exists()
    if not (root / WAREHOUSE).exists() and not before_7:
        (root / WAREHOUSE).write_text(WAREHOUSE_TEXT, encoding="utf-8")
        added.append(f"{WAREHOUSE}: each notebook gives its connect(...) your connection")
    if added:
        _log(root, "project.start()", [], [f"added {', '.join(added)}"], frame)
    return _completed_report(added, before_7)


def _add_what_start_lacks(root: Path) -> list[str]:
    """Add each folder, Template and admin notebook start() makes that the Project at `root`
    lacks, writing over nothing: the paths added, such as references/ and
    admin/new_block.ipynb."""
    added = []
    for name in FOLDERS[1:]:
        if not (root / name).exists():
            (root / name).mkdir()
            added.append(f"{name}/")
    return added + _add_admin_files(root)


def admin_notebook_cells(name: str) -> list[tuple[str, str]]:
    """The cells of one admin notebook, such as check_project: what it is for, the lines that
    put the Project on Python's path, then its own code cells, each as write_notebook writes
    it."""
    about, cells = ADMIN_NOTEBOOKS[name]
    return [("markdown", about), ("code", "\n".join(ADMIN_PATH_LINES)),
            *[cell_as_written("code", cell) for cell in cells]]


def _add_admin_files(root: Path) -> list[str]:
    """Write each Template into admin/templates/, then each admin notebook into admin/,
    where it isn't there already, writing over nothing: the files written, such as
    admin/new_block.ipynb."""
    templates = root / "admin" / "templates"
    templates.mkdir(exist_ok=True)
    added = []
    for name, text in TEMPLATES.items():
        path = templates / f"{name}.py"
        if not path.exists():
            path.write_text(text, encoding="utf-8")
            added.append(f"admin/templates/{name}.py")
    for name in ADMIN_NOTEBOOKS:
        path = root / "admin" / f"{name}.ipynb"
        if not path.exists():
            write_notebook(path, admin_notebook_cells(name))
            added.append(f"admin/{name}.ipynb")
    for workflow in workflows.WORKFLOWS:
        path = workflows.notebook_path(root, workflow)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            write_notebook(path, workflows.notebook_cells(workflow, WORKFLOW_PATH_LINES))
            added.append(path.relative_to(root).as_posix())
    for path, text in ((DATABASES, DATABASES_TEXT), (unchecked.SENT, SENT_HEADER)):
        if not (root / path).exists():
            (root / path).write_text(text, encoding="utf-8")
            added.append(path.as_posix())
    return added


def _completed_report(added: list[str], before_7: bool) -> ProjectReport:
    """What start(), run again in a Project, says: what it added, and how to write a
    warehouse.py for a Project from before 7.0."""
    if added:
        lines = [f"This folder is a Project already. Added what it lacked: {', '.join(added)}."]
    elif before_7:
        lines = ["This folder is a Project already."]
    else:
        lines = ["This folder is a Project already, and lacks nothing start() makes."]
    if before_7:
        lines.append(f"{OLD_SEND} is from before 7.0, so no {WAREHOUSE} was written: write "
                     f"a new {WAREHOUSE}, as CHANGES.md's 8.6 says, each notebook giving its "
                     f"connect(...) your connection, then delete {OLD_SEND}.")
    return ProjectReport(lines)


# --- new_table --------------------------------------------------------------------------------


def new_table(name: str | list[str], template: str = "saved_table",
              queries: dict[str, str] | None = None, *,
              query: Callable[[str], pd.DataFrame] | None = None) -> ProjectReport:
    """Make a Table folder for a Saved table: its notebook, lineage/ and reference.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_table("mart.daily_job_runs")
    Made tables/mart__daily_job_runs/: mart__daily_job_runs.ipynb and lineage/, from
    admin/templates/saved_table.py.
    Wrote references/mart__daily_job_runs.py: project.reference_from_logic writes it.

    `name` is the table's name in the warehouse, such as "mart.daily_job_runs". It makes
    tables/mart__daily_job_runs/, holding mart__daily_job_runs.ipynb, made from
    admin/templates/saved_table.py (or the Template `template` names), and an empty lineage/;
    and references/mart__daily_job_runs.py, the table's Table reference, from
    admin/templates/saved_table_reference.py, unless that file is there already: a stand-in
    until project.reference_from_logic writes it from the logic. In both, <DB>, <TABLE> and
    <NAME> are filled in; fill in the notebook's other <...> yourself. It registers
    both and logs them. It refuses a table that has a Table folder, or that the registry lists,
    and never touches the warehouse: the notebook's create() makes the table.

    `queries` gives a table's query, by its name without its database, as Hive text or a .hql
    file in the folder you're working in, such as {"daily_runs": "daily_runs.hql"} for
    mart_dev.daily_runs: that table is made from it, in your Dev Database, DEV in
    admin/databases.py, as project.convert makes one query alone a batch of one, template=
    passed over. Its logic is written for you, and its Table reference from the logic, its Key
    proposed; its location is placed under DEV's location_root in admin/databases.py, or you
    answer it when DEV has none, and the new_table Workflow writes it, then compares it
    with its query, so the promote Workflow takes it to prod. A table the query reads that has
    no Table reference gets one first, written from its DESCRIBE through your `query`, as the
    references Workflow writes one, its Key proposed for you to accept: the report names each
    file it added. A query for a table it isn't given, or outside DEV, or Hive that is more
    than one query, is refused before anything is made; so is a table whose DESCRIBE fails,
    naming it. A refusal after its Table references are added takes them back, so the table
    refused leaves nothing written.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()
    queries = queries or {}
    _refuse_queries_it_cant_make(name, queries)
    more = _template_shown(template) + (", queries=..." if queries else "")
    report = run_for_each_name(name, "project.new_table", _new_table_one, template, frame,
                               queries, query, more=more)
    return _report_once_recorded(report, "new_table", name)


def references_new_table_adds(names: str | list[str], queries: dict[str, str]) -> list[str]:
    """Each table a query of `queries` reads that has no Table reference, which new_table
    adds from its DESCRIBE before it makes anything, refusing first what new_table refuses:
    for project.run_workflow's dry run, which says the DESCRIBE it would send and writes
    nothing (Toolbox 8.10, ticket 02)."""
    return _refuse_queries_it_cant_make(names, queries)


def references_write_decisions_adds(answers: dict[str, object]) -> list[str]:
    """Each table a "sources" answer of `answers` gives that has no Table reference, which
    write_decisions adds from its DESCRIBE before it writes any answer: for
    project.run_workflow's dry run, which writes nothing (Toolbox 8.10, ticket 02)."""
    root = _project_root("project.write_decisions(...)")
    by_table = {table: answer for table, answer in answers.items() if isinstance(answer, dict)}
    return [table for table in _sources_given(by_table)
            if not REFERENCE.path(root, table_stem(table)).is_file()]


def _refuse_queries_it_cant_make(names: str | list[str], queries: dict[str, str]) -> list[str]:
    """Refuse queries= before any table is made: one naming a table the names don't, names
    sharing one table's name, a table outside the Dev Database, or Hive that isn't one query.
    Gives each table the queries read that has no Table reference, which new_table adds."""
    if not queries:
        return []
    call = "project.new_table(..., queries=...)"
    listed = [names] if isinstance(names, str) else _names_in_list(names, call)
    by_short_name: dict[str, list[str]] = {}
    for each in listed:
        by_short_name.setdefault(split_table_name(str(each))[1], []).append(str(each))
    unnamed = [each for each in queries if each not in by_short_name]
    if unnamed:
        refuse(what=f"{call} was given queries for {in_words(unnamed)}, which the tables don't "
               "name.",
               why="queries= gives a table's query by its name without its database, such as "
               '{"daily_runs": "daily_runs.hql"} for mart_dev.daily_runs.',
               fix=f"Use one of {in_words(list(by_short_name))}.", error=ValueError)
    shared = [in_words(tables) for short, tables in by_short_name.items()
              if short in queries and len(tables) > 1]
    if shared:
        refuse(what=f"{call} names {shared[0]}, one name in two databases.",
               why="queries= gives a table's query by its name without its database.",
               fix="Make the table from its query in its own call.", error=ValueError)
    root = _project_root(call)
    dev = dev_database(root, call)
    unreferenced = []
    for short, tables in by_short_name.items():
        if short in queries:
            unreferenced += _refuse_a_query_it_cant_make(root, dev, tables[0], queries[short],
                                                         call)
    return list(dict.fromkeys(unreferenced))


def _refuse_a_query_it_cant_make(root: Path, dev: str, name: str, query_or_file: str,
                                 call: str) -> list[str]:
    """Refuse one table's query: a table with a Table folder already, as new_table refuses
    one, the table outside the Dev Database, or Hive that isn't one query. Gives each table
    the query reads that has no Table reference."""
    database, table = split_table_name(name)
    if TABLE_FOLDER.path(root, table_stem(name)).exists():
        refuse(what=f"{call}: {name} has a Table folder already, so nothing was made.",
               why="A table is made from its query once; converting it again writes over "
               "the files of the one there.",
               fix=f"Open {TABLE_FOLDER.shown(table_stem(name))}. To make it again, archive it "
               f'first with project.remove_table("{name}").', error=FileExistsError)
    if database != dev:
        refuse(what=f"{call}: {name} is in {database}, not your Dev Database, {dev}.",
               why="A table made from a query is made in dev, a batch of one, compared with "
               "its query there, and promoted to prod, as a Conversion's tables are.",
               fix=f"Name it {dev}.{table}: project.promote makes its prod copy.",
               error=ValueError)
    statements = _batch_statements(call, _query_scripts(call, query_or_file), "default",
                                   f"default.{table}")
    kinds = [each.kind for each in statements if each.kind != converting.SETTING]
    if kinds != [converting.QUERY]:
        refuse(what=f"{call}: the Hive for {table} isn't one query.",
               why="queries= makes each table from one SELECT, its rows; Hive that writes or "
               "creates tables is a batch for the convert Workflow.",
               fix="Give the SELECT alone, or convert the scripts with the convert Workflow.",
               error=ValueError)
    unreferenced = []
    for each in statements:
        unreferenced += [read for read in each.reads
                         if not REFERENCE.path(root, table_stem(read)).is_file()]
    return unreferenced


# What a batch calls Hive given as text, not in a file, as a script of its own.
HIVE_GIVEN = "hive.hql"


def _query_scripts(call: str, query_or_file: str) -> list[tuple[str, str]]:
    """A query given as Hive text or a .hql file's name, as convert's scripts."""
    if query_or_file.strip().lower().endswith(".hql"):
        return scripts_given(call, [query_or_file.strip()])
    return [(HIVE_GIVEN, query_or_file)]


def _new_table_from_query(name: str, query_or_file: str,
                          query: Callable[[str], pd.DataFrame] | None,
                          frame: FrameType) -> ProjectReport:
    """A new table made from its query, Hive text or a .hql file's name: converted in the Dev
    Database, a batch of one named for the table, which new_table's Workflow takes on. Each
    table the query reads that has no Table reference gets one first, from its DESCRIBE through
    your `query`; a refusal after that puts every file back as it was (Toolbox 8.11, ticket
    07)."""
    call = f"project.new_table({python_literal(name)}, queries=...)"
    root = _project_root(call)
    table = split_table_name(name)[1]
    unreferenced = _refuse_a_query_it_cant_make(root, dev_database(root, call), name,
                                                query_or_file, call)
    read_from = {}
    if query_or_file.strip().lower().endswith(".hql"):
        read_from = _where_each_is(root, query_or_file.strip())
    with put_back_if_refused(root):
        added = _add_references_for("project.new_table(..., queries=...)", root,
                                    unreferenced, query, frame)
        report = _convert_batch(table, _query_scripts(call, query_or_file), None, "default",
                                {}, None, frame, {}, made_for=NEW_TABLE_WORKFLOW,
                                read_from=read_from)
    return ProjectReport([*added, *report.lines])


def _template_shown(template: str) -> str:
    """new_table's template= as its call writes it: nothing for the default, saved_table."""
    if template == "saved_table":
        return ""
    return f", template={python_literal(template)}"


def _new_table_one(name: str, template: str, frame: FrameType, queries: dict[str, str],
                   query: Callable[[str], pd.DataFrame] | None) -> ProjectReport:
    """new_table(...) for one name: from its query when `queries` gives one, by the table's
    name without its database, through your `query` for each Table reference it adds, else
    from its Template. `frame` is its caller's, for the Admin log."""
    short = ""
    if isinstance(name, str) and "." in name:
        short = split_table_name(name)[1]
    if short in queries:
        return _new_table_from_query(name, queries[short], query, frame)
    call = project_action_call("new_table", name, _template_shown(template))
    root = _project_root(call)
    database, table, stem = _table_name_parts(name, call)
    _check_table_isnt_a_keyword(database, table, call)
    shown = TABLE_FOLDER.shown(stem)
    registry = _registry_for_new(
        call, TABLE_FOLDER, name, root, TABLE_FOLDER.path(root, stem), shown,
        f"a Table folder for {name}", writes_over="your notebook and its lineage",
        fix=f"Open {table_notebook(stem)}. To start the table again, archive the folder first "
        f'with project.remove_table("{name}").')
    template_path = _notebook_template(root, template, call)
    fills = {"<DB>": database, "<TABLE>": table, "<NAME>": stem}
    _make_table_folder(root, stem, template_path, fills)
    made = [f"created {shown} ({stem}.ipynb, lineage/)"]
    report = [f"Made {shown}: {stem}.ipynb and lineage/, from",
              f"admin/templates/{template}.py."]
    to_register = [(TABLE_FOLDER, name)]
    reference = REFERENCE.path(root, stem)
    reference_shown = REFERENCE.shown(stem)
    if reference.exists():
        made.append(f"kept {reference_shown}, already there")
        report.append(f"Kept {reference_shown}, which was there already.")
    else:
        reference_template = template_path.parent / f"{REFERENCE_TEMPLATE}.py"
        text = _filled_template(reference_template.read_text(encoding="utf-8"), fills)
        reference.write_text(_with_location_placed(root, text, name), encoding="utf-8")
        made.append(f"created {reference_shown}")
        if not registry.listed(REFERENCE, name):
            to_register.append((REFERENCE, name))
        report.append(f"Wrote {reference_shown}: project.reference_from_logic writes it.")
    registry.add(to_register, unchecked.now())
    changed, databases_report = _write_databases(root)
    _log(root, call, [name], made + changed, frame)
    return ProjectReport(report + databases_report)


def _check_table_isnt_a_keyword(database: str, table: str, call: str) -> None:
    """Refuse a table named by a word Python keeps for itself, as its notebook couldn't name
    its Table reference by it."""
    if keyword.iskeyword(table):
        refuse(
            what=f"{call}: {table} is a word Python keeps for itself, so the notebook "
            "couldn't name its Table reference by it.",
            why=f"The notebook's code reads the table as {table}, and Python stops at a word "
            "it keeps for itself.",
            fix="Name the Saved table something else, such as "
            f'"{database}.{table}_table".',
            error=ValueError,
        )


def _notebook_template(root: Path, template: object, call: str) -> Path:
    """The path of the Table notebook Template `template` names in admin/templates/; refused
    if there is none, naming those there are."""
    path = root / "admin" / "templates" / f"{template}.py"
    if isinstance(template, str) and _is_notebook_template(path):
        return path
    there = sorted(found.stem for found in path.parent.glob("*.py")
                   if _is_notebook_template(found))
    refuse(
        what=f"{call}: there is no Table notebook Template {template!r} in "
        "admin/templates/.",
        why="The notebook is made from the Template's cells, each starting at a # %% "
        "line.",
        fix=f"Use one of: {', '.join(repr(stem) for stem in there)}, or add your own "
        f"{template}.py beside them.",
        error=FileNotFoundError,
    )


def _make_table_folder(root: Path, stem: str, template_path: Path,
                       fills: dict[str, str]) -> None:
    """Make tables/<stem>/: its notebook, from the Template at `template_path` with `fills`
    filled in, and an empty lineage/."""
    folder = TABLE_FOLDER.path(root, stem)
    folder.mkdir(parents=True)
    (folder / "lineage").mkdir()
    text = _filled_template(template_path.read_text(encoding="utf-8"), fills)
    write_notebook(root / table_notebook(stem), template_cells(text))


def _registry_for_new(call: str, kind: FileKind, name: str, root: Path, path: Path,
                      shown: str, listed: str, *, writes_over: str, fix: str) -> Registry:
    """The Project's registry, once `name` is sure to be free for a new Table folder or
    Building block, `kind`, at `path`: it refuses one there already, and one the registry
    lists, as `listed`, though it isn't there. `writes_over` and `fix` are the words of the
    first refusal that differ by kind."""
    if path.exists():
        refuse(
            what=f"{call}: {shown} is already there, so nothing was made.",
            why=f"A {kind.label} is made once, and making it again would write over "
            f"{writes_over}.",
            fix=fix,
            error=FileExistsError,
        )
    registry = Registry(root)
    if registry.listed(kind, name):
        held = "folder" if kind.is_folder else "file"
        refuse(
            what=f"{call}: the registry lists {listed}, though {shown} isn't there.",
            why=f"Its {held} was moved or deleted by hand, and making a new one would hide "
            "that.",
            fix=f"Run admin/check_project.ipynb to see what is missing. Put the {held} back, "
            f'or mark its registry row removed with project.{kind.remover}("{name}").',
            error=FileExistsError,
        )
    return registry


# --- remove_table and remove_reference --------------------------------------------------------


def remove_table(name: str | list[str]) -> ProjectReport:
    """Move a table's Table folder and Table reference into admin/removed/.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_table("mart.daily_job_runs")
    Made tables/mart__daily_job_runs/: mart__daily_job_runs.ipynb and lineage/, from
    admin/templates/saved_table.py.
    Wrote references/mart__daily_job_runs.py: project.reference_from_logic writes it.
    >>> project.remove_table("mart.daily_job_runs")  # the time it ran, as yyyymmdd-hhmmss
    Moved tables/mart__daily_job_runs/ to admin/removed/...-mart__daily_job_runs/.
    Moved references/mart__daily_job_runs.py to admin/removed/...-mart__daily_job_runs.py.

    tables/mart__daily_job_runs/ moves, whole, to a folder such as
    admin/removed/20261021-093000-mart__daily_job_runs/, and its Table reference to a file
    such as admin/removed/20261021-093000-mart__daily_job_runs.py, and their registry rows are
    marked removed: a fresh start you can undo, by moving them back. The Table reference
    stays while another table's logic, a Building block or a Scheduled run reads it, and the
    report names what does: archive it with remove_reference once nothing does. A Table
    folder or Table reference the registry lists but that was deleted by hand only has its row
    marked.

    Nothing here calls the warehouse, so the table stays there. For a table created in your
    Dev Database, as admin/sent.csv says, it prints the Hive of admin.drop_table, for you to
    send where you run Hive; never one for a table in your Prod Database. The table's name is
    taken out of each Workflow notebook's names cell and decisions cell, so project.check()
    names nothing of it: reload a notebook you have open before you save it.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    going = name if isinstance(name, (list, tuple)) else [name]
    report = run_for_each_name(name, "project.remove_table", _remove_table_one, frame, going)
    return _report_once_recorded(report, "remove_table", name)


def _remove_table_one(name: str, frame: FrameType, going: list[str]) -> ProjectReport:
    """remove_table(...) for one name: `frame` is its caller's, for the Admin log, and `going`
    every name of the call, whose Table folders go too, so none of them keeps a Table
    reference, whatever their order."""
    call = project_action_call("remove_table", name)
    root = _project_root(call)
    _table_name_parts(name, call)
    registry = Registry(root)
    _check_there_or_listed(root, registry, TABLE_FOLDER, name, call)
    readers = _readers_of(root, name, going)
    drops = []
    if not readers:
        drops = _drop_lines(root, name)
    now = unchecked.now()
    report_line, log_line = _archive_or_mark(root, registry, TABLE_FOLDER, name, now)
    lines, log = [report_line], [log_line]
    changed, databases_report = [], []
    stem = table_stem(name)
    if readers:
        lines.append(f"Kept {REFERENCE.shown(stem)}: {_read_by_line(readers, name)} Remove it "
                     f"with {project_action_call('remove_reference', name)} once nothing does.")
        log.append(_kept_log(REFERENCE.shown(stem), readers))
    elif _is_there_or_listed(root, registry, REFERENCE, name):
        was_there = REFERENCE.path(root, stem).exists()
        report_line, log_line = _archive_or_mark(root, registry, REFERENCE, name, now)
        lines += [report_line, *drops]
        log.append(log_line)
        if was_there:
            changed, databases_report = _write_databases(root)
    taken = workflows.take_names_out(root, [name])
    _log(root, call, [name], [*log, *changed, *_taken_out_log(taken)], frame)
    return ProjectReport([*lines, *databases_report, *_taken_out_lines(taken)])


def remove_reference(name: str | list[str]) -> ProjectReport:
    """Move a Table reference into admin/removed/, deleting nothing of yours.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("references/ops__jobs.py").write_text(
    ...     'from sqlglot_composer import Table\\n\\n'
    ...     'jobs = Table("ops.jobs", columns={"job_id": "bigint"})\\n')
    >>> project.remove_reference("ops.jobs")
    Moved references/ops__jobs.py to admin/removed/...-ops__jobs.py.

    references/ops__jobs.py moves to a file named by the time, such as
    admin/removed/20261021-093000-ops__jobs.py, and its registry row is marked removed. Only
    its Database's module, such as references/ops.py, which the Project actions write, is
    deleted, once no Table reference is left in that Database. It refuses while the table has
    a Table folder, whose notebook imports the reference: remove_table, which takes the Table
    reference with it. A Table reference the registry lists but that was deleted by hand only
    has its row marked. The table's name is taken out of each Workflow notebook's names cell
    and decisions cell, as remove_table does.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    return run_for_each_name(name, "project.remove_reference", _remove_reference_one, frame)


def _remove_reference_one(name: str, frame: FrameType) -> ProjectReport:
    """remove_reference(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("remove_reference", name)
    root = _project_root(call)
    _, _, stem = _table_name_parts(name, call)
    if TABLE_FOLDER.path(root, stem).exists():
        refuse(
            what=f"{call}: {TABLE_FOLDER.shown(stem)} is still there, and its notebook imports "
            f"{REFERENCE.shown(stem)}.",
            why="Without its Table reference, the table's notebook would stop at its first "
            "import.",
            fix=f'Archive the Table folder first, with project.remove_table("{name}"), which '
            "takes the Table reference with it.",
            error=ValueError,
        )
    return _remove(root, REFERENCE, name, call, frame)


def _remove(root: Path, kind: FileKind, name: str, call: str,
            frame: FrameType) -> ProjectReport:
    """Archive a Table reference, Building block, Scheduled run or Conversion folder, mark its
    registry row removed, take its name out of the Workflow notebooks, and log it.
    One the registry lists that was deleted by hand has only its row marked; one neither
    there nor listed is refused."""
    registry = Registry(root)
    _check_there_or_listed(root, registry, kind, name, call)
    was_there = kind.path(root, kind.stem(name)).exists()
    report_line, log_line = _archive_or_mark(root, registry, kind, name, unchecked.now())
    changed, databases_report = ([], [])
    if was_there and kind.writes_databases:
        changed, databases_report = _write_databases(root)
    taken = _take_out_of_workflows(root, kind, name)
    _log(root, call, [name], [log_line, *changed, *_taken_out_log(taken)], frame)
    return ProjectReport([report_line, *databases_report, *_taken_out_lines(taken)])


def _is_there_or_listed(root: Path, registry: Registry, kind: FileKind, name: str) -> bool:
    """Whether a `kind` of `name` is in the Project, or the registry lists it."""
    return kind.path(root, kind.stem(name)).exists() or registry.listed(kind, name)


def _check_there_or_listed(root: Path, registry: Registry, kind: FileKind, name: str,
                           call: str) -> None:
    """Refuse removing a `kind` of `name` that is neither there nor listed in the registry."""
    if _is_there_or_listed(root, registry, kind, name):
        return
    refuse(
        what=f"{call}: there is no {kind.shown(kind.stem(name))} to remove, and the registry "
        "lists none.",
        why=f"It archives a {kind.label} that is there, or marks one the registry lists "
        "removed.",
        fix="Check the name: admin/check_project.ipynb lists what the registry knows, "
        f"and {kind.named_as}.",
        error=FileNotFoundError,
    )


def _archive_or_mark(root: Path, registry: Registry, kind: FileKind, name: str,
                     now: datetime.datetime) -> tuple[str, str]:
    """Move a `kind` of `name` into admin/removed/, named by `now`, and mark its registry row
    removed; one deleted by hand only has its row marked. Gives what the report says of it,
    and what the Admin log does."""
    shown = kind.shown(kind.stem(name))
    if not kind.path(root, kind.stem(name)).exists():
        registry.mark_removed(kind, name, now)
        return (f"{shown} wasn't there, so only its registry row is marked removed.",
                f"{shown} wasn't there: marked its registry row removed")
    moved = kind.archive(root, kind.stem(name), now)
    registry.mark_removed(kind, name, now)
    return f"Moved {shown} to {moved}.", f"moved {shown} to {moved}"


def _readers_of(root: Path, table: str, going: Iterable[str] = ()) -> list[str]:
    """Each file, as messages show it, that reads `table` and isn't in its own Table folder or
    that of a table in `going`, the tables removed with it: another Table notebook or its Hive,
    a Building block, a Scheduled run or its Hive."""
    leaving = [TABLE_FOLDER.path(root, table_stem(each)) for each in (table, *going)]
    readers = []
    for path in _files_reading(root, table):
        if not any(path.is_relative_to(folder) for folder in leaving) and (
                _is_named_in_code(path, table)):
            readers.append(path.relative_to(root).as_posix())
    return readers


def _is_named_in_code(path: Path, table: str) -> bool:
    """Whether a notebook's code cells name `table`, as _files_reading finds it, or any other
    file's text does: a markdown cell naming it, as a prod copy's names its dev table, reads
    nothing."""
    if path.suffix != ".ipynb":
        return True
    cells = read_cells_if_readable(path) or []
    return bool(_naming_pattern(table).search("\n".join(text for kind, text in cells
                                                if kind == "code")))


def _read_by_line(readers: list[str], table: str) -> str:
    """What a report says of the files that read a table, keeping its files: "x reads t."."""
    return f"{_readers_read(readers)} {table}."


def _kept_log(shown: str, readers: list[str]) -> str:
    """What the Admin log says of files kept, as `shown`, as `readers` read them."""
    return f"kept {shown}, which {_readers_read(readers)}"


def _readers_read(readers: list[str]) -> str:
    """The files that read something, with the verb: "x reads", or "x and y read"."""
    return f"{in_words(readers)} {singular_or_plural(len(readers), 'reads', 'read')}"


def _drop_lines(root: Path, table: str) -> list[str]:
    """What a remover prints of a table it removes that admin/sent.csv says was created in
    the Dev Database: that it stays there, and the Hive of its admin.drop_table, to send. None
    for a table in any other Database, the Prod Database's included, one never created, and
    one whose Table reference has no location=, which no create_table made."""
    if split_table_name(table)[0] != workflows.database_name(root, "DEV"):
        return []
    if not workflows.was_sent(root, kinds.CREATE, table):
        return []
    referenced = _table_in(root, table)
    if referenced._location is None:
        return []
    return [f"{table} was created in your Dev Database, as admin/sent.csv says, and stays "
            "there, as nothing here calls the warehouse. To drop it, send this Hive where you "
            "run Hive, such as Hue or Beeline:", statement_text(drop_table(referenced))]


def _take_out_of_workflows(root: Path, kind: FileKind, name: str) -> dict[str, list[str]]:
    """Take a removed `kind`'s name out of the Workflow notebooks, as workflows.take_names_out
    does: a table's, a batch's or a Scheduled run's; a Building block's is in none."""
    if kind.by_table:
        return workflows.take_names_out(root, [name])
    if kind is CONVERSION_FOLDER:
        return workflows.take_names_out(root, [], batches=[name])
    if kind is SCHEDULED_RUN:
        return workflows.take_names_out(root, [], runs=[name])
    return {}


def _taken_out_lines(taken: dict[str, list[str]]) -> list[str]:
    """What a remover's report says of the names it took out of the Workflow notebooks."""
    if not taken:
        return []
    names: list[str] = []
    for each in taken.values():
        names += each
    names = list(dict.fromkeys(names))
    return [f"Took {in_words(names)} out of {in_words(list(taken))}: if one is open in "
            "Jupyter, reload it before you save it, or saving puts the name back."]


def _taken_out_log(taken: dict[str, list[str]]) -> list[str]:
    """What the Admin log says of the names a remover took out of the Workflow notebooks."""
    return [f"took {in_words(names)} out of {notebook}" for notebook, names in taken.items()]


# --- rename_table, and admin.change_column's Table reference (Toolbox 8.11, ticket 04) -------


def rename_table(old: str, new: str) -> Statement:
    r"""Rename one of your Saved tables, in the Project and then in the warehouse.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("references/mart__daily_runs.py").write_text(
    ...     'from sqlglot_composer import Table\n\n'
    ...     'daily_runs = Table("mart.daily_runs", columns={"job_id": "bigint"},\n'
    ...     '                   location="/data/your_team/mart.db/daily_runs")\n')
    >>> rename = project.rename_table("mart.daily_runs", "mart.runs_per_day")
    >>> print(to_hive(rename))
    ALTER TABLE mart.daily_runs RENAME TO mart.runs_per_day

    A Project action, then an Admin statement. First it renames the table's files in your
    Project: its Table reference and its Table folder, written again at the new name, the
    table named so in each of their files; the Database module, such as references/mart.py;
    and each Table notebook, Building block and Scheduled run that reads the table, and each
    table's Hive beside its notebook, naming it so now. The old files go to admin/removed/,
    the registry follows, and the Project's Lineage state is recorded. Then send the Statement
    it gives back, ALTER TABLE ... RENAME TO, with run_execute(rename, execute): until you do,
    each notebook reading the table stops at a name the warehouse doesn't have yet. show_hive
    prints first which files it renamed, and how to undo it.

    The table's files stay where they are: Hive renames a table whose files are in a folder
    you give without moving them, and its Table reference keeps its location=. Rename it back
    with project.rename_table(new, old), and send what that gives back.

    It refuses, writing nothing, a new name in another Database, a name another Table
    reference or Table folder has, a table promote's record names (help(project.promote)), and
    a table that isn't one of your Saved tables, a Table reference with no location=.
    """
    frame = callers_frame()
    call = f"project.rename_table({python_literal(old)}, {python_literal(new)})"
    root = _project_root(call)
    t = _table_to_rename(root, old, new, call)
    readers = _files_reading(root, old)
    written = _write_table_renamed(root, old, new)
    give_back_folder(old)
    for path in readers:
        _write_reader_renamed(path, old, new)
    read_by = [path.relative_to(root).as_posix() for path in readers]
    changed, databases_report = _write_databases(root)
    _log(root, call, [old, new], [f"renamed {old} to {new} in {in_words([*written, *read_by])}",
                                  f"moved the old files to {REMOVED}/", *changed], frame)
    database, short = split_table_name(new)
    about = [f"{call} renamed its files: {in_words(written)}; the old ones are in {REMOVED}/."]
    if read_by:
        about.append(f"{in_words(read_by)} read {old}, and name it {new} now.")
    about += [f"This ALTER TABLE renames the table in the warehouse: send it now, or each "
              f"notebook that reads it stops at the name {new}, which the warehouse hasn't got "
              "yet.",
              f"Its files stay in {t._location}: Hive renames a table whose files are in a "
              "folder you give without moving them, and its Table reference keeps location=.",
              f"Can be undone: project.rename_table({python_literal(new)}, "
              f"{python_literal(old)}), and send what it gives back.",
              f"Check first: SHOW TABLES IN {database} LIKE '{short}' lists nothing: no table "
              "has the name yet.",
              *databases_report, *_unrecorded_lines(root, call)]
    return rename_statement(t, new, call, about)


def _table_to_rename(root: Path, old: str, new: str, call: str) -> Table:
    """The Table reference of the table rename_table renames, refused, before anything is
    written, where it can't be: see rename_table's docstring."""
    old_database, _, old_stem = _table_name_parts(old, call)
    new_database, new_short, new_stem = _table_name_parts(new, call)
    if new == old:
        refuse(what=f"{call}: {new} is the name it has.",
               why="It gives a table a new name.",
               fix="Give the name you want it to have.", error=ValueError)
    if new_database != old_database:
        refuse(what=f"{call}: {new} is in the Database {new_database}, and {old} in "
               f"{old_database}.",
               why="It renames a table within its own Database: your Database settings, in "
               "admin/databases.py, put each table in one, and promote copies a dev table to "
               "prod.",
               fix=f"Give it a new name in {old_database}, such as "
               f'"{old_database}.{new_short}".',
               error=ValueError)
    if not REFERENCE.path(root, old_stem).is_file():
        refuse(what=f"{call}: there is no {REFERENCE.shown(old_stem)}.",
               why="It renames a table by its Table reference, and the files named for it.",
               fix="Check the name: admin/check_project.ipynb lists what the registry knows.",
               error=FileNotFoundError)
    _check_table_isnt_a_keyword(new_database, new_short, call)
    registry = Registry(root)
    for kind in (REFERENCE, TABLE_FOLDER):
        if kind.path(root, new_stem).exists() or registry.listed(kind, new):
            refuse(what=f"{call}: {new} has a {kind.label} already, {kind.shown(new_stem)}.",
                   why="Two tables can't share a name, nor their files.",
                   fix=f"Give it a name no table has, or archive the other first with "
                   f"project.{kind.remover}({python_literal(new)}).", error=ValueError)
    _check_not_promoted(root, old, call)
    return need_saved_table(_table_in(root, old), call)


def _check_not_promoted(root: Path, table: str, call: str) -> None:
    """Refuse renaming a table promote's record names, as a dev table or its prod copy."""
    for prod, entry in workflows.promoted_record(root).items():
        if table in (prod, entry["dev"]):
            refuse(
                what=f"{call}: promote's record ties {entry['dev']} to its prod copy, {prod}, "
                "in admin/workflows/promote/promoted.json.",
                why="promote finds each prod table's dev table, and says when it changed, by "
                "their names: renaming one would lose that.",
                fix="Rename a dev table before you promote it. To give a prod table another "
                "name, promote its dev table again with rename=, as help(project.promote) "
                "says.",
                error=ValueError,
            )


def _files_reading(root: Path, table: str) -> list[Path]:
    """Each Table notebook and its Hive, Building block, and Scheduled run and its Hive, of
    the Project, outside the table's own Table folder, whose text imports the table's Table
    reference or names it in full, as mart.daily_runs."""
    names_it = _naming_pattern(table)
    own = TABLE_FOLDER.path(root, table_stem(table))
    return [path for path in _files_holding_logic(root)
            if path.parent != own and names_it.search(path.read_text(encoding="utf-8"))]


def _naming_pattern(table: str) -> re.Pattern[str]:
    """What finds a table named in a file's text: the import of its Table reference, or its
    name in full, as mart.daily_runs."""
    stem = table_stem(table)
    return re.compile(rf"\breferences\.{re.escape(stem)}\b|(?<![\w.]){re.escape(table)}"
                      r"(?!\w)")


def _files_holding_logic(root: Path) -> list[Path]:
    """Each file of the Project that holds a table's logic, in path order: each Table notebook
    and its Hive, each Building block, and each Scheduled run and its Hive."""
    return sorted([*root.glob(f"{TABLE_FOLDER.folder}/*/*.ipynb"),
                   *root.glob(f"{TABLE_FOLDER.folder}/*/*.hql"),
                   *root.glob(f"{BUILDING_BLOCK.folder}/*.py"),
                   *root.glob(f"{SCHEDULED_RUN.folder}/*/*.ipynb"),
                   *root.glob(f"{SCHEDULED_RUN.folder}/*/*.hql")])


def _write_table_renamed(root: Path, old: str, new: str) -> list[str]:
    """Write a table's Table reference and Table folder again at `new`'s paths, its location=
    kept, archive the old ones, and follow it in the registry and in any batch's record that
    made it: each file written, as messages show it."""
    old_reference = REFERENCE.path(root, table_stem(old)).read_text(encoding="utf-8")
    has_folder = TABLE_FOLDER.path(root, table_stem(old)).is_dir()
    moved = _write_table_files_as(root, old, new)
    reference = REFERENCE.path(root, table_stem(new))
    reference.write_text(_with_location_of(old_reference, reference.read_text(
        encoding="utf-8")), encoding="utf-8")
    _archive_converted_table(root, old)
    _rename_in_batch_records(root, old, new, moved)
    made = [(REFERENCE, new)]
    if has_folder:
        made.append((TABLE_FOLDER, new))
    Registry(root).add(made, unchecked.now())
    _write_checklist_again(root, new)
    return list(moved.values())


def _with_location_of(old_text: str, new_text: str) -> str:
    """A renamed Table reference's text, `new_text`, with the location= the table had before,
    in `old_text`: renaming the table moves none of its files."""
    location = re.compile(r"""\blocation\s*=\s*("[^"\n]*"|'[^'\n]*')""")
    before, after = location.search(old_text), location.search(new_text)
    if before is None or after is None:
        return new_text
    return new_text[:after.start()] + before.group(0) + new_text[after.end():]


def _write_reader_renamed(path: Path, old: str, new: str) -> None:
    """Write a file that reads the table `old` naming it `new`: its full name and its Table
    reference's file, and, where it imports the Table reference by its file, the variable it
    imports too. A notebook's cells are written one at a time, the rest of it kept."""
    text = path.read_text(encoding="utf-8")
    imports_it = f"references.{table_stem(old)} import" in text
    if path.suffix != ".ipynb":
        path.write_text(_table_renamed(text, old, new, imports_it), encoding="utf-8")
        return
    for number, (_, cell) in enumerate(read_cells(path), start=1):
        renamed = _table_renamed(cell, old, new, imports_it)
        if renamed != cell:
            write_cell_text(path, number, renamed)


def write_column_changed(t: Table, column: str, name: str, column_type: str,
                         call: str) -> list[str]:
    """For admin.change_column, as `call`: in the Project you're working in, write the
    column's line in the table's Table reference again, as `name` of `column_type`, the column
    named so in the rest of its Table(...) call and in its Aliases too, and record the Lineage
    state; then name each notebook, Building block and Scheduled run whose logic names the old
    column, writing none. A line saying each, for show_hive to print; outside a Project, the
    line to write by hand."""
    line = f"{python_literal(name)}: {python_literal(column_type)}"
    root = project_folder(_working_folder())
    if root is None or not REFERENCE.path(root, table_stem(t._name)).is_file():
        return [f"Change the column in its Table reference to match, its line as {line}."]
    path = REFERENCE.path(root, table_stem(t._name))
    shown = REFERENCE.shown(table_stem(t._name))
    text = path.read_text(encoding="utf-8")
    written = _reference_with_column_changed(text, t, column, name, column_type)
    if written is None and f"{python_literal(name)}:" in text:
        lines = [f"{shown}'s line for {name} is there already: check it says {line}."]
    elif written is None:
        lines = [f"{shown} has no line for {column} in its columns: change it by hand, its "
                 f"line as {line}."]
    else:
        path.write_text(written, encoding="utf-8")
        lines = [f"Wrote {shown}'s line for {column} again, as {line}, so it matches the "
                 "table once this is sent.", *_unrecorded_lines(root, call)]
    naming = _logic_naming_column(root, t, column)
    if naming:
        lines.append(f"{in_words(naming)} name {column} in their logic, which this doesn't "
                     "change: change each by hand, or its next run stops at the old name.")
    return lines


def _reference_with_column_changed(text: str, t: Table, column: str, name: str,
                                   column_type: str) -> str | None:
    """A Table reference's text with `column` written as `name` of `column_type`: its key and
    value in columns=, each item naming it in the Table(...) call's other lists, such as key=,
    and each Alias naming it, as daily_runs.runs; None when columns= has no key `column`."""
    call = _table_call_in(text, t._name)
    if call is None:
        return None
    data = text.encode("utf-8")
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    edits = []
    is_in_columns = False
    for argument in call.keywords:
        constants = _column_constants(argument, column, name, column_type)
        if argument.arg == "columns" and constants:
            is_in_columns = True
        for constant, written in constants:
            edits.append((starts[constant.lineno - 1] + constant.col_offset,
                          starts[constant.end_lineno - 1] + constant.end_col_offset, written))
    if not is_in_columns:
        return None
    for start, end, written in sorted(edits, reverse=True):
        data = data[:start] + written.encode("utf-8") + data[end:]
    variable = re.escape(split_table_name(t._name)[1])
    return re.sub(rf"(?<![\w.])({variable})\.{re.escape(column)}(?!\w)", rf"\1.{name}",
                  data.decode("utf-8"))


def _table_call_in(text: str, name: str) -> ast.Call | None:
    """The Table(...) call of a Table reference's text that makes the table `name`, or None."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        is_table = (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "Table")
        if is_table and node.args and isinstance(node.args[0], ast.Constant) and (
                node.args[0].value == name):
            return node
    return None


def _column_constants(keyword: ast.keyword, column: str, name: str, column_type: str
                      ) -> list[tuple[ast.Constant, str]]:
    """Each text of a Table(...) call's keyword that names `column`, with what to write in
    its place: in columns=, its key first, as `name`, then its type, as `column_type`; in a
    list, such as key=, each item naming it."""
    value = keyword.value
    if keyword.arg == "columns" and isinstance(value, ast.Dict):
        for key, kind in zip(value.keys, value.values, strict=True):
            if isinstance(key, ast.Constant) and key.value == column:
                found = [(key, python_literal(name))]
                if isinstance(kind, ast.Constant):
                    found.append((kind, python_literal(column_type)))
                return found
        return []
    if isinstance(value, (ast.List, ast.Tuple)):
        return [(item, python_literal(name)) for item in value.elts
                if isinstance(item, ast.Constant) and item.value == column]
    return []


def _logic_naming_column(root: Path, t: Table, column: str) -> list[str]:
    """Each Table notebook, Building block and Scheduled run of the Project whose code names
    the column of `t`: as daily_runs.runs or mart.daily_runs.runs, or, in the table's own
    notebook, which writes it, by its name in quotes. By their paths in the Project."""
    database, short = split_table_name(t._name)
    attribute = re.compile(rf"(?<![\w.])(?:{re.escape(database)}\.)?{re.escape(short)}\."
                           rf"{re.escape(column)}(?!\w)")
    quoted = re.compile(rf"([\"']){re.escape(column)}\1")
    own = TABLE_FOLDER.path(root, table_stem(t._name))
    found = []
    for path in _files_holding_logic(root):
        if path.suffix == ".hql":
            # The Hive export_hive wrote from the notebook beside it, which it writes again.
            continue
        code = path.read_text(encoding="utf-8")
        if path.suffix == ".ipynb":
            cells = read_cells_if_readable(path)
            if cells is None:
                # A notebook Jupyter can't open, which the search passes over.
                continue
            code = "\n".join(text for kind, text in cells if kind == "code")
        if attribute.search(code) or (path.parent == own and quoted.search(code)):
            found.append(path.relative_to(root).as_posix())
    return found


# --- new_block and remove_block ---------------------------------------------------------------


def new_block(name: str | list[str]) -> ProjectReport:
    """Make a Building block, building_blocks/<name>.py, from its Template.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_block("runs_per_job")
    Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
    fill in its <...> and TODO lines.

    `name` is the Building block's name, a Python name such as "runs_per_job": its file is
    building_blocks/runs_per_job.py, and a notebook's logic cell imports it by that name, as
    from building_blocks.runs_per_job import runs_per_job. The file is made from
    admin/templates/building_block.py, a Derived table to fill in, with <BLOCK> filled in;
    fill in every other <...> yourself, or write over its code with a piece of your own, such
    as a join, or the function a Python step names. One Building block to a file. It
    registers the file and logs it. It refuses a name already taken, by a file in
    building_blocks/ or by the registry, and a name Python can't import, and never touches
    the warehouse.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    return run_for_each_name(name, "project.new_block", _new_block_one, frame)


def _new_block_one(name: str, frame: FrameType) -> ProjectReport:
    """new_block(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("new_block", name)
    root = _project_root(call)
    check_block_name(name, call)
    shown, path = BUILDING_BLOCK.shown(name), BUILDING_BLOCK.path(root, name)
    registry = _registry_for_new(
        call, BUILDING_BLOCK, name, root, path, shown, f"a Building block {name}",
        writes_over="your file",
        fix=f"Open {shown}, or give the new Building block a name of its own. To start it "
        f'again, archive it first with project.remove_block("{name}").')
    report = write_building_block(root, name, call)
    registry.add([(BUILDING_BLOCK, name)], unchecked.now())
    _log(root, call, [], [f"created {shown}"], frame)
    return report


def write_building_block(root: Path, name: str, call: str, *,
                         restore_template: str | None = None) -> ProjectReport:
    """Make a Building block from the Project's Template after checking its name."""
    shown = BUILDING_BLOCK.shown(name)
    template = _project_template(root, BLOCK_TEMPLATE, call, "Building block", restore_template)
    # A Template from before 7.0 also has <BLOCK_NAME>, the name in quotes.
    fills = {"<BLOCK>": name, "<BLOCK_NAME>": python_literal(name)}
    try:
        with open(BUILDING_BLOCK.path(root, name), "x", encoding="utf-8") as block:
            block.write(_filled_template(template, fills))
    except FileExistsError:
        refuse(what=f"{call} found {shown} already in this Project.",
               why="Making this Building block again would write over your file.",
               fix=f"Open {shown} or give the new Building block a name of its own.",
               error=FileExistsError)
    return ProjectReport([f"Wrote {shown}, from admin/templates/{BLOCK_TEMPLATE}.py:",
                          "fill in its <...> and TODO lines."])


def remove_block(name: str | list[str]) -> ProjectReport:
    """Move a Building block into admin/removed/, named by the time, deleting nothing.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_block("runs_per_job")
    Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
    fill in its <...> and TODO lines.
    >>> project.remove_block("runs_per_job")  # the time it ran, as yyyymmdd-hhmmss
    Moved building_blocks/runs_per_job.py to admin/removed/...-runs_per_job.py.

    building_blocks/runs_per_job.py moves to a file such as
    admin/removed/20261021-093000-runs_per_job.py, and its registry row is marked removed. It
    refuses while a Table notebook or another Building block imports it, naming each, since
    each would stop at that import: change them first. A Building block the registry lists
    but that was deleted by hand only has its row marked.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    return run_for_each_name(name, "project.remove_block", _remove_block_one, frame)


def _remove_block_one(name: str, frame: FrameType) -> ProjectReport:
    """remove_block(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("remove_block", name)
    root = _project_root(call)
    check_block_name(name, call)
    check_no_block_imports(root, name, call)
    return _remove(root, BUILDING_BLOCK, name, call, frame)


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
        from . import project_9  # project_9 imports this file

        try:
            return f"{BUILDING_BLOCK.folder}.{name}" in project_9.modules_imported(text)
        except SyntaxError:
            pass
    return bool(imports.search(text))


# --- new_scheduled_run and remove_scheduled_run -----------------------------------------------


def new_scheduled_run(name: str | list[str]) -> ProjectReport:
    """Make a Scheduled run, a notebook an outside scheduler runs, from its Template.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("weekly")
    Made scheduled_runs/weekly/: weekly.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.

    `name` is the Scheduled run's name, a Python name such as "weekly": its folder is
    scheduled_runs/weekly/, holding weekly.ipynb, which an outside scheduler, such as
    papermill, runs top to bottom. The notebook is made from admin/templates/scheduled_run.py,
    with <NAME> filled in; fill in every other <...> yourself. Its cells, top to bottom: the
    parameters cell, whose first line is # parameters, tagged parameters, as papermill finds
    it, holding the values the scheduler passes in, START_FROM among them; setup, which
    connects; the run's own cell, # scheduled, whose statements() gives what it sends; then
    Days, which sets the Run days the loop runs, and Loop, which builds and sends its
    Statements once for each Run day, as of that day, writing the run's Run log,
    run_log.csv, beside the notebook. It registers the folder and logs it. It refuses a name
    already taken, by a folder in scheduled_runs/ or by the registry, a name Python can't
    import, and a folder outside a Project, and never touches the warehouse.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    report = run_for_each_name(name, "project.new_scheduled_run", _new_scheduled_run_one,
                               frame)
    return _report_once_recorded(report, "new_scheduled_run", name)


def _new_scheduled_run_one(name: str, frame: FrameType) -> ProjectReport:
    """new_scheduled_run(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("new_scheduled_run", name)
    root = _project_root(call)
    check_scheduled_run_name(name, call)
    shown = SCHEDULED_RUN.shown(name)
    folder = SCHEDULED_RUN.path(root, name)
    registry = _registry_for_new(
        call, SCHEDULED_RUN, name, root, folder, shown, f"a Scheduled run {name}",
        writes_over="your notebook",
        fix=f"Open {shown}{name}.ipynb, or give the new Scheduled run a name of its own. To "
        f'start it again, archive it first with project.remove_scheduled_run("{name}").')
    write_scheduled_run_notebook(root, name, call)
    registry.add([(SCHEDULED_RUN, name)], unchecked.now())
    _log(root, call, [], [f"created {shown} ({name}.ipynb)"], frame)
    return ProjectReport([
        f"Made {shown}: {name}.ipynb, from admin/templates/{SCHEDULED_RUN_TEMPLATE}.py.",
        "Fill in its <...>: its parameters, its connection and the Statements it runs."])


def write_scheduled_run_notebook(root: Path, name: str, call: str, *,
                                 restore_template: str | None = None) -> None:
    """Make a new folder and notebook from the Project's own Scheduled run Template."""
    folder = SCHEDULED_RUN.path(root, name)
    template = _project_template(root, SCHEDULED_RUN_TEMPLATE, call, "Scheduled run",
                                 restore_template)
    text = _filled_template(template, {"<NAME>": name})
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


def remove_scheduled_run(name: str | list[str]) -> ProjectReport:
    """Move a Scheduled run's folder into admin/removed/, deleting nothing.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("weekly")
    Made scheduled_runs/weekly/: weekly.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> project.remove_scheduled_run("weekly")
    Moved scheduled_runs/weekly/ to admin/removed/...-weekly/.

    The ... in the folder's name is the time the removal ran, as yyyymmdd-hhmmss.
    scheduled_runs/weekly/ moves, whole, to a folder such as
    admin/removed/20261109-093000-weekly/, and its registry row is marked removed. Take it out
    of your scheduler too: the scheduler still names the notebook it ran. One the registry
    lists but that was deleted by hand only has its row marked.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    report = run_for_each_name(name, "project.remove_scheduled_run",
                               _remove_scheduled_run_one, frame)
    return _report_once_recorded(report, "remove_scheduled_run", name)


def _remove_scheduled_run_one(name: str, frame: FrameType) -> ProjectReport:
    """remove_scheduled_run(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("remove_scheduled_run", name)
    root = _project_root(call)
    check_scheduled_run_name(name, call)
    return _remove(root, SCHEDULED_RUN, name, call, frame)


# --- new_run_value ----------------------------------------------------------------------------

# The Building block new_run_value writes each Run value's function into.
RUN_VALUES_BLOCK = "run_values"
# The module docstring of building_blocks/run_values.py, when new_run_value makes the file.
RUN_VALUES_DOCSTRING = (
    '"""Run values: functions of your Project\'s, each called as a table is written.\n'
    "\n"
    "A Workflow's decisions cell imports one to answer a Script tag or a seed, such as\n"
    '"PERIOD_END": period_end. project.new_run_value writes one that gives a table\'s latest\n'
    "Partition; write any other kind here yourself, as a function that takes nothing.\n"
    '"""')
# The partition column types whose values latest_partition gives as a number.
WHOLE_NUMBER_TYPES = ("tinyint", "smallint", "int", "integer", "bigint")


def new_run_value(name: str, *, latest_partition: str,
                  query: Callable[[str], pd.DataFrame] | None = None) -> ProjectReport:
    '''Write a Run value: a function giving a table's latest Partition.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = project.add_references(["ops.job_runs"], query=query)
    >>> project.new_run_value("period_end", latest_partition="ops.job_runs.dt")
    Wrote period_end into building_blocks/run_values.py: the latest Partition of
    ops.job_runs, by dt.
    Registered building_blocks/run_values.py.
    Import it at the top of the decisions cell:
    from building_blocks.run_values import period_end
    >>> print(Path("building_blocks/run_values.py").read_text())
    """Run values: functions of your Project's, each called as a table is written.
    <BLANKLINE>
    A Workflow's decisions cell imports one to answer a Script tag or a seed, such as
    "PERIOD_END": period_end. project.new_run_value writes one that gives a table's latest
    Partition; write any other kind here yourself, as a function that takes nothing.
    """
    <BLANKLINE>
    import datetime
    <BLANKLINE>
    from sqlglot_composer import latest_partition
    from references.ops__job_runs import job_runs
    from warehouse import query
    <BLANKLINE>
    <BLANKLINE>
    def period_end() -> datetime.date | int | str:
        """The latest Partition of ops.job_runs, by dt."""
        return latest_partition(job_runs.dt, query)
    <BLANKLINE>

    `latest_partition` names a partition column by its table, as "ops.job_runs.dt". The
    function it writes, period_end() here, gives that column's newest value each time it is
    called, from SHOW PARTITIONS sent through your query, as latest_partition(...) gives it:
    a date as a datetime.date, a number or text as the values listed read, and, for a column
    of whole numbers, such as year INT, a number, which its type hint says. It goes into
    building_blocks/run_values.py with the imports it needs, the file made if it isn't there
    and registered as a Building block. Import it at the top of a
    Workflow's decisions cell, by the line it prints, and answer a Script tag with it, as
    "tags": {"PERIOD_END": period_end}.

    In the convert notebook, write the call at the top of the decisions cell, the import under
    it, and run the cell once before "Run the rest". Run again as it was, it changes nothing,
    so the cell can run again. A table with no Table reference gets one first, written from
    its DESCRIBE through your `query`, as the references Workflow writes one, its Key
    proposed for you to accept, and the report names the file it added; that DESCRIBE is the
    only call it sends, and only then. A name the file has already for anything else is
    refused, as is a table whose DESCRIBE fails, and a column that isn't one of the table's
    partition columns.

    Any other kind of Run value, such as the last day of last month, is a function you write
    in building_blocks/run_values.py yourself: it takes nothing, and gives a date, a number
    or text.
    '''
    frame = callers_frame()
    call = (f"project.new_run_value({python_literal(name)}, "
            f"latest_partition={python_literal(latest_partition)})")
    root = _project_root(call)
    _check_run_value_name(name, call)
    table_name, column = _partition_column_given(latest_partition, call)
    # A refusal once the table's Table reference is added takes it back (Toolbox 8.11, ticket
    # 07).
    with put_back_if_refused(root):
        return _new_run_value(call, root, name, table_name, column, query, frame)


def _new_run_value(call: str, root: Path, name: str, table_name: str, column: str,
                   query: Callable[[str], pd.DataFrame] | None,
                   frame: FrameType) -> ProjectReport:
    """new_run_value(...) in the Project at `root`, once its name and latest_partition are
    checked: `table_name`'s Run value `name`, the latest Partition by `column`. `frame` is its
    caller's, for the Admin log."""
    added = _add_references_for(call, root, [table_name], query, frame)
    table = _partition_column_of(root, table_name, column, call)
    shown = BUILDING_BLOCK.shown(RUN_VALUES_BLOCK)
    path = BUILDING_BLOCK.path(root, RUN_VALUES_BLOCK)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    bound = _names_bound(text, shown, call)
    function, needs = _run_value_code(bound, name, table, column)
    import_lines = ["Import it at the top of the decisions cell:",
                    f"from building_blocks.{RUN_VALUES_BLOCK} import {name}"]
    if function in text:
        return ProjectReport([*added, f"{shown} holds {name} already, as this call writes "
                              "it: nothing changed.", *import_lines])
    _check_names_are_free(bound, needs, name, shown, call)
    lacking = [line for local, (from_where, line) in needs.items()
               if bound.get(local) != from_where]
    path.write_text(_run_values_with(text, lacking, function), encoding="utf-8")
    files = [f"{'changed' if text else 'created'} {shown}"]
    lines = [f"Wrote {name} into {shown}: the latest Partition of {table._name}, by "
             f"{column}."]
    registry = Registry(root)
    if not registry.listed(BUILDING_BLOCK, RUN_VALUES_BLOCK):
        registry.add([(BUILDING_BLOCK, RUN_VALUES_BLOCK)], unchecked.now())
        files.append(f"registered {shown}")
        lines.append(f"Registered {shown}.")
    _log(root, call, [table._name], files, frame)
    return ProjectReport([*added, *lines, *import_lines])


def _check_run_value_name(name: object, call: str) -> None:
    """Refuse a Run value's name that a decisions cell couldn't import it by."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        refuse(
            what=f"{call}: {name!r} isn't a name Python can import a Run value by.",
            why="A decisions cell imports it by its name, as from building_blocks.run_values "
            "import period_end, so the name is letters, digits and _, not starting with a "
            "digit.",
            fix='Write it like "period_end".',
            error=ValueError,
        )
    if keyword.iskeyword(name) or (name.startswith("__") and name.endswith("__")):
        refuse(
            what=f"{call}: {name} is a name Python keeps for itself.",
            why="A decisions cell imports a Run value by its name, and Python can't import "
            "one named so.",
            fix=f'Name it something else, such as "{name.strip("_")}_value".',
            error=ValueError,
        )


def _partition_column_given(given: object, call: str) -> tuple[str, str]:
    """The table and the partition column new_run_value's latest_partition= names, such as
    "ops.job_runs.dt"; refused when it isn't written so."""
    parts = given.split(".") if isinstance(given, str) else []
    if len(parts) != 3 or not all(re.fullmatch(r"[A-Za-z0-9_]+", part) for part in parts):
        refuse(
            what=f"{call}: latest_partition= is {given!r}, which isn't a partition column by "
            "its table's name.",
            why="It names the table whose latest Partition the function gives, and its "
            "partition column: the database, the table and the column, a dot between each.",
            fix='Write it like "ops.job_runs.dt".',
            error=ValueError,
        )
    return f"{parts[0]}.{parts[1]}", parts[2]


def _partition_column_of(root: Path, name: str, column: str, call: str) -> Table:
    """The Table reference of `name`, refused when `column` isn't one of its partition
    columns."""
    table = _table_in(root, name)
    partitioned_by = table._partitioned_by
    if column in partitioned_by:
        return table
    if partitioned_by:
        what = (f"{call}: {column} isn't a partition column of {name}: its partition "
                f"{singular_or_plural(len(partitioned_by), 'column is', 'columns are')} "
                f"{in_words(partitioned_by)}.")
        fix = f'Give one of them, such as "{name}.{partitioned_by[0]}".'
    else:
        what = f"{call}: {name} has no partition column, so it has no latest Partition."
        fix = ("Write the function you need yourself in building_blocks/run_values.py: "
               "help(project.new_run_value) shows one.")
    refuse(
        what=what,
        why="The function gives the newest value of a partition column, from SHOW "
        "PARTITIONS, which lists a table's Partitions by their partition columns alone.",
        fix=fix,
        error=ValueError,
    )


def _run_value_code(bound: dict[str, str], name: str, table: Table,
                    column: str) -> tuple[str, dict[str, tuple[str, str]]]:
    """A Run value's function giving the latest Partition of `table` by `column`, and each
    name it reads with what it imports and the line importing it, for a file whose top binds
    the names `bound` holds: the table is imported by its file's name, as ops__job_runs, when
    the file has its short name for another thing."""
    stem = table_stem(table._name)
    short = split_table_name(table._name)[1]
    origin = f"references.{stem}.{short}"
    reads, table_import = short, f"from references.{stem} import {short}"
    if bound.get(short, origin) != origin:
        # The file has the table's short name for another thing: import it by its file's.
        reads, table_import = stem, f"{table_import} as {stem}"
    # What latest_partition gives: a number for a whole-number column; else a date, a number or
    # text, as the values SHOW PARTITIONS lists read, which no type says beforehand.
    returns = "datetime.date | int | str"
    if table._columns[column].strip().lower() in WHOLE_NUMBER_TYPES:
        returns = "int"
    needs = {"latest_partition": ("sqlglot_composer.latest_partition",
                                  "from sqlglot_composer import latest_partition"),
             reads: (origin, table_import),
             "query": ("warehouse.query", "from warehouse import query")}
    if returns != "int":
        needs = {"datetime": ("datetime", "import datetime"), **needs}
    function = (f"def {name}() -> {returns}:\n"
                f'    """The latest Partition of {table._name}, by {column}."""\n'
                f"    return latest_partition({reads}.{column}, query)\n")
    return function, needs


def _names_bound(text: str, shown: str, call: str) -> dict[str, str]:
    """Each name the top level of a Python file's text binds, and to what: an import's module
    and name, such as "warehouse.query", or "" for a function, class or assignment of its
    own; refused when the text isn't Python."""
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        refuse(
            what=f"{call}: {shown} isn't Python that runs: line {error.lineno}, {error.msg}.",
            why="It adds a function to the file, which each decisions cell importing from it "
            "runs.",
            fix=f"Mend {shown} first, then run this again.",
            error=ValueError,
        )
    bound: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            bound.update({alias.asname or alias.name: f"{node.module}.{alias.name}"
                          for alias in node.names})
        elif isinstance(node, ast.Import):
            bound.update({alias.asname or alias.name.split(".")[0]: alias.name
                          for alias in node.names})
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound[node.name] = ""
        elif isinstance(node, ast.Assign):
            bound.update({target.id: "" for target in node.targets
                          if isinstance(target, ast.Name)})
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            bound[node.target.id] = ""
    return bound


def _check_names_are_free(bound: dict[str, str], needs: dict[str, tuple[str, str]], name: str,
                          shown: str, call: str) -> None:
    """Refuse a Run value's name the file has already, or that an import it needs takes, and
    an import whose name the file has for another thing."""
    if name in bound:
        refuse(
            what=f"{call}: {shown} has a {name} already, so nothing was written.",
            why="One name in one file is one thing: a second would hide the first, and each "
            "import of it would give the second.",
            fix=f"Give the new Run value a name of its own, or change the {name} {shown} has "
            "by hand.",
            error=FileExistsError,
        )
    taken = [local for local, (from_where, _) in needs.items()
             if local == name or bound.get(local, from_where) != from_where]
    if taken:
        refuse(
            what=f"{call}: the function needs {in_words([needs[each][1] for each in taken])}, "
            f"and {in_words(taken)} {singular_or_plural(len(taken), 'is', 'are')} another "
            f"thing in {shown} or the Run value's name, so nothing was written.",
            why="The function reads each import by its name.",
            fix=f"Give the new Run value another name, or rename the {in_words(taken)} of "
            f"{shown}.",
            error=FileExistsError,
        )


def _run_values_with(text: str, imports: list[str], function: str) -> str:
    """building_blocks/run_values.py's text, `text`, with the import lines it lacked under its
    own imports and the function at its end; made with its docstring when `text` is empty."""
    if not text.strip():
        plain = [line for line in imports if line.startswith("import ")]
        others = [line for line in imports if not line.startswith("import ")]
        groups = ["\n".join(group) for group in (plain, others) if group]
        return RUN_VALUES_DOCSTRING + "\n\n" + "\n\n".join(groups) + "\n\n\n" + function
    lines = text.rstrip("\n").split("\n")
    body = ast.parse(text).body
    own_imports = [node for node in body if isinstance(node, (ast.Import, ast.ImportFrom))]
    if own_imports:
        at = own_imports[-1].end_lineno or 0
        lines[at:at] = imports
    elif body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        at = body[0].end_lineno or 0
        lines[at:at] = ["", *imports] if imports else []
    elif imports:
        lines[0:0] = [*imports, ""]
    return "\n".join(lines) + "\n\n\n" + function


# --- add_references ---------------------------------------------------------------------------


class SkippedTables(Exception):
    """Raised by add_references once it has written every table it could: it names each table
    it skipped, and why."""


def add_references(names: str | list[str],
                   *, query: Callable[[str], pd.DataFrame] | None = None,
                   **removed: object) -> ProjectReport:
    """Write a Table reference for each table into references/, skipping any it can't.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.add_references(["ops.jobs", "ops.job_runs"], query=query)
    Wrote references/ops__jobs.py and references/ops__job_runs.py: fill in their TODO lines.
    ops.jobs: its Key proposed, (job_id), checked with check_key:
      ops.jobs: the key (job_id) holds.
    ops.job_runs: its Key proposed, (run_id), checked with check_key:
      ops.job_runs: the key (run_id) holds where job_runs.dt IN ('2026-09-23',
      '2026-09-24').
    To accept every proposed Key, write in the decisions cell: "all_tables": {"key":
    "proposed"}
    Wrote references/ops.py: from references import ops gives ops.job_runs and ops.jobs.
    Restart the kernel of a notebook that imported references, to see a table added since.

    `names` is a list of tables by their names in the warehouse, such as ["ops.jobs",
    "ops.job_runs"], or one such name alone. Each is written as write_table_reference writes
    one, into references/<db>__<table>.py, and registered. Then it proposes what it can, each
    line marked proposed, through your `query`: the table's Key, from its columns named like
    an id, such as run_id, the first whose count of distinct values on the latest Partition
    is its count of rows, checked with check_key on the latest two Partitions, and with its
    partition columns added when it repeats there; its first line, what one row is, from that
    Key, such as "One row per run_id."; and its does_not_add_up=, from its columns' names,
    such as avg_retry_secs. The Key stays an open Decision, its key= line holding the
    proposal: the report says what check_key found, and the decisions cell's answer that
    accepts it, "key": "proposed", or "all_tables": {"key": "proposed"} for each table at
    once. A table with no column named like an id, or whose Key repeats still, keeps its key=
    and its first line TODO lines. A table whose file is there already,
    a name not written as database.table, and a table whose DESCRIBE (the command that lists
    its columns) fails through your `query` are each skipped, and the rest still written. It
    logs them all in one entry; then, if it skipped any, it raises one SkippedTables error
    naming each, and why.
    Fix those names, then run add_references again with them alone. It also writes the
    Database module of each Database the tables are in, such as references/ops.py, so that in
    a notebook of the Project, from references import ops gives the table as ops.jobs, and a
    column of it as ops.jobs.job_id.
    If the notebook hasn't connected yet, through connect(...) in its setup cell, then
    add_references is refused at the first DESCRIBE with a RuntimeError, not SkippedTables:
    it writes no file at all, and says how to connect.
    """
    refuse_removed_arguments("add_references", removed, add_references)
    need_warehouse_call("project.add_references", "query", query, "It sends each table's "
                        "DESCRIBE through your query.")
    frame = callers_frame()
    if isinstance(names, str):
        names = [names]
    call = f"project.add_references({_names_as_written(names)}, query=...)"
    root = _project_root(call)
    _check_names_are_a_list(names, call)
    files, skipped = _write_each_reference(call, root, names, query)
    written = [name for name in names if isinstance(name, str)
               and REFERENCE.shown(REFERENCE.stem(name)) in files]
    proposed = _write_proposals(root, written, query)
    result = "worked"
    if skipped:
        result = f"{len(files)} of {len(names)} written; SkippedTables named the rest, above"
    changed, databases = _write_databases(root)
    _log(root, call, [str(name) for name in names],
         [f"created {file}" for file in files] + changed, frame, skipped, result)
    recorded = _unrecorded_lines(root, call)
    if skipped:
        _refuse_skipped_tables(skipped, files, len(names))
    if len(files) > 1:
        wrote = f"Wrote {in_words(files)}: fill in their TODO lines."
    else:
        wrote = f"Wrote {files[0]}: fill in its TODO lines."
    return ProjectReport([wrote, *proposed, *databases, *recorded])


def _write_proposals(root: Path, tables: list[str],
                     query: Callable[[str], pd.DataFrame]) -> list[str]:
    """Write into each new Table reference of `tables` what add_references proposes for it
    (Toolbox 8.5): its Key, worked out of its rows and checked through your query, still open
    to accept, its first line from that Key, and its does_not_add_up=; and what it says of
    each: each check_key Verdict, or why it proposed no Key, then the DECISIONS line that
    accepts each Key proposed."""
    lines, accepted = [], {}
    for table in tables:
        path = REFERENCE.path(root, table_stem(table))
        _, _, _, values = _read_reference(path)
        read = Table(table, columns=values["columns"],
                     partitioned_by=values.get("partitioned_by") or [])
        try:
            key, said = proposed_key_from_rows(read, query)
        # Whatever the query raises, the reference stays written, its Key a TODO.
        except Exception as error:  # noqa: BLE001
            key, said = None, [f"{table}: no Key proposed: counting its rows failed: "
                               f"{type(error).__name__}: {one_line_message(error)}"]
        text = decisions.with_proposals(path.read_text(encoding="utf-8"), table,
                                        values["columns"], key)
        path.write_text(text, encoding="utf-8")
        if key is not None:
            accepted[table] = key
            lines.append(f"{table}: its Key proposed, ({', '.join(key)}), checked with "
                         "check_key:")
            for verdict in said:
                lines += [f"  {line}" for line in verdict.split("\n")]
        else:
            lines += said
    if len(accepted) > 1:
        lines.append('To accept every proposed Key, write in the decisions cell: '
                     f'"{decisions.ALL_TABLES}": {{"key": "{decisions.ACCEPT_PROPOSED}"}}')
    elif accepted:
        ((table, key),) = accepted.items()
        lines.append(f"To accept it, write in the decisions cell: {escaped_literal(table)}: "
                     f'{{"key": {escaped_literal(key)}}}')
    return lines


def _check_names_are_a_list(names: object, call: str) -> None:
    """Refuse add_references' `names` unless it is a list of names, with one in it at least."""
    if not isinstance(names, (list, tuple)) or not names:
        refuse(
            what=f"{call}: names isn't a list of tables.",
            why="It writes a Table reference for each table in the list.",
            fix="Write it as a list, such as "
            'project.add_references(["ops.jobs"], query=query).',
            error=ValueError,
        )


def _write_each_reference(call: str, root: Path, names: list[object],
                          query: Callable[[str], pd.DataFrame]) -> tuple[list[str], list[str]]:
    """Write a Table reference for each of `names` that can be, and register each: the files
    written, and each table skipped, with why. A DESCRIBE your query refuses as warehouse.py
    does with no connection yet refuses `call` at once, before anything is written: every
    DESCRIBE after it would fail alike."""
    registry = Registry(root)
    files, skipped, to_register = [], [], []
    for name in names:
        if not isinstance(name, str) or not TABLE_NAME.fullmatch(name) or "." not in name:
            skipped.append(f"{name!r} (not written as database.table, such as ops.jobs)")
            continue
        stem = REFERENCE.stem(name)
        file = REFERENCE.shown(stem)
        if REFERENCE.path(root, stem).exists():
            skipped.append(f"{name} ({file} is there already)")
            continue
        failure = None
        try:
            write_table_reference(name, query=query, folder=root / REFERENCE.folder)
        # Whatever the query raises, the table is reported, and the rest still written.
        except Exception as error:  # noqa: BLE001
            failure = error
        # Refused out here, past the except, so it shows alone, not under warehouse.py's.
        if failure is not None and _is_no_connection(failure):
            _refuse_with_no_connection(call, name)
        if failure is not None:
            skipped.append(f"{name} (DESCRIBE failed: {type(failure).__name__}: "
                           f"{one_line_message(failure)})")
            continue
        files.append(file)
        if not registry.listed(REFERENCE, name):
            to_register.append((REFERENCE, name))
    registry.add(to_register, unchecked.now())
    return files, skipped


def _write_references_from_describe(call: str, root: Path, missing: list[str],
                                    query: Callable[[str], pd.DataFrame] | None
                                    ) -> tuple[list[str], list[str]]:
    """Write a Table reference from DESCRIBE, through your query, for each of `missing`, the
    tables `call` reads that have none, then each Database module again: the files written,
    and each table skipped, with why. Refused, writing nothing, when no query was given, or
    the notebook hasn't connected it yet."""
    need_warehouse_call(call, "query", query, "It writes a Table reference for each table "
                        f"it reads that has none ({in_words(missing)}), through your query, "
                        "which gives back DESCRIBE's rows.")
    added, skipped = _write_each_reference(call, root, missing, query)
    _write_databases(root)
    return added, skipped


def _is_no_connection(error: Exception) -> bool:
    """Whether `error` is warehouse.py's refusal of a query sent before the notebook
    connected."""
    return isinstance(error, RuntimeError) and one_line_message(error).startswith(NO_CONNECTION)


def _refuse_with_no_connection(call: str, table: object) -> NoReturn:
    """Refuse `call`, which has written nothing, as your query can't send DESCRIBE `table`
    until the notebook connects."""
    refuse(
        what=f"{call} wrote nothing: this notebook hasn't connected to the warehouse yet, so "
        f"your query couldn't send DESCRIBE {table}.",
        why="It writes a Table reference for each table it needs that has none yet, from that "
        "table's DESCRIBE, sent through your query. Until this notebook connects, your query "
        "sends nothing, so none of those Table references could be written.",
        fix="Delete the # and the space after it at the start of the line "
        "# connect(your_connection), in this notebook's first code cell, its setup cell, and "
        "write your connection in its brackets, such as connect(conn). Then run the setup "
        "cell, and this cell again. A line pasted at the end of a # line never runs. "
        "Connected already? A restarted kernel, or another notebook, doesn't connect this "
        "one: run its setup cell again.",
        error=RuntimeError,
    )


def _add_references_for(call: str, root: Path, tables: list[str],
                        query: Callable[[str], pd.DataFrame] | None,
                        frame: FrameType) -> list[str]:
    """Add the Table reference of each of `tables` that has none (Toolbox 8.10), as the
    references Workflow's first step writes one: from DESCRIBE through your query, its Key
    proposed for you to accept, then its rows in the Reference sheet; then log it and record
    the Lineage state. What it says: a line naming each file added, then what it proposed. A
    reference there already is left as it is. A DESCRIBE that fails is refused, naming the
    table and the warehouse's error, once the rest are written, which the Project action
    calling it takes back, as it writes nothing when refused (Toolbox 8.11, ticket 07)."""
    missing = [table for table in dict.fromkeys(tables)
               if not REFERENCE.path(root, table_stem(table)).is_file()]
    if not missing:
        return []
    files, skipped = _write_references_from_describe(call, root, missing, query)
    written = [table for table in missing if REFERENCE.path(root, table_stem(table)).is_file()]
    lines = [f"Added {REFERENCE.shown(table_stem(table))}: {table} had no Table reference, so "
             "it was written from its DESCRIBE." for table in written]
    lines += _write_proposals(root, written, query)
    for table in written:
        _refresh_reference_sheet_one(table)
    result = "worked"
    if skipped:
        result = f"{len(files)} of {len(missing)} written; the rest refused, above"
    _log(root, call, missing, [f"created {file}" for file in files], frame, skipped, result)
    if skipped:
        _refuse_a_reference_not_added(call, skipped)
    return [*lines, *_unrecorded_lines(root, call)]


def _refuse_a_reference_not_added(call: str, skipped: list[str]) -> NoReturn:
    """Refuse `call`, naming each table whose Table reference couldn't be added, with the
    warehouse's error: the Project action calling it takes back each one added, so it says
    nothing was written."""
    refuse(
        what=f"{call} couldn't write a Table reference for a table it reads, so it stopped: "
        + "; ".join(skipped) + ".",
        why="It reads each table through its Table reference, written from the table's "
        "DESCRIBE, sent through your query; with none, it can't go on, so it wrote nothing "
        "for this table: your files are as they were before it.",
        fix="Check the table's name, and that your query can read it, such as by sending "
        "DESCRIBE with that name yourself, then run it again; for a list of names, the note "
        "below gives the call that runs the rest.",
        error=ValueError,
    )


def _refuse_skipped_tables(skipped: list[str], files: list[str], count: int) -> NoReturn:
    """Refuse, once add_references has written what it could, naming each table it skipped
    of the `count` it was given, and why."""
    written = "."
    if files:
        were = singular_or_plural(len(files), "was", "were")
        written = f": {in_words(files)} {were} written."
    refuse(
        what=f"add_references skipped {len(skipped)} of {count} tables: "
        + "; ".join(skipped) + ".",
        why="Each table is written or skipped on its own, so one name that is wrong or "
        f"already there never stops the rest{written}",
        fix="Fix each name skipped as wrong or whose DESCRIBE failed, then run "
        "add_references again with those names alone; a table whose file is there "
        "already needs nothing. Each is in admin/admin_log.md.",
        error=SkippedTables,
    )


def one_line_message(error: Exception) -> str:
    """An error's message on one line: for one of the Toolbox's four-part messages, only what
    happened, so it reads inside another."""
    text = str(error)
    happened = re.search(r"What happened:\s*(.+)", text)
    return happened.group(1).strip() if happened else " ".join(text.split())


def _names_as_written(names: object) -> str:
    """The list of names as the call is written in a notebook, each in double quotes."""
    if isinstance(names, (list, tuple)):
        return "[" + ", ".join(python_literal(name) for name in names) + "]"
    return python_literal(names)


# --- register and check -----------------------------------------------------------------------


def register(name: str | list[str]) -> ProjectReport:
    """Adopt a Table folder, Table reference, Building block or Scheduled run you made.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("references/ops__jobs.py").write_text("# written by hand")
    >>> project.register("ops.jobs")
    Registered references/ops__jobs.py.
    >>> _ = Path("building_blocks/runs_per_job.py").write_text("# written by hand")
    >>> project.register("runs_per_job")
    Registered building_blocks/runs_per_job.py.

    check() then stops reporting it, and the Project's Lineage state is recorded, as a Project
    action that makes a Table folder or Table reference records it.

    Given a table's name, such as "ops.jobs", it adds a registry row for tables/ops__jobs/ and
    for references/ops__jobs.py, whichever is there and isn't registered yet. Given a name with
    no dot, such as "runs_per_job" or "weekly", it adds one for building_blocks/runs_per_job.py
    or scheduled_runs/weekly/, whichever is there: that is how a Building block written by hand
    before 7.0 joins the registry, since new_block refuses a name already taken. It logs what
    it adopted, and refuses when there is nothing to adopt.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()
    report = run_for_each_name(name, "project.register", _register_one, frame)
    return _report_once_recorded(report, "register", name)


def _register_one(name: str, frame: FrameType) -> ProjectReport:
    """register(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("register", name)
    root = _project_root(call)
    if isinstance(name, str) and "." not in name:
        check_block_name(name, call, scheduled_run_too=True)
    else:
        _table_name_parts(name, call)
    named = kinds_named_by(name)
    stem = named[0].stem(name)
    tables = [name] if named[0].by_table else []
    there = f"{' and '.join(kind.shown(stem) for kind in named)} " + (
        "are each" if len(named) > 1 else "is")
    registry = Registry(root)
    adopted = [kind for kind in named
               if kind.path(root, stem).exists() and not registry.listed(kind, name)]
    if not adopted:
        refuse(
            what=f"{call}: nothing to register: {there} either registered already or not "
            "there.",
            why="register adopts a Table folder, Table reference, Building block or Scheduled "
            "run made by hand: a table by its name with its database, such as \"ops.jobs\", "
            "and a Building block or a Scheduled run by its own, such as \"runs_per_job\" or "
            "\"weekly\".",
            fix="Run admin/check_project.ipynb to see what isn't registered, and the call that "
            "adopts each.",
            error=ValueError,
        )
    registry.add([(kind, name) for kind in adopted], unchecked.now())
    changed, databases_report = ([], [])
    if any(kind.writes_databases for kind in adopted):
        changed, databases_report = _write_databases(root)
    _log(root, call, tables, [f"registered {kind.shown(stem)}" for kind in adopted] + changed,
         frame)
    return ProjectReport([f"Registered {' and '.join(kind.shown(stem) for kind in adopted)}.",
                          *databases_report])


def check(*, query: Callable[[str], pd.DataFrame] | None = None) -> ProjectReport:
    """Report what the registry gets wrong, and the call that mends each.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("references/ops__jobs.py").write_text("# written by hand")
    >>> project.check()
    Not registered, made by hand or left behind. Adopt each with its register call, or archive
        it with its remove call:
      references/ops__jobs.py: project.register("ops.jobs"), or
        project.remove_reference("ops.jobs")

    It reports each Table folder, Table reference, Building block and Scheduled run the
    registry doesn't list, with the call that adopts it and the call that archives it. It
    reports each it lists that isn't there, with the call that mends it. It reports each
    Conversion folder it doesn't list, in admin/workflows/convert/ or its finished/, with the
    call that archives it. It reports each batch whose last convert stopped before writing
    over files, with the OVERWRITE to paste and the convert call that answers it. It changes
    nothing. It also reports a send.py
    from before 7.0 with no warehouse.py beside it; a Project an older Toolbox last wrote, which
    project.upgrade() carries on to this one; a Project a newer Toolbox last wrote, which
    needs that newer Toolbox copied in; an admin/project_version.txt that holds no version;
    each `# UPGRADE <version>:` mark an Upgrade left for you, with its file and line; each file
    of a prod copy project.promote wrote that was changed or deleted by hand since; the next
    step of each Workflow you have started, in admin/workflows/, with its call, which
    project.do_next() runs for you when it can, and why a step is due when its files can say,
    such as which Table reference changed after the Reference sheet was last written; a loop
    among the Project's tables, two or more each waiting on another so that none can be
    written first, naming each table in it and the notebook whose # logic cell to mend, which
    it finds by loading each Table folder's logic, as run_tables does, and building its
    write(), which works out each of its Run values, so one that reads the warehouse reads it
    through the connection of the notebook check() runs in; each Table folder whose logic
    fails, passed over in looking for a loop, with what stops it, a typo Python can't read
    among them, though not one whose logic cell still holds a <...> from its Template, at the
    line Python stops on; whether the Lineage state is behind, which the next paragraph says
    more of; each table whose kind, Rebuilt or History, or whose Seed is open in its Table
    reference, as project.upgrade() to 8.10 leaves a write that fills dt from its rows' own
    values, which promote refuses until you answer it, with where to answer it;
    each batch the convert Workflow finished, as done; and last, since they block nothing, each
    line of a Table reference marked # proposed, a proposal the Toolbox made that is used as
    it is until you accept it, and each `# CONVERSION:` mark project.convert left for you,
    each with its file and line. Where a decision step deciding Keys waits on two tables or
    more with a proposed Key, the DECISIONS it prints to paste offers "all_tables": {"key":
    "proposed"}, which accepts each.

    The Lineage state is behind when a column's logic changed since its last recording, as a
    logic cell edited but not exported with export_hive() leaves it: check() names each table,
    and records nothing itself. A Project from 8.8 on, which holds admin/lineage.ipynb, is also
    told when it has no recording yet.

    Given your query, as admin/check_project.ipynb gives it, check() also reads, through it,
    the Partitions of each History table with a Seed that admin/sent.csv records as written
    at least once, and gives a Warning, which blocks nothing, for each that lacks days its
    Seed loads, or holds one with no rows:
    "Warning: mart.job_day_events lacks 2 of the 31 days its Seed loads: 2026-09-15 (no rows)
    and 2026-09-20. ...", the first five named and the rest counted. The days are counted as
    its Seed counts them, by its SEED, from the same source: each day its Original holds
    within its SEED, for a Seed copied, or each past day its write is run as of, for one with
    no Original. It goes quiet once each day is written. A table never written is passed
    over, as its Seed runs at its first write; so is one with no Seed, as a table with no
    Original whose write reads no today, such as one that reads a day typed in, has none. A
    table whose Partitions your query can't read is named, with what your query said.
    Without your query, it reads nothing of the warehouse.

    One made by hand, such as a reference file copied in, is adopted with register(...), or
    archived with remove_table, remove_reference, remove_block or remove_scheduled_run, as one
    a Project action stopped partway left behind before 8.11 is. One moved or deleted by hand
    is put back, or has its registry row marked removed with the same calls.
    """
    root = _project_root("project.check()")
    if query is not None:
        need_warehouse_call(seeding.CHECK_ACTION, "query", query,
                            "It reads the Partitions of each History table through it.")
    upgrade_lines = put_back_unfinished_upgrade(root)
    registry = Registry(root)
    lines = upgrade_lines + _registry_mismatch_lines(root, registry)
    if (root / OLD_SEND).exists() and not (root / WAREHOUSE).exists():
        lines.append(f"{OLD_SEND} is from before 7.0, and there is no {WAREHOUSE}: write your "
                     "query and execute in")
        lines.append(f"a new {WAREHOUSE}, as CHANGES.md's 8.6 says, each notebook giving its "
                     f"connect(...) your connection, then delete {OLD_SEND}.")
    version_line = _version_check_line(root)
    if version_line:
        lines.append(version_line)
    marks = upgrades.marks_in(root, upgrades.MARK_LINE)
    if marks:
        lines.append("Marked by project.upgrade() for you to change: make each change, then "
                     "delete its mark.")
        lines += [f"  {mark}" for mark in marks]
    lines += _edited_by_hand_lines(root)
    lines += _workflow_lines(root)
    lines += _databases_lines(root)
    # project_lineage imports this file, so it is read here, when check() runs.
    from .lineage.project_lineage import failing_logic_lines, loop_lines, project_tables

    tables = project_tables(registry, "project.check()")
    lines += loop_lines(tables) + failing_logic_lines(tables.passed_over)
    if not lines:
        lines = ["Every Table folder, Table reference, Building block and Scheduled run is "
                 "registered, and each one registered is there."]
    # What blocks nothing comes last, so it never reads as a step to take first.
    missing_days = []
    if query is not None:
        missing_days = seeding.missing_days_lines(root, registry.in_force(TABLE_FOLDER), query)
    return ProjectReport([*lines, *_open_kind_lines(root), *missing_days,
                          *_lineage_state_lines(root, registry),
                          *_finished_batch_lines(root), *_proposed_line_lines(root),
                          *_conversion_note_lines(root)])


def _lineage_state_lines(root: Path, registry: Registry) -> list[str]:
    """What check() says of the Lineage state: that the Project has none yet, where its
    notebook, admin/lineage.ipynb, is there and it has a table or run to record, or which
    tables' columns changed since its last recording, and the cell that records them. It
    records nothing: a logic cell edited and written, but not exported, leaves the state
    behind (Toolbox 8.8, ticket 04). A Project with no admin/lineage.ipynb is from before 8.8,
    which the version check names."""
    # effective_logic reads this file's Table references, so both are imported here, when
    # check() runs, as record_lineage_state imports them.
    from .lineage import effective_logic, lineage_state

    record_cell = f"project.record_lineage_state(), in {LINEAGE_NOTEBOOK.as_posix()}"
    if not lineage_state.read_rows(root):
        if not (root / LINEAGE_NOTEBOOK).is_file() or not any(
                registry.in_force(kind) for kind in (TABLE_FOLDER, SCHEDULED_RUN, REFERENCE)):
            return []
        # A table whose logic holds a <...> still, as new_table writes it, has no column to
        # record: asking for a recording that would find none would ask again each time.
        if not effective_logic.project_logic(root).columns:
            return []
        return [f"No Lineage state yet: record the first with {record_cell}."]
    logic = effective_logic.project_logic(root)
    changes = lineage_state.unrecorded_changes(root, logic)
    if not changes:
        return []
    tables = sorted({table for table, _ in changes})
    columns = singular_or_plural(len(changes), "column's", "columns'")
    behind = (f"The Lineage state is behind: {len(changes)} {columns} logic differs from its "
              f"last recording, in {in_words(tables)}.")
    # Any Table notebook's cell 5 records the whole Project, whatever was changed by hand,
    # a Table reference among them, so the record cell comes first, cell 5 beside it.
    return [f"{behind} Record it with {record_cell}; a Table notebook's cell 5, "
            "export_hive(), records the whole Project too."]


def _open_kind_lines(root: Path) -> list[str]:
    """What check() says of each Table reference whose kind, Rebuilt or History, or whose Seed
    is still open (Toolbox 8.10): each one, with its file and what it asks, under a line
    saying what waits on it and how to answer it, since a table project.upgrade() left open
    may be in no Workflow, whose next step would name it."""
    found = []
    for path in table_references(root):
        name = REFERENCE.name_of(path.stem)
        text = path.read_text(encoding="utf-8")
        for decision in decisions.open_decisions(text, name, (decisions.TABLE_KIND,
                                                              decisions.SEED_LIMIT)):
            what, proposal = "kind", decision.subject
            if decision.kind == decisions.SEED_LIMIT:
                what, proposal = "seed", decision.proposal
            proposed = f"proposed {proposal}" if proposal else "nothing proposed"
            found.append(f"  {REFERENCE.shown(path.stem)}: {possessive(name)} {what}, "
                         f"{proposed}")
    if not found:
        return []
    return ["Open in a Table reference, which only promote waits on: each table's kind, "
            "Rebuilt or History, or its Seed, below. Answer each by the table's name in the "
            "decisions cell of the Workflow you run next on it, or in "
            'admin/check_project.ipynb, such as project.write_decisions({"mart.x": {"kind": '
            '"history"}}).', *found]


def _proposed_line_lines(root: Path) -> list[str]:
    """What check() says of each line of a Table reference marked # proposed, a proposal the
    Toolbox made that is used as it is: each one, with its file and line, under a line saying
    how to accept it, since it blocks nothing."""
    found = []
    for path in table_references(root):
        shown = REFERENCE.shown(path.stem)
        for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if decisions.PROPOSED_MARK.search(line):
                found.append(f"  {shown}, line {number}: {line.strip()}")
    if not found:
        return []
    return ["Proposed by the Toolbox, which blocks nothing: each line marked # proposed is "
            "used as it is. Accept a proposed Key or write in its Workflow's decisions cell, "
            f'with "key" or "write": "{decisions.ACCEPT_PROPOSED}" under its table\'s name or '
            "under "
            f'"{decisions.ALL_TABLES}"; accept any other line by taking off its # proposed '
            "comment, or change it.", *found]


def _conversion_note_lines(root: Path) -> list[str]:
    """What check() says of the `# CONVERSION:` marks project.convert left: each one, with its
    file and line, under a line saying they block nothing."""
    converted = upgrades.marks_in(root, converting.CONVERSION_MARK_LINE)
    if not converted:
        return []
    return ["Noted by project.convert(...), which blocks nothing: each opt-out keeps what the "
            "original did, and the compare step checks the rows. Change what made one needed "
            "only if you want to, such as a WHERE on the partition column or a key= in a Table "
            "reference, then take it off and delete its mark.",
            *[f"  {mark}" for mark in converted]]


def _finished_batch_lines(root: Path) -> list[str]:
    """What check() says of each batch the convert Workflow finished: that it is done, where
    its folder moved, and each table whose compare didn't pass, which stops nothing."""
    names = workflows.finished_batch_names(root)
    if not names:
        return []
    where = workflows.notebook_path(root, workflows.CONVERT).relative_to(root).as_posix()
    lines = ["Done: each convert batch below."]
    for name in names:
        folder = f"{(BATCHES / FINISHED / name).as_posix()}/"
        not_passed = _not_passed(root, list(workflows.batch_record(root, name).get(
            "originals", {})))
        if not not_passed:
            lines.append(f"  {where}, {name}: every table the batch wrote passed its compare, "
                         f"and its folder is {folder}.")
            continue
        lines.append(f"  {where}, {name}: every table the batch wrote was compared, and its "
                     f"folder is {folder}; {in_words(not_passed)}: check "
                     f"{singular_or_plural(len(not_passed), 'its', 'their')} conversion/"
                     f"compare.md before you promote "
                     f"{singular_or_plural(len(not_passed), 'it', 'them')}.")
    return lines


def _workflow_lines(root: Path) -> list[str]:
    """What check() says of the Workflows: each started one's next step, and its call."""
    lines = []
    for workflow in workflows.WORKFLOWS:
        for inputs in workflows.instances_of(root, workflow):
            step = workflows.next_step(root, workflow, inputs)
            if step is not None:
                lines.append(_next_step_line(root, workflow, step, inputs))
    if lines:
        lines.insert(0, "The next step of each Workflow you have started; project.do_next() "
                        "runs the steps it can for you:")
    return lines


def _databases_lines(root: Path) -> list[str]:
    """What check() says of admin/databases.py: each setting of the Databases a started
    Workflow reads that it doesn't fill in yet."""
    wanted: list[str] = []
    for workflow in workflows.WORKFLOWS:
        if workflows.started_inputs(root, workflow) is not None:
            wanted += workflow.databases
    if not wanted:
        return []
    left = workflows.databases_to_fill(root, tuple(dict.fromkeys(wanted)))
    if not left:
        return []
    return [f"{workflows.DATABASES.as_posix()}: fill in {in_words(left)}, the Database "
            "settings of a Workflow you have started."]


def scripts_given(call: str, files: str | list[str], *,
                  for_batch: bool = True) -> list[tuple[str, str]]:
    """Each script `files` names, a path or a list of them from the folder you're working
    in, as (its file's name, its Hive); refused when one isn't there."""
    if isinstance(files, str):
        files = [files]
    scripts = []
    for file in files:
        path = _working_folder() / Path(file)
        if not path.is_file():
            _refuse_no_file(call, path, for_batch=for_batch)
        if path.name in dict(scripts):
            why = ("A batch keeps each script by its file's name, and names a query alone in "
                   "it for its file.")
            if not for_batch:
                why = ("When you give several scripts, convert uses each file's name for "
                       "its last standalone SELECT.")
            refuse(
                what=f"{call}: two of its files are named {path.name}.",
                why=why,
                fix="Rename one of the two files, then run it again.",
                error=ValueError,
            )
        scripts.append((path.name, path.read_text(encoding="utf-8")))
    return scripts


def _scripts_and_workbooks(call: str, root: Path, name: str, files: str | list[str],
                           database: str) -> tuple[list[tuple[str, str]], BatchWorkbooks]:
    """Each script `files` names, as scripts_given reads it, then each final of each
    workbook it names (Toolbox 8.9, ticket 07) as a script named for its table, its sources in
    `database`, as `_read_workbooks` reads them; and the workbooks. A script named for a final,
    as Copilot names one, is that final's Hive, which the batch converts in place of the
    workbook's; a final whose Hive holds a `<...>` to fill in is no script. Refused when an
    .xls is given, or no final of a batch of workbooks alone can be converted."""
    named = [str(file) for file in items_of(files)]
    for file in named:
        if Path(file).suffix.lower() == workbook_conversion.OLD_WORKBOOK:
            workbook_conversion.refuse_an_old_workbook(call, file)
    hql = [file for file in named if not workbook_conversion.is_workbook(file)]
    scripts = scripts_given(call, hql) if hql else []
    workbooks = _read_workbooks(call, root, name, named, database)
    for script, _ in scripts:
        for final in workbooks.every_final():
            if workbook_conversion.is_copilots_hive_of(script, final):
                workbooks.copilot_finals[script] = final
    for final in workbooks.finals_converted():
        _check_named_once(call, final, scripts)
        scripts.append((final.script, final.hive + ";\n"))
    if workbooks.workbooks and not scripts:
        _refuse_every_final_to_fill_in(call, workbooks.every_final())
    return scripts, workbooks


def _read_workbooks(call: str, root: Path, name: str, files: list[str],
                    database: str) -> BatchWorkbooks:
    """Each workbook of `files`, read as converted_workbook reads it, each final's table named
    as the batch `name` named it when it was converted before; refused when one isn't
    there."""
    origins = workbook_conversion.final_origins_of_batch(root, name)
    places = _where_each_is(root, files)
    found = BatchWorkbooks()
    for file in files:
        if not workbook_conversion.is_workbook(file):
            continue
        path = _working_folder() / Path(file)
        if not path.is_file():
            _refuse_no_file(call, path)
        found.places[path.name] = places[path.name]
        kept = workbook_conversion.names_kept_of(origins, places[path.name])
        found.workbooks.append(
            workbook_conversion.converted_workbook(call, path, database, kept))
    return found


def _refuse_no_file(call: str, path: Path, *, for_batch: bool = True) -> NoReturn:
    """Refuse a file files= names that isn't there, its example a workbook's for a workbook."""
    example = 'such as files=["daily.hql", "weekly.hql"]'
    why = ("files= names each script or workbook of the batch, from the folder you're "
           "working in.")
    if not for_batch:
        why = "convert reads each path in files= from the folder you're working in."
    elif workbook_conversion.is_workbook(path.name):
        example = 'such as files=["runs.xlsx"], a workbook saved beside this notebook'
    refuse(
        what=f"{call}: there is no file {path}.",
        why=why,
        fix=f"Check each path, {example}.",
        error=FileNotFoundError,
    )


def _check_named_once(call: str, final: WorkbookFinal, scripts: list[tuple[str, str]]) -> None:
    """Refuse a workbook's final whose script, named for its table, another workbook's final
    of the batch has the name of."""
    if final.script not in dict(scripts):
        return
    refuse(
        what=f"{call}: {final.final} of {final.workbook} becomes the table {final.table}, and "
        f"a final of another workbook of the batch is named {final.table} too.",
        why="A batch keeps each final's Hive as a script named for its table, and two tables "
        "can't share a name.",
        fix="Give one of the two a name of its own in its workbook, such as its Table's or its "
        "PivotTable's, then run it again; or convert the two workbooks as two batches.",
        error=ValueError,
    )


def _refuse_every_final_to_fill_in(call: str, finals: list[WorkbookFinal]) -> NoReturn:
    """Refuse a batch of workbooks alone each of whose finals holds a `<...>` to fill in."""
    finals_named = [f"{final.final} of {final.workbook} ({in_words(final.to_fill_in)})"
                    for final in finals]
    refuse(
        what=f"{call}: the Hive of each final holds a name to fill in: "
        f"{'; '.join(finals_named)}.",
        why="A Conversion reads each final's Hive to make its Saved table, and a <...> in "
        "place of a table's or a column's name it can't read.",
        fix="In the workbook, name each Table and each column as its table and column are "
        "named in the database, in lowercase letters, digits and _; save it, and convert it "
        "again.",
        error=ValueError,
    )


def _next_step_line(root: Path, workflow: workflows.Workflow, step: workflows.Step,
                    inputs: dict[str, object], paste: bool = True) -> str:
    """One Workflow's next step as check() and do_next() say it: its notebook, its number and
    name, its kind, and its call when it has one, ready to run; and, unless not `paste`, the
    DECISIONS to paste for the Decisions it waits on."""
    number = workflow.steps.index(step) + 1
    where = workflows.notebook_path(root, workflow).relative_to(root).as_posix()
    if workflow.instances is not None and inputs.get("NAME"):
        where += f", {inputs['NAME']}"
    said = f"  {where}: {number}. {step.name}. It {workflows.step_said(workflow, step)}"
    if step.call:
        said += f": {workflows.ready_call(step.call, inputs)}"
    if step.done is None:
        said += ("\n    No file tells when it is done, so this names it until a later step is "
                 "done: once you have, go on.")
    if step.why_due is not None:
        said += f"\n    Why: {step.why_due(root, inputs)}."
    read = workflows.read_before(workflow, step)
    if read is not None:
        number_read = workflow.steps.index(read) + 1
        said += (f"\n    Before it, read what step {number_read} prints, which waits on "
                 f"nothing: {workflows.ready_call(read.call, inputs)}")
    waited_on = workflows.decisions_waited_on(root, workflow, inputs, step)
    if waited_on:
        said += ("\n    Answer each in its decisions cell, DECISIONS, by the table's name as "
                 "it is written here:")
    for decision in waited_on:
        said += f"\n    {decision.table}: {decision.question()}"
    if paste:
        said += _paste_text(waited_on, where,
                            workflows.proposed_keys_waited_on(root, workflow, inputs, step))
    return said


def _paste_text(still_open: list[decisions.Decision], notebook: str,
                proposed: list[str]) -> str:
    """The DECISIONS to paste into `notebook`'s decisions cell for the Decisions `still_open`,
    `proposed` naming the tables whose Key the Toolbox proposed, between blank lines and
    unindented, so it pastes into the cell as it is; or "" when the cell answers none of
    them."""
    if not any(decision.kind in decisions.ANSWERS for decision in still_open):
        return ""
    return (f"\nPaste this over the DECISIONS = ... line of {notebook}'s decisions cell, or "
            "over a DECISIONS you pasted before (each answer written into a Table reference "
            "already is kept), "
            f"then fill in each {decisions.FILL_IN} and check each guessed type:\n\n"
            + "\n".join(decisions.paste_lines(still_open, proposed)) + "\n")


def do_next(workflow: str | None = None) -> ProjectReport:
    """Run the next steps it can of each Workflow you have started.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> # Only to stand in for typing the name in the notebook's names cell, and saving it:
    >>> notebook = Path("admin/workflows/new_table/new_table.ipynb")
    >>> _ = notebook.write_text(notebook.read_text(encoding="utf-8").replace(
    ...     "TABLES = []", "TABLES = ['mart.daily_job_runs']"), encoding="utf-8")
    >>> project.do_next()
      new_table: ran project.new_table(["mart.daily_job_runs"], queries={}, query=query)
        Made tables/mart__daily_job_runs/: mart__daily_job_runs.ipynb and lineage/, from
        admin/templates/saved_table.py.
        Wrote references/mart__daily_job_runs.py: project.reference_from_logic writes it.
      admin/workflows/new_table/new_table.ipynb: 2. Write each table's logic in its Table
        notebook, and save it. It is a decision, yours to make: for table in
        ["mart.daily_job_runs"]:
        project.load(table).preview()  # says what stops it, if anything does

    It runs each step that changes only files and has a call of its own, in order, up to the
    first it can't run for you: a decision, a call to the warehouse, a step done by hand, or
    one only its cell runs. A Workflow is started once its notebook's names cell, in
    admin/workflows/<name>/, names what it works on, such as TABLES = ["mart.daily_job_runs"]:
    save the notebook, then run this. A step whose done function, read from the Project's
    files, says it is done is passed over, and so is each step before it, though the files
    can't tell of some. A step of Decisions still open, such as a Table reference's Key, is
    named until it is made, whatever ran after it. A Workflow none of whose steps the files
    can tell of is named at its first step. So running it again does nothing
    more. It reports each step it ran, and the next step left for you, with its call; it
    never sends anything to the warehouse.
    `workflow` names one Workflow, such as "new_table", to run only its steps.
    """
    root = _project_root("project.do_next()")
    lines = []
    for each in workflows.WORKFLOWS:
        if workflow is not None and each.name != workflow:
            continue
        for inputs in workflows.instances_of(root, each):
            lines += _run_file_steps(root, each, inputs)
    return ProjectReport(lines or ["No Workflow has a step left: each Workflow you started "
                                   "is done, or you have started none. To start one, name what "
                                   "it works on in the names cell of its notebook, in "
                                   "admin/workflows/, and save it."])


def _run_file_steps(root: Path, workflow: workflows.Workflow,
                    inputs: dict[str, object]) -> list[str]:
    """Run a Workflow's next steps while each is a file step that can run itself, and say
    what ran and what is next."""
    lines = []
    while True:
        step = workflows.next_step(root, workflow, inputs)
        if step is None:
            return [*lines, f"  {workflow.name}: every step is done."]
        if step.kind != workflows.FILE_STEP or step.run is None:
            return [*lines, _next_step_line(root, workflow, step, inputs)]
        report = step.run(inputs)
        lines.append(f"  {workflow.name}: ran {workflows.ready_call(step.call, inputs)}")
        lines += [f"    {line}" for line in report.lines]
        if step.done is None or not step.done(root, inputs):
            return lines


def run_workflow(workflow: str, *, query: Callable[[str], pd.DataFrame] | None = None,
                 execute: Callable[[str], None] | None = None, dry_run: bool = False,
                 change: Statement | UncheckedStatement | list[Statement | UncheckedStatement]
                 | None = None) -> ProjectReport:
    """Run every step left of a Workflow, up to the first only you can do.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> # Only to stand in for typing the names cell and the decisions cell, and saving:
    >>> notebook = Path("admin/workflows/references/references.ipynb")
    >>> _ = notebook.write_text(notebook.read_text(encoding="utf-8").replace(
    ...     "TABLES = []", "TABLES = ['ops.job_events']").replace(
    ...     "DECISIONS = {}", "DECISIONS = {'ops.job_events': {'key': 'proposed'}}"),
    ...     encoding="utf-8")
    >>> project.run_workflow("references", query=query, execute=execute)
      references: 1. Write the Table references from DESCRIBE
        Wrote references/ops__job_events.py: fill in its TODO lines.
        ops.job_events: its Key proposed, (event_id), checked with check_key:
          ops.job_events: the key (event_id) holds where job_events.dt IN ('2026-09-23',
          '2026-09-24').
        To accept it, write in the decisions cell: "ops.job_events": {"key": ["event_id"]}
        Wrote references/ops.py: from references import ops gives ops.job_events.
        Restart the kernel of a notebook that imported references, to see a table added
        since.
      references: 2. Answer each table's open Decisions in the decisions cell: done already,
        skipped
      references: 3. Write each answer into its table's Table reference
        Wrote 1 answer into references/ops__job_events.py.
        Each Decision of ops.job_events is made.
      references: 4. Refresh the Reference sheet and the Database modules
        Wrote references/reference_sheet.csv: 5 rows, 1 table.
      references: every step is done.

    Its notebook's run cells run it, with your query and execute, in place of each step's
    cell: in convert's, promote's, new_table's and references', the two under the names cell,
    "Run up to your Decisions", then, under the decisions cell, "Run the rest"; in the others',
    the last cell. It reads the notebook as you last saved it: fill in its names cell, and its
    decisions cell if you know the answers already, as above, and save it first. It runs each
    step the Project's files don't say is done, in order, as the step's own cell runs it, its
    calls to the warehouse too, and reports each, a step done already as skipped. A step that
    only reads, such as new_table's preview, it runs, printing what it reads, and goes on.

    It stops at the first step only you can do, and the steps after it don't run:

    - a Decision open, which it names, as check() does: answer it in the decisions cell;
    - a check of what a step printed, such as change_a_saved_table's Hive and what the check
      its Check first line names reads, which it sends through your query: read them, then
      run the next step's own cell, which only you start;
    - a refusal or the warehouse's error, written in full: mend what it says;
    - a step that ran and isn't done, such as a compare of a batch whose record names no
      table: mend what it says. A compare that failed, or wasn't sent, is no stop.

    Then save the notebook and run it again, from "Run the rest" or the last cell: each step
    done is skipped, so it goes on where it stopped. `workflow` is one Workflow's name, such as
    "convert". The convert Workflow runs the batch its names cell's NAME names, or, when NAME
    is a list, each batch it names in turn, each converted already: a stop in one stops the
    rest. It never runs a batch you didn't name. A batch you named that is finished, in
    admin/workflows/convert/finished/, has no step left; but when the names cell's PARTITIONS
    lists a Partition, its compare step runs again, on the latest and each listed, each time
    you run it, and compare_batch's report says the batch was finished. With
    EACH_SCRIPT_ITS_OWN_BATCH = True, each file of FILES is a batch of its own, named for its
    file: it converts each first, then runs
    each one's steps left in turn, a Decision open in one leaving the next to run, and names
    each batch's state, then, last, one DECISIONS for every batch's open Decisions. It refuses,
    before anything is written, two files of one name, and two scripts whose tables read each
    other's, which convert as one batch. The promote Workflow, its TABLES left [],
    promotes every finished table, of a finished convert batch or a finished new_table, not
    promoted yet or changed in dev since it was, with each dev table one of those reads, and
    each whose promotion it began and hasn't finished; it names each, with why, or says it
    found none to promote and stops.

    With dry_run=True it sends nothing through your execute. Each step that would send says
    the Hive it would send, "would send: ...", and a preview or a compare says what it would
    read. Some steps it runs for real, since the steps after them read their files:

    - convert, and the references Workflow's first step, which read DESCRIBE through your query
      and write Table references;
    - each step that changes only files, such as promote's first, which writes the prod Table
      folders, up to the first step that would send. After that, such a step is named with its
      call, "would run: ...", and not run. One that would add a Table reference for you, as
      new_table's first step does for a table its query reads, or convert's answers step for
      a "sources" answer, isn't run either: it says the DESCRIBE it would send, and writes
      nothing.

    So a dry run of a new batch converts it and writes each answer of the decisions cell in; it
    stops, as a run does, at a Decision still open. Run one before you send anything for the
    first time.

    `change` is change_a_saved_table's change, which its notebook's step 1 writes: an Admin
    statement, an Unchecked statement written with unchecked_hive where no admin function does
    the job, or a list of Statements, such as admin.move_to_own_folder's, which step 3's cell
    sends in turn. Its last cell passes it, change=change. The run stops after step 2, as it
    does at any check you read, and never sends the change: step 3's cell, yours, does.
    """
    root = _project_root(f"project.run_workflow({workflow!r})")
    found = _workflow_named(workflow)
    started, said = _inputs_to_run(root, found)
    if started is None:
        return ProjectReport(said)
    # The names cell's instances alone: the runner sends, so only what you named. A finished
    # batch is run only to compare it again, on the Partitions PARTITIONS lists.
    instances = [workflows.read_again(root, found, each)
                 for each in workflows.one_per_name(root, started)
                 if not workflows.is_finished(root, found, each)
                 or workflows.is_compared_again(root, found, each)]
    if not instances:
        return ProjectReport([f"  {workflow}: every step is done."])
    lines = []
    if dry_run:
        lines.append("A dry run: nothing is sent through your execute.")
    lines += said
    # Each instance its own: a dry run of one batch says nothing of what another sends.
    calls = [workflows.Calls(query, execute, dry_run, change) for _ in instances]
    if started.get(workflows.EACH_SCRIPT_ITS_OWN_BATCH) is True:
        _check_each_its_own_batch(root, instances)
        ran, stopped = _run_each_batch(root, found, instances, calls)
        if stopped:
            ran.append(_run_again_line(root, found, instances))
        return ProjectReport([*lines, *ran])
    for inputs, its_calls in zip(instances, calls, strict=True):
        if workflows.is_finished(root, found, inputs):
            ran, stopped = _compare_again(root, found, inputs, its_calls)
        else:
            ran, stopped = _run_steps(root, found, inputs, its_calls)
        lines += ran
        if stopped:
            lines.append(_run_again_line(root, found, [inputs]))
            break
    return ProjectReport(lines)


def _run_again_line(root: Path, workflow: workflows.Workflow,
                    instances: list[dict[str, object]]) -> str:
    """What run_workflow says last when it stopped: the cell to run again once you have mended
    what it said. In a notebook that reads straight down, that is "Run up to your Decisions"
    while one of `instances` stopped before its first Decision, as at a refusal in step 1,
    and "Run the rest", under the decisions cell, once each is past it."""
    if not workflows.reads_straight_down(workflow):
        return ("    Then save the notebook, and run its last cell again: each step done is "
                "skipped.")
    decides_at = [index for index, step in enumerate(workflow.steps) if step.decides][0]
    for inputs in instances:
        step = workflows.next_step(root, workflow, workflows.read_again(root, workflow, inputs))
        if step is not None and workflow.steps.index(step) < decides_at:
            return (f'    Then save the notebook, and run "{workflows.RUN_UP_TO_DECISIONS}" '
                    "again: each step done is skipped.")
    return (f'    Then save the notebook, and run "{workflows.RUN_THE_REST}", the cell under '
            "the decisions cell: each step done is skipped.")


def _inputs_to_run(root: Path, workflow: workflows.Workflow
                   ) -> tuple[dict[str, object] | None, list[str]]:
    """The inputs run_workflow runs a Workflow with, and what it says of them first: its
    names cell's, once it is started; for promote's TABLES left [], each table
    tables_to_promote finds, each named with why. None, with why, when there is nothing to
    run."""
    if not workflows.is_startable(workflow):
        return {}, []
    given = workflows.given_inputs(root, workflow)
    if workflow.name == "promote" and not workflows.names_in(given, "TABLES"):
        found = tables_to_promote(root)
        if not found:
            return None, ["  promote: TABLES is left [], and no table is finished and not "
                          "promoted yet, nor changed in dev since it was: nothing to promote. "
                          "A table is finished once its convert batch is, in "
                          f"{(BATCHES / FINISHED).as_posix()}/, or each step of its "
                          "new_table is done."]
        return {**given, "TABLES": list(found)}, [
            "  promote: TABLES is left [], so it promotes each finished table not promoted "
            "yet, or changed in dev since it was, each with why:",
            *[f"    {table}: {why}" for table, why in found.items()]]
    started = workflows.started_inputs(root, workflow)
    if started is None:
        where = workflows.notebook_path(root, workflow).relative_to(root).as_posix()
        return None, [f"{workflow.name} isn't started: name what it works on in the names "
                      f"cell of {where}, and save it."]
    return started, []


def _workflow_named(name: str) -> workflows.Workflow:
    """The Workflow `name` names, refusing a name none has."""
    for each in workflows.WORKFLOWS:
        if each.name == name:
            return each
    names = [each.name for each in workflows.WORKFLOWS]
    refuse(what=f"project.run_workflow({name!r}) names no Workflow.",
           why="It runs one of the Project's Workflows, each a notebook in admin/workflows/.",
           fix=f"Name one of them: {in_words(names)}.", error=ValueError)


def _run_steps(root: Path, workflow: workflows.Workflow, inputs: dict[str, object],
               calls: workflows.Calls, before: int | None = None,
               paste: bool = True) -> tuple[list[str], bool]:
    """Run each step left of one instance of a Workflow, up to the first that needs you, or,
    `before` given, up to the step of that index alone: what each did, and whether it stopped
    at one that needs you, which names its DECISIONS to paste unless not `paste`."""
    where = workflow.name
    if inputs.get("NAME"):
        where += f", {inputs['NAME']}"
    lines = []
    for step in workflows.steps_left(root, workflow, inputs):
        if before is not None and workflow.steps.index(step) >= before:
            return lines, False
        heading = f"  {where}: {workflow.steps.index(step) + 1}. {step.name}"
        if step.done is not None and step.done(root, inputs):
            lines.append(f"{heading}: done already, skipped")
            continue
        if step.run is None and step.send is None:
            return [*lines, _next_step_line(root, workflow, step, inputs, paste)], True
        lines.append(heading)
        try:
            step_lines = _step_lines(step, inputs, calls)
        # Whatever stops a step, a refusal or the warehouse's error, stops the Workflow there.
        except Exception as error:  # noqa: BLE001
            return [*lines, *_stopped_by(error)], True
        lines += [f"    {line}" for line in step_lines]
        inputs = workflows.read_again(root, workflow, inputs)
        stop = _stop_after(root, step, inputs, calls)
        if stop:
            return [*lines, stop], True
    return [*lines, _end_line(where, calls)], False


def _compare_again(root: Path, workflow: workflows.Workflow, inputs: dict[str, object],
                   calls: workflows.Calls) -> tuple[list[str], bool]:
    """Run convert's last step, its compare, once more on a finished batch, on the latest
    Partition and each PARTITIONS lists, saying so: what it did, and whether it stopped there,
    on a result that failed."""
    where = f"{workflow.name}, {inputs['NAME']}"
    step = workflow.steps[-1]
    lines = [f"  {where}: {len(workflow.steps)}. {step.name}, again, on each Partition "
             "PARTITIONS lists"]
    try:
        lines += [f"    {line}" for line in _step_lines(step, inputs, calls)]
    # Whatever stops it, a refusal or the warehouse's error, stops the Workflow there.
    except Exception as error:  # noqa: BLE001
        return [*lines, *_stopped_by(error)], True
    stop = _stop_after(root, step, inputs, calls)
    if stop:
        return [*lines, stop], True
    return [*lines, _end_line(where, calls)], False


def _stopped_by(error: Exception) -> list[str]:
    """What run_workflow says of a step that a refusal or the warehouse's error stopped: that
    it stopped, then the error in full."""
    return ["    Stopped by what this says: mend it.",
            *[f"    {line}" for line in str(error).strip("\n").split("\n")]]


def _end_line(where: str, calls: workflows.Calls) -> str:
    """What run_workflow says once each step of one instance has run, or, in a dry run, been
    shown."""
    if calls.dry_run:
        return f"  {where}: each step left is shown above."
    return f"  {where}: every step is done."


def _run_each_batch(root: Path, workflow: workflows.Workflow,
                    instances: list[dict[str, object]],
                    calls: list[workflows.Calls]) -> tuple[list[str], bool]:
    """Run convert's batches when each script is its own, each in turn: first each one's
    conversion, so every table is there before an answer is written in; then each one's steps
    left, a Decision open in one leaving the next to run, any other stop stopping the rest.
    What each did, each batch's state, and, last, one DECISIONS to paste for every batch's
    open Decisions; and whether it stopped where you are needed."""
    decides_at = [index for index, step in enumerate(workflow.steps) if step.decides][0]
    lines = []
    for inputs, its_calls in zip(instances, calls, strict=True):
        ran, stopped = _run_steps(root, workflow, inputs, its_calls, before=decides_at)
        lines += ran
        if stopped:
            return lines, True
    waiting: list[decisions.Decision] = []
    proposed: list[str] = []
    for inputs, its_calls in zip(instances, calls, strict=True):
        inputs = workflows.read_again(root, workflow, inputs)
        ran, stopped = _run_steps(root, workflow, inputs, its_calls, paste=False)
        lines += ran
        step = workflows.next_step(root, workflow, inputs)
        if stopped and (step is None or not step.decides):
            return lines, True
        if stopped:
            waiting += workflows.decisions_waited_on(root, workflow, inputs, step)
            proposed += workflows.proposed_keys_waited_on(root, workflow, inputs, step)
    lines += _batch_state_lines(root, workflow, instances)
    if not waiting:
        return lines, False
    notebook = workflows.notebook_path(root, workflow).relative_to(root).as_posix()
    return [*lines, _paste_text(waiting, notebook, proposed).removeprefix("\n")], True


def _batch_state_lines(root: Path, workflow: workflows.Workflow,
                       instances: list[dict[str, object]]) -> list[str]:
    """What run_workflow says of each batch once it has run them: finished, the step it is at,
    or that every step is done."""
    lines = [f"  {workflow.name}: each batch, as it stands:"]
    for inputs in instances:
        inputs = workflows.read_again(root, workflow, inputs)
        step = workflows.next_step(root, workflow, inputs)
        state = "every step is done"
        if workflows.is_finished(root, workflow, inputs):
            state = (f"finished, every step done: its folder is "
                     f"{(BATCHES / FINISHED / str(inputs['NAME'])).as_posix()}/")
        elif step is not None:
            state = f"at {workflow.steps.index(step) + 1}. {step.name}"
        lines.append(f"    {inputs['NAME']}: {state}")
    return lines


def _check_each_its_own_batch(root: Path, instances: list[dict[str, object]]) -> None:
    """Refuse, before anything is written, convert's batches when each script is its own:
    one whose name, its file's, isn't a plain one; two files of one name; and two scripts
    whose tables read each other's, which only one batch converts together."""
    call = 'project.run_workflow("convert")'
    files = [workflows.names_in(inputs, "FILES")[0] for inputs in instances]
    for inputs in instances:
        _check_conversion_name(inputs["NAME"], call)
    for name in dict.fromkeys(str(inputs["NAME"]) for inputs in instances):
        same = [file for file in files if Path(file).stem == name]
        if len(same) > 1:
            refuse(what=f"{call}: two of FILES are named {name}: {in_words(same)}.",
                   why="Each script its own batch is a batch named for its file, so two of "
                   "one name would be one batch.",
                   fix="Rename one of the two files, or convert them as one batch: set "
                   "EACH_SCRIPT_ITS_OWN_BATCH = False and name the batch in NAME.",
                   error=ValueError)
    _refuse_batches_reading_each_others_tables(call, root, files,
                                               str(instances[0].get("DATABASE", "default")))


def _refuse_batches_reading_each_others_tables(call: str, root: Path, files: list[str],
                                               database: str) -> None:
    """Refuse two scripts, each its own batch, one of which reads a table the other writes,
    naming the pair."""
    writes, reads = {}, {}
    for file in files:
        name = Path(file).stem
        scripts, workbooks = _scripts_and_workbooks(call, root, name, [file], database)
        statements = _batch_statements(call, scripts, database, f"{database}.{name}",
                                       workbooks)
        writes[file] = {each.table for each in statements
                        if each.kind in converting.MAKES and each.table}
        reads[file] = set()
        for each in statements:
            reads[file] |= set(each.reads) - writes[file]
    for reader in files:
        for writer in files:
            shared = sorted(reads[reader] & writes[writer])
            if writer != reader and shared:
                refuse(what=f"{call}: {writer} and {reader}, each its own batch, read each "
                       f"other's tables: {reader} reads {in_words(shared)}, which {writer} "
                       "writes.",
                       why="A batch's tables read each other's copies in dev; two batches "
                       "would read the originals, so their rows wouldn't be those the scripts "
                       "make together.",
                       fix="Convert the two as one batch: set EACH_SCRIPT_ITS_OWN_BATCH = "
                       "False, name the batch in NAME, and list both in FILES.",
                       error=ValueError)


def _step_lines(step: workflows.Step, inputs: dict[str, object],
                calls: workflows.Calls) -> list[str]:
    """What one step does, run or sent: a file step with a send of its own, which takes your
    query, is sent. In a dry run, a file step after one that would have sent is only named,
    with its call: run, its files would say the steps before it are done, though nothing was
    sent."""
    if step.run is not None and calls.dry_run and calls.would_have_sent:
        return [f"would run: {workflows.ready_call(step.call, inputs)}"]
    if step.send is not None:
        return step.send(inputs, calls)
    return step.run(inputs).lines


def _stop_after(root: Path, step: workflows.Step, inputs: dict[str, object],
                calls: workflows.Calls) -> str:
    """Why run_workflow stops once `step` has run, or "" when it goes on: a step that isn't
    done, or a check of what it printed, which only you make. A dry run goes on."""
    if calls.dry_run:
        return ""
    if step.done is not None and not step.done(root, inputs):
        return "    Stopped: it ran, and isn't done, as it says above: mend what it says."
    if step.done is None and not step.reads_only:
        # A step no file tells of is a check of what it printed, which only you make.
        return ("    Stopped: read what it printed, and check it shows what you mean it to; "
                "then run the next step's own cell, which only you start.")
    return ""


def _registry_mismatch_lines(root: Path, registry: Registry) -> list[str]:
    """What check() says of each Table folder, Table reference, Building block and Scheduled run
    on disk that the registry doesn't list, with the call that adopts it and the call that
    archives it, as a Project action may have left one behind before 8.11, and each it lists
    that isn't there, with the call that mends each; then of each Conversion folder it doesn't
    list (Toolbox 8.11, ticket 07)."""
    # Each (kind, stem) the registry lists, with the name it lists it by, and each on disk.
    named: dict[tuple[FileKind, str], str] = {}
    on_disk: set[tuple[FileKind, str]] = set()
    for kind in KINDS:
        for name in registry.in_force(kind):
            named[kind, kind.stem(name)] = name
        for stem in kind.found(root):
            on_disk.add((kind, stem))
    lines = []
    unlisted = sorted(on_disk - set(named), key=lambda found: found[0].shown(found[1]))
    if unlisted:
        lines.append("Not registered, made by hand or left behind. Adopt each with its "
                     "register call, or archive it with its remove call:")
        lines += [f"  {kind.shown(stem)}: "
                  f"project.register({python_literal(kind.name_of(stem))}), or "
                  f"project.{kind.remover}({python_literal(kind.name_of(stem))})"
                  for kind, stem in unlisted]
    missing = sorted(set(named) - on_disk, key=lambda found: found[0].shown(found[1]))
    if missing:
        lines.append("Registered, but not there. Put each back, or mark it removed with the "
                     "call beside it:")
        lines += [f"  {kind.shown(stem)}: project.{kind.remover}"
                  f"({python_literal(named[kind, stem])})" for kind, stem in missing]
    return lines + _unregistered_batch_lines(root, registry) + _stopped_batch_lines(root)


def _unregistered_batch_lines(root: Path, registry: Registry) -> list[str]:
    """What check() says of each Conversion folder the registry doesn't list, as a
    Conversion refused partway left one before 8.11: its folder, in admin/workflows/convert/
    or its finished/, and the call that archives it (Toolbox 8.11, ticket 07)."""
    listed = set(registry.in_force(CONVERSION_FOLDER))
    unlisted = {batch.name: f"{batch.relative_to(root).as_posix()}/"
                for batch in batch_folders(root) if batch.name not in listed}
    if not unlisted:
        return []
    lines = ["Not registered, a Conversion folder left behind. Archive each with the call "
             "beside it:"]
    lines += [f"  {shown}: project.remove_conversion({python_literal(name)})"
              for name, shown in sorted(unlisted.items())]
    return lines


def _stopped_batch_lines(root: Path) -> list[str]:
    """What check() says of each batch whose last convert stopped before writing over files,
    as its folder's stopped.json records them: the OVERWRITE to paste, and the call that
    answers it (Toolbox 8.12, ticket 01)."""
    lines = []
    for record in sorted((root / BATCHES).glob(f"*/{STOPPED_RECORD}")):
        batch = record.parent.name
        conflicts = json.loads(record.read_text(encoding="utf-8"))
        lines += [f"Batch {batch}: its last convert stopped before writing over "
                  f"{counted(len(conflicts), 'file')}, and wrote nothing. Paste this over "
                  "OVERWRITE = {} in its convert notebook's names cell, change "
                  '"overwrite" to "keep" for each file you want left as it is, then run step '
                  "1 again: "
                  f"project.convert({python_literal(batch)}, ..., overwrite=OVERWRITE).",
                  *overwrite_block(conflicts).splitlines()]
    return lines


def batch_folders(root: Path, *, include_stopped: bool = False) -> list[Path]:
    """Each folder in convert/ or its finished/ holding batch.md or written.json.

    The Upgrade also archives a batch that stopped with only stopped.json.
    """
    records = [BATCH_LIST, BATCH_RECORD]
    if include_stopped:
        records.append(STOPPED_RECORD)
    found = []
    for folder in (root / BATCHES, root / BATCHES / FINISHED):
        if not folder.is_dir():
            continue
        for batch in sorted(folder.iterdir()):
            if batch.name != FINISHED and any((batch / name).is_file() for name in records):
                found.append(batch)
    return found


# --- upgrade ----------------------------------------------------------------------------------


def upgrade() -> ProjectReport:
    """Carry the Project's files on to this Toolbox's version, step by step.

    In an empty folder, start a Project to try the call. A new Project already matches
    the Toolbox, so the Upgrade leaves its files alone.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.upgrade()
    The Project is at 8.13 already, as this Toolbox is: nothing to upgrade.

    In an existing Project, read `admin/project_version.txt`. If it records 8.10 or later,
    copy in the newer Toolbox and restart the kernel. Run `project.upgrade()` once in step 1
    of `admin/workflows/upgrade/upgrade.ipynb`. It runs each step from the recorded version
    to the new one in order. Each step keeps the files it changes in `admin/removed/` and
    marks each line that needs you with `# UPGRADE <version>: <what to change>`.

    Read the checklists in the order the last line gives them. Each `admin/upgrade_<version>.md`
    lists what that step did and has a box for each mark. Make each change, delete its mark
    and tick its box. Run `project.check()` to see any marks left. The Upgrade changes only
    Project files and records its work in the Admin log. It sends nothing to the warehouse.
    """
    return upgrade_in(_project_root("project.upgrade()"), _toolbox_version())


def upgrade_in(root: Path, toolbox: str) -> ProjectReport:
    """Run the Project's steps. Through 8.13 each step stands on its own. In 9 the
    whole Upgrade is one Project action, including any steps through 8.13."""
    call = "project.upgrade()"
    put_back = upgrades.put_back_unfinished(root)
    start_from = _version_of_or_refuse(root, call, toolbox)
    versions = upgrades.steps_between(start_from, toolbox)
    if not versions:
        return ProjectReport([f"The Project is at {toolbox} already, as this Toolbox is: "
                              "nothing to upgrade."])
    when = unchecked.now()
    lines = [] if put_back is None else [put_back]
    lines.append(f"Upgraded the Project from {start_from} to {toolbox}.")
    reports: list[str] = []
    to_9 = "9.0" in versions
    rollback = contextlib.nullcontext()
    if to_9:
        rollback = upgrades.put_back_unless_finished(root)
    with rollback:
        for upgraded_from, version in zip([start_from, *versions], versions):
            archive = root / "admin" / "removed" / (
                f"{when.strftime(unchecked.TIME_IN_A_NAME)}-upgrade_{version}")
            step = upgrades.Upgrade(root, version, archive, _add_what_start_lacks,
                                    target=toolbox)
            if version == "9.0":
                broken_before = _tables_broken_before_9(root)
            upgrades.STEPS[version](step)
            if version == "9.0":
                broken_lines = _broken_table_lines_or_refuse(step, broken_before)
                step.changed += broken_lines
                lines += broken_lines
                _record_upgrade_to_9(step, start_from)
            step.finish(upgraded_from, when.strftime(unchecked.TIME_SHOWN))
            if not to_9:
                marked = [f"marked {mark}" for mark in step.marks]
                wrote_version = f"wrote {upgrades.PROJECT_VERSION.as_posix()}: {version}"
                _log(root, call, [], [*step.changed, *marked, f"wrote {step.checklist_path}",
                                      wrote_version], callers_frame())
            lines.append(step.report_line())
            reports.append(step.checklist_path)
    lines.append(_checklists_line(reports))
    return ProjectReport(lines)


def _error_line(error: Exception) -> str:
    """An error on one line, after its type, such as "FileNotFoundError: ..."."""
    return f"{type(error).__name__}: {one_line_message(error)}"


def _tables_broken_before_9(root: Path) -> set[str]:
    """Each table whose Table reference or logic already stops when Python runs it, so the
    Upgrade can tell those from a table it would break itself."""
    broken = set()
    names = upgrade_tables.reference_names(root)
    with warehouse_closed_for_upgrade():
        for stem, name in names.items():
            table = split_table_name(name)[1]
            notebook = root / table_notebook(stem)
            try:
                run_logic(root, f"from references.{stem} import {table}", "upgrade")
                if notebook.is_file():
                    logic = upgrade_tables.notebook_logic(notebook)
                    run_logic(root, logic, f"{LOGIC_OF}{name}")
            # Whatever stops the table, it stopped before this Upgrade.
            except Exception:  # noqa: BLE001
                broken.add(name)
    return broken


def _file_that_stopped(root: Path, error: Exception, file: str) -> str:
    """The Project's own file the error comes from, the last it passed through after `file`,
    the one being imported."""
    traceback = error.__traceback__
    while traceback is not None:
        path = Path(traceback.tb_frame.f_code.co_filename)
        if path.is_relative_to(root) and not path.is_relative_to(root / "sqlglot_composer"):
            file = path.relative_to(root).as_posix()
        traceback = traceback.tb_next
    if isinstance(error, SyntaxError) and error.filename:
        path = Path(error.filename)
        if path.is_relative_to(root):
            file = path.relative_to(root).as_posix()
    return file


def _stopped_in(error: Exception, function: Callable[..., object]) -> bool:
    """Whether an error was raised in a function, or in what it called."""
    traceback = error.__traceback__
    while traceback is not None:
        if traceback.tb_frame.f_code is function.__code__:
            return True
        traceback = traceback.tb_next
    return False


def _broken_table_lines_or_refuse(step: upgrades.Upgrade,
                                  broken_before: set[str]) -> list[str]:
    """A line for each table that was broken before the Upgrade, once each table it made a file
    for is imported. Refuse if one that worked before is missing or stops now, even one that
    stops because it reads a table that was broken: only that table's reference was read. One
    that uses the warehouse as it is imported may well work, so it gets a line too."""
    from . import project_9
    from .lineage.project_lineage import table_files

    root = step.root
    with warehouse_closed_for_upgrade():
        # The stand-in that refuses each call to the warehouse during the Upgrade.
        closed_query = sys.modules["warehouse"].query
        found = table_files(root)
    imported = {table._name for table in found.tables}
    made_from = {project_9.table_file_path(name): in_words(files)
                 for name, files in step.planned_tables.items()}
    lines = []
    stopped = []
    for name in step.planned_tables:
        if name in imported:
            continue
        file = project_9.table_file_path(name)
        error = found.not_imported.get(name)
        if error is None:
            stopped.append(f"{file}: no table named {name}")
            continue
        from_file = _file_that_stopped(root, error, file)
        problem = f"{from_file}: {_error_line(error)}"
        if _stopped_in(error, closed_query):
            lines.append(f"{name} wasn't checked, since importing it uses the warehouse, "
                         "which an Upgrade keeps closed. It may well work: import it once "
                         f"in admin/workbench.ipynb to see. {problem}")
        elif name in broken_before:
            lines.append(f"{name} didn't work before the Upgrade either, so it is "
                         f"yours to fix. {problem}")
        else:
            table_file = from_file if from_file in made_from else file
            whose = "" if from_file == file else f"{name} can't be imported: "
            stopped.append(f"{whose}{problem} (the Upgrade made {table_file} from "
                           f"{made_from[table_file]})")
    if stopped:
        refuse(what="project.upgrade() stopped, since a table that worked before can't be "
               f"imported in Toolbox 9. {'; '.join(dict.fromkeys(stopped))}.",
               why="The Upgrade imports each table before it finishes, so no table is lost. "
               "The Project is as it was before this call.",
               fix="Change the code the error names. A file in tables/ named above is gone "
               "again, so make the change in the files it was made from; change a Building "
               "block in its own file. Then run project.upgrade() again.",
               error=ValueError)
    return lines


def _record_upgrade_to_9(step: upgrades.Upgrade, start_from: str) -> None:
    """Record once from the new table files. Never build the old notebooks."""
    from . import lineage, project_9  # project_9 imports this module

    call = upgrades.RECORDED_BY.format(version=step.version)
    with warehouse_closed_for_upgrade():
        recorded = lineage.record_lineage_state(step.root, call, by_upgrade=True)
    step.changed += recorded
    project_9.log_action(step.root, "upgrade", "", f"from {start_from} to {step.version}")


def _checklists_line(reports: list[str]) -> str:
    """project.upgrade()'s last line: each step's admin/upgrade_<version>.md, in order."""
    if len(reports) == 1:
        return f"Read the step's checklist: {reports[0]}."
    return f"Read each step's checklist, in order: {in_words(reports)}."


def _version_of_or_refuse(root: Path, call: str, toolbox: str) -> str:
    """The recorded version, if this Toolbox can carry the Project on from there."""
    have = upgrades.project_version(root)
    if have is None:
        refuse(
            what=f"{call}: {upgrades.PROJECT_VERSION.as_posix()} gives no Toolbox version.",
            why=f"An Upgrade needs a recorded version from {upgrades.FIRST_UPGRADABLE} on "
            "to know which steps to run.",
            fix="Restore the version file from a backup of this Project. If it records a "
            "version before 8.10, use Toolbox 8.10 to bring the Project to 8.10 first.",
            error=ValueError,
        )
    if not upgrades.is_upgradable(have):
        refuse(
            what=f"{call}: {upgrades.PROJECT_VERSION.as_posix()} says {have!r}, which isn't a "
            f"version an Upgrade starts from.",
            why=f"An Upgrade carries a Project from {upgrades.FIRST_UPGRADABLE} on, and reads "
            "where to start from that file.",
            fix="If the version is invalid, restore the version file from a backup of "
            "this Project. If the recorded version is before 8.10, use Toolbox 8.10 "
            "to bring the Project to 8.10 first.",
            error=ValueError,
        )
    if upgrades.is_older(toolbox, than=have):
        refuse(
            what=f"{call}: the Project was last written by Toolbox {have}, and this Toolbox is "
            f"{toolbox}.",
            why="An Upgrade only carries a Project forward; an older Toolbox may not read "
            "files a newer one wrote.",
            fix=f"Copy in the {have} download of sqlglot_composer, or a newer one, and restart "
            "the kernel.",
            error=ValueError,
        )
    if have != upgrades.FIRST_UPGRADABLE and have not in upgrades.STEPS:
        refuse(
            what=f"{call}: the Project records an unsupported Toolbox version, {have!r}.",
            why="Each Upgrade starts from a version the Toolbox knows how to read.",
            fix="Check which Toolbox last wrote this Project and restore "
            f"{upgrades.PROJECT_VERSION.as_posix()} from a backup of the Project.",
            error=ValueError,
        )
    return have


RUN_UPGRADE = "run step 1's cell of admin/workflows/upgrade/upgrade.ipynb, project.upgrade()"


def _is_before_the_first_upgradable(have: str | None) -> bool:
    """Whether a recorded version is one from before 8.10, which no Upgrade starts from."""
    return (have is not None and upgrades.is_version(have)
            and upgrades.is_older(have, than=upgrades.FIRST_UPGRADABLE))


def _advice_before_8_10(toolbox: str) -> str:
    """How a Project from before 8.10 gets to this Toolbox."""
    first = upgrades.FIRST_UPGRADABLE
    return (f"First copy in Toolbox {first} and run project.upgrade(). Then copy in Toolbox "
            f"{toolbox} and run project.upgrade().")


def before_8_10_line(root: Path) -> str | None:
    """What check() says of a Project last written before 8.10, or None for any other."""
    have = upgrades.project_version(root)
    if not _is_before_the_first_upgradable(have):
        return None
    return (f"The Project was last written by Toolbox {have}, and an Upgrade starts from "
            f"{upgrades.FIRST_UPGRADABLE} on. {_advice_before_8_10(_toolbox_version())}")


def put_back_unfinished_upgrade(root: Path) -> list[str]:
    """Put back a Project whose Upgrade was killed partway, and what check() says of it."""
    put_back = upgrades.put_back_unfinished(root)
    if put_back is None:
        return []
    return [f"{put_back} Run project.upgrade() again."]


def _versions_behind(root: Path) -> tuple[str, str] | None:
    """The version that last wrote the Project and this Toolbox's, when the Toolbox copied in
    is the newer, or None when it isn't, or the Project's version can't be told."""
    have, toolbox = upgrades.project_version(root), _toolbox_version()
    if have is None or not upgrades.is_version(have):
        return None
    if upgrades.is_older(have, than=toolbox):
        return have, toolbox
    return None


def _version_check_line(root: Path) -> str | None:
    """What check() says when the Toolbox copied in and the version that last wrote the Project
    differ, or that version can't be read, or None when they match."""
    have, toolbox = upgrades.project_version(root), _toolbox_version()
    if have is None:
        return (f"{upgrades.PROJECT_VERSION.as_posix()} gives no Toolbox version. An Upgrade "
                f"needs a recorded version from {upgrades.FIRST_UPGRADABLE} on.")
    if _is_before_the_first_upgradable(have):
        return before_8_10_line(root)
    if not upgrades.is_upgradable(have):
        return (f"{upgrades.PROJECT_VERSION.as_posix()} says {have!r}, which isn't a version "
                f"an Upgrade starts from. It needs {upgrades.FIRST_UPGRADABLE} or later.")
    if upgrades.is_older(have, than=toolbox):
        return (f"The Project was last written by Toolbox {have}, and this Toolbox is "
                f"{toolbox}: {RUN_UPGRADE}.")
    if upgrades.is_older(toolbox, than=have):
        return (f"The Project was last written by Toolbox {have}, newer than this Toolbox, "
                f"{toolbox}: copy in the {have} download of sqlglot_composer, or a newer one.")
    return None


def warn_if_behind() -> None:
    """Warn, when the Toolbox is imported inside a Project, that the Project needs an Upgrade.

    It only warns: a Statement run in a notebook harms nothing. The import calls it, and
    project.check() says the same.
    """
    root = project_folder(_working_folder())
    if root is None:
        return
    behind = _versions_behind(root)
    if behind is None:
        return
    have, toolbox = behind
    why = ("A newer Toolbox may change what your files need, and an Upgrade makes those "
           "changes, or marks them for you. The import worked, and your notebooks still run "
           "meanwhile: this only warns.")
    fix = ("Run step 1's cell of admin/workflows/upgrade/upgrade.ipynb, project.upgrade(), "
           f"then work through the checklist it writes, admin/upgrade_{toolbox}.md.")
    if _is_before_the_first_upgradable(have):
        fix = _advice_before_8_10(toolbox)
    message = "sqlglot_composer on import:" + four_part_message(
        what=f"The Project was last written by Toolbox {have}, and this Toolbox is {toolbox}.",
        why=why, fix=fix,
        opt_out="none - it shows at each import until the Project is upgraded.")
    warn_at_callers_line(message, UserWarning)


def _toolbox_version() -> str:
    """This Toolbox's version, as its version.txt says."""
    from . import TOOLBOX_VERSION  # __init__.py sets it before importing this module

    return TOOLBOX_VERSION


# --- Conversions ------------------------------------------------------------------------------

SCAN_REPORT = "scan.md"
# The most opt-outs a Conversion adds before it stops and says which refusal it couldn't meet.
MOST_OPT_OUTS = 30


def scan_hive(hive: str | None = None, *, file: str | None = None,
              database: str = "default") -> ProjectReport:
    """Say what a Conversion of some Hive would make, and change nothing.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> print(project.scan_hive('''
    ...     SELECT r.job_id, COUNT(*) AS runs
    ...     FROM ops.job_runs r
    ...     WHERE r.dt = '2026-09-24' AND r.status IN ('FAILED', 'RETRY', 'SKIPPED', 'TEST')
    ...     GROUP BY r.job_id'''))
    4 lines of Hive, one query reading ops.job_runs.
    No Table reference yet for ops.job_runs: project.convert(...) adds it through your query.
    Found:
      line 3: the IN list of 4 values is the constant STATUS_VALUES

    Give it the Hive as text, pasted between triple quotes in
    admin/workflows/convert/convert.ipynb, or as file=, a .hql or .sql file's path from the
    folder you're working in. It reads the one query in it with sqlglot, the way
    project.convert(...) does, and reports, with the line of each: the tables it reads and which
    have no Table reference yet, each long IN list and lookup CASE that becomes a named
    constant, each piece no Toolbox function writes yet, which stays Hive (an Unchecked
    expression, an Unchecked derived table, or the whole query as an Unchecked statement), what
    becomes of its SET lines and its INSERT, if it has them, each ${...} such as ${hivevar:day},
    kept as written for Hive to fill in from a SET line sent first, and each piece written
    another way: a * as its table's columns, a CASE WHEN chain as first_match(...), a lookup as
    mapped(...), a function no Toolbox function wraps as hive_function(...), and the like. It
    changes no file and sends nothing. A table named without its database, such as job_runs, is
    taken to be in `database`.

    It reads one query: a script of several, which project.convert(...) takes as a batch, an
    INSERT ... VALUES, an INSERT into a folder, and a FROM with several INSERTs are refused,
    each saying what to do instead.
    """
    call = "project.scan_hive(...)"
    root = _project_root(call)
    text = hive_given(call, hive, file)
    hive_read = _converted_query(call, text, root, database)
    return ProjectReport(_scan_lines(text, hive_read))


def convert(name: str, hive: str | None = None, *, file: str | None = None,
            files: str | list[str] | None = None,
            query: Callable[[str], pd.DataFrame] | None = None,
            database: str = "default", rename: dict[str, str] | None = None,
            overwrite: dict[str, str] | None = None,
            staging: dict[str, str] | None = None) -> ProjectReport:
    """Turn Hive someone else wrote into your own Saved tables, in your Dev Database.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> databases = Path("admin/databases.py")  # only to stand in for filling in DEV
    >>> _ = databases.write_text(databases.read_text().replace('"<DEV_DATABASE>"',
    ...                                                        '"mart_dev"'))
    >>> print(project.convert("failed_runs", '''
    ...     SELECT r.run_id, r.status
    ...     FROM ops.job_runs r
    ...     WHERE r.dt = '2026-09-24' AND r.status = 'FAILED' ''',
    ...     query=query, database="ops"))
    Converted failed_runs: 1 script, 1 statement, into 1 Saved table in mart_dev:
    mart_dev.failed_runs.
    Added Table references, from DESCRIBE: references/ops__job_runs.py.
    ops.job_runs: its Key proposed, (run_id), checked with check_key:
      ops.job_runs: the key (run_id) holds where job_runs.dt IN ('2026-09-23',
      '2026-09-24').
    To accept it, write in the decisions cell: "ops.job_runs": {"key": ["run_id"]}
    admin/workflows/convert/failed_runs/batch.md lists each statement, in the order they run,
    and what it became.
    Next: answer each table's open Decisions in the decisions cell of
    admin/workflows/convert/convert.ipynb, then run its next steps: write the answers in, create
    each table in dev, write each, each History table's Seed first, and compare each with its
    original.
    Paste this over the DECISIONS = ... line of admin/workflows/convert/convert.ipynb,
    failed_runs's decisions cell, or over a DECISIONS you pasted before (each answer written
    into a Table reference already is kept), then fill in each <FILL IN> and check each guessed
    type:
    <BLANKLINE>
    DECISIONS = {
        "mart_dev.failed_runs": {
            "location": "<FILL IN>",  # its folder, such as
                "/data/your_team/mart_dev.db/failed_runs"
            "key": "<FILL IN>",  # a list, such as ["job_id", "dt"], or None when no columns
                name one row
            "kind": "rebuilt",  # proposed, as it is a query alone, which each write writes
                whole: keep it to accept it, or answer "history"
        },
    }
    <BLANKLINE>

    Each line of DECISIONS answers one Decision: "kind" is the table's, a Rebuilt table, which
    each write replaces whole, as here, or a History table, which each write keeps.

    Run it from admin/workflows/convert/convert.ipynb, with your own query. It takes the Hive
    as text, or file= one script's path, or files=[...] several scripts' paths, each from the
    folder you're working in or anywhere: a batch, `name` its name, a plain lowercase name such
    as weekly. files=[] with no Hive reads every .hql file in the folder you're working in, the
    convert notebook's, in name order, and the report names each. Each file is read where it
    is, never copied, and batch.md names where.
    It reads DEV, your Dev Database, from admin/databases.py, and refuses until you fill it in.

    An Excel workbook, an .xlsx, goes in files= too: alone, files=["runs.xlsx"], or beside
    scripts. It is read where it is. Each final of it becomes a Saved table. A final is a
    calculation that nothing else in the workbook reads: a Table with formula columns, a Table
    a Power Query loads, or a PivotTable, with each total it shows. Each final's Hive, its
    tables in `database`, is kept in the batch's scripts/, then converted as a script is.
    A final's table is named for its Table or its PivotTable. Two names are only proposed,
    each a Decision in the decisions cell: a PivotTable keeping Excel's name, such as
    PivotTable1, is named for its sheet, and a Table named as a table it reads gets _report.
    Each source it reads, a Table of typed rows or cells a PivotTable reads, stands for a
    database table, proposed from its name, Table1 as ops.table1 and cells for their sheet:
    a Decision too, so a Table needn't be named as the warehouse names it. Where DESCRIBE finds
    no table of that name, its Table reference is written from the workbook's rows, each type
    a guess, until you answer. What the conversion found of each final, such as
    a formula marked or refused, is a note in its table's checklist; batch.md lists what
    belongs to no table, such as a chart. A workbook whose pieces read each other in a loop,
    or that holds no final, is refused. Last comes the Workbook check: the Hive of each table
    the workbook gave, or a script Copilot wrote for it, is run on this computer over the
    workbook's own Tables, and its rows compared with the values the workbook shows, as last
    saved. The report and batch.md list each cell where the two differ, each on a line of its
    own; a difference stops nothing, but is yours to look at. It never reads your warehouse:
    the workbook's rows are an old sample, so the warehouse's will differ.
    In a script, a comment above a condition, -- Pivot filter: slicer status, as Copilot
    writes it, marks a Pivot filter, as the workbook's own are kept: each is recorded for its
    table, for its Decision.
    It needs your query, for DESCRIBE, only when a table it reads has no Table reference yet,
    and never your execute: it changes only files. If the notebook hasn't connected yet,
    through connect(...) in its setup cell, then convert is refused at its first DESCRIBE,
    writing no file, and says how to connect; a table whose DESCRIBE fails for another reason
    is skipped, named in the report.

    It splits each script into its statements and orders them by what reads what, refusing two
    tables in different scripts that read each other. Each table the batch writes becomes a
    Saved table in dev. A FROM with several INSERTs, FROM t INSERT ... SELECT ... INSERT ...
    SELECT ..., gives each target a Saved table of its own. Several writes to one table give it
    one write, their queries stacked in script order with UNION ALL, each naming its columns as
    the first does: a later INSERT OVERWRITE of the same Partition replaces the writes before
    it, and writes to different Partitions are all kept. Where a script writes a table A, then
    writes a table B that reads A, then writes A again, as when it fills A again for its next
    run, A's logic is its writes before B's, the rows B saw. Each write of A after the last
    table that reads it, a view among them, is the state the next run reads: left out of A's
    logic, and a note in batch.md and A's checklist, with its Hive. Each Saved table is named
    <table>_<its database>,
    such as mart_dev.weekly_events_ops_reports, or the name rename={"ops_reports.weekly_events":
    "weekly"} gives it; one query alone, which writes no table, becomes mart_dev.<name>, and of
    several scripts, each that holds one query alone becomes a Saved table named for its file,
    such as mart_dev.sales for sales.hql. A script's Final query, its last query, after the
    statements that write what it reads, with only SET lines and DROPs after it, is named as
    a query alone is: mart_dev.<name> when the batch is that one script, and for its file
    otherwise; "keep": False in the decisions cell leaves it out, as
    help(project.write_decisions) says. Any other query among other statements is listed in
    batch.md as Hive. Two tables with one name in dev are refused, naming both, before
    anything is written, and so are two files of one name, from different folders, and a
    query alone or a Final query named as a table the batch reads or writes, such as
    job_runs.hql in a batch that reads ops.job_runs. A statement that reads a table the batch
    writes before it reads its copy in dev; one that reads it before its write, in the same
    script, reads it as it was; a table it only reads keeps its name, and gets a Table
    reference from DESCRIBE.

    A staging table, a table one CREATE TABLE ... AS SELECT, or a CREATE VIEW, of the batch
    writes and a statement after it reads, is either kept, a Saved table of its own in dev, or
    folded: its query a Derived table in each table that reads it, never created, written,
    compared or promoted. Left out of `staging`, a temporary table, or one a DROP later in its
    script removes, is folded, as it was scratch; any other is kept, as something else may
    read it. A table one INSERT fills, read after, that its script fills again for the next
    run, as a state-based script's staging table is, is one too: folded where a
    Newest-version write's new rows came through it, which holds that state itself, and kept
    otherwise.
    `staging` chooses for each, by its name as db.table, such as {"ops_reports.failed":
    "keep"} or "fold"; a name without its database is in `database`. The report names each
    staging table, folded or kept, so convert, choose, then convert again, answering
    "overwrite" for each file it stops on: a table kept before and folded now leaves its
    Table folder, which project.remove_table removes. One a statement reading it can't take as
    a Derived table,
    such as one sqlglot couldn't read, is kept, and the report says so.

    Each table in dev gets its Table folder, its notebook's logic cell building the same query
    from the Toolbox's own functions, with create(), preview() and write(): each CTE a Derived
    table, each long IN list and lookup CASE a named constant, and what no Toolbox function
    writes yet kept as Hive at the smallest size it can (an Unchecked expression, an Unchecked
    derived table, or the whole query as an Unchecked statement). Where a Guard or Load limit
    refuses what the original did, such as a join that may repeat rows, it adds that opt-out,
    which keeps the original's rows, marked `# CONVERSION:` at its line. Its Table reference
    takes its columns, types and Partitions from its CREATE, or from its query and DESCRIBE of
    the original, and STORED AS and LOCATION from its CREATE; a table the scripts create and
    never write gets its Table reference alone. Each table's kind, KIND in its Table
    reference, is proposed from its write: a History table, which each write keeps, as an
    INSERT OVERWRITE of one Partition or an incremental INSERT does, has its Seed, its
    original's rows copied into its dev copy once, before its first write, by
    project.seed_tables in the convert Workflow's write step, as SEED picks them; a Rebuilt
    table has none. Its folder's conversion/ keeps statement.hql,
    each statement of its write as its script wrote it; in_dev.hql, the Hive its logic was built
    from; scan.md, what it found and how the two compare; and checklist.md, written again
    each time, which lists its open Decisions, what only you can decide, such as its location=,
    its Key and each column type it could only guess, and notes that block nothing, such as
    each mark, and the Key it proposed, from its query, when it could work one out. A table it
    can't make is named, with why, and the rest are still made.

    A column with no name of its own is a Decision of the table it is in: one Hive names _c0,
    _c1 and so on by its place in its SELECT, such as SUM(r.duration_mins) with no AS, in the
    table's query or in a staging table folded into it. The table's Table reference lists each
    such column in COLUMN_NAMES, with a name proposed for it: from the function and the column
    the function reads, such as sum_duration_mins; or, where the script writes a table whose
    columns are known, as its CREATE or a DESCRIBE gives them, that table's column at the same
    place, as Hive fills a table by place.
    Answered in the decisions cell, as help(project.write_decisions) says, each name is written
    everywhere convert wrote the column.

    The batch keeps batch.md, where each script is and what each statement became, Hive given
    as text in scripts/, and written.json, each
    file it wrote, in admin/workflows/convert/<name>/: a SET line becomes the Session settings
    of the writes after it, a DROP, TRUNCATE, ADD PARTITION or MSCK REPAIR nothing, and any
    other statement an Unchecked statement, with its names in dev.

    Run again, it never writes over a file without your answer. A file it would write that is
    there already, holding something else, whoever wrote it, is a conflict: on any conflict
    that `overwrite` doesn't answer, it writes nothing at all, and stops, listing every
    conflict of the batch at once, ending with an OVERWRITE = {...} to paste into the convert
    notebook's names cell. `overwrite` answers by each file's path in the Project, such as
    {"tables/mart_dev__fails/mart_dev__fails.ipynb": "keep"}: "overwrite" moves the file to
    admin/removed/, then writes the new one; "keep" leaves it, and writes nothing in its
    place. The key "all_files" answers every file no path in the dict names: to write over
    them all, give {"all_files": "overwrite"}; to keep them all, {"all_files": "keep"}.
    An answer naming a file convert doesn't write is refused. A batch's own batch.md and
    scripts/, still as it last wrote them, are moved to admin/removed/ and written again
    without asking. A source table's Table reference is never a conflict: convert keeps it as
    it is. project.check() names a batch whose last convert stopped, with its OVERWRITE.

    A batch that
    wrote none of its tables, as when the DESCRIBE of a table it reads failed, isn't converted
    yet: mend what the report said, then convert the batch again by running the convert
    notebook's "Run up to your Decisions" cell again. A batch whose
    tables project.compare_batch has all compared, passed or not, is finished, in
    admin/workflows/convert/finished/<name>/. Its name can be used again: converting under it
    is a conflict on that finished folder, which "overwrite" moves whole to admin/removed/.
    project.batch_tables(name) gives the Saved tables a batch made, for run_tables.
    """
    frame = callers_frame()
    call = project_action_call("convert", name, ", ...")
    root = _project_root(call)
    _check_conversion_name(name, call)
    answers = _overwrite_answers(call, overwrite)
    beside: list[str] = []
    if files == [] and hive is None and file is None:
        beside = scripts_beside_the_notebook(call)
        files = beside
    if file is not None and hive is None and workbook_conversion.is_workbook(file):
        files, file = [file], None
    read_from: dict[str, str] = {}
    workbooks = BatchWorkbooks()
    if files:
        scripts, workbooks = _scripts_and_workbooks(call, root, name, files, database)
        read_from = _where_each_is(root, files)
    else:
        script = HIVE_GIVEN
        if file is not None:
            script = Path(file).name
            read_from = _where_each_is(root, [file])
        scripts = [(script, hive_given(call, hive, file))]
    report = _run_recording_its_stop(root, name, functools.partial(
        _convert_batch, name, scripts, query, database, rename or {}, answers, frame,
        staging or {}, read_from=read_from, workbooks=workbooks))
    if not beside:
        return report
    # After its first line, which says what it converted: the files it found to read.
    return ProjectReport([report.lines[0], "FILES is left [], so it read every .hql file "
                          f"beside the notebook, in name order: {in_words(beside)}.",
                          *report.lines[1:]])


def _run_recording_its_stop(root: Path, name: str,
                            run: Callable[[], ProjectReport]) -> ProjectReport:
    """Run a batch's convert, `run`, putting every file back if it refuses. Where it stopped
    before writing over files, the batch's folder keeps stopped.json, naming them, the one file
    a stop leaves, which check() reads; a convert that runs through takes it away (Toolbox
    8.12, ticket 01)."""
    record = CONVERSION_FOLDER.path(root, name) / STOPPED_RECORD
    try:
        with put_back_if_refused(root):
            report = run()
    except ConvertStopped as stopped:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps(stopped.conflicts, indent=1), encoding="utf-8")
        raise
    record.unlink(missing_ok=True)
    return report


def _overwrite_answers(call: str, overwrite: dict[str, str] | bool | None) -> dict[str, str]:
    """convert's overwrite=, each answer by its file's path with / between folders: {} for
    none, or False, which convert's hint doesn't offer but a caller may still pass; refused
    unless a dict of "overwrite" or "keep", and True, which 8.13 takes away, with the
    OVERWRITE = {...} to paste."""
    if overwrite is None or overwrite is False:
        return {}
    if overwrite is True:
        refuse_overwrite_true(call)
    if not isinstance(overwrite, dict):
        refuse(what=f"{call} was given overwrite={python_literal(overwrite)}.",
               why='overwrite= answers each file convert would write over, by its path in the '
               'Project, "overwrite" or "keep", so it is a dict.',
               fix=f'Give a dict, such as {{"{ALL_FILES}": "overwrite"}}, or paste the '
               "OVERWRITE = {...} convert stopped with.",
               error=TypeError)
    answers = {}
    for path, answer in overwrite.items():
        if answer not in (OVERWRITE, KEEP) or not isinstance(path, str):
            refuse(what=f"{call} was given overwrite={{{python_literal(path)}: "
                   f"{python_literal(answer)}}}.",
                   why='Each file convert would write over is answered "overwrite", which '
                   'replaces it, the old one moved to admin/removed/, or "keep", which leaves '
                   "it as it is.",
                   fix=f'Give {python_literal(path)}: "overwrite" or "keep", in small letters.',
                   error=ValueError)
        answers[path.replace("\\", "/")] = answer
    return answers


def scripts_beside_the_notebook(call: str, *, for_batch: bool = True) -> list[str]:
    """The name of each .hql file in the folder you're working in, the convert notebook's, in
    name order: what FILES left [] reads; refused when there is none."""
    folder = _working_folder()
    found = [path.name for path in workflows.scripts_in(folder)]
    if not found:
        if not for_batch:
            refuse(what=f"{call} found no .hql files in {folder}.",
                   why="files=[] reads all the .hql files in the folder you're working in.",
                   fix='Save the scripts there or give a path, such as files=["jobs.hql"].',
                   error=FileNotFoundError)
        refuse(
            what=f"{call}: FILES is left [] and HIVE is None, and there is no .hql file beside "
            f"the notebook, in {folder}.",
            why="Left [], FILES reads every .hql file in the folder you're working in, the "
            "convert notebook's, in name order.",
            fix='Save each script there, or name each in FILES, such as ["daily.hql"], or by a '
            'path anywhere, such as ["C:/work/daily.hql"]; or paste one query into HIVE.',
            error=FileNotFoundError,
        )
    return found


def _where_each_is(root: Path, files: str | list[str]) -> dict[str, str]:
    """Where each script `files` names is read from, by its file's name: its path in the
    Project, or, for one outside it, its whole path. A script is read where it is, never
    copied."""
    if isinstance(files, str):
        files = [files]
    found = {}
    for file in files:
        path = (_working_folder() / Path(file)).resolve()
        shown = path.as_posix()
        if path.is_relative_to(root.resolve()):
            shown = path.relative_to(root.resolve()).as_posix()
        found[path.name] = shown
    return found


# --- A batch of scripts (Toolbox 8.0, tickets 13 and 14) -------------------------------------

# Where a batch's index is kept: the scripts as given, batch.md, what each statement became,
# and written.json, each file the batch wrote with the hash it had then, so running it again
# writes a file afresh only while it is still as the batch wrote it.
BATCH_SCRIPTS = "scripts"
# In a batch's folder, before 8.12: the fresh copy of each file it would have written over one
# you changed, which only the Upgrade still reads (Toolbox 8.12, ticket 01, map Q11 and Q23).
FRESH = "fresh"
# In a batch's folder: the files its last convert stopped on, which check() names (ticket 01).
STOPPED_RECORD = "stopped.json"
# convert's answers for a file it would write over (overwrite=), and the name of every file.
OVERWRITE = "overwrite"
KEEP = "keep"
ALL_FILES = "all_files"
# In a converted table's own folder, conversion/, beside its checklist: the statement as its
# script wrote it, and the Hive in dev its logic was built from.
STATEMENT = "statement.hql"
IN_DEV = "in_dev.hql"
# In a batch's record, written.json: each table convert added a Table reference for, from
# DESCRIBE or from a workbook's rows, which remove_conversion takes with the batch (Toolbox
# 8.11, ticket 06).
REFERENCES_ADDED = "references_added"
# In a batch's record: the names answered for the columns each of its tables' Hive gave no
# name, by the table, each by its key (Toolbox 8.12, ticket 02), which the compare pairs each
# with the original's _c1 by.
COLUMNS_NAMED = "columns_named"


class _BeforeFirstReference(NamedTuple):
    """What a batch kept before a table reading itself had its Table reference written first,
    for _BatchFiles.take_back (Toolbox 8.11, ticket 07): the files as they were, and the
    batch's own record of what it had written, kept as you changed it, and archived."""

    files: FilesBefore
    after: dict[str, str]
    kept: list[str]
    archived: list[str]
    conflicts: dict[str, str]


class _BatchFiles:
    """Writes a batch's files so that running it again never writes over a file without your
    answer (Toolbox 8.12, ticket 01). A file there already that holds something else, whoever
    wrote it, is a conflict: answered "overwrite", the old one goes to admin/removed/ first;
    "keep", it is left, and nothing written in its place; not answered, it is written all the
    same and noted, and convert stops at the end, every file put back. The batch's own files
    in its folder, still as it last wrote them, are moved to admin/removed/ and written again
    without asking."""

    def __init__(self, root: Path, index: Path, answers: dict[str, str] | None,
                 made_for: str = "", workbooks: BatchWorkbooks | None = None) -> None:
        self.root = root
        self.index = index
        self.answers = answers or {}  # by each file's path; new_table gives None, no answer
        self.before = _written_before(index)
        self.after: dict[str, str] = {}
        # The tables the batch makes in dev, in order, which its record lists for its
        # Workflow's steps.
        self.tables: list[str] = []
        # Each table's `# CONVERSION:` marks, which batch.md lists under it, and the
        # tables that read themselves, which its Workflow seeds first.
        self.marks: dict[str, list[str]] = {}
        self.seeded: list[str] = []
        # Each table the batch writes in dev and its original, the table its rows are compared
        # with; None for a query alone, compared with its query.
        self.originals: dict[str, str | None] = {}
        # Toolbox 8.12: each file kept, or archived, as answered; each conflict, and why.
        self.kept: list[str] = []
        self.archived: list[str] = []
        self.conflicts: dict[str, str] = {}
        self.paths_it_would_write: set[str] = set()
        self.now = unchecked.now()
        # The Workflow that made the batch when not convert's: new_table's, for a table made
        # from its query, which convert's Workflow then passes over.
        self.made_for = made_for
        # The workbooks the batch reads (Toolbox 8.9, ticket 07); each Pivot filter of each
        # table it makes, by the table, as its Hive marks it or its workbook gives it, for its
        # Decision; and where each table made from a workbook's final came from.
        self.workbooks = workbooks or BatchWorkbooks()
        self.pivot_filters: dict[str, list[ConvertedPivotFilter]] = {}
        self.origins: dict[str, FinalOrigin] = {}
        # Each Table reference written from a workbook source's own columns, a Table's or a
        # plain range's, which DESCRIBE couldn't give.
        self.source_references: list[str] = []
        # What it proposed for each Table reference it added from DESCRIBE (Toolbox 8.10):
        # its Key, to accept, as the references Workflow proposes one.
        self.proposals: list[str] = []
        # The Workbook check of each workbook it read (ticket 09), for batch.md and the report.
        self.workbook_checks: list[WorkbookCheck] = []
        # Each Final query's table (Toolbox 8.10, ticket 11), by its name in dev: batch.md's
        # lines for it, made and left out, which its "keep" answer swaps; and each one that
        # answer left out, with where its files were moved, as the batch last recorded it.
        self.final_queries: dict[str, dict[str, object]] = {}
        self.left_out: dict[str, dict[str, object]] = _left_out_before(index)
        # Each Original an "original" answer named for a Final query's table (ticket 13), as
        # the batch last recorded it, which converting again keeps.
        self.originals_answered: dict[str, str] = _originals_answered_before(index)
        # Toolbox 8.11: what take_back puts back, by each table reading itself (ticket 07); each
        # table convert added a Table reference for, which remove_conversion takes (ticket 06).
        self.before_first_reference: dict[str, _BeforeFirstReference] = {}
        self.references_added: list[str] = list(_record_before(index).get(REFERENCES_ADDED, []))

    def note_references(self, added: list[str], source_references: list[str]) -> None:
        """Keep the Table references convert added, each file as messages show it: `added`,
        from DESCRIBE, and `source_references`, from a workbook's rows, which batch.md and the
        report name; and each one's table among those the record keeps."""
        self.source_references = source_references
        for written in [*added, *source_references]:
            table = REFERENCE.name_of(Path(written).stem)
            if table not in self.references_added:
                self.references_added.append(table)

    def original_of(self, ordered: list[converting.BatchStatement], table: str,
                    dev: str) -> str | None:
        """What a table the batch writes, `dev` in dev, is seeded from and compared with: the
        original table; for a Final query's table, the Original an "original" answer named
        before, which converting again keeps (ticket 13); or None, compared with its query."""
        return _original_of(ordered, table) or self.originals_answered.get(dev)

    def answer_for(self, relative: str) -> str | None:
        """The answer for a file convert would write over: its own, or all_files's, or None."""
        return self.answers.get(relative, self.answers.get(ALL_FILES))

    def answer_the_finished_folder(self, call: str, name: str) -> None:
        """A finished batch named `name` is a conflict on its folder (ticket 01, map Q12):
        "overwrite" moves it whole to admin/removed/; "keep" is refused, as two batches of one
        name would mix."""
        relative = f"{BATCHES.as_posix()}/{FINISHED}/{name}/"
        if not (self.root / relative).is_dir():
            return
        self.paths_it_would_write.add(relative)
        answer = self.answer_for(relative)
        if answer is None:
            self.conflicts[relative] = FINISHED_FOLDER
        elif answer == KEEP:
            refuse(
                what=f'{call} was given "keep" for {relative}, the finished batch named '
                f"{name}.",
                why="A batch keeps its name, which its finished folder holds: converting "
                "another under it, the finished one kept, would mix the two.",
                fix=f'Answer "overwrite" for {relative}, which moves it whole to '
                "admin/removed/, or give this batch another name.",
                error=ValueError,
            )
        else:
            kept = self._archive_path(relative)
            (self.root / kept).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(self.root / relative), str(self.root / kept))
            self.archived.append(f"{kept.as_posix()}/")

    def stop_on_conflicts(self, call: str) -> None:
        """Refuse an answer naming a file convert doesn't write; then stop, naming each
        conflict no answer names, so that nothing is written (ticket 01)."""
        unknown = [path for path in self.answers
                   if path != ALL_FILES and path not in self.paths_it_would_write]
        if unknown:
            refuse(
                what=f"{call} was given an answer for {in_words(unknown)}, but it writes no "
                "such file.",
                why="Each answer in OVERWRITE names a file convert would write over, by its "
                "path in the Project, as the OVERWRITE it stopped with lists it.",
                fix="Check its spelling against that OVERWRITE, or take its line out.",
                error=ValueError,
            )
        if self.conflicts:
            stop_before_overwriting(call, self.conflicts)

    def keep_what_is_there(self, dev: str) -> None:
        """Keep the Table references, the batch's folder and admin/removed/ as they are, and
        what the batch has written, before `dev`'s Table reference is written first, for
        take_back."""
        parts = (REFERENCE.folder, self.index.relative_to(self.root).as_posix(), REMOVED)
        self.before_first_reference[dev] = _BeforeFirstReference(
            FilesBefore(self.root, parts), dict(self.after), list(self.kept),
            list(self.archived), dict(self.conflicts))

    def take_back(self, dev: str) -> None:
        """Put back what keep_what_is_there kept for `dev`, if it kept any: a table that
        fails leaves no Table reference behind, which nothing would register."""
        if dev not in self.before_first_reference:
            return
        before = self.before_first_reference.pop(dev)
        before.files.put_back()
        self.after, self.kept, self.archived = before.after, before.kept, before.archived
        self.conflicts = before.conflicts

    def write_text(self, relative: str, text: str) -> str:
        """Write a text file, as the batch writes it: the path it went to."""
        return self._write(relative, text.encode("utf-8"))

    def write_notebook(self, relative: str, cells: list[tuple[str, str]]) -> str:
        """Write a notebook, as the batch writes it: the path it went to."""
        return self._write(relative, notebook_bytes(cells))

    def _write(self, relative: str, content: bytes) -> str:
        """Write `content` at `relative`, as the class docstring says: the path it went to."""
        path = self.root / relative
        self.paths_it_would_write.add(relative)
        if (path.exists() and relative not in self.after
                and _hash(path.read_bytes()) != _hash(content)):
            why = self._why_a_conflict(relative, path)
            answer = self.answer_for(relative)
            if why is None or answer == OVERWRITE:
                self._archive(relative)
            elif answer == KEEP:
                self.kept.append(relative)
                return relative
            else:
                self.conflicts[relative] = why
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        self.after[relative] = _hash(content)
        return relative

    def _why_a_conflict(self, relative: str, path: Path) -> str | None:
        """Why a file there already, holding something else, is a conflict: changed since the
        batch wrote it, as the batch last wrote it, or not the batch's; None for the batch's
        own file in its folder, still as it last wrote it, written again without asking."""
        written = self.before.get(relative)
        if written is None:
            return NOT_THE_BATCHS
        if _hash(path.read_bytes()) != written:
            return CHANGED_SINCE
        if path.is_relative_to(self.index):
            return None
        return AS_IT_WROTE

    def _archive_path(self, relative: str) -> Path:
        """Where a file or folder convert writes over is kept in admin/removed/, named by
        the run's time and the batch."""
        stamp = self.now.strftime(unchecked.TIME_IN_A_NAME)
        return Path(REMOVED) / f"{stamp}-{self.index.name}" / relative.rstrip("/")

    def _archive(self, relative: str) -> None:
        """Keep a file as it was in admin/removed/, before writing over it."""
        kept = self._archive_path(relative)
        (self.root / kept).parent.mkdir(parents=True, exist_ok=True)
        (self.root / kept).write_bytes((self.root / relative).read_bytes())
        self.archived.append(kept.as_posix())

    def save(self) -> None:
        """Write written.json: the tables the batch makes, and each file it wrote, with its
        hash."""
        self.index.mkdir(parents=True, exist_ok=True)
        record = {"tables": self.tables, "seeded": self.seeded, "originals": self.originals,
                  "files": {**self.before, **self.after}}
        if self.final_queries:
            record[FINAL_QUERIES] = self.final_queries
        if self.left_out:
            record[LEFT_OUT] = self.left_out
        if self.made_for:
            record["made_for"] = self.made_for
        if self.references_added:
            record[REFERENCES_ADDED] = self.references_added
        record.update(self.workbook_parts())
        record = _with_tables_per_value(self.root, record)
        (self.index / BATCH_RECORD).write_text(json.dumps(record, indent=1, sort_keys=True),
                                               encoding="utf-8")

    def workbook_parts(self) -> dict[str, object]:
        """What written.json keeps of the workbooks the batch read, where it read any: each
        table's Pivot filters, and where each table made from a workbook came from."""
        parts: dict[str, object] = {}
        kept: dict[str, list[dict[str, object]]] = {}
        for table, filters in self.pivot_filters.items():
            if filters:
                kept[table] = [pivot_filter_record(each) for each in filters]
        if kept:
            parts[PIVOT_FILTERS] = kept
        if self.origins:
            parts[WORKBOOK_FINALS] = {table: dataclasses.asdict(origin)
                                      for table, origin in self.origins.items()}
        return parts


def _record_before(index: Path) -> dict[str, object]:
    """What a batch's record, written.json in its folder `index`, said the last time it ran;
    nothing the first time."""
    record = index / BATCH_RECORD
    if not record.is_file():
        return {}
    return json.loads(record.read_text(encoding="utf-8"))


def _left_out_before(index: Path) -> dict[str, dict[str, object]]:
    """Each Final query's table a batch's record says its "keep" answer left out, with where
    its files were moved; none the first time."""
    return _record_before(index).get(LEFT_OUT, {})


def _originals_answered_before(index: Path) -> dict[str, str]:
    """Each Final query's table whose "original" answer a batch's record keeps, and the
    Original it named (Toolbox 8.10, ticket 13); none the first time, or where none was
    named."""
    record = _record_before(index)
    finals = record.get(FINAL_QUERIES, {})
    return {table: original for table, original in record.get("originals", {}).items()
            if table in finals and original is not None}


def _written_before(index: Path) -> dict[str, str]:
    """Each file a batch wrote the last time it ran, and its hash then; none the first time."""
    return _record_before(index).get("files", {})


def _hash(content: bytes) -> str:
    """A file's hash, to tell whether it is still as the batch wrote it: its lines' ends
    read alike, as an editor on Windows may save them either way."""
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


# Excel's AND(...) and OR(...), written as functions, which Hive writes as operators: one
# where a value starts, as in IF(AND(a, b), 1, 0), and not Hive's x AND (y OR z).
_EXCEL_AND_OR = re.compile(r"(?:^|[(,=]\s*)(AND|OR)\(", re.IGNORECASE)


def _unread_where(statement: converting.BatchStatement) -> str:
    """Where a statement sqlglot can't read is, and what sqlglot found there: its script, for
    one of several files, and sqlglot's own line and column, counted from the first line of
    the Hive given, as "in daily.hql (Expecting ). line 3, Col: 12)"."""
    found = statement.note.removeprefix(converting.UNREAD)
    # sqlglot counts lines in the statement: from the Hive's first line, they are one on for
    # each line before the statement's start.
    counted = re.search(r"Line (\d+)", found)
    if counted:
        line = int(counted[1]) + statement.line - 1
        found = f"{found[:counted.start()]}line {line}{found[counted.end():]}"
    if statement.script == HIVE_GIVEN:
        return f"({found})"
    return f"in {statement.script} ({found})"


def _check_hive_sqlglot_can_read(call: str, statements: list[converting.BatchStatement]
                                   ) -> None:
    """Refuse a batch that writes nothing because sqlglot can't read a statement of it, naming
    each such statement's script and line and what sqlglot found."""
    unread = [each for each in statements if each.note.startswith(converting.UNREAD)]
    if not unread:
        return
    found = "; ".join(_unread_where(each) for each in unread)
    fix = ("Correct the Hive there, so that it reads as Hive, and convert it again: sqlglot's "
           "words above say what it expected, and at which line and column.")
    if any(_EXCEL_AND_OR.search(each.text) for each in unread):
        fix = ("Excel has AND() and OR() functions, but Hive has none: write AND(a, b) as "
               "a AND b, and OR(a, b) as (a OR b), then convert it again.")
    refuse(
        what=f"{call}: sqlglot can't read its Hive {found}.",
        why="A Conversion reads each statement as Hive to know what it writes; this one it "
        "can't read, so it would write nothing.",
        fix=fix,
        error=ValueError,
    )


def _convert_batch(name: str, scripts: list[tuple[str, str]], query: Callable[[str],
                   pd.DataFrame] | None, database: str, rename: dict[str, str],
                   answers: dict[str, str] | None, frame: FrameType, staging: dict[str, str],
                   made_for: str = "", read_from: dict[str, str] | None = None,
                   workbooks: BatchWorkbooks | None = None) -> ProjectReport:
    """convert(...) for a batch: each script split into its statements, ordered by what reads
    what, and each table it writes a Saved table in the Dev Database, as convert says.
    `answers` are overwrite='s, each file's answer by its path; None, for new_table, which
    takes none, refuses a finished batch's name.
    `read_from` gives where each script read from a file is, by its file's name, which
    batch.md names; one given as text, which no file holds, is kept in the batch's scripts/,
    as each final of `workbooks` is, a script of the batch already."""
    call = project_action_call("convert", name, ", ...")
    root = _project_root(call)
    dev = dev_database(root, call)
    index = CONVERSION_FOLDER.path(root, name)
    if answers is None:
        _refuse_a_finished_name(root, name, call)
    statements = _batch_statements(call, scripts, database, f"{database}.{name}", workbooks)
    staging_found, folded, unfoldable = fold_staging_tables(call, statements, staging,
                                                             database)
    _refuse_a_query_named_like_another(call, statements, _names_queries_for_files(workbooks))
    names, ordered = conversion_plan(call, statements, dev, rename)
    if not names:
        _check_hive_sqlglot_can_read(call, statements)
        refuse(
            what=f"{call}: its Hive writes no table, and holds no query alone to save.",
            why="A Conversion makes each table its Hive writes a Saved table in dev, or one "
            "query alone a Saved table named for the batch, or for its file.",
            fix="Give it Hive that writes a table, or one query.",
            error=ValueError,
        )
    added, skipped = _write_missing_references(call, root, ordered, names, query)
    files = _BatchFiles(root, index, answers, made_for, workbooks)
    files.answer_the_finished_folder(call, name)
    files.proposals = _write_proposals_of_added(root, ordered, names, added, query)
    files.note_references(added, _write_source_references(root, files.workbooks, skipped))
    skipped += _finals_not_converted(files.workbooks.every_final())
    made, created_only = [], []
    for table in _tables_to_make(ordered, names, files.left_out):
        failure = _convert_or_take_back(files, table, name, ordered, names, query, database)
        if failure:
            skipped.append(f"{names[table]} ({failure})")
        elif converting.writes_to(ordered, table):
            made.append(names[table])
            files.originals[names[table]] = files.original_of(ordered, table, names[table])
        else:
            created_only.append(names[table])
    files.workbook_checks = _workbook_checks(files, scripts, dev, database)
    _write_batch_index(files, name, scripts, ordered, names, database, dev, made, read_from)
    files.stop_on_conflicts(call)
    files.tables = [names[table] for table in _tables_to_make(ordered, names, files.left_out)]
    files.save()
    _register_batch(root, name)
    _log(root, call, made, _batch_log_lines(name, scripts, made, files), frame, skipped)
    report = _batch_report(name, scripts, statements, made, created_only, added, skipped,
                           files, dev)
    # After its first line, which says what it converted: each staging table, and its choice,
    # and each name proposed for a workbook's final, a Decision.
    report[1:1] = [*_staging_lines(staging_found, folded, unfoldable),
                   *_workbook_report_lines(files, names), *_pivot_filter_report_lines(files)]
    return ProjectReport([*report, *_unrecorded_lines(root, call)])


def _register_batch(root: Path, name: str) -> None:
    """Register the batch `name`'s Conversion folder, unless it is listed already, as it is
    when the batch runs again."""
    registry = Registry(root)
    if not registry.listed(CONVERSION_FOLDER, name):
        registry.add([(CONVERSION_FOLDER, name)], unchecked.now())


def fold_staging_tables(call: str, statements: list[converting.BatchStatement],
                        staging: dict[str, str], database: str, *, for_batch: bool = True
                        ) -> tuple[dict[str, str], list[str], list[str]]:
    """Each staging table of a batch, with convert's choice for it, those folded and those
    that couldn't be; then each write that keeps the newest row of each Key made a
    Newest-version write. A staging table a state-based script fills again for the next run,
    which such a write's new rows read, is proposed folded too, once the views it read through
    are (Toolbox 8.11, ticket 03)."""
    staging_found = converting.staging_tables(statements)
    choices = _staging_choices(call, staging_found, staging, database, for_batch=for_batch)
    folded, unfoldable = converting.fold_staging(statements, choices, database)
    for table in converting.refilled_for_newest_version(statements, staging_found, database):
        staging_found[table] = converting.FOLD
        folded_now, kept_now = converting.fold_staging(statements, choices, database,
                                                       {table: converting.FOLD})
        folded, unfoldable = [*folded, *folded_now], [*unfoldable, *kept_now]
    converting.make_newest_version_writes(statements, database)
    return staging_found, folded, unfoldable


def _workbook_check_lines(checks: list[WorkbookCheck]) -> list[str]:
    """What convert's report says of each workbook's Workbook check."""
    lines = []
    for check in checks:
        lines += report_lines(check)
    return lines


def _workbook_checks(files: _BatchFiles, scripts: list[tuple[str, str]], dev: str,
                     database: str) -> list[WorkbookCheck]:
    """The Workbook check of each workbook the batch read (Toolbox 8.9, ticket 09): each of
    its finals the batch converted, its table in `dev`, from the workbook's own Hive or from
    the script Copilot wrote for it, run on this computer over the workbook's own Tables, a
    table its Hive names without a database in `database`, and compared with the values the
    workbook shows, as last saved. It never calls your query. A table whose Pivot filters
    were answered other than "keep" is checked as converted (_as_converted)."""
    checks = []
    for workbook in files.workbooks.workbooks:
        finals = files.workbooks.finals_to_check(workbook, dict(scripts), dev)
        if not finals:
            continue  # each is skipped, and the report says why
        book = read_workbook(files.root / files.workbooks.places[workbook.file])
        checks.append(check_workbook(book, workbook.file,
                                     [_as_converted(files.root, final) for final in finals],
                                     database))
    return checks


def _as_converted(root: Path, final: FinalHive) -> FinalHive:
    """A final to check, as the Workbook check takes it once its table's Pivot filters were
    answered (ticket 08): its Hive is the one it was converted from, the workbook's own or
    Copilot's, never the one the answers wrote, so it says what the answers made of the table,
    and names each table per value made beside it, in the order of its values."""
    tables = _pivot_filter_tables(root, final.table)
    held = tables.made.get(final.table, {})
    return dataclasses.replace(
        final, as_converted=pivot_filters.answered_since_converted(tables.keyed,
                                                                   tables.answers, held),
        beside=tuple(_tables_made_beside(final.table, tables)))


def _tables_made_beside(table: str, tables: _PivotFilterTables) -> list[str]:
    """Each table per value a Pivot filter's answers made beside `table`, `tables` what they
    made of the table it was converted as, as each one's pivot_filters.json says, in the order
    of their values: none where no answer made one. One the answers `table` holds now no
    longer give, as after converting again over them, comes last: it is taken away
    only when they are answered again."""
    slices = pivot_filters.table_slices(tables.converted_as, tables.keyed, tables.answers)
    ordered = [made for made in slices if made in tables.made]
    ordered += [made for made in tables.made if made not in ordered]
    return [made for made in ordered if made != table]


def _with_tables_per_value(root: Path, record: dict[str, object]) -> dict[str, object]:
    """A batch's record as a convert run again writes it, each table per value its Pivot
    filters' answers made beside a table it converts kept beside it, a copy of it, as
    write_decisions listed it (ticket 08): its statements write only the first value's
    table, which its workbook final is named for, so the others would drop out of the batch,
    and their Pivot filters' Decision with them."""
    for table in list(record["tables"]):
        beside = [made for made in _tables_made_beside(table, _pivot_filter_tables(root, table))
                  if made not in record["tables"]]
        for made in beside:
            record = _record_copied(record, table, made)
        if beside:
            listed = [each for each in record["tables"] if each not in beside]
            at = listed.index(table) + 1
            record["tables"] = [*listed[:at], *beside, *listed[at:]]
    return record


def _your_files_kept_lines(files: _BatchFiles) -> list[str]:
    """What convert's report says of each file it was answered "keep" for, and each it moved
    to admin/removed/ before writing over it (Toolbox 8.12, ticket 01)."""
    lines = []
    if files.kept:
        lines.append(f'Left as they are, as answered "keep": {in_words(files.kept)}.')
    if files.archived:
        lines.append("Moved to admin/removed/ before writing over them: "
                     f"{in_words(files.archived)}.")
    return lines


def _batch_log_lines(name: str, scripts: list[tuple[str, str]], made: list[str],
                     files: _BatchFiles) -> list[str]:
    """What admin's log says a batch's convert did: what it converted, the batch's folder it
    wrote, each file left as answered "keep", and each kept before writing over it."""
    converted = (f"converted {counted(len(scripts), 'script')} into "
                 f"{counted(len(made), 'Saved table')}")
    done = [converted, f"wrote {CONVERSION_FOLDER.shown(name)}"]
    done += [f'left {each} as it is, as answered "keep"' for each in files.kept]
    done += [f"kept {each}, before writing over it" for each in files.archived]
    return done


def _finals_not_converted(finals: list[WorkbookFinal]) -> list[str]:
    """Each final whose Hive holds a `<...>` to fill in, with why it wasn't converted, as
    convert's report lists what it skipped."""
    return [f"{final.final} of {final.workbook} "
            f"({workbook_conversion.not_converted_text(final)})"
            for final in finals if final.to_fill_in]


def _write_source_references(root: Path, workbooks: BatchWorkbooks,
                             skipped: list[str]) -> list[str]:
    """Write the Table reference of each database table a source of a workbook samples, a
    Table of typed rows or a plain range, proposed from its name, that DESCRIBE couldn't give,
    from the source's own columns, each type a guess, so the final reading it converts; take
    its line out of `skipped`, and give each file written. Its name is a Decision of each table
    reading it."""
    written, to_register = [], []
    for final in workbooks.finals_converted():
        for source in final.sources:
            stem = REFERENCE.stem(source.table)
            if REFERENCE.path(root, stem).exists():
                continue
            text = table_reference_text(source.table, source.columns, [],
                                        f"{REFERENCE.folder}.{stem}",
                                        guessed=tuple(source.columns))
            REFERENCE.path(root, stem).write_text(text, encoding="utf-8")
            written.append(REFERENCE.shown(stem))
            to_register.append((REFERENCE, source.table))
            skipped[:] = [each for each in skipped if not each.startswith(f"{source.table} (")]
    if written:
        Registry(root).add(to_register, unchecked.now())
        _write_databases(root)
    return written


def _workbook_report_lines(files: _BatchFiles, names: dict[str, str]) -> list[str]:
    """What convert's report says of the batch's workbooks: each script that is a final's
    Hive, as Copilot writes it; each table whose name was proposed, a Decision; each Table
    reference written from a workbook's own rows; and each workbook with things that belong
    to no table,
    which batch.md lists."""
    workbooks = files.workbooks
    in_dev = {split_table_name(table)[1]: copy for table, copy in names.items()}
    lines = [f"{script} is {final.final} of {final.workbook}'s Hive, as Copilot writes it: it "
             "is converted in place of the workbook's own."
             for script, final in workbooks.copilot_finals.items()]
    proposed = [final for final in workbooks.finals_converted()
                if final.proposed and final.table in in_dev]
    if proposed:
        said = [f"{in_dev[final.table]}, for {final.final} of {final.workbook}"
                for final in proposed]
        lines.append("Named as proposed, a Decision of each in its checklist: "
                     f'{in_words(said)}. Answer "name" in the decisions cell: "proposed" keeps '
                     "it, or a name of your own renames the table.")
    if files.source_references:
        lines.append(f"Wrote {in_words(files.source_references)} from the rows of the "
                     "workbook's Tables and cells, each type a guess, as the database has no "
                     "table of that name: which database table each samples is a Decision of "
                     "each table reading it, its \"sources\".")
    for workbook in workbooks.workbooks:
        count = len(workbook.notes)
        if count:
            lines.append(f"{counted(count, 'thing')} in {workbook.file} "
                         f"{singular_or_plural(count, 'belongs', 'belong')} to no table, such "
                         "as a chart left alone or a PivotTable refused: batch.md lists "
                         f"{singular_or_plural(count, 'it', 'them')}, each with what to do.")
    return lines


def _staging_lines(found: dict[str, str], folded: list[str],
                   unfoldable: list[str]) -> list[str]:
    """What convert's report says of the batch's staging tables: those folded, those kept, and
    how to choose otherwise."""
    lines = []
    if folded:
        lines.append(f"Folded {in_words(folded)}, each a staging table, a Derived table in the "
                     "tables that read it: batch.md says where.")
    kept = [table for table in found if table not in folded and table not in unfoldable]
    if kept:
        lines.append(f"Kept {in_words(kept)}, each a staging table, a Saved table of its own: "
                     'staging={"<table>": "fold"} folds one.')
    if unfoldable:
        lines.append(f"Kept {in_words(unfoldable)}, though folded was chosen: a statement "
                     "reading it can't take its query as a Derived table.")
    return lines


def _staging_choices(call: str, found: dict[str, str], staging: dict[str, str],
                     database: str, *, for_batch: bool) -> dict[str, str]:
    """The choice `staging` makes for each staging table `found`, by its name as db.table,
    refusing a choice but "fold" or "keep", or a name that isn't one."""
    if not isinstance(staging, dict):
        fix = ("This Hive has no staging tables: leave staging= out, or give {}, as "
               "STAGING = {} in the convert notebook's names cell.")
        if not for_batch:
            fix = "This Hive has no Staging tables. Leave out staging=."
        if found:
            example = python_literal(list(found)[0])
            fix = (f'Give a dict, such as staging={{{example}: "fold"}}, each table named with '
                   "its database, as convert names it.")
        refuse(what=f"{call} was given staging={python_literal(staging)}.",
               why="staging= says of each staging table, by its name, whether it is folded or "
               "kept, so it is a dict.",
               fix=fix, error=TypeError)
    choices = {}
    for name, choice in staging.items():
        given = f"staging={{{python_literal(name)}: {python_literal(choice)}}}"
        if choice not in (converting.FOLD, converting.KEEP):
            refuse(what=f"{call} was given {given}.",
                   why='Each staging table is folded or kept: "fold" or "keep", in small '
                   "letters.",
                   fix=f'Give {python_literal(name)}: "fold" or "keep".', error=ValueError)
        bare = name.replace("`", "").lower()
        table = bare if "." in bare else f"{database}.{bare}"
        if table not in found:
            if not for_batch:
                fix = "Leave out staging= because this Hive has no Staging tables."
                if found:
                    fix = f"Give staging= for {in_words(list(found), 'or')}."
                refuse(what=f"{call} can't use {given}.",
                       why=f"{table} isn't a Staging table that a later statement reads.",
                       fix=fix, error=ValueError)
            refuse(what=f"{call} was given {given}, but {table} isn't one of its staging "
                   "tables.",
                   why="A staging table is one CREATE TABLE ... AS SELECT, or a view, of the "
                   "batch writes and a statement after it reads, or one INSERT fills that its "
                   "script fills again for the next run.",
                   fix=f"Its staging tables are {in_words(list(found)) or 'none'}.",
                   error=ValueError)
        choices[table] = choice
    return choices


def _refuse_a_finished_name(root: Path, name: str, call: str) -> None:
    """Refuse a batch's name that a finished batch has, in admin/workflows/convert/finished/."""
    if (root / BATCHES / FINISHED / name).exists():
        refuse(
            what=f"{call}: a batch named {name} is finished, in admin/workflows/convert/"
            f"{FINISHED}/{name}/.",
            why="Each batch keeps its name, which its finished folder holds; converting "
            "another under it would mix the two.",
            fix="Give this batch a name of its own, or archive the finished one first with "
            f'project.remove_conversion("{name}"), which frees its name.',
            error=FileExistsError,
        )


def _original_of(ordered: list[converting.BatchStatement], table: str) -> str | None:
    """What a table the batch writes is compared with: the original table, or None for a
    query alone, which is compared with its query."""
    if converting.writes_to(ordered, table)[0].kind == converting.QUERY:
        return None
    return table


def _refuse_a_query_named_like_another(call: str,
                                       statements: list[converting.BatchStatement],
                                       named_for_files: bool) -> None:
    """Refuse a query alone or a Final query named as a table the batch reads or writes,
    saying whether its file's name or the batch's is the one to change: the batch's when the
    batch is that one script, unless, as for a workbook's finals, `named_for_files`."""
    clash = converting.query_named_like_another(statements)
    if clash is None:
        return
    short = split_table_name(clash.table)[1]
    scripts = {each.script for each in statements}
    if len(scripts) > 1 or named_for_files:
        named_for = f"its file, {clash.script}"
        fix = f"Rename {clash.script}, such as {short}_report.hql, and FILES with it"
    else:
        named_for, fix = "the batch", f'Name the batch otherwise, such as "{short}_report"'
    query = "query alone"
    if clash.final_query:
        query = "Final query"
    refuse(
        what=f"{call}: the {query} in {clash.script} is named {short}, for {named_for}, "
        f"and so is {clash.table}, a table the batch reads or writes.",
        why="A query alone, or a script's Final query, its last query, becomes a Saved table "
        "named for its file, or for the batch when the batch is that one script, and taken "
        "as a table of the database the Hive names none in: named as a table the batch "
        "reads, it would read itself in its place.",
        fix=f"{fix}, then run it again.",
        error=ValueError,
    )


def _names_queries_for_files(workbooks: BatchWorkbooks | None) -> bool:
    """Whether a batch names each query alone for its file, as it does where it reads
    `workbooks`, whose finals are each a query alone."""
    return workbooks is not None and bool(workbooks.workbooks)


def _batch_statements(call: str, scripts: list[tuple[str, str]], database: str,
                      query_table: str, workbooks: BatchWorkbooks | None = None
                      ) -> list[converting.BatchStatement]:
    """Each statement of the batch's scripts, as converting.batch_statements reads them, each
    query alone named for its file where the batch reads `workbooks`, as a workbook's finals
    are; refused, before anything is written, where a Script tag's shape isn't the one a
    Conversion reads, or a tag stands where no value goes."""
    named_for_files = _names_queries_for_files(workbooks)
    try:
        return converting.batch_statements(scripts, database, query_table, named_for_files)
    except converting.ConversionRefused as why:
        refuse(
            what=f"{call} can't convert the batch: {why}.",
            why="A Script tag is a value the program that ran the scripts filled in, which a "
            "Conversion leaves in TAGS for you to give; a table's name, a column's name or a "
            "whole condition it can't leave there.",
            fix='Edit that line of the script: write a tag as <PARM="NAME"/>, NAME in double '
            "quotes, or, where a tag stands for a name or a condition, write in its place "
            "what the program put there; then run it again.",
            error=ValueError,
        )


def conversion_plan(call: str, statements: list[converting.BatchStatement], dev: str,
                    rename: dict[str, str], *, for_batch: bool = True
                    ) -> tuple[dict[str, str], list[converting.BatchStatement]]:
    """Each table the batch creates or writes and its name in dev, and its statements in the
    order they run; refused, before anything is written, when a rename= names a table the
    scripts don't create or write, or two tables share a name in dev or read each other."""
    written = {each.table for each in statements if each.kind in converting.MAKES}
    unknown = sorted(set(rename) - written)
    try:
        if unknown:
            raise converting.ConversionRefused(
                f"rename= names {in_words(unknown)}, which the scripts don't create or write: "
                "name each as its database and table, such as ops_reports.weekly_events")
        return (converting.dev_names(statements, dev, rename),
                converting.in_batch_order(statements))
    except converting.ConversionRefused as why:
        if not for_batch:
            refuse(what=f"{call} couldn't name the Saved tables or order their writes.",
                   why=f"{why}.",
                   fix="Check the names in rename= against the Hive. If two tables read each "
                   "other, change the queries so one can run first.", error=ValueError)
        refuse(
            what=f"{call} can't convert the batch: {why}.",
            why="Each table the batch writes becomes a Saved table of its own in the Dev "
            "Database, named for it, and is written after every table it reads.",
            fix="Change the scripts, or rename= a table, then run it again.",
            error=ValueError,
        )


def _write_missing_references(call: str, root: Path,
                              ordered: list[converting.BatchStatement], names: dict[str, str],
                              query: Callable[[str], pd.DataFrame] | None
                              ) -> tuple[list[str], list[str]]:
    """Write a Table reference, from DESCRIBE, for each table the batch reads as it was that
    has none: the files written, and each table skipped, with why."""
    missing = [table for table in converting.tables_read_as_they_were(ordered, names)
               if not REFERENCE.path(root, REFERENCE.stem(table)).exists()]
    if not missing:
        return [], []
    return _write_references_from_describe(call, root, missing, query)


def _write_proposals_of_added(root: Path, ordered: list[converting.BatchStatement],
                              names: dict[str, str], added: list[str],
                              query: Callable[[str], pd.DataFrame] | None) -> list[str]:
    """Write into each Table reference convert added, `added`, by its file, the Key proposed
    for it, as the references Workflow proposes one (Toolbox 8.10, ticket 02): what it says
    of each, as _write_proposals says it."""
    tables = [table for table in converting.tables_read_as_they_were(ordered, names)
              if REFERENCE.shown(REFERENCE.stem(table)) in added]
    if not tables:
        return []
    return _write_proposals(root, tables, query)


def database_settings(name: str) -> dict[str, str]:
    """The Database settings of your Dev or Prod Database, by its name or a table's.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("admin/databases.py").write_text(  # only to stand in for filling it in
    ...     'DEV = {"database": "mart_dev", "location_root": "/data/team/dev", '
    ...     '"run_as": "svc_team_dev"}\\n'
    ...     'PROD = {"database": "mart", "location_root": "/data/team/prod", '
    ...     '"run_as": "svc_team_prod"}\\n')
    >>> database_settings("mart.daily_runs")["run_as"]
    'svc_team_prod'
    >>> database_settings("mart_dev")
    {'database': 'mart_dev', 'location_root': '/data/team/dev', 'run_as': 'svc_team_dev'}

    `name` is a table's name, such as "mart.daily_runs", or a Database's, such as "mart_dev":
    it gives DEV's settings for your Dev Database, PROD's for your Prod Database, each a dict
    of text by name. Use it in your own code, such as a Building block or warehouse.py, for a
    value that differs between dev and prod: a setting of yours, such as "run_as", the
    account a connection runs as, is given in DEV and PROD both, each its own value, and the
    Toolbox carries it and never acts on it. "database" is the Database's name, and
    "location_root" the folder its tables' files go under, which the Workflows read. It reads
    admin/databases.py of the Project you're working in each time, and refuses a Database
    that is neither yours, such as ops, as admin/databases.py refuses a setting given in one
    and not the other.
    """
    call = f"database_settings({python_literal(name)})"
    root = _project_root(call)
    database = split_table_name(name)[0] if "." in name else name
    settings = workflows.read_database_settings(root)
    for each in settings.values():
        if each[workflows.DATABASE_NAME] == database:
            return dict(each)
    dev, prod = (settings.get(which, {}).get(workflows.DATABASE_NAME, "<not given>")
                 for which in workflows.DATABASE_NAMES)
    refuse(
        what=f"{call}: {database} is neither your Dev Database, {dev}, nor your Prod "
        f"Database, {prod}.",
        why="admin/databases.py gives the settings of those two alone: any other Database is "
        "someone else's, whose settings the Project doesn't keep.",
        fix=f"Name a table in {dev} or {prod}, or one of the two, or fill in the Database's "
        'name as "database" in DEV or PROD in admin/databases.py.',
        error=ValueError,
    )


def dev_database(root: Path, call: str) -> str:
    """The Dev Database admin/databases.py names; refused until it is filled in."""
    dev = workflows.database_name(root, "DEV")
    if not dev or workflows.PLACEHOLDER.fullmatch(dev):
        refuse(
            what=f"{call}: DEV in admin/databases.py isn't filled in.",
            why="A Conversion makes each table a Saved table in your Dev Database, and a "
            "Promotion copies tables from it: the one DEV names.",
            fix="Write your Dev Database's name in admin/databases.py, as DEV's "
            '"database", such as DEV = {"database": "mart_dev", ...}, and save it.',
            error=ValueError,
        )
    return dev


def _described_columns(table: str, query: Callable[[str], pd.DataFrame]) -> dict[str, str]:
    """The columns and types DESCRIBE gives of a table, through your query; none when it
    fails, as it does for a table that isn't there."""
    try:
        return describe.describe_table(table, query, f"DESCRIBE {table}").columns
    # The original may not be there to DESCRIBE: its types are then left to the caller.
    except Exception:  # noqa: BLE001
        return {}


# A write's part in its table's write, as batch.md tells it: the first, one stacked after
# it, one a later INSERT OVERWRITE replaces, or one after the tables reading it were written,
# which leaves only the state the next run reads (Toolbox 8.11, ticket 02).
_FIRST = "first"
_STACKED = "stacked"
_REPLACED = "replaced"
_NEXT_RUN = "next run"


def _result_of(statement: converting.BatchStatement, part: str,
               ordered: list[converting.BatchStatement], names: dict[str, str],
               database: str) -> str:
    """What one statement became, as batch.md says it: `part` is a write's in its table's
    write, _FIRST, _STACKED, _REPLACED or _NEXT_RUN, or "" for one its table's notebook
    doesn't make."""
    if statement.kind in converting.WRITES:
        return _write_result(statement, part, ordered, names, database)
    if statement.kind == converting.CREATE:
        return (f"the columns, types and Partitions of {names[statement.table]}'s Table "
                "reference")
    if statement.kind == converting.SETTING:
        return "the Session settings of the writes after it in its script"
    if statement.kind == converting.NOTHING:
        return statement.note
    kept = _kept_hive(statement, ordered, names, database)
    return f"kept as Hive, an Unchecked statement: {kept}"


def _write_result(statement: converting.BatchStatement, part: str,
                  ordered: list[converting.BatchStatement], names: dict[str, str],
                  database: str) -> str:
    """What one write became, as batch.md says it, by its part in its table's write."""
    table = names[statement.table]
    if part == _FIRST:
        note = ""
        if statement.note:
            note = f" ({statement.note})"
        return f"{table}, written by its notebook{note}"
    if part == _STACKED:
        return f"stacked into {table}'s write after the one before it, with UNION ALL"
    if part == _REPLACED:
        return f"nothing: a later INSERT OVERWRITE of {table} replaces it"
    if part == _NEXT_RUN:
        return (f"the state the next run reads, left out of {possessive(table)} logic, as the "
                "tables that read it saw the write before it; a note on its checklist. This "
                f"write's Hive: `{_next_run_hive(statement, ordered, names, database)}`")
    return (f"a write to {table} its notebook doesn't make, kept as Hive: "
            f"{_kept_hive(statement, ordered, names, database)}")


def _kept_hive(statement: converting.BatchStatement, ordered: list[converting.BatchStatement],
               names: dict[str, str], database: str) -> str:
    """A statement kept as Hive, as batch.md writes it: unchecked_hive(...) of its Hive in dev,
    as _hive_in_dev gives it."""
    hive = python_literal(_hive_in_dev(statement, ordered, names, database))
    return f"unchecked_hive({hive})"


def _hive_in_dev(statement: converting.BatchStatement,
                 ordered: list[converting.BatchStatement], names: dict[str, str],
                 database: str) -> str:
    """A statement's Hive with each table it reads named as it is by then in dev: the copy in
    dev of each table the batch writes before it, and of the one it writes."""
    now_names = converting.names_by_then(ordered, statement, names)
    return converting.with_dev_names(statement, now_names, database)


def _first_words(text: str) -> str:
    """A statement's Hive on one line, cut short after 80 characters."""
    one_line = " ".join(text.split())
    if len(one_line) > 80:
        return one_line[:77] + "..."
    return one_line


def _convert_or_take_back(files: _BatchFiles, table: str, batch: str,
                          ordered: list[converting.BatchStatement], names: dict[str, str],
                          query: Callable[[str], pd.DataFrame] | None, database: str) -> str:
    """_convert_one_table: what went wrong, or "" when nothing did. A table that fails has
    the Table reference written for it first, as one reading itself has, taken back, so it
    leaves nothing behind (Toolbox 8.11, ticket 07)."""
    failure = _convert_one_table(files, table, batch, ordered, names, query, database)
    if failure:
        files.take_back(names[table])
    return failure


def _convert_one_table(files: _BatchFiles, table: str, batch: str,
                       ordered: list[converting.BatchStatement], names: dict[str, str],
                       query: Callable[[str], pd.DataFrame] | None, database: str) -> str:
    """Make one table a batch writes a Saved table in dev: its Table reference, first when
    its query reads its own table; its Table folder, its logic built from its write, each piece
    of it stacked with UNION ALL; and its conversion/ folder: what went wrong, or "" when
    nothing did. Its Seed, if it is a History table, is SEED in its Table reference (Toolbox
    8.10), which the write step reads. A write its script makes after the tables reading it
    were written is left out of its logic, a note on its checklist (Toolbox 8.11, ticket 02)."""
    order = converting.without_next_run_writes(ordered, table)
    writes = converting.writes_to(order, table)
    if not writes:
        _write_reference_of_a_create_alone(files, table, ordered, names)
        return ""
    pieces = converting.pieces_of(writes)
    first = pieces[0]
    write_hive = converting.write_of_pieces(table, pieces, order, names, database)
    text = converting.settings_before(first, order) + write_hive
    dev = names[table]
    if any(converting.reads_itself(each, database) for each in pieces):
        # Its query reads its own copy in dev, whose Table reference it needs first.
        _write_first_reference(files, table, dev, order, first, query)
    try:
        hive_read = _converted_query(f"project.convert(...) on {dev}", text, files.root,
                                     database)
    except ValueError as refusal:
        return _what_happened(str(refusal))
    if hive_read.missing:
        return f"it reads {in_words(hive_read.missing)}, which has no Table reference"
    logic, built, opt_outs, stopped = _logic_with_opt_outs(files.root, hive_read)
    columns, partitions = conversion_columns(files.root, table, order, first, built, query)
    if not columns:
        return ("neither its query nor DESCRIBE of the original names a column, so it can't "
                "have a Table reference: it is kept as Hive in batch.md")
    files.marks[dev] = list(opt_outs)
    write = converting.proposed_write_of(order, first, database)
    proposed = proposed_keys_of_write(built, partitions, list(columns), write[0], first.newest)
    storage = converting.storage_from_create(table, order)
    workbook_notes = _record_workbook_parts(files, dev, pieces)
    seed = _seed_proposal(query, files.original_of(order, table, dev), partitions, built)
    named = converting.columns_named(write_hive, target=target_columns(columns, partitions))
    _write_table_reference(files, dev, _untyped_as_string(columns), partitions, storage,
                           _guessed(columns), proposed=proposed,
                           tag_is_quoted=hive_read.tag_is_quoted,
                           tag_places=_first_place_of_each_tag(pieces),
                           decided=_decision_blocks(files, order, pieces, dev,
                                                    database, seed, write, named.columns))
    whole_hive = write_hive if hive_read.kept_whole else None
    _write_table_files(files, dev, batch, hive_read, logic, whole_hive,
                       only_new_rows=write[0] == decisions.TableWrite.NEW_ROWS,
                       newest_version=first.newest.version if first.newest else None)
    scan = _batch_scan_lines(text, hive_read, pieces, order, list(opt_outs))
    scan += _hive_compared(built, text, stopped)
    items = [*_checklist_notes(opt_outs, hive_read, stopped, proposed),
             *_next_run_notes(ordered, table, names, database), SEED_NOTE]
    items += [*workbook_notes, *_pivot_filter_notes(dev, files.pivot_filters[dev], text)]
    _write_conversion_folder(files, dev, pieces, text, scan, items, database)
    _register_table(files.root, dev, folder=True)
    return ""


def target_columns(columns: dict[str, str], partitions: list[str]) -> list[str] | None:
    """The columns a batch table's write fills, in order, each partition column last, as Hive
    fills them by place: what names its query's columns with no name (ticket 02). None where
    they are its query's own, as one of them is named as Hive names a column with no name."""
    names = [*columns, *[column for column in partitions if column not in columns]]
    if any(converting.UNNAMED_NAME.fullmatch(name) for name in names):
        return None
    return names


def _record_workbook_parts(files: _BatchFiles, dev: str,
                          pieces: list[converting.BatchStatement]) -> list[str]:
    """Record each Pivot filter of a dev table, for its Decision (ticket 08), and the workbook
    and the final it came from, for the Workbook check (ticket 09); and give its checklist's
    notes of them: for a workbook's final, each line of the map about it, its Pivot filters
    among them; for a script, each Pivot filter its Hive marks, `-- Pivot filter: <kind>
    <field>`, as Copilot writes it, every value its field takes the workbook's where the
    script is the Hive of a final of a workbook in the batch."""
    script = pieces[0].script
    final = files.workbooks.final_of_script().get(script)
    if final is not None:
        files.pivot_filters[dev] = workbook_conversion.filters_retargeted_to(final, dev)
        files.origins[dev] = FinalOrigin(files.workbooks.places[final.workbook], final.final)
        return workbook_conversion.notes_retargeted_to(final, dev)
    marked: list[ConvertedPivotFilter] = []
    for each in pieces:
        marked += pivot_filters_in(each.text, dev)
    stood_for = files.workbooks.copilot_finals.get(script)
    if stood_for is not None:
        marked = with_field_values_of(marked, stood_for.filters)
        files.origins[dev] = FinalOrigin(files.workbooks.places[stood_for.workbook],
                                         stood_for.final)
    files.pivot_filters[dev] = list(dict.fromkeys(marked))
    return [f"{pivot_filter_text(each)}, as its Hive marks it: a Decision of its table."
            for each in files.pivot_filters[dev]]


def _decision_blocks(files: _BatchFiles, ordered: list[converting.BatchStatement],
                     pieces: list[converting.BatchStatement], dev: str, database: str,
                     seed: tuple[dict[str, object] | None, str],
                     write: tuple[decisions.TableWrite | None, str],
                     to_name: list[converting.NamedColumn]) -> list[list[str]]:
    """The Decisions a batch table's Table reference, `dev`'s, holds besides its columns: each
    column its Hive gives no name, `to_name`, with the name proposed for it (ticket 02); its
    kind, Rebuilt or History, proposed from what its writes, `pieces`, do to the rows already
    there, how each write adds its rows, `write` (ticket 12), and its seed limits, `seed`, each
    proposed or not, and why (Toolbox 8.10), after a workbook's Decisions
    (`_workbook_decision_blocks`): neither of the last two for a table proposed Rebuilt, which
    has no write to decide and no Seed unless you answer it History."""
    first = pieces[0]
    kind = converting.proposed_table_kind(ordered, first.table, database)
    blocks = []
    if to_name:
        blocks.append(decisions.column_names_block(
            {column.key: (column.name, column.expression) for column in to_name}))
    blocks += _workbook_decision_blocks(files, first.script, dev)
    blocks.append(decisions.kind_block(*kind))
    if kind[0] != decisions.TableKind.REBUILT:
        blocks.append(decisions.write_block(*write))
        if first.newest is not None:
            # Its Version column, after its WRITE (Toolbox 8.11, ticket 03).
            why = f"its write kept the highest {first.newest.version} for each Key"
            blocks.append(decisions.version_block(first.newest.version, why))
        blocks.append(decisions.seed_block(*seed))
    return blocks


def _seed_proposal(query: Callable[[str], pd.DataFrame] | None, original: str | None,
                   partitions: list[str], built: Statement | UncheckedStatement | None
                   ) -> tuple[dict[str, object] | None, str]:
    """The seed limits proposed for a converted table, and why: from its Original's
    Partitions, or, for a query alone, from those of each table its Statement reads, read
    through your query (Toolbox 8.10)."""
    if original is not None:
        return seeding.proposed_seed(query, [original], partitions, original=True)
    reads = []
    if isinstance(built, Statement):
        reads = [table._name for table in tables_read_by(built)]
    return seeding.proposed_seed(query, reads, partitions, original=False)


def _workbook_decision_blocks(files: _BatchFiles, script: str, dev: str) -> list[list[str]]:
    """The Decisions a workbook's final gives its table's Table reference, `dev`'s: its name,
    where it was proposed, and the database table each source it reads samples; and, a
    script's too, each of its Pivot filters (ticket 08)."""
    pivot_filter_blocks = _pivot_filters_blocks(files.pivot_filters.get(dev, []))
    final = files.workbooks.final_of_script().get(script)
    if final is None:
        return pivot_filter_blocks
    blocks = []
    if final.proposed:
        blocks.append(decisions.name_block(final.table, final.final, final.workbook))
    if final.sources:
        blocks.append(decisions.sources_block({source.table: source.where
                                               for source in final.sources}))
    return [*blocks, *pivot_filter_blocks]


# The checklist's note of each table's Seed (Toolbox 8.10), which the write step loads first.
SEED_NOTE = ("If it is a History table, which each write adds to, its copy in dev starts "
             "with none of the past rows its original holds. So the convert Workflow's write "
             "step first loads them, its Seed, once, copied from its original: SEED, in its "
             "Table reference, picks which, such as {\"months\": 1}, one month back from the "
             "newest Partition. To load others, answer \"seed\" in the decisions cell, such as "
             "{\"dt\": {\"from\": \"2026-01-01\"}}. A table with no Partitions copies every "
             "row. A Rebuilt table has no Seed. The write step's report says what its Seed "
             "loaded.")


def _batch_scan_lines(text: str, hive_read: converting.ConvertedQuery,
                      pieces: list[converting.BatchStatement],
                      ordered: list[converting.BatchStatement],
                      opt_outs: list[str]) -> list[str]:
    """What a batch table's scan says: its Hive's lines as its script wrote them, its
    findings, a query's write said as one, and each opt-out it added."""
    first = pieces[0]
    written = converting.settings_before(first, ordered)
    written += "".join(f"{each.text};\n" for each in pieces)
    # A tag is noted at its script's line, which the Hive the scan reads, folded, doesn't keep.
    findings = [each for each in hive_read.findings if each.kind != "tag"]
    without_tags = dataclasses.replace(hive_read, findings=findings)
    lines = _scan_lines(text, without_tags, written, first.kind == converting.QUERY)
    tags = _tags_at_their_lines(pieces)
    if tags and "Found:" not in lines:
        lines.append("Found:")
    return lines + tags + [
        f"Opt-out added, marked # CONVERSION: at its line: {opt_out}" for opt_out in opt_outs]


def _tag_places(pieces: list[converting.BatchStatement]) -> list[tuple[str, FoundTag]]:
    """Each Script tag in a batch table's statements and in each staging table's folded into
    them, with its place in the scripts, such as "daily.hql, line 4"."""
    statements = list(pieces)
    for each in pieces:
        statements += each.folded
    places = []
    for read in statements:
        for tag in tags_in(read.text):
            places.append((f"{read.script}, line {read.line + tag.line - 1}", tag))
    return places


def _tags_at_their_lines(pieces: list[converting.BatchStatement]) -> list[str]:
    """A scan's line for each Script tag of a batch table, naming its script and its line
    there."""
    lines = []
    for place, tag in _tag_places(pieces):
        how = "inside quotes" if tag.quoted else "bare"
        lines.append(f'  {place}: <PARM="{tag.name}"/>, a Script tag, {how}. '
                     f"{converting.TAG_FINDING}")
    return lines


def _first_place_of_each_tag(pieces: list[converting.BatchStatement]) -> dict[str, str]:
    """Where each Script tag of a batch table first stands in the scripts, by its NAME."""
    first: dict[str, str] = {}
    for place, tag in _tag_places(pieces):
        first.setdefault(tag.name, place)
    return first


def _write_table_files(files: _BatchFiles, dev: str, batch: str,
                       hive_read: converting.ConvertedQuery, logic: str,
                       whole_hive: str | None, only_new_rows: bool = False,
                       newest_version: str | None = None) -> None:
    """Write a dev table's notebook, its logic a Saved table's, with write() kept as Hive,
    `whole_hive`, when its query is, a New-rows write when its WRITE proposes one,
    `only_new_rows` (Toolbox 8.10, ticket 12), and a Newest-version write by its Version
    column, `newest_version`, when its WRITE proposes that (Toolbox 8.11, ticket 03); and its
    lineage/ folder."""
    stem = TABLE_FOLDER.stem(dev)
    files.write_notebook(table_notebook(stem),
                         _saved_table_cells(dev, batch, files.made_for, hive_read, logic,
                                            whole_hive, only_new_rows, newest_version))
    (TABLE_FOLDER.path(files.root, stem) / "lineage").mkdir(parents=True, exist_ok=True)


def _saved_table_cells(table: str, batch: str, made_for: str,
                       hive_read: converting.ConvertedQuery, logic: str,
                       whole_hive: str | None, only_new_rows: bool = False,
                       newest_version: str | None = None) -> list[tuple[str, str]]:
    """The cells of a converted table's notebook, made from its logic, `logic`, as a Saved
    table's, as convert writes it and each answer that writes it again from its Hive: write()
    kept as Hive, `whole_hive`, when its query is, a New-rows write for `only_new_rows`, and a
    Newest-version write by its Version column, `newest_version`. `made_for` names the
    Workflow that made it, when convert's didn't."""
    table_logic = converting.saved_table_logic(logic, table, split_table_name(table)[1],
                                               hive_read.write, hive_read.static_partition,
                                               whole_hive, only_new_rows, newest_version)
    return _converted_table_cells(table, batch, table_logic, hive_read, made_for)


def _write_conversion_folder(files: _BatchFiles, dev: str,
                             pieces: list[converting.BatchStatement], text: str,
                             scan: list[str], items: list[str], database: str) -> None:
    """Write a dev table's conversion/ folder: each statement of its write as its script wrote
    it, or, for a Final query a Staging table was folded into, its query with each one's in
    its WITH, a table the Hive names without a database in `database`; the Hive its logic was
    built from, what the scan found, and its checklist, a view of its open Decisions and its
    notes."""
    first = pieces[0]
    conversion = f"{TABLE_FOLDER.shown(TABLE_FOLDER.stem(dev))}{CONVERSION}"
    written = list(dict.fromkeys(converting.original_hive(each, database) for each in pieces))
    files.write_text(f"{conversion}/{STATEMENT}", "".join(f"{each};\n" for each in written))
    files.write_text(f"{conversion}/{IN_DEV}", text)
    files.write_text(f"{conversion}/{SCAN_REPORT}", _scan_report_text(dev, scan))
    if first.note:
        items = [*items, f"The original {first.note}."]
    files.write_text(f"{conversion}/{CHECKLIST}",
                     _checklist_text(files.root, dev, items,
                                     _decisions_notebook(files.made_for)))
    # Its old result compared the rows the last conversion wrote: the next compare writes it.
    (TABLE_FOLDER.path(files.root, TABLE_FOLDER.stem(dev)) / CONVERSION / COMPARED).unlink(
        missing_ok=True)


def _logic_with_opt_outs(root: Path, hive_read: converting.ConvertedQuery
                         ) -> tuple[str, Statement | UncheckedStatement | None, dict[str, str],
                                    str | None]:
    """A converted query's logic, its Statement built, adding the opt-out each refusal names
    until none refuses, as convert does: the logic, the Statement (None when one refusal had
    no opt-out to add), each opt-out added, once, with the first line of the refusal it
    answers, and the first line of a refusal it had no opt-out for, or None."""
    return _with_opt_outs_needed(root, hive_read.logic())


def _with_opt_outs_needed(root: Path, logic: str
                          ) -> tuple[str, Statement | UncheckedStatement | None, dict[str, str],
                                     str | None]:
    """A logic cell's logic with each opt-out its refusals name added, as
    _logic_with_opt_outs gives it."""
    added: dict[str, str] = {}
    for _ in range(MOST_OPT_OUTS):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", UserWarning)
                built = run_logic(root, logic, f"{LOGIC_OF}converted")["converted"]()
                to_hive(built)
            return logic, built, added, None
        except (GuardRefused, LoadRefused, UserWarning) as refusal:
            with_opt_out = converting.with_opt_out(logic, str(refusal))
            if with_opt_out is None:
                return logic, None, added, _what_happened(str(refusal))
            logic, opt_out = with_opt_out
            # One table read three times takes the same opt-out three times: noted once.
            added.setdefault(opt_out, _what_happened(str(refusal)))
        # Logic the Toolbox then refuses: the table is still made, its logic to mend by hand.
        except (TypeError, ValueError) as refusal:
            return logic, None, added, _what_happened(str(refusal))
    return logic, None, added, "more refusals than a Conversion adds opt-outs for"


def _hive_compared(built: Statement | UncheckedStatement | None, text: str,
                   stopped: str | None) -> list[str]:
    """What compare_hive says of the Statement built and the Hive in dev, as scan.md lists it:
    its first line, then each line saying where the two differ, indented."""
    if stopped is not None:
        return [f"Stopped: a refusal it couldn't add an opt-out for, first line: {stopped}"]
    if not isinstance(built, Statement):
        return ["Not compared: the whole query stays Hive, as an Unchecked statement, so its "
                "Hive is the original's, as written."]
    verdict = repr(compare_hive(built, text)).splitlines()
    return [f"Its Hive and the original's: {verdict[0]}",
            *[f"  {line.strip()}" for line in verdict[1:] if line.strip()]]


def _write_table_reference(files: _BatchFiles, dev: str, columns: dict[str, str],
                           partitions: list[str], storage: dict[str, str],
                           guessed: tuple[str, ...],
                           proposed: tuple[list[str], ...] = (),
                           tag_is_quoted: dict[str, bool] | None = None,
                           tag_places: dict[str, str] | None = None,
                           decided: list[list[str]] | None = None) -> None:
    """Write a dev table's Table reference, each column whose type it could only guess marked
    as a Decision, TAGS, what each of its Script tags stands for, when it has any, and each
    block of lines `decided` gives, its kind, its seed limits and a workbook's Decisions
    (`_decision_blocks`), before its Aliases; then the Database modules, which the next
    table's logic imports it through."""
    stem = REFERENCE.stem(dev)
    text = table_reference_text(dev, columns, partitions, f"{REFERENCE.folder}.{stem}",
                                guessed=guessed, proposed=proposed, **storage)
    text = _with_location_placed(files.root, text, dev)
    blocks = []
    if tag_is_quoted:
        blocks.append(converting.tags_block(tag_is_quoted, tag_places))
    blocks += decided or []
    files.write_text(REFERENCE.shown(stem), _with_blocks_before_aliases(text, blocks))
    _write_databases(files.root)


def _with_blocks_before_aliases(text: str, blocks: list[list[str]]) -> str:
    """A Table reference's text with each block of lines `blocks` gives before its Aliases, in
    order, a blank line after each."""
    for block in blocks:
        at = text.index(ALIASES_HEADING)
        text = text[:at] + "\n".join(block) + "\n\n" + text[at:]
    return text


# What a location= line placed under its Database's location_root says beside it.
PLACED = "  # under its Database's location_root, in admin/databases.py"


def _with_location_placed(root: Path, text: str, table: str) -> str:
    """A Table reference's text, `table`'s, its location= placed in its own folder under its
    Database's location_root, <location_root>/<database>.db/<table>, when it has no location
    of its own and admin/databases.py gives its Database a root (Toolbox 8.5): else as it
    is."""
    folder = workflows.location_root(root, split_table_name(table)[0])
    found = re.search(r"^    location=None,.*$", text, flags=re.MULTILINE)
    if folder is None or found is None:
        return text
    placed = decisions.location_under(folder, table)
    line = f"    location={escaped_literal(placed)},{PLACED}"
    return text[:found.start()] + line + text[found.end():]


# A Table reference's location= line with no folder yet, as convert writes it.
_LOCATION_TO_FILL_IN = ('    location=None,  # TODO: its own folder, such as '
                        '"/data/your_team/mart_dev.db/this_table"')


def _with_location_for_its_new_name(root: Path, text: str, table: str,
                                    keep_answered: bool) -> str:
    """A Table reference's text written for `table`, a new name, its location= its own: one
    placed under its Database's location_root for the old name placed again, in its own folder
    under it, or left to fill in where there is no root; a location answered kept where
    `keep_answered`, as a table renamed keeps it, else written again as one placed is, as for
    a copy, which never shares another table's folder."""
    found = re.search(rf"^    location=.*{re.escape(PLACED) if keep_answered else ''}$", text,
                      flags=re.MULTILINE)
    if found is None:
        return text
    return _with_location_placed(
        root, text[:found.start()] + _LOCATION_TO_FILL_IN + text[found.end():], table)


def _register_table(root: Path, dev: str, folder: bool) -> None:
    """Register a dev table's Table reference, and its Table folder when it has one, unless
    they are listed already, as they are when the batch runs again."""
    registry = Registry(root)
    kinds = [REFERENCE, TABLE_FOLDER] if folder else [REFERENCE]
    new = [(kind, dev) for kind in kinds if not registry.listed(kind, dev)]
    registry.add(new, unchecked.now())


# What follows an opt-out's name in its checklist note: where it is.
OPT_OUT_NOTE_PLACE = ", in the logic cell"


def _checklist_notes(opt_outs: dict[str, str], hive_read: converting.ConvertedQuery,
                     stopped: str | None, proposed: tuple[list[str], ...]) -> list[str]:
    """What a converted table's checklist notes, which blocks nothing: each mark, with what
    the Toolbox refuses without it, each piece kept as Hive, a logic cell the Toolbox refused,
    which its create says why, and the Key it proposed."""
    notes = []
    for opt_out, refused in opt_outs.items():
        # An opt-out is written as FROM(job_runs, reads_all_partitions=True): its keyword last.
        keyword = opt_out.rsplit(", ", 1)[-1].removesuffix(")")
        notes.append(f"{opt_out}{OPT_OUT_NOTE_PLACE}, keeps what the original did, as its "
                     f"`# CONVERSION:` mark says until you delete it. Without {keyword} the "
                     f"Toolbox refuses the logic, saying: {refused.rstrip('.')}. If you want "
                     "to, change what made it needed, such as a WHERE on the partition "
                     "column, then take the opt-out off; the compare step checks the rows "
                     "either way.")
    if any(finding.kind == "unchecked" for finding in hive_read.findings):
        notes.append("Make each unchecked_ piece a Toolbox function where you can.")
    if stopped is not None:
        notes.append(f"Mend the logic cell, which the Toolbox refused: {stopped}")
    if proposed:
        notes.append(f"project.convert proposed its Key, ({', '.join(proposed[0])}), from its "
                     'query: if it is wrong, answer "key" in the decisions cell, such as '
                     '"key": ["a", "b"], or "key": None when no columns name one row.')
    return notes


# --- Step 3 takes out the needless many_matches=True (Toolbox 8.4, ticket 10) ---------------
# Step 1 builds each table's logic before step 3 writes the Keys, so a join on a table whose Key
# is still open takes many_matches=True, marked. Once a Key is written, the join may need it no
# more.

_MANY_MATCHES = "many_matches"


def _take_out_needless_many_matches(root: Path) -> list[str]:
    """Take each many_matches=True a Conversion added, with its `# CONVERSION:` mark, out of
    each Table folder's logic cell where its Repeated-rows Warning no longer fires, as once
    step 3 writes the Keys, and its note out of the table's checklist.md and batch.md: a line
    for each taken out. One whose Warning still fires stays, as do yours and every other
    mark."""
    lines = []
    for stem in TABLE_FOLDER.found(root):
        notebook = TABLE_FOLDER.path(root, stem) / f"{stem}.ipynb"
        found = _logic_cell_of(notebook)
        if found is None:
            continue
        number, logic = found
        if not converting.marked_opt_outs(logic, _MANY_MATCHES):
            continue
        table = TABLE_FOLDER.name_of(stem)
        logic, taken = _logic_without_needless_many_matches(root, table, logic)
        if not taken:
            continue
        write_cell_text(notebook, number, logic)
        # A note stays while a mark it notes is left, as when one table is joined twice.
        left = converting.marked_opt_outs(logic, _MANY_MATCHES)
        _take_out_notes(root, table, set(taken) - {opt_out for opt_out, _ in left})
        lines += [f"{table}: took {opt_out} out of {table_notebook(stem)}, with its "
                  "# CONVERSION: mark and its checklist note: with the Keys written, the join "
                  "no longer repeats rows." for opt_out in dict.fromkeys(taken)]
    return lines


def _logic_cell_of(notebook: Path) -> tuple[int, str] | None:
    """A Table notebook's logic cell: its number, counted from 1, every cell counted, and its
    text; None when the notebook isn't there, Jupyter couldn't open it, or it has no logic
    cell."""
    cells = None
    if notebook.is_file():
        cells = read_cells_if_readable(notebook)
    for number, (kind, text) in enumerate(cells or [], 1):
        if kind == "code" and text.strip().splitlines()[:1] == [LOGIC]:
            return number, text
    return None


def _logic_without_needless_many_matches(root: Path, table: str,
                                         logic: str) -> tuple[str, list[str]]:
    """A table's logic cell, each many_matches=True a Conversion added taken out, with its
    mark, where building it without shows no Repeated-rows Warning more than with it; and
    each taken out. Logic that doesn't build, as yours may not yet, is kept as it is."""
    warning_count = _repeated_rows_warning_count(root, table, logic)
    if warning_count is None:
        return logic, []
    taken: list[str] = []
    next_to_try = 0
    marked = converting.marked_opt_outs(logic, _MANY_MATCHES)
    while next_to_try < len(marked):
        opt_out, without = marked[next_to_try]
        if _repeated_rows_warning_count(root, table, without) == warning_count:
            logic = without
            taken.append(opt_out)
        else:
            next_to_try += 1  # it is still needed: the next one is tried
        marked = converting.marked_opt_outs(logic, _MANY_MATCHES)
    return logic, taken


def _repeated_rows_warning_count(root: Path, table: str, logic: str) -> int | None:
    """How many Repeated-rows Warnings building a converted table's preview() shows, the query
    its write() saves, which builds before its location= is answered; None when it doesn't
    build."""
    with warnings.catch_warnings(record=True) as shown:
        warnings.simplefilter("always")
        try:
            run_logic(root, logic, f"{LOGIC_OF}{table}")["preview"]()
        # Whatever stops it building, its logic is left as it is.
        except Exception:  # noqa: BLE001
            return None
    return len([each for each in shown if issubclass(each.category, RepeatedRowsWarning)])


def _take_out_notes(root: Path, table: str, opt_outs: set[str]) -> None:
    """Take each opt-out's note out of a converted table's checklist.md, and its line out of
    the batch.md that lists it under the table, its batch's or a finished one's."""
    checklist = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION / CHECKLIST
    if checklist.is_file():
        text = checklist.read_text(encoding="utf-8")
        notes = [note for note in _notes_of(text)
                 if note.split(OPT_OUT_NOTE_PLACE, 1)[0] not in opt_outs]
        checklist.write_text(_checklist_text(root, table, notes, _decisions_notebook_of(text)),
                             encoding="utf-8")
    mark_lines = {_batch_md_mark_line(opt_out) for opt_out in opt_outs}
    batch_lists = [*(root / BATCHES).glob(f"*/{BATCH_LIST}"),
                   *(root / BATCHES / FINISHED).glob(f"*/{BATCH_LIST}")]
    for batch_list in batch_lists:
        text = batch_list.read_text(encoding="utf-8")
        lines, entry = [], ""
        for line in text.split("\n"):
            if line.startswith("- "):
                entry = line
            # A table's entry names its copy in dev, after its original or first.
            is_the_tables = entry.startswith(f"- {table}, ") or f": {table}, " in entry
            if not (is_the_tables and line in mark_lines):
                lines.append(line)
        if "\n".join(lines) != text:
            batch_list.write_text("\n".join(lines), encoding="utf-8")


def _decisions_notebook(made_for: str = "") -> str:
    """The notebook whose decisions cell answers a batch's Decisions: the Workflow's that made
    it, new_table's for a table made from its query, else convert's."""
    workflow = made_for or "convert"
    return f"admin/workflows/{workflow}/{workflow}.ipynb"


def _decisions_notebook_of(checklist: str) -> str:
    """The notebook a checklist.md sends its Decisions to, as _checklist_text wrote it."""
    found = re.search(r"decisions cell of (admin/workflows/\w+/\w+\.ipynb)", checklist)
    return found.group(1) if found else _decisions_notebook()


def _checklist_text(root: Path, dev: str, notes: list[str], notebook: str) -> str:
    """A converted table's checklist.md, a view written again each time: its open Decisions,
    read from its Table reference, to answer in `notebook`'s decisions cell, then its
    notes."""
    reference = REFERENCE.shown(REFERENCE.stem(dev))
    still_open = decisions.open_decisions(workflows.file_text(root / reference), dev)
    lines = [f"{CHECKLIST_HEADING}{dev}", "",
             "Written again each time its Decisions are written: don't tick or edit it. Answer "
             f"each open Decision in the decisions cell of {notebook}.", "",
             "## Open Decisions", ""]
    lines += [f"- {decision.question()}, in {reference}" for decision in still_open]
    if not still_open:
        lines.append(f"None: each Decision in {reference} is made.")
    if notes:
        lines += ["", "## Notes, which block nothing", "", *[f"- {note}" for note in notes]]
    return "\n".join(lines) + "\n"


def _notes_of(checklist: str) -> list[str]:
    """The notes a checklist.md holds, to write it again with them."""
    if "## Notes" not in checklist:
        return []
    section = checklist.split("## Notes", 1)[1]
    return [line.removeprefix("- ") for line in section.split("\n") if line.startswith("- ")]


def _converted_table_cells(dev: str, batch: str, logic: str,
                           hive_read: converting.ConvertedQuery,
                           made_for: str) -> list[tuple[str, str]]:
    """The cells of a converted table's notebook: its text, the Project, its logic with
    create(), preview() and write(), trying it, its lineage, its Hive in a file beside it, its
    checks against the original, and its rows in the Reference sheet. `made_for` names the
    Workflow that made it, when convert's didn't."""
    return [
        ("markdown", converted_notebook_text(dev, batch, made_for)),
        ("code", "import pathlib\nimport sys\n"
         "sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))  # the Project: two up\n\n"
         "from sqlglot_composer import (compare_hive, compare_with_original, export_hive, "
         "export_lineage,\n                              project, run_query, show_hive)\n"
         f"from warehouse import connect, query\n{CONNECT_LINES}"),
        ("code", f"{LOGIC}\n{logic}"),
        ("code", "# Try it: its rows, then, once its Table reference has its location=, the "
         "Hive of\n# each step\nrun_query(preview(), query)\nshow_hive([create(), write()])"),
        ("code", "# Lineage: a new pair in lineage/, named by the time and this table\n"
         "export_lineage(write())"),
        ("code", f"# Its Hive: {table_stem(dev)}.hql beside this notebook, from the logic as "
         "last saved\nexport_hive()"),
        ("code", f"# Its Hive against the original's, as {CONVERSION}/{IN_DEV} holds it\n"
         f'ORIGINAL = pathlib.Path("{CONVERSION}/{IN_DEV}").read_text(encoding="utf-8")\n'
         "show_hive(preview())\nprint(compare_hive(preview(), ORIGINAL))"),
        ("code", _rows_compared(hive_read, made_for)),
        ("code", "# Its rows in the Reference sheet\n"
         f'project.refresh_reference_sheet("{dev}")'),
    ]


def converted_notebook_text(dev: str, batch: str, made_for: str) -> str:
    """A converted table's notebook's text cell: what made it, and where its Decisions are
    answered. `made_for` names the Workflow that made it, when convert's didn't."""
    if made_for == NEW_TABLE_WORKFLOW:
        made_by = ("project.new_table(..., queries=...), from its query in "
                   f"`{CONVERSION}/{STATEMENT}`")
    else:
        made_by = (f"the batch {batch}, with project.convert(...), from the statements in "
                   f"`{CONVERSION}/{STATEMENT}`, as its script wrote them")
    checklist = f"`{CONVERSION}/{CHECKLIST}`"
    return "\n".join([
        f"# {dev}", "",
        f"A Saved table made by {made_by}. Its logic cell builds the same query from the "
        "Toolbox's own functions, with `create()`, `preview()` and `write()`.", "",
        "## Terms", "",
        "- **Saved table**: a table in the warehouse that only your own code writes, its files "
        "in a folder of its own.",
        "- **Logic cell**: the code cell whose first line is `# logic`: the table's imports "
        "and functions alone.",
        "- **Decision**: one thing about this table that only you decide, such as its location "
        f"or its Key; {checklist} lists each one still open.",
        "- **Key**: the columns whose values name exactly one row of the table.",
        "- **Original**: the table the converted script writes, in the warehouse already, "
        "which this table copies, or, for a table made from a query, that query. "
        f"`{CONVERSION}/{IN_DEV}` holds the original's Hive, which the cells comparing it "
        "read.", "",
        "## Steps", "",
        "1. **Answer its Decisions.** Goal: each Decision made. Action: answer each open "
        f"Decision {checklist} lists in the decisions cell of "
        f"`{_decisions_notebook(made_for)}`. Done when {checklist} says None under Open "
        "Decisions, once that Workflow's next step writes your answers in; then step 2.",
        "2. **Run the cells.** Goal: its rows, its Hive and its lineage, tried. Action: run "
        "the code cells top to bottom. Done when each runs with no error.", "",
        "## Decision rules", "",
        "- If you still want to compare it with the original, keep the cells comparing them.",
        "- If you don't, delete those cells: they stay until you delete them.", "",
        "## Self-check", "",
        f"- {checklist} says None under Open Decisions.",
        "- Each code cell runs top to bottom with no error."])


def compare_ahead(made_for: str) -> str:
    """The lines a converted table's compare cell starts with, saying its Workflow's compare
    step compares the table once written. `made_for` names that Workflow, when not convert."""
    return (f"# The {made_for or 'convert'} Workflow's compare step, project.compare_batch, "
            "compares this table once\n# written. This compares its query with the "
            "original's first:\n")


def _rows_compared(hive_read: converting.ConvertedQuery, made_for: str) -> str:
    """The cell comparing a converted table's rows with the original's, commented until you
    choose the Partition to compare on. `made_for` names the Workflow that made it, when
    convert's didn't."""
    ahead = compare_ahead(made_for)
    given = [column for column in hive_read.partition_columns
             if column not in hive_read.static_partition]
    if given or not hive_read.static_partition:
        # The partition column to compare on: the first the query gives, or dt as an example.
        compared_on = "dt"
        if given:
            compared_on = given[0]
        return (ahead + "# Its rows against the original's, through your query, on one "
                "Partition:\n# print(compare_with_original(preview(), ORIGINAL, query=query, "
                f'partition={{"{compared_on}": "<a value>"}}))')
    return (ahead + "# Its rows against the original's, through your query. Its query gives no "
            "partition column,\n# as the original's PARTITION(...) names its value: check its "
            "WHERE keeps it small.\n# print(compare_with_original(preview(), ORIGINAL, "
            "query=query, reads_all_partitions=True))")


def _next_run_hive(statement: converting.BatchStatement,
                   ordered: list[converting.BatchStatement], names: dict[str, str],
                   database: str) -> str:
    """A write that leaves the state the next run reads, as its table's checklist and batch.md
    note it: its Hive in dev, as _hive_in_dev gives it, on one line, since a note isn't sent
    and batch.md gives each statement one line."""
    return " ".join(_hive_in_dev(statement, ordered, names, database).split())


def _next_run_notes(ordered: list[converting.BatchStatement], table: str,
                    names: dict[str, str], database: str) -> list[str]:
    """The checklist's note of each write of `table` its logic leaves out, as it only leaves
    the state the next run reads, with its Hive (Toolbox 8.11, ticket 02)."""
    return [f"The state the next run reads: {each.where()} writes this table again after the "
            "tables that read it. That write isn't part of its logic, which is the write those "
            "tables saw, and nothing runs it for you: each run writes this table from its "
            "logic alone. The original, your warehouse's table, holds what that later write "
            "left, so a compare with it shows differences you should expect. That write's "
            f"Hive: `{_next_run_hive(each, ordered, names, database)}`"
            for each in converting.writes_after_their_readers(ordered, table)]


def _write_first_reference(files: _BatchFiles, table: str, dev: str,
                           ordered: list[converting.BatchStatement],
                           first: converting.BatchStatement,
                           query: Callable[[str], pd.DataFrame] | None) -> None:
    """Write a dev table's Table reference before its query is converted, as one that reads
    itself needs: its CREATE's columns, else DESCRIBE of the original's, else the names its
    SELECT gives, each typed from the Table references of the tables it reads, "string" where
    none tells, until convert writes it again with the types its query tells. What was there
    before is kept, for files.take_back if the table then fails (Toolbox 8.11, ticket 07)."""
    columns, partitions = conversion_columns(files.root, table, ordered, first, None, query)
    if columns:
        files.keep_what_is_there(dev)
        _write_table_reference(files, dev, _untyped_as_string(columns), partitions,
                               converting.storage_from_create(table, ordered),
                               _guessed(columns))


def _proposed_keys(built: Statement | UncheckedStatement | None,
                   partitions: list[str]) -> tuple[list[str], ...]:
    """Each Key keys.py works out of a converted query, with each of the table's partition
    columns: a write into one Partition, PARTITION (dt='...'), holds dt to one value, which
    keys.py leaves out, but the table keeps every Partition's rows. None when it finds none, or
    the query stays Hive."""
    if not isinstance(built, Statement):
        return ()
    proposed = []
    for found in keys.statement_keys(built).found:
        if found.names:
            added = [column for column in partitions if column not in found.names]
            proposed.append([*found.names, *added])
    return tuple(proposed)


def proposed_keys_of_write(built: Statement | UncheckedStatement | None, partitions: list[str],
                           columns: list[str],
                           write: decisions.TableWrite | None,
                           newest: converting.NewestVersion | None = None
                           ) -> tuple[list[str], ...]:
    """Each Key proposed for a converted table: those _proposed_keys works out of its query,
    or, where its write is proposed a New-rows write, every column, `columns`, the one Key it
    is sure to keep, as it adds a row differing in any column from those the table holds
    (Toolbox 8.10, ticket 12); or, where it is proposed a Newest-version write, the Key its
    script kept one row for, `newest`'s, with its Partition columns (Toolbox 8.11, ticket
    03), as the write keeps one row for each of those in each Partition."""
    if write == decisions.TableWrite.NEW_ROWS:
        return (columns,)
    if newest is not None:
        return ([*newest.key, *(column for column in partitions if column not in newest.key)],)
    return _proposed_keys(built, partitions)


def _guessed(columns: dict[str, str]) -> tuple[str, ...]:
    """The columns whose type nothing told (""), each written "string" as a guess."""
    return tuple(column for column, kind in columns.items() if not kind)


def _untyped_as_string(columns: dict[str, str]) -> dict[str, str]:
    """A table's columns and types, "string" for each whose type nothing told ("")."""
    typed = {}
    for column, kind in columns.items():
        typed[column] = kind
        if kind == "":
            typed[column] = "string"
    return typed


def _write_reference_of_a_create_alone(files: _BatchFiles, table: str,
                                       ordered: list[converting.BatchStatement],
                                       names: dict[str, str]) -> None:
    """Write the Table reference of a table the batch creates and never writes, from its
    CREATE, and register it: it has no logic, so no Table folder."""
    create = converting.create_of(ordered, table)
    columns, partitions = converting.created_columns(create)
    _write_table_reference(files, names[table], columns, partitions,
                           converting.created_storage(create), guessed=())
    _register_table(files.root, names[table], folder=False)


def conversion_columns(root: Path, table: str, ordered: list[converting.BatchStatement],
                       first: converting.BatchStatement,
                       statement: Statement | UncheckedStatement | None,
                       query: Callable[[str], pd.DataFrame] | None,
                       reference_types: dict[str, dict[str, str]] | None = None
                       ) -> tuple[dict[str, str], list[str]]:
    """A batch table's columns and types, and its partition columns: its CREATE's when the
    batch has one; else its query's, each type the query doesn't tell taken from DESCRIBE of
    the original, through your query, and "" for each neither tells. A query kept whole as
    Hive tells its types from the Project's Table references."""
    create = converting.create_of(ordered, table)
    if create is not None:
        return converting.created_columns(create)
    columns: dict[str, str] = {}
    if isinstance(statement, Statement):
        for column, column_name in statement._outputs:
            columns[column_name] = column._type or ""
    else:
        # A Statement that didn't build, or one kept whole as Hive: the names its SELECT
        # gives, typed from the tables it reads.
        if reference_types is None:
            reference_types = _reference_types(root)
        columns = converting.typed_selected_columns(first, reference_types)
    partitions = converting.insert_partitions(first)
    for column in partitions:
        columns.setdefault(column, "")
    if query is not None and (not columns or "" in columns.values()):
        for column, kind in _described_columns(table, query).items():
            if columns.get(column, "") == "":
                columns[column] = kind
    return columns, partitions


def _write_batch_index(files: _BatchFiles, name: str, scripts: list[tuple[str, str]],
                       ordered: list[converting.BatchStatement], names: dict[str, str],
                       database: str, dev: str, made: list[str],
                       read_from: dict[str, str] | None) -> None:
    """Write batch.md: where each script is, each table, its copy in dev and its checklist,
    what each workbook's map names of no one table, then each statement, in the order they
    run, and what it became. A script read from a file is read where it is, which `read_from`
    gives by its file's name, never copied; Hive given as text, with no `read_from`, is kept
    in the batch's scripts/, as no file holds it, and so is each final of a workbook."""
    index = CONVERSION_FOLDER.shown(name)
    kept = [(script, text) for script, text in scripts if script not in (read_from or {})]
    kept += [(final.script, final.hive + ";\n") for final in files.workbooks.finals_kept()
             if final.to_fill_in]
    for script, text in kept:
        files.write_text(f"{index}{BATCH_SCRIPTS}/{script}", text)
    lines = [f"# Batch {name}", "",
             f"{_scripts_where(scripts, read_from or {}, files.workbooks)} Each table they "
             f"write is a Saved table in the Dev Database, {dev}; one they only create has its "
             "Table reference alone.", "", "## Tables", ""]
    _record_final_query_lines(files, ordered, names, database, made)
    for table in converting.tables_in_order(ordered):
        final = files.final_queries.get(names[table])
        if final is None:
            lines += _table_lines(files, table, ordered, names, made)
        else:
            lines += final[_final_query_form(files, names[table])][TABLES_LINES]
    for workbook in files.workbooks.workbooks:
        lines += _workbook_lines(workbook, index)
    for check in files.workbook_checks:
        lines += batch_md_lines(check)
    lines += ["", "## Each statement, in the order they run", ""]
    # Each write's part in its table's write: the first piece, a later one, or replaced.
    parts: dict[int, str] = {}
    for table, copy in names.items():
        if copy in made:
            logic_order = converting.without_next_run_writes(ordered, table)
            pieces = converting.pieces_of(converting.writes_to(logic_order, table))
            parts.update({id(each): _STACKED for each in pieces[1:]})
            parts[id(pieces[0])] = _FIRST
            parts.update({id(each): _NEXT_RUN
                          for each in converting.writes_after_their_readers(ordered, table)})
            for each in converting.writes_to(ordered, table):
                parts.setdefault(id(each), _REPLACED)
    lines += _statement_lines(files, ordered, names, database, parts)
    files.write_text(f"{index}{BATCH_LIST}", "\n".join(lines) + "\n")


def _statement_lines(files: _BatchFiles, ordered: list[converting.BatchStatement],
                     names: dict[str, str], database: str, parts: dict[int, str]) -> list[str]:
    """batch.md's line for each statement, in the order they run, saying what it became:
    `parts` gives each write's part in its table's write, by the write's id; a Final query's
    line is the one its form, made or left out, gives."""
    lines = []
    for number, each in enumerate(ordered, 1):
        if converting.is_final_query(each):
            copy = names[each.table]
            lines.append(files.final_queries[copy][_final_query_form(files, copy)][
                STATEMENT_LINE])
            continue
        result = _result_of(each, parts.get(id(each), ""), ordered, names, database)
        lines.append(f"{_statement_line_start(number, each)}{result}")
    return lines


def _statement_line_start(number: int, statement: converting.BatchStatement) -> str:
    """How batch.md's line for a statement starts, before what it became: its number in the
    order they run, where it is, and its first words."""
    return f"{number}. {statement.where()}, `{_first_words(statement.text)}`: "


# --- A Final query, made or left out (Toolbox 8.10, ticket 11) -------------------------------

# What a batch's record, written.json, keeps of each Final query's table, by its name in dev:
# batch.md's lines for it in each form, made and left out; and of each one its "keep" answer
# left out, where its Table folder and Table reference were moved, its place among the
# batch's tables, and whether the write step seeds it.
FINAL_QUERIES = "final_queries"
LEFT_OUT = "left_out"
MADE_FORM, LEFT_OUT_FORM = "made", "left_out"
TABLES_LINES, STATEMENT_LINE = "tables", "statement"
# What batch.md says of a Final query's table its "keep" answer left out.
LEFT_OUT_TEXT = 'left out, as "keep": False answers'


def _final_query_tables(ordered: list[converting.BatchStatement],
                        names: dict[str, str]) -> list[str]:
    """The name in dev of each table a Final query of the batch writes."""
    return [names[each.table] for each in ordered if converting.is_final_query(each)]


def _tables_to_make(ordered: list[converting.BatchStatement], names: dict[str, str],
                    left_out: dict[str, dict[str, object]]) -> list[str]:
    """Each table the batch writes, once, in the order of its first write, but each Final
    query's table a "keep" answer left out, which `left_out` names in dev."""
    finals = _final_query_tables(ordered, names)
    return [table for table in converting.tables_in_order(ordered)
            if not (names[table] in left_out and names[table] in finals)]


def _final_query_form(files: _BatchFiles, copy: str) -> str:
    """Which of a Final query's forms batch.md shows for its table `copy`: left out, where
    its "keep" answer left it out, or made."""
    if copy in files.left_out:
        return LEFT_OUT_FORM
    return MADE_FORM


def _record_final_query_lines(files: _BatchFiles, ordered: list[converting.BatchStatement],
                              names: dict[str, str], database: str, made: list[str]) -> None:
    """Keep in files.final_queries, for each Final query's table, batch.md's lines for it made
    and left out: its line under Tables, and its statement's, which a "keep" answer swaps in
    place. Where it is left out, its made form says it is made, as it is once that answer
    brings it back. One the record left out that no Final query makes now is forgotten."""
    finals = _final_query_tables(ordered, names)
    files.left_out = {table: left for table, left in files.left_out.items() if table in finals}
    for number, each in enumerate(ordered, 1):
        if not converting.is_final_query(each):
            continue
        copy = names[each.table]
        made_as = made
        if copy in files.left_out:
            made_as = [*made, copy]
        start = _statement_line_start(number, each)
        kept = _kept_hive(each, ordered, names, database)
        made_form = {TABLES_LINES: _table_lines(files, each.table, ordered, names, made_as),
                     STATEMENT_LINE: start + _write_result(each, _FIRST, ordered, names,
                                                           database)}
        left_out_form = {
            TABLES_LINES: [f"- {copy}, from its Final query: {LEFT_OUT_TEXT}, so its query is "
                           "kept as Hive below"],
            STATEMENT_LINE: f"{start}{LEFT_OUT_TEXT}: kept as Hive, an Unchecked statement: "
            f"{kept}"}
        files.final_queries[copy] = {MADE_FORM: made_form, LEFT_OUT_FORM: left_out_form}


def _left_out_report_lines(files: _BatchFiles) -> list[str]:
    """What convert's report says of each Final query's table a "keep" answer left out: that
    it stays out, and how to make it again."""
    if not files.left_out:
        return []
    left_out = list(files.left_out)
    each = singular_or_plural(len(left_out), "its", "each")
    return [f'Left out, as "keep": False answers in the decisions cell: {in_words(left_out)}; '
            f"batch.md lists {each} Final query as Hive. Answer \"keep\": True to make "
            f"{singular_or_plural(len(left_out), 'it', 'them')} again."]


def _final_query_batches(root: Path) -> dict[str, str]:
    """Each Final query's table, made or left out, by its name in dev, and the batch whose
    record keeps it."""
    found = {}
    for batch in _batch_names(root):
        for table in workflows.batch_record(root, batch).get(FINAL_QUERIES, {}):
            found[table] = batch
    return found


def _left_out_tables(root: Path) -> set[str]:
    """Each Final query's table a "keep" answer left out, as its batch's record says."""
    found = set()
    for batch in _batch_names(root):
        found.update(workflows.batch_record(root, batch).get(LEFT_OUT, {}))
    return found


def _keeps_and_other_answers(root: Path, answers: dict[str, dict[str, object]],
                             tables: list[str]
                             ) -> tuple[dict[str, object], dict[str, dict[str, object]],
                                        list[str]]:
    """A decisions cell's "keep" answers, by table; then its other answers, and `tables`,
    without each table a "keep" leaves out or left out already, which has no Table reference
    to write into."""
    keeps = {table: answer[decisions.KEEP] for table, answer in answers.items()
             if decisions.KEEP in answer}
    set_aside = _final_queries_set_aside(root, keeps)
    others = {}
    for table, answer in answers.items():
        if table not in set_aside:
            others[table] = {kind: given for kind, given in answer.items()
                             if kind != decisions.KEEP}
    return keeps, others, [table for table in tables if table not in set_aside]


def _final_queries_set_aside(root: Path, keeps: dict[str, object]) -> set[str]:
    """The tables whose answers, other than "keep", write_decisions sets aside: each a "keep"
    of `keeps` leaves out, and each left out already, which has no Table reference to write
    into until "keep": True makes it again."""
    leaving = {table for table, keep in keeps.items() if keep is False}
    return leaving | _left_out_tables(root)


def _unmatched_keeps(root: Path, keeps: dict[str, object]) -> list[str]:
    """A line naming each "keep" of `keeps` that can't be written: one for a table no Final
    query made, and one that is neither True nor False."""
    finals = _final_query_batches(root)
    problems = []
    for table, keep in keeps.items():
        if table not in finals:
            problems.append(f"{table}: keep: {table} is made by no Final query, so it can't be "
                            "left out: only the table of a script's Final query, its last "
                            "query, may be")
        elif not isinstance(keep, bool):
            problems.append(f"{table}: keep: give True or False, not {keep!r}")
    return problems


def _write_keeps(root: Path, keeps: dict[str, object]) -> tuple[list[str], list[str]]:
    """Write each "keep" of `keeps`, by its Final query's table: False leaves the table out,
    True makes again one left out, and either, as the table is already, changes nothing. The
    lines of the report saying each, and what the Admin log keeps of each change."""
    lines, logged = [], []
    finals, left_out_before = _final_query_batches(root), _left_out_tables(root)
    for table, keep in keeps.items():
        left_out = table in left_out_before
        if keep is False and left_out:
            lines.append(f"{table}: left out already, as \"keep\": False answers.")
        elif keep is False:
            lines.append(_leave_out_final_query(root, finals[table], table))
            logged.append(f"left out {table}, as \"keep\": False answers")
        elif left_out:
            lines.append(_make_final_query_again(root, finals[table], table))
            logged.append(f"made {table} again, as \"keep\": True answers")
    return lines, logged


def _leave_out_final_query(root: Path, batch: str, table: str) -> str:
    """Leave out a Final query's table, as "keep": False answers: its Table folder and Table
    reference moved to admin/removed/, as remove_table and remove_reference move them, its
    registry rows marked removed, its batch's record naming it among the left out, with
    where each went, and batch.md listing its Final query as Hive. The line saying so."""
    record = workflows.batch_record(root, batch)
    stem, now = table_stem(table), unchecked.now()
    listed = record.get("tables", [])
    left = {"at": len(listed), "seeded": table in record.get("seeded", [])}
    if table in listed:
        left["at"] = listed.index(table)
    registry = Registry(root)
    for kind in (TABLE_FOLDER, REFERENCE):
        if kind.path(root, stem).exists():
            left[kind.kind] = kind.archive(root, stem, now)
        registry.mark_removed(kind, table, now)
    record["tables"] = [each for each in listed if each != table]
    record["seeded"] = [each for each in record.get("seeded", []) if each != table]
    # An Original its "original" answer named comes back with the table.
    left["original"] = record.get("originals", {}).pop(table, None)
    record.setdefault(LEFT_OUT, {})[table] = left
    _swap_final_query_lines(root, batch, record, table, MADE_FORM, LEFT_OUT_FORM)
    workflows.write_batch_record(root, batch, record)
    _write_databases(root)
    moved = in_words([left[kind.kind] for kind in (TABLE_FOLDER, REFERENCE)
                      if kind.kind in left])
    return (f'Left out {table}, as "keep": False answers: moved its Table folder and Table '
            f"reference to {moved}, and batch.md lists its Final query as Hive. To make it "
            'again, answer "keep": True.')


def _make_final_query_again(root: Path, batch: str, table: str) -> str:
    """Make again a Final query's table "keep": False left out, as "keep": True answers: its
    Table folder and Table reference moved back from admin/removed/, its registry rows added,
    its batch's record listing it where it stood, and batch.md naming it again. Where either
    is gone from admin/removed/, it is no longer left out, so converting the batch again makes
    it. The line saying so."""
    record = workflows.batch_record(root, batch)
    left = record[LEFT_OUT].pop(table)
    if not record[LEFT_OUT]:
        del record[LEFT_OUT]
    stem = table_stem(table)
    kinds = (TABLE_FOLDER, REFERENCE)
    gone = [kind.label for kind in kinds
            if kind.kind not in left or not (root / left[kind.kind]).exists()]
    if gone:
        workflows.write_batch_record(root, batch, record)
        are = singular_or_plural(len(gone), "is", "are")
        return (f'{table}: "keep": True, but its {in_words(gone)} moved to admin/removed/ '
                f"{are} gone, so it can't be moved back: convert the batch {batch} again, "
                "with its Workflow's first step, to make it.")
    for kind in kinds:
        (root / left[kind.kind]).rename(kind.path(root, stem))
    Registry(root).add([(REFERENCE, table), (TABLE_FOLDER, table)], unchecked.now())
    listed = record.get("tables", [])
    listed.insert(min(left["at"], len(listed)), table)
    record["tables"] = listed
    if left["seeded"]:
        record["seeded"] = [*record.get("seeded", []), table]
    record.setdefault("originals", {})[table] = left.get("original")
    _swap_final_query_lines(root, batch, record, table, LEFT_OUT_FORM, MADE_FORM)
    workflows.write_batch_record(root, batch, record)
    _write_databases(root)
    return (f'Made again {table}, as "keep": True answers: moved its Table folder and Table '
            f"reference back, to {TABLE_FOLDER.shown(stem)} and {REFERENCE.shown(stem)}, and "
            "batch.md names it again.")


def _swap_final_query_lines(root: Path, batch: str, record: dict[str, object], table: str,
                            shown: str, to_show: str) -> None:
    """Write batch.md again with a Final query's table in the form `to_show`, made or left
    out, in place of the form `shown`, as `record`, its batch's, keeps both; and the record's
    hash of batch.md with it, where batch.md was still as the batch wrote it, so converting
    again writes it afresh."""
    index = workflows.batch_record_path(root, batch).parent / BATCH_LIST
    before, after = record[FINAL_QUERIES][table][shown], record[FINAL_QUERIES][table][to_show]
    text = index.read_text(encoding="utf-8")
    swapped = text.replace("\n".join(before[TABLES_LINES]) + "\n",
                           "\n".join(after[TABLES_LINES]) + "\n", 1)
    swapped = swapped.replace(before[STATEMENT_LINE] + "\n", after[STATEMENT_LINE] + "\n", 1)
    index.write_text(swapped, encoding="utf-8")
    files = record.get("files", {})
    relative = index.relative_to(root).as_posix()
    if files.get(relative) == _hash(text.encode("utf-8")):
        files[relative] = _hash(swapped.encode("utf-8"))


def _unmatched_original(table: str, answer: dict[str, object],
                        finals: dict[str, str]) -> list[str]:
    """A line naming one table's "original" answer where it can't be written (Toolbox 8.10,
    ticket 13): for a table no Final query of `finals` made, or one that names no table."""
    if decisions.ORIGINAL not in answer:
        return []
    original = answer[decisions.ORIGINAL]
    if table not in finals:
        return [f"{table}: original: {table} is made by no Final query, and only a Final "
                "query's table takes an Original you name: any other table is compared with "
                "the table its statement writes, or, for a query alone, with its query's rows, "
                'so take "original" out of its answer']
    if original is not None and not is_a_table_name(original):
        return [f"{table}: original: give the table its Final query's rows are stored in, "
                f"written as database.table, such as ops.job_history, or None, not "
                f"{original!r}"]
    return []


def _originals_and_other_answers(
        answers: dict[str, dict[str, object]],
) -> tuple[dict[str, str | None], dict[str, dict[str, object]]]:
    """A decisions cell's "original" answers, by table, and its other answers without them,
    which are written into the Table references."""
    originals = {table: answer[decisions.ORIGINAL] for table, answer in answers.items()
                 if decisions.ORIGINAL in answer}
    others = {}
    for table, answer in answers.items():
        others[table] = {kind: given for kind, given in answer.items()
                         if kind != decisions.ORIGINAL}
    return originals, others


def _unmatched_partition(root: Path, table: str, answer: dict[str, object],
                         finals: dict[str, str], gives: list[str], text: str,
                         query: Callable[[str], pd.DataFrame] | None) -> list[str]:
    """A line naming one table's "partition" answer where it can't be written (Toolbox 8.10,
    ticket 15): for a table no Final query of `finals` made; one that is neither a column's
    name, a list of them, None, nor "proposed"; "proposed" where nothing is, nor an Original
    answered beside it, which _partitions_to_write checks once its proposal is worked out
    (ticket 20); and each of _partition_columns_problems'."""
    if decisions.PARTITION not in answer:
        return []
    said = f"{table}: {decisions.PARTITION}"
    if table not in finals:
        return [f"{said}: {table} is made by no Final query, and only a Final query's table "
                "takes a Partition you pick: any other table keeps the Partitions its Table "
                "reference's partitioned_by= names"]
    picked = answer[decisions.PARTITION]
    if picked == decisions.ACCEPT_PROPOSED:
        if (decisions.is_partition_proposed(text)
                or _is_accepting_the_originals_proposal(answer, text)):
            return []
        return [f'{said}: "{decisions.ACCEPT_PROPOSED}" accepts a Partition proposed from its '
                'Original, and none is proposed for it: answer the column to partition it on, '
                'such as "dt"']
    columns = _partition_answered(picked)
    if columns is None:
        return [f'{said}: give the column to partition it on, such as "dt", a list of them in '
                f'order, such as ["region", "dt"], None for no Partition, or '
                f'"{decisions.ACCEPT_PROPOSED}" to accept the one proposed, not {picked!r}']
    return _partition_columns_problems(root, table, columns, gives, text, query)


def _partition_columns_problems(root: Path, table: str, columns: list[str], gives: list[str],
                                text: str, query: Callable[[str], pd.DataFrame] | None
                                ) -> list[str]:
    """Why a Final query's table can't be partitioned by `columns`, a line each: a column its
    Final query doesn't give, `gives` holding those it does; one named twice; every column; or
    a Partition other than its own, `text`'s, while it is created in dev."""
    said = f"{table}: {decisions.PARTITION}"
    missing = [column for column in columns if column not in gives]
    if missing:
        return [f"{said}: its Final query gives no column {in_words(missing)}: it gives "
                f"{in_words(gives)}. To partition it on another, such as a date from a table "
                "it joins, add it to the SELECT in its Table notebook's logic and to "
                "columns={...} in its Table reference first"]
    if len(set(columns)) < len(columns):
        return [f"{said}: name each column once, not {columns!r}"]
    if len(columns) == len(gives):
        return [f"{said}: {in_words(columns)} are every column its Final query gives, and a "
                "table needs at least one column that isn't a partition column"]
    if (columns != decisions.partition_columns(text)
            and _is_created_in_dev(root, table, query)):
        return [f"{said}: {table} is created in dev already, and Hive can't partition a table "
                "again in place: drop it with admin.drop_table first, then answer "
                '"partition" again, and the step that creates it creates it partitioned']
    return []


def _is_created_in_dev(root: Path, table: str,
                       query: Callable[[str], pd.DataFrame] | None) -> bool:
    """Whether a dev table is created, as admin/sent.csv records its create, and, given your
    query, as its DESCRIBE still finds it there: admin/sent.csv keeps the create of a table
    dropped since."""
    if not workflows.was_sent(root, "create", table):
        return False
    if query is None:
        return True
    try:
        describe.describe_table(table, query, "project.write_decisions(...)")
    # A table the warehouse can't describe is no table to partition again.
    except Exception:  # noqa: BLE001
        return False
    return True


def _partition_answered(answer: object) -> list[str] | None:
    """The partition columns a "partition" answer picks, in order: a column's name alone, or
    each of a list's; none for None; None for an answer that is none of these."""
    if answer is None:
        return []
    if isinstance(answer, str) and answer:
        return [answer]
    if (isinstance(answer, list) and answer
            and all(isinstance(column, str) and column for column in answer)):
        return list(answer)
    return None


def _is_accepting_the_originals_proposal(answer: dict[str, object], text: str) -> bool:
    """Whether one table's answer, its Table reference's text being `text`, accepts the
    Partition its "original" answered beside it proposes (Toolbox 8.10, ticket 20):
    "partition": "proposed" where nothing is proposed yet, with an Original named in the same
    answer, as if "original" were written in first."""
    return (answer.get(decisions.PARTITION) == decisions.ACCEPT_PROPOSED
            and not decisions.is_partition_proposed(text)
            and answer.get(decisions.ORIGINAL) is not None)


def _partitions_and_other_answers(
        root: Path, answers: dict[str, dict[str, object]],
) -> tuple[dict[str, list[str]], list[str], dict[str, dict[str, object]]]:
    """A decisions cell's "partition" answers, by table, each the partition columns it picks,
    checked already, "proposed" the ones proposed in its Table reference; each table whose
    "proposed" accepts the Partition its Original, answered beside it, proposes
    (_is_accepting_the_originals_proposal); and its other answers without them."""
    partitions = {}
    tables_accepting = []
    others = {}
    for table, answer in answers.items():
        picked = answer.get(decisions.PARTITION)
        if picked == decisions.ACCEPT_PROPOSED:
            text = REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8")
            if _is_accepting_the_originals_proposal(answer, text):
                tables_accepting.append(table)
            else:
                partitions[table] = decisions.partition_columns(text)
        elif decisions.PARTITION in answer:
            partitions[table] = _partition_answered(picked) or []
        others[table] = {kind: given for kind, given in answer.items()
                         if kind != decisions.PARTITION}
    return partitions, tables_accepting, others


def _write_partitions(root: Path, partitions: dict[str, tuple[list[str], str]]
                      ) -> tuple[list[str], list[str]]:
    """Write each Partition of `partitions`, by its Final query's table, its partition columns
    and, for one proposed, why, into the table's Table reference: partitioned_by=, and each
    partition column moved last in its columns, so its write() fills each Partition from its
    rows (Toolbox 8.10, ticket 15); the lines of the report saying each, and what the Admin log
    keeps of each change."""
    lines, logged = [], []
    for table, (columns, why) in partitions.items():
        path = REFERENCE.path(root, table_stem(table))
        shown = REFERENCE.shown(table_stem(table))
        text = path.read_text(encoding="utf-8")
        written = decisions.with_partition(text, columns, why)
        if written == text:
            continue
        path.write_text(written, encoding="utf-8")
        logged.append(f"wrote {table}'s Partition into {shown}")
        lines.append(_partition_written_line(table, columns, why, shown))
    return lines, logged


def _partition_written_line(table: str, columns: list[str], why: str, shown: str) -> str:
    """What write_decisions says of a Final query's table whose Partition it wrote."""
    said = f"{table}: {decisions.PARTITION}"
    if not columns and why:
        return f"{said}: its proposed Partition taken out of {shown}, as {why}."
    if not columns:
        return f"{said}: None: it has no Partition now, in {shown}."
    if why:
        return (f"{said}: proposed {in_words(columns)} in {shown}, as {why}: answer "
                '"partition" to change it, or None for none.')
    return (f"{said}: {in_words(columns)}, written into {shown}: "
            f"partitioned_by={escaped_literal(columns)}, {in_words(columns)} moved last in its "
            "columns, where Hive keeps a partition column, so its write() fills each Partition "
            "from its rows.")


def _partitions_to_write(call: str, root: Path, originals: dict[str, str | None],
                         partitions: dict[str, list[str]], tables_accepting: list[str],
                         query: Callable[[str], pd.DataFrame] | None
                         ) -> dict[str, tuple[list[str], str]]:
    """Each Partition write_decisions writes, by its Final query's table, its partition columns
    and, for one proposed or taken away, why (Toolbox 8.10, ticket 15): each "partition"
    answer of `partitions`, and each proposed from, or taken away with, an Original `originals`
    answers, accepted as if typed for each table of `tables_accepting`, whose "partition" of
    "proposed" accepts it (ticket 20). Each Original its table can't have is refused first,
    before anything is written: one whose DESCRIBE, through your query, fails, and one whose
    columns differ from the Final query's, in the order they are in once its Partition is
    written, naming each difference; an Original named before is checked so too where only
    "partition" is answered; and a "proposed" of `tables_accepting` where the Original proposes
    none, saying why."""
    to_write = {table: (columns, "") for table, columns in partitions.items()}
    for table, original in originals.items():
        if original is None and table not in partitions:
            to_write.update(_partition_proposed(root, table, None, [], query))
    named = _originals_to_check(root, originals, partitions)
    if not named:
        return to_write
    need_warehouse_call(call, "query", query, 'It reads the DESCRIBE of each Original an '
                        '"original" answer names, to check it holds its Final query\'s '
                        "columns.")
    problems = []
    for table, original in named.items():
        try:
            described = describe.describe_table(original, query, call)
        # What the warehouse says of a table it can't describe is the refusal's to name.
        except Exception as error:  # noqa: BLE001
            problems.append(f"{table}: original: DESCRIBE {original} failed: "
                            f"{_what_happened(str(error))}")
            continue
        if table in tables_accepting:
            accepted, refused = _proposal_accepted(root, table, original,
                                                   described.partitioned_by, query)
            to_write.update(accepted)
            problems += refused
        elif table not in partitions:
            to_write.update(_partition_proposed(root, table, original,
                                                described.partitioned_by, query))
        if table in to_write:
            partitioned = to_write[table][0]
        else:
            partitioned = decisions.partition_columns(
                REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8"))
        problems += [f"{table}: original: {difference}"
                     for difference in _columns_differing(root, table, original,
                                                          described.columns, partitioned)]
    if problems:
        _refuse_originals(call, problems)
    return to_write


def _originals_to_check(root: Path, originals: dict[str, str | None],
                        partitions: dict[str, list[str]]) -> dict[str, str]:
    """Each Original to check by its DESCRIBE, by its Final query's table: each `originals`
    names, and the one named before of each table only `partitions` answers, whose order its
    new Partition may change."""
    named = {table: original for table, original in originals.items() if original is not None}
    for table in partitions:
        if table not in originals and _recorded_original(root, table) is not None:
            named[table] = _recorded_original(root, table)
    return named


def _partition_proposed(root: Path, table: str, original: str | None, columns: list[str],
                        query: Callable[[str], pd.DataFrame] | None
                        ) -> dict[str, tuple[list[str], str]]:
    """The Partition proposed for a Final query's table from its Original, `original`, which is
    partitioned by `columns`, by the table, with why (Toolbox 8.10, ticket 15): those columns,
    in the Original's order, where the Final query gives each and one more; or none, taking a
    proposal made before away, where the Original names none so, or there is no Original now.
    Nothing where its Partition was answered, or the table is created in dev already, which
    Hive can't partition again in place."""
    text = REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8")
    proposed = decisions.is_partition_proposed(text)
    if ((decisions.partition_columns(text) and not proposed)
            or _is_created_in_dev(root, table, query)):
        return {}
    gives = _columns_given(root, table)
    lowered = [column.lower() for column in columns]
    if _is_proposable(lowered, gives):
        return {table: (lowered, f"{original}, its Original, is partitioned by "
                                 f"{in_words(lowered)}")}
    if not proposed:
        return {}
    if original is None:
        return {table: ([], "it has no Original now")}
    return {table: ([], f"{original}, its Original, {_partition_not_given(lowered, gives)}")}


def _columns_given(root: Path, table: str) -> list[str]:
    """The columns a Final query's table gives, as its Table reference lists them, lowered, as
    an Original's partition columns are compared with them."""
    return [column.lower() for column in _reference_types(root)[table]]


def _is_proposable(columns: list[str], gives: list[str]) -> bool:
    """Whether an Original's partition columns, `columns`, can be proposed as the Partition of
    a Final query's table that gives `gives`: it gives each, and one more."""
    return bool(columns) and set(columns) <= set(gives) and len(columns) < len(gives)


def _proposal_accepted(root: Path, table: str, original: str, columns: list[str],
                       query: Callable[[str], pd.DataFrame] | None
                       ) -> tuple[dict[str, tuple[list[str], str]], list[str]]:
    """The Partition an Original answered beside "partition": "proposed" proposes for a Final
    query's table, accepted as if typed, by the table (Toolbox 8.10, ticket 20), `original`
    being partitioned by `columns`; or, where it proposes none, the line refusing it, saying
    why: the Original gives none the table can take, its Partition is answered already, or it
    is created in dev, which Hive can't partition again in place."""
    said = (f'{table}: {decisions.PARTITION}: "{decisions.ACCEPT_PROPOSED}" accepts the '
            "Partition proposed from its Original, and")
    fix = 'answer the column to partition it on, such as "dt", or leave "partition" out'
    if _is_created_in_dev(root, table, query):
        return {}, [f"{said} {table} is created in dev already, so none is proposed: Hive "
                    "can't partition a table again in place: drop it with admin.drop_table "
                    'first, then answer "partition" again']
    text = REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8")
    if decisions.partition_columns(text):
        return {}, [f"{said} none is proposed, as its Partition, "
                    f"{in_words(decisions.partition_columns(text))}, is answered already, and "
                    'an answer is kept over any proposal: leave "partition" out to keep it']
    gives = _columns_given(root, table)
    lowered = [column.lower() for column in columns]
    if _is_proposable(lowered, gives):
        return {table: (lowered, "")}, []
    return {}, [f"{said} {original}, its Original, {_partition_not_given(lowered, gives)}: "
                f"{fix}"]


def _partition_not_given(columns: list[str], gives: list[str]) -> str:
    """Why an Original partitioned by `columns` proposes no Partition for a Final query's
    table that gives `gives`: it has none; it is partitioned only by columns the query doesn't
    give, or by one or more of those too; or by every column the query gives, which would leave
    the table none that isn't a partition column."""
    if not columns:
        return "has no Partition"
    missing = [column for column in columns if column not in gives]
    if len(missing) == len(columns):
        return "is partitioned only by columns its Final query doesn't give"
    if missing:
        return f"is partitioned by {in_words(missing)} too, which its Final query doesn't give"
    return "is partitioned by every column its Final query gives"


def _refuse_originals(call: str, problems: list[str]) -> NoReturn:
    """Refuse the Originals a decisions cell names, each of `problems` a line."""
    refuse(
        what=f"{call} wrote nothing: {counted(len(problems), 'problem')} with an Original the "
        "decisions cell names, or one named before whose table's Partition it answers:\n"
        + "\n".join(f"  {problem}" for problem in problems),
        why="A Final query's Original is the table its rows are stored in outside its script: "
        "its Seed copies every column of it by place, and the compare step reads it beside the "
        "table, so it must exist, and hold the Final query's columns, in the same order.",
        fix='Check the name, by sending DESCRIBE with it yourself, and answer "original" with '
        'the table that stores the Final query\'s rows; or leave "original" out, and the table '
        'is compared with its query. Where only the order differs, answer "partition" with the '
        "Partition the Original has, or None where it has none.",
        error=ValueError,
    )


def _columns_differing(root: Path, table: str, original: str, described: dict[str, str],
                       partitioned: list[str]) -> list[str]:
    """Each way the columns of `original`, as its DESCRIBE gives them, differ from those of
    the Final query's table `table`: a column one has and the other lacks, a type of another
    family, as bigint and string are, and, with the same columns, another order, theirs read
    with the table's partition columns, `partitioned`, last, as its Table reference holds them
    once its Partition is written. A column whose type was guessed, which is open still, is no
    difference."""
    text = REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8")
    types = {column.lower(): kind for column, kind in _reference_types(root)[table].items()}
    order = [column for column in types if column not in partitioned] + partitioned
    ours = {column: types[column] for column in order}
    theirs = {column.lower(): kind for column, kind in described.items()}
    lacked = [column for column in ours if column not in theirs]
    added = [column for column in theirs if column not in ours]
    differences = []
    if lacked:
        differences.append(f"{original} lacks {in_words(lacked)}, which its Final query gives")
    if added:
        differences.append(f"{original} has {in_words(added)}, which its Final query doesn't "
                           "give")
    # A column written "string" as a guess, an open Decision its "types" answer decides.
    guessed = {decision.subject.lower() for decision in decisions.open_decisions(
        text, table, (decisions.GUESSED_TYPE,))}
    for column, kind in ours.items():
        if (column in theirs and column not in guessed
                and _types_differ(kind, theirs[column])):
            differences.append(f"{column} is {kind} in its Final query and {theirs[column]} in "
                               f"{original}")
    if not lacked and not added and list(ours) != list(theirs):
        differences.append(f"{original} holds them in another order: {', '.join(theirs)}, "
                           f"where its Final query gives {', '.join(ours)}, and its Seed "
                           "copies each column by its place")
    return differences


def _types_differ(ours: str, theirs: str) -> bool:
    """Whether two Hive types differ for a Seed's copy: by family, as bigint and string do, or,
    where neither has one, as array<string> hasn't, by name."""
    if type_family(ours) is None and type_family(theirs) is None:
        return ours.strip().lower() != theirs.strip().lower()
    return type_family(ours) != type_family(theirs)


def _write_originals(root: Path, originals: dict[str, str | None]
                     ) -> tuple[list[str], list[str]]:
    """Write each "original" of `originals`, by its Final query's table, into its batch's
    record, where the Seed and the compare step read every Original; the lines of the report
    saying each, and what the Admin log keeps of each change. Its SEED's proposal is written
    again after (_write_each_seed_proposed_again)."""
    finals = _final_query_batches(root)
    lines, logged = [], []
    for table, original in originals.items():
        record = workflows.batch_record(root, finals[table])
        recorded = workflows.batch_record_path(root, finals[table]).relative_to(root)
        if record.get("originals", {}).get(table) == original:
            lines.append(f"{table}: original: {original}, as {recorded.as_posix()} records it "
                         "already.")
            continue
        record.setdefault("originals", {})[table] = original
        workflows.write_batch_record(root, finals[table], record)
        lines.append(_original_answered_line(table, original))
        logged.append(f"recorded {original} as the Original of {table} in "
                      f"{recorded.as_posix()}")
    return lines, logged


def _original_answered_line(table: str, original: str | None) -> str:
    """What write_decisions says of a Final query's table whose "original" answer it wrote."""
    if original is None:
        return (f"{table}: original: None: it has no Original now, so the compare step "
                "compares it with its query.")
    return (f"{table}: original: {original} is its Original now: the write step's Seed copies "
            f"it while {table} holds no rows, and the compare step compares {table} with it.")


def _recorded_original(root: Path, table: str) -> str | None:
    """The Original a Final query's table's batch records for it, named by an "original"
    answer (ticket 13), or None."""
    batch = _final_query_batches(root)[table]
    return workflows.batch_record(root, batch).get("originals", {}).get(table)


def _write_each_seed_proposed_again(root: Path, tables: list[str],
                                    query: Callable[[str], pd.DataFrame] | None) -> list[str]:
    """Write again the SEED line of each Final query's table of `tables`, whose Original or
    Partition an answer changed, where it isn't answered (Toolbox 8.10, tickets 13 and 15):
    proposed from its Partition as ticket 05 proposes one, {"months": 1} where a partition
    column of its Original, or, with none, of a table its write reads, holds dates, read
    through your query; with no Partition, its Original copied whole, or, with none, one month
    of its own write. The lines saying each. An answered SEED is kept."""
    lines = []
    for table in dict.fromkeys(tables):
        lines += _write_seed_proposed_again(root, table, _recorded_original(root, table),
                                            query)
    return lines


def _write_seed_proposed_again(root: Path, table: str, original: str | None,
                               query: Callable[[str], pd.DataFrame] | None) -> list[str]:
    """Write again one Final query's table's SEED line, as _write_each_seed_proposed_again
    says,
    where it is a proposal made, or open with nothing proposed; the line saying so."""
    path = REFERENCE.path(root, table_stem(table))
    text = path.read_text(encoding="utf-8")
    line = decisions.seed_line(text)
    if line is None:
        return []
    found = decisions.SEED_LINE.match(line)
    # An answered SEED has no comment; "TODO: proposed" is an older proposal, open, kept.
    if found is None or found["what"] is None or "TODO: proposed" in line:
        return []
    partitions = decisions.partition_columns(text)
    sources = []
    if original is not None:
        sources = [original]
    elif partitions:
        sources = _tables_read_by_logic(root, table)
    limits, why = seeding.proposed_seed(query, sources, partitions, original is not None)
    proposed = decisions.seed_block(limits, why)[-1]
    if proposed == line:
        return []
    path.write_text(text.replace(line, proposed, 1), encoding="utf-8")
    return [f"{table}: seed: proposed again in {REFERENCE.shown(table_stem(table))}, since "
            f"its \"original\" or \"partition\" answer changed: {proposed}"]


def _tables_read_by_logic(root: Path, name: str) -> list[str]:
    """Each table a Saved table's logic's preview() reads, by its name; none where its logic
    doesn't build."""
    call = "project.write_decisions(...)"
    try:
        # Its preview() said each warning already: building it says none again.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            namespace = _logic_namespace(root, name, table_notebook(table_stem(name)), call)
            preview = _preview_of(namespace, name, call)
    # What stops its logic is the logic's to mend, as its notebook's cells say.
    except (GuardRefused, LoadRefused, ValueError, TypeError):
        return []
    return [table._name for table in tables_read_by(preview)]


def _scripts_where(scripts: list[tuple[str, str]], read_from: dict[str, str],
                   workbooks: BatchWorkbooks) -> str:
    """batch.md's sentence saying where each script is: each read from a file where it is,
    or each given as text kept in scripts/; and each workbook read where it is, each of its
    finals no script stands for kept as its Hive in scripts/."""
    finals = {final.script for final in workbooks.finals_converted()}
    files = [script for script, _ in scripts if script not in finals]
    if not workbooks.workbooks and read_from:
        return (f"{counted(len(files), 'script')}, each read where it is: "
                f"{in_words([read_from[script] for script in files])}.")
    if not workbooks.workbooks:
        return (f"{counted(len(files), 'script')}, kept as given in {BATCH_SCRIPTS}/: "
                f"{in_words(files)}.")
    parts = []
    if files:
        parts.append(f"{counted(len(files), 'script')}, each read where it is: "
                     f"{in_words([read_from[script] for script in files])}")
    for workbook in workbooks.workbooks:
        kept = workbooks.finals_kept(workbook)
        finals_kept = singular_or_plural(len(kept), "its final",
                                         f"each of its {len(kept)} finals")
        parts.append(f"{read_from[workbook.file]}, a workbook read where it is, {finals_kept} "
                     f"kept as its Hive in {BATCH_SCRIPTS}/: "
                     f"{in_words([each.script for each in kept]) or 'none'}")
    return "; ".join(parts) + "."


def _workbook_lines(workbook: ConvertedWorkbook, index: str) -> list[str]:
    """batch.md's lines for a workbook: each final not converted, with why, and each line of
    its map about no one table, such as a chart left alone or a pivot refused."""
    lines = [f"- {final.final}, not converted, its Hive kept in {index}{BATCH_SCRIPTS}/"
             f"{final.script}: {workbook_conversion.not_converted_text(final)}."
             for final in workbook.finals if final.to_fill_in]
    lines += [f"- {note}" for note in workbook.notes]
    if not lines:
        return []
    return ["", f"## The workbook {workbook.file}", "", *lines]


def _table_lines(files: _BatchFiles, table: str, ordered: list[converting.BatchStatement],
                 names: dict[str, str], made: list[str]) -> list[str]:
    """batch.md's lines for one table: its copy in dev and what was made of it, then each
    `# CONVERSION:` mark its checklist notes."""
    copy = names[table]
    stem = TABLE_FOLDER.stem(copy)
    made_as = (f"{TABLE_FOLDER.shown(stem)}, its checklist {TABLE_FOLDER.shown(stem)}"
               f"{CONVERSION}/{CHECKLIST}")
    if not converting.writes_to(ordered, table):
        made_as = f"its Table reference alone, {REFERENCE.shown(REFERENCE.stem(copy))}"
    elif copy not in made:
        made_as = "not made: convert's report says why"
    notes = [_batch_md_mark_line(opt_out) for opt_out in files.marks.get(copy, [])]
    writes = converting.writes_to(ordered, table)
    if writes and all(each.kind == converting.QUERY for each in writes):
        # Its query names no table to write: the name it was given is only the batch's.
        return [f"- {copy}, from its query: {made_as}", *notes]
    return [f"- {table}: {copy}, {made_as}", *notes]


def _batch_md_mark_line(opt_out: str) -> str:
    """batch.md's line for a `# CONVERSION:` mark, under its table's: the opt-out added, such
    as JOIN(t, many_matches=True)."""
    return f"  - # CONVERSION: {opt_out}, a note on its checklist"


def _batch_report(name: str, scripts: list[tuple[str, str]],
                  statements: list[converting.BatchStatement], made: list[str],
                  created_only: list[str], added: list[str], skipped: list[str],
                  files: _BatchFiles, dev: str) -> list[str]:
    """What convert says of a batch: what it read, the Saved tables it made in dev, the Table
    references it added, what it kept of yours, what it skipped and why, what each
    workbook's Workbook check found (ticket 09), and last, what is next."""
    tables_listed = "."
    if made:
        tables_listed = f": {in_words(made)}."
    lines = [f"Converted {name}: {_scripts_counted(scripts, files.workbooks)}, "
             f"{counted(len(statements), 'statement')}, into "
             f"{counted(len(made), 'Saved table')} in {dev}{tables_listed}"]
    if created_only:
        lines.append("A Table reference alone, since the scripts create it and never write "
                     f"it: {in_words(created_only)}.")
    if added:
        lines.append(f"Added Table references, from DESCRIBE: {in_words(added)}.")
        lines += files.proposals
    lines += _your_files_kept_lines(files)
    if skipped:
        lines.append("Skipped, each with why: " + "; ".join(skipped) + ".")
    lines += _left_out_report_lines(files)
    lines.append(f"{CONVERSION_FOLDER.shown(name)}{BATCH_LIST} lists each statement, in the "
                 "order they run, and what it became.")
    lines += _workbook_check_lines(files.workbook_checks)
    still_open = workflows.open_decisions_of(files.root, made, workflows.DEV_DECISIONS)
    proposed = [table for table in made if decisions.proposed_key(
        workflows.file_text(workflows.reference_path(files.root, table))) is not None]
    if files.made_for:
        # A batch another Workflow made, as new_table makes a table from its query: its own.
        lines.append("Next: answer its open Decisions in the decisions cell of "
                     f"{_decisions_notebook(files.made_for)}, then run its next steps."
                     + _paste_text(still_open, _decisions_notebook(files.made_for), proposed))
        return lines
    if skipped and not made and not created_only:
        lines.append("Next: mend what the Skipped line above says of each table, such as a "
                     "table the batch reads whose DESCRIBE failed, then convert the batch "
                     f'again: run "{workflows.RUN_UP_TO_DECISIONS}" in '
                     "admin/workflows/convert/convert.ipynb again, which converts again a "
                     "batch that wrote none of its tables.")
        return lines
    lines.append("Next: answer each table's open Decisions in the decisions cell of "
                 "admin/workflows/convert/convert.ipynb, then run its next steps: write the "
                 "answers in, create each table in dev, write each, each History table's Seed "
                 "first, and compare each with its original."
                 + _paste_text(still_open, f"admin/workflows/convert/convert.ipynb, {name}",
                               proposed))
    return lines


def _scripts_counted(scripts: list[tuple[str, str]], workbooks: BatchWorkbooks) -> str:
    """What convert's report says it read: "2 scripts", or, with a workbook, "1 script and 3
    finals of runs.xlsx", each final a script of the batch."""
    converted = workbooks.finals_converted()
    parts = []
    files = len(scripts) - len(converted)
    if files or not workbooks.workbooks:
        parts.append(counted(files, "script"))
    for workbook in workbooks.workbooks:
        finals = [final for final in converted if final.workbook == workbook.file]
        parts.append(f"{counted(len(finals), 'final')} of {workbook.file}")
    return in_words(parts)


def _scan_report_text(name: str, lines: list[str]) -> str:
    """A Conversion's scan.md: a heading, then each line as an item of a list, and an indented
    line as an item under the one before."""
    return f"# Conversion {name}\n\n" + "\n".join(_scan_items(lines)) + "\n"


def _scan_items(lines: list[str]) -> list[str]:
    """Each line of a scan as an item of scan.md's list, an indented line as an item under the
    one before."""
    items = []
    for line in lines:
        if line.startswith("  "):
            items.append(f"  - {line.strip()}")
        else:
            items.append(f"- {line}")
    return items


def batch_tables(name: str, seeded: bool = False) -> list[str]:
    """The Saved tables a batch made in your Dev Database, in the order they run.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> databases = Path("admin/databases.py")  # only to stand in for filling in DEV
    >>> _ = databases.write_text(databases.read_text().replace('"<DEV_DATABASE>"',
    ...                                                        '"mart_dev"'))
    >>> _ = project.convert("spare",
    ...                     "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'",
    ...                     query=query, database="ops")
    >>> project.batch_tables("spare")
    ['mart_dev.spare']

    It reads the batch's record, admin/workflows/convert/<name>/written.json, which convert
    writes, or admin/workflows/convert/finished/<name>/written.json once compare_batch has
    finished the batch, so the convert Workflow's notebook writes them with
    project.run_tables(tables=project.batch_tables(NAME), execute=execute). With seeded=True,
    it gives only those that read themselves, which the Workflow seeds first. It refuses a
    name no batch has.
    """
    call = project_action_call("batch_tables", name)
    kept = json.loads((_batch_index(_project_root(call), name, call) / BATCH_RECORD).read_text(
        encoding="utf-8"))
    if seeded:
        return list(kept.get("seeded", []))
    return list(kept["tables"])


def _batch_index(root: Path, name: str, call: str) -> Path:
    """A batch's folder: admin/workflows/convert/<name>/, or finished/<name>/ in it once the
    compare step compared every table; refused when neither holds its record."""
    record = workflows.batch_record_path(root, name)
    if record is not None:
        return record.parent
    refuse(
        what=f"{call}: no batch is named {name}: there is no "
        f"{CONVERSION_FOLDER.shown(name)}{BATCH_RECORD}, nor one in "
        f"admin/workflows/convert/{FINISHED}/.",
        why="It reads the tables a batch made from the record convert writes.",
        fix="Check the name: the batches are in admin/workflows/convert/, each named as "
        "project.convert(...) named it.",
        error=FileNotFoundError,
    )


def compare_batch(name: str, *, query: Callable[[str], pd.DataFrame] | None = None,
                  tables: str | list[str] | None = None,
                  partitions: list[dict[str, object]] | None = None,
                  **removed: object) -> ProjectReport:
    """Compare each Saved table a batch made in dev with the table it copies.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> databases = Path("admin/databases.py")  # only to stand in for filling in DEV
    >>> _ = databases.write_text(databases.read_text().replace('"<DEV_DATABASE>"',
    ...                                                        '"mart_dev"'))
    >>> _ = project.convert("spare",
    ...                     "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'",
    ...                     query=query, database="ops")
    >>> print(project.compare_batch("spare", query=query))
    mart_dev.spare: failed, couldn't compare: The Example database couldn't run this Hive: it
    has no table mart_dev.spare.
    The batch is finished, though not every table passed: mart_dev.spare failed its compare.
    That stops nothing: promote promotes each all the same, naming it, as promoting is your
    call: read its conversion/compare.md first. Finished: moved admin/workflows/convert/spare/
    to admin/workflows/convert/finished/spare/, and project.check() names it done.

    The Example database holds no Dev Database, so mart_dev.spare isn't there to read: at
    work, once the convert Workflow has written it, its rows are compared with the query's,
    and its tables/mart_dev__spare/conversion/compare.md says whether they are the same, as in:

        # mart_dev.spare against its query, in conversion/statement.hql

        Below, the Statement is mart_dev.spare's rows, and the original its query's.

        ## Every row

        Passed: every row: it has no Partitions.
        Compared at 2026-10-31 09:30:00.

        The Statement and the original give the same rows: 4 rows each.

    A table with a Key, such as one project.convert proposed, has its Key checked on the same
    rows once they match, a line of its own below: a Key they repeat fails it, naming each key
    that repeats. It is the convert Workflow's last step. It compares the tables once written,
    not their queries: each dev table's rows with the rows of the table it copies, its original,
    through your query, as compare_with_original compares them. A table partitioned by a column,
    such as dt, is compared on the latest Partition both hold, of the Partitions Hive's SHOW
    PARTITIONS lists for each, such as dt=2026-09-24; then on each Partition partitions= lists,
    such as [{"dt": "2026-09-23"}], that it is partitioned by, each value as SHOW PARTITIONS
    lists it, with no quotes of its own. Left out, or [], the latest alone is compared. When the
    two hold no Partition in common, or not one you listed, that compare fails, naming what
    each holds: write the dev copy for a Partition the original holds, or list one both hold. A
    table with no Partitions is compared on every row, and a Partition listed that it isn't
    partitioned by is named as left out. A query alone, which convert made a Saved table named
    for the batch, or for its file in a batch of several scripts, has no original table: its
    rows are compared with the query's, kept in its conversion/statement.hql, filled in first
    as the dev table read it (Toolbox 8.10): each Script tag with its answer in the table's
    TAGS, a Run value's function with the value it gave when the table was last written, never
    called again, and each Hivevar with the value its notebook's session_settings() sets.
    Where one isn't known, such as a tag no answer fills or a Hivevar only your program sets,
    the query isn't sent: its result is "not compared", saying why. A partitions= is
    refused when it isn't a list, when a Partition in it isn't a dict, when a value is in quotes
    of its own, as '2026-09-23' (SHOW PARTITIONS lists dt=2026-09-23), or when a Partition names
    no column any of the tables is partitioned by. Toolbox 8.5 replaced 8.4's partition=, one
    Partition, compared in place of the latest: it is refused, naming the partitions= to pass.

    Each result is written in the table's conversion/compare.md, under a heading naming the
    Partition it compared, such as ## dt = '2026-09-24', or ## Every row: a compare of another
    Partition adds its own beside the others, one of the same Partition replaces its result,
    and one after the table was written again drops each from before. The table has passed
    when every result it keeps passed. Each holds the rows that differ, at
    most 5 from each, as compare_with_original gives them, where the Statement is the dev
    table's rows. A result that failed comes first, then one not compared, then each that
    passed, under a warning in plain words at the top: a fail of a table whose Script tags you
    answered adds that the original's last run may have used other values for them.
    `tables` names which, by their names in dev, such as
    mart_dev.weekly_events_ops_reports, one or a list; left out, each the batch made. Once
    every one has a result, whether it passed, failed or wasn't compared, the batch's folder
    moves to admin/workflows/convert/finished/<name>/: no result stops you, since promoting is
    your call, and the report, check and promote name each table that didn't pass. Check
    names the batch done; batch_tables still reads it, and compare_batch run on it again,
    as the convert notebook's step 6 does with another Partition in PARTITIONS, compares
    again, says the batch was finished, and moves nothing. project.remove_conversion(name)
    archives a finished batch, which frees its name. It never needs your execute: it only reads.
    """
    frame = callers_frame()
    call = project_action_call("compare_batch", name)
    _refuse_partition_given(call, removed)
    refuse_removed_arguments(call, removed, compare_batch)
    root = _project_root(call)
    need_warehouse_call(call, "query", query, "It reads the rows of each table and its "
                        "original, and their Partitions, through your query.")
    index = _batch_index(root, name, call)
    originals = json.loads((index / BATCH_RECORD).read_text(encoding="utf-8")).get(
        "originals", {})
    chosen = _tables_compared(call, tables, originals)
    read = {dev: _table_in(root, dev) for dev in chosen}
    listed = _partitions_to_compare(call, partitions, read)
    said = {dev: _compare_lines(root, read[dev], originals[dev], query, listed)
            for dev in chosen}
    lines = []
    # Each table that failed first, then each not compared, then each that passed.
    results = {dev: workflows.compare_result(root, dev) for dev in chosen}
    for dev in sorted(chosen, key=lambda dev: _RESULT_RANKS[results[dev]]):
        lines += said[dev]
    written = [f"wrote tables/{table_stem(dev)}/{CONVERSION}/{COMPARED}" for dev in chosen]
    not_passed = _not_passed(root, list(originals))
    if index.parent.name == FINISHED:
        finished_line = (f"The batch was finished already, in admin/workflows/convert/"
                         f"{FINISHED}/{name}/: it stays there.")
        if not_passed:
            finished_line += (f" Not every table passed: {in_words(not_passed)}. "
                              f"{_STOPS_NOTHING}")
        lines.append(finished_line)
    # A result stops nothing, a fail or a compare not sent among them (Toolbox 8.10).
    elif originals and all(
            workflows.compare_result(root, dev) is not None for dev in originals):
        finished = root / BATCHES / FINISHED / name
        finished.parent.mkdir(parents=True, exist_ok=True)
        moved = _finish_batch(root, index, finished)
        written.append(moved)
        finished_line = (f"Every table the batch wrote passed, so it is finished: {moved}, "
                         "and project.check() names it done.")
        if not_passed:
            finished_line = (f"The batch is finished, though not every table passed: "
                             f"{in_words(not_passed)}. {_STOPS_NOTHING} Finished: {moved}, and "
                             "project.check() names it done.")
        lines.append(finished_line)
    _log(root, call, chosen, written, frame)
    return ProjectReport(lines)


def _finish_batch(root: Path, index: Path, finished: Path) -> str:
    """Move a batch's folder, `index`, to `finished`: what moved where, as compare_batch's
    report and the Admin log say it."""
    index.rename(finished)
    return (f"moved {CONVERSION_FOLDER.shown(index.name)} to admin/workflows/convert/"
            f"{FINISHED}/{index.name}/")


# What compare_batch says of a table that didn't pass.
_STOPS_NOTHING = ("That stops nothing: promote promotes each all the same, naming it, as "
                  "promoting is your call: read its conversion/compare.md first.")
# Where compare_batch's report puts a table, by what workflows.compare_result says of it.
_RESULT_RANKS = {workflows.RESULT_FAILED: 0, workflows.RESULT_NOT_COMPARED: 1,
                 workflows.RESULT_PASSED: 2, None: 2}


def _not_passed(root: Path, tables: list[str]) -> list[str]:
    """Each of a batch's dev tables, `tables`, whose compare didn't pass, with what it didn't
    do, such as "mart_dev.weekly failed its compare"."""
    said = {dev: _compare_shortfall(root, dev) for dev in tables}
    return [f"{dev} {shortfall}" for dev, shortfall in said.items() if shortfall]


def _compare_shortfall(root: Path, dev: str) -> str:
    """What a converted dev table's compare didn't do, said after its name: "failed its
    compare", "wasn't compared", or "wasn't compared since it was last written"; "" when it
    passed, or when no Conversion made the table."""
    folder = TABLE_FOLDER.path(root, table_stem(dev)) / CONVERSION
    result = workflows.compare_result(root, dev)
    if not folder.is_dir() or result == workflows.RESULT_PASSED:
        return ""
    if result == workflows.RESULT_FAILED:
        return "failed its compare"
    if result is None and (folder / COMPARED).is_file():
        return "wasn't compared since it was last written"
    return "wasn't compared"


def _tables_compared(call: str, tables: str | list[str] | None,
                     originals: dict[str, str | None]) -> list[str]:
    """The tables a compare_batch call compares: those `tables` names, or each the batch
    wrote; one it didn't write is refused."""
    if tables is None:
        return list(originals)
    if isinstance(tables, str):
        tables = [tables]
    unknown = [table for table in tables if table not in originals]
    if unknown:
        refuse(
            what=f"{call} was given {in_words(unknown)}, which the batch didn't write.",
            why="It compares the tables a batch wrote in dev with their originals.",
            fix=f"Name one of {in_words(list(originals))}, or leave tables= out for each.",
            error=ValueError,
        )
    return list(tables)


# The answers that rewrite a table's write() as well as its Table reference: "write", and
# "version", a Newest-version write's Version column (Toolbox 8.11, ticket 03).
_ANSWERS_OF_THE_WRITE = frozenset({decisions.ANSWERS[decisions.TABLE_WRITE],
                                   decisions.ANSWERS[decisions.TABLE_VERSION]})


def write_decisions(answers: dict[str, dict[str, object]],
                    tables: str | list[str] | None = None, *,
                    query: Callable[[str], pd.DataFrame] | None = None) -> ProjectReport:
    """Write each answer of a decisions cell into its table's Table reference.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = project.add_references("ops.team_notes", query=query)
    >>> print(project.write_decisions({"ops.team_notes": {"key": None}}))
    Wrote 1 answer into references/ops__team_notes.py.
    ops.team_notes: 1 TODO line left in references/ops__team_notes.py, which waits on
    nothing: fill it in when you like.
      line 1: ops.team_notes - TODO: say in one line what one row is.
    Each Decision of ops.team_notes is made.

    A Decision is one line of a table's Table reference only you can fill in, open while it
    holds a TODO: or a <...>: its location=, the folder its files go in; its key=, the
    columns whose values name one row, or None when none do; each column a Conversion wrote
    "string" because nothing told it the type; and each Script tag's line in TAGS, the value
    a <PARM="NAME"/> in the scripts stands for, open while it holds the tag itself. A TODO:
    on any other line, such as the docstring's first line or does_not_add_up=, is no
    Decision: it waits on nothing, as the one above does. A "key" of "proposed" accepts the
    Key the Toolbox proposed for the table, marked # proposed on its key= line, written as if
    typed; a table with no proposal is given no Key by it. A Key written into a Table
    reference whose first line project.add_references proposed proposes that line again from
    it. `answers` is the decisions cell,
    DECISIONS, of a Workflow's notebook: by table, a dict holding "location", "key", "types"
    or "tags", such as {"mart_dev.weekly_ops": {"location": "/data/team/mart_dev.db/weekly",
    "key": ["job_id"], "types": {"fails": "bigint"}, "tags": {"PERIOD_END":
    "'2026-10-31'"}}}. Each answer is written into the open line it answers. A tag's answer
    is the Hive the program put where the tag stood, a bare tag's with the value's own quotes,
    or a Run value's function, imported in the decisions cell from a file of your Project's,
    which is written into TAGS with its import; answering it again writes the new value over
    the old. An answer left <FILL IN>, as
    check() prints it to paste, is no answer: nothing is written for it, and the report names
    it. Any other Decision made already,
    as yours is once you change its line, is kept, and an answer that differs from it is
    named; so is a type for a column the table has whose type the Toolbox didn't guess. A
    converted table's conversion/checklist.md, which lists its open Decisions, is written
    again. Once a Key is written, each many_matches=True a Conversion added to a join, marked
    `# CONVERSION:`, is taken out, with its mark and its checklist note, wherever the join
    no longer repeats rows without it, and the report names each one; one still needed stays.
    Its Workflow's next step names each Decision still open.

    A table made from an Excel workbook may have three more. "name" answers its NAME, the
    name proposed for it: "proposed" keeps it; a name of your own, such as "runs_by_job",
    renames the table, its Table folder and its Table reference, and its Total Row's table,
    if it has one, with it, before it is created in dev. "sources" answers its SOURCES, the
    database table proposed for each Table or cells of the workbook it reads, from its name,
    such as {"ops.table1": "ops.job_runs"}, each a table by its name, in any database:
    "proposed" keeps it; its logic reads the table given then, with any opt-out it now needs.
    A table given that has no Table reference gets one first, written from its DESCRIBE
    through your `query`, as the references Workflow writes one, its Key proposed for you to
    accept: the report names each file it added. One whose DESCRIBE fails is refused, naming
    it, and no answer is written.
    "pivot_filters" answers its PIVOT_FILTERS, what the PivotTable it was made from leaves
    out, each Pivot filter by its field, such as {"status": "fold"}: "keep" keeps the filter
    as converted; "fold" makes its column part of what one row is; "batch" partitions the
    table on its column, each write inserting the slice of one value, a Script tag answered
    under "tags", such as with a Run value; and "tables" makes a table per value,
    <table>_<value>, as its checklist says how many. Each rewrites the table's logic, its
    Table reference and its conversion/ Hive from the Hive it was converted from, so answering
    again changes it back, before it is created in dev.

    Each table convert or new_table writes has a kind (Toolbox 8.10), its KIND line: a Rebuilt
    table, which each write replaces whole, or a History table, which each write adds rows to
    or replaces some of, such as one day's Partition, keeping the rest. "kind" answers it:
    "rebuilt", "history", or "proposed", which accepts the kind proposed from its write; a
    write that fills its Partitions from its rows' own values, PARTITION (dt), has none
    proposed. Answering again changes it.

    A History table convert or new_table writes has a write too, its WRITE line:
    how each write adds its rows. "write" answers it: "append", every row it gives;
    "replace_partition", replacing each Partition its rows land in; "new_rows", a New-rows
    write, adding only the rows the table doesn't hold yet, a row identical to one it holds,
    NULLs matching NULLs, left out; "newest_version", a Newest-version write (Toolbox 8.11),
    keeping for each Key and Partition only the row with the highest Version column, which
    "version" names beside it, such as {"write": "newest_version", "version": "version_n"},
    a tie going to the new row; or "proposed", which accepts the one proposed from its write.
    "version" is written into the table's VERSION line, added after its WRITE, and taken out
    again by any other write answered later; answered alone, it changes the column of a
    Newest-version write already answered or proposed, and "proposed" accepts the one convert
    proposed. A Version column of text, which Hive orders letter by letter, so '10' comes
    before '9', is written, and the report says so. The answer is written into the table's
    write() too, as INSERT_INTO(...), INSERT_OVERWRITE(...), INSERT_INTO(...,
    only_new_rows=True) or INSERT_OVERWRITE(..., newest_version=<table>.<version>), and the
    report says so; a write() that doesn't call one of them once for the table is left to
    change by hand, and the report says what to write. "append" and "replace_partition" save
    every row the table's logic gives, so each is refused where the Toolbox can't see that no
    row comes twice, by its Key, saying to answer "new_rows". A Rebuilt table has no write to
    decide.

    A table convert made from a script's Final query, its last query, may be left out
    (Toolbox 8.10): "keep": False moves its Table folder and Table reference to
    admin/removed/, takes it off project.batch_tables, and batch.md lists its query as Hive
    again; converting the batch again leaves it out still. "keep": True makes it again, moving
    both back. A table with no "keep" answer is kept: it is no open Decision. While a table is
    left out, its other answers in the cell are set aside, not written: run the convert
    notebook's step that writes the answers once with "keep": True, which makes the table
    again, then once more, which writes them.

    A Final query's rows are stored outside its script, in a table no statement of the script
    names, so its table has no Original until you name one: "original":
    "ops.job_history" names the table they are stored in, read through your query by its
    DESCRIBE, which must hold the Final query's columns, in the same order, each a number,
    text or date where the Final query's is, as bigint and int both are numbers. It is written
    into its batch's record, admin/workflows/convert/<name>/written.json, where every Original
    is: the write step's Seed copies it, while the table holds no rows, in place of running
    its write as of each past day, and the compare step compares the table with it, not with
    its query. A SEED still as proposed is proposed again, as its Original is copied whole.
    Answering again changes it; "original": None takes it away, so the table is compared with
    its query again. With no answer, none is named: it blocks nothing.

    "columns" names each column a converted table's Hive gives no name of its own, by its key
    in COLUMN_NAMES, in its Table reference, the name Hive gives it: _c0, _c1 and so on by its
    place in its SELECT, or the _c name of the column it reads: {"_c1":
    "total_mins"}, or "proposed" to keep the name proposed, which convert proposed from the
    function and the column it reads, such as sum_duration_mins, or, for a table it writes, from
    that table's column at its place. Once every one of a table's is answered, the names are
    written everywhere convert wrote: its conversion/in_dev.hql, its notebook's logic, written
    again from it, its Table reference, its scan.md, and each other table of its batch reading
    it; COLUMN_NAMES is taken out, and the names kept in its batch's record, written.json, where
    the compare step pairs each with its own _c0, _c1 and so on in the query it is compared
    with.

    A Final query's table has no Partition, as a query names none, so its New-rows write reads
    the whole table each time, and the write warns. "partition": "dt", or a list of columns in
    order, such as ["region", "dt"], partitions it. Any column the Final query gives may be one,
    as its Table reference lists them, including one you add to its logic's SELECT and to its
    Table reference's columns. Its Table reference gains partitioned_by=, each partition column
    moved last in its columns, as Hive lists a partition column after the others, so its
    write() fills each Partition from its rows and the Warning goes; its SEED, where it isn't
    answered, is proposed again from the Partition, as convert proposes one, {"months": 1}
    where a partition column of its Original, or else of a table its write reads, holds dates,
    whatever its name. An "original" partitioned by columns the Final query gives proposes
    them, in its order, made and marked # proposed, as a Key proposed from a query is; the
    order check reads the table's columns as the Partition leaves them, so a dt-partitioned
    Original, which lists dt last, matches. An answered Partition is kept over any proposal;
    "partition": "proposed" accepts one, as if typed. It accepts the one an "original" in the
    same answer proposes too; where that Original proposes none, it is refused, saying why.
    With an Original, pick the
    Partition it has, or none where it has none: another moves the columns out of its order,
    which is refused. Answering again changes it; "partition": None takes it away, the
    columns left as they are, a partition column still last. With no answer and no
    partitioned Original, the table stays as it is: it blocks nothing. Hive can't partition a
    table again in place, so the answer is refused once the table is created in dev. Only a
    Final query's table has a "partition" answer: any other History table's Partition comes
    from its script, as its INSERT's PARTITION (...) names it, or, for one new_table made, from
    partitioned_by= in its Table reference, as you write it.

    Nothing is written if any answer matches no Decision: a table with no Table reference, a
    kind other than location, key, types, columns, tags, name, sources, pivot_filters, kind,
    write, version, seed, keep, original and partition, a "columns" key naming no column of its
    COLUMN_NAMES, a name that isn't a plain lowercase one, one another column beside it has, or
    any "columns" once the table is created in dev, a "keep" for a table no Final query made or
    one that is neither True nor False, an "original" for a table no Final query made, one that
    is no table's name, one whose DESCRIBE fails, or one whose columns differ from the Final
    query's, each difference named, a "partition" for a table no Final query made, one that is
    no column's name, list of them, None or "proposed", "proposed" where nothing is, a column
    the Final query doesn't give, naming those it does, a column twice, every column, or, while
    the table is created in dev, a Partition other than the one it has, a "types", "tags",
    "sources", "pivot_filters" or "seed" that isn't a dict, a seed limit on a column that isn't
    a partition column, a column the table doesn't have, a tag its TAGS doesn't hold, a name it
    can't take, as one another table has, or once it is created in dev, a Pivot filter it
    doesn't have or an answer its Hive can't take, as "tables" for a value filter, a "kind" for
    a table with no KIND line, one that is no kind, or "proposed" where none was, or a "write"
    for a Rebuilt table or one with no WRITE line, one that is no write, "proposed" where none
    was, "replace_partition" for a table with no Partition, even once the "partition" or
    "original" in the same answer is written in, "append" or "replace_partition" for rows that
    may come twice, or "newest_version" for a table with no Key, with no Version column answered
    beside it or proposed, or under "all_tables", as each table names its own, or a "version"
    for a table whose write isn't "newest_version", one that is no column of the table,
    "proposed" where none was, or a column whose type Hive can't order, an array, a map or a
    struct. The refusal names each one, and the name it may have meant, as in "ops.job_runs:
    'keys' is no kind of answer; ...; did you mean key?".

    DECISIONS["all_tables"] answers for every table the Workflow's notebook names, which
    `tables` gives, as each Workflow's step cell does: project.batch_tables(NAME) in convert's
    notebook, project.promoted_tables(TABLES) in promote's, and TABLES in the others. It takes
    "tags", each written into each table that holds it, "seed", the limits of the seed's
    copy, "kind", written into each table with a KIND line, "proposed" accepting each
    one's proposal and leaving open each with none, and "write", written into each table
    with a WRITE line, a History table's, "proposed" accepting each one's. It loads first,
    and a table's own answer overwrites it, kind by kind and, for tags, tag by tag:
    {"all_tables": {"tags": {"PERIOD_END": "'2026-10-31'"}},
    "mart_dev.weekly_ops": {"tags": {"PERIOD_END": "'2026-10-25'"}}}. Its "key" takes only
    "proposed", which accepts each table's proposed Key; a table's own "key" wins, and a table
    with no proposal keeps its Key open, named in the report. The report says which tables each
    of its answers was written into. Any other Key, and a type, which is each table's own, is
    refused under all_tables, naming the tables to answer it for; so is a tag no table of
    `tables` holds, and all_tables with no `tables`. So is "location_root", 8.4's folder every
    table's own went under: since 8.5 it is a Database setting, in admin/databases.py, which
    places each table with no location of its own as it is written.
    """
    frame = callers_frame()
    call = "project.write_decisions(...)"
    root = _project_root(call)
    # A refusal partway, as a "sources" answer's DESCRIBE failing once "keep" has moved files,
    # puts every file back (Toolbox 8.11, ticket 07).
    with put_back_if_refused(root):
        return _write_decisions(call, root, answers, tables, query, frame)


def _write_decisions(call: str, root: Path, answers: dict[str, dict[str, object]],
                     tables: str | list[str] | None,
                     query: Callable[[str], pd.DataFrame] | None,
                     frame: FrameType) -> ProjectReport:
    """write_decisions(...) in the Project at `root`, as its docstring says: `frame` is its
    caller's, for the Admin log."""
    keeps, originals, partitions, answers, tables = _answers_checked(call, root, answers,
                                                                     tables, query)
    lines, keeps_logged = _write_keeps(root, keeps)
    lines += _add_references_for(call, root, _sources_given(answers), query, frame)
    named = [table for table in answers if table != decisions.ALL_TABLES]
    if decisions.ALL_TABLES in answers:
        named = list(dict.fromkeys([*tables, *named]))
    files = []
    before, written = {}, {}
    renamed: dict[str, str] = {}
    filters_answered: list[str] = []
    keys_written = False
    for table in named:
        stem = table_stem(table)
        path = REFERENCE.path(root, stem)
        before[table] = path.read_text(encoding="utf-8")
        answer = decisions.table_answer(answers, table, before[table])
        answer = decisions.seed_answer(answers, table, before[table], answer)
        answered = decisions.answered_text(before[table], answer, REFERENCE.shown(stem))
        written[table] = answered.written
        keys_written = keys_written or decisions.ANSWERS[decisions.KEY] in answered.written
        if answered.written:
            path.write_text(answered.text, encoding="utf-8")
            files.append(f"wrote {REFERENCE.shown(stem)}")
            lines.append(f"Wrote {counted(len(answered.written), 'answer')} into "
                         f"{REFERENCE.shown(stem)}.")
            lines += _point_sources_answered(root, table, before[table], answered.text)
            if _has_named_every_column(table, answered):
                lines += _write_columns_named(root, table, answered.text)
            renamed.update(_name_answered_change(table, before[table], answered.text))
            if _ANSWERS_OF_THE_WRITE & set(answered.written):
                lines += _write_answered_into_logic(root, table, answered.text)
            if (decisions.pivot_filter_answers(before[table])
                    != decisions.pivot_filter_answers(answered.text)):
                filters_answered.append(table)
        # A table its Pivot filters' answers write again says what is open once they have.
        lines += _answered_lines(root, table, answer, answered,
                                 says_open=table not in filters_answered)
    lines += _rename_and_write_pivot_filters(root, renamed, filters_answered)
    lines += _all_tables_report_lines(answers, before, written)
    if keys_written:
        lines += _take_out_needless_many_matches(root)
    partition_lines, partitions_logged = _write_partitions(root, partitions)
    originals_lines, originals_logged = _write_originals(root, originals)
    lines += [*partition_lines, *originals_lines,
              *_write_each_seed_proposed_again(root, [*partitions, *originals], query)]
    _log(root, call, [*named, *keeps, *originals, *partitions],
         [*files, *keeps_logged, *partitions_logged, *originals_logged], frame)
    return ProjectReport(lines or ["Wrote no answer: the decisions cell answers no table."])


def _answers_checked(call: str, root: Path, answers: dict[str, dict[str, object]],
                     tables: str | list[str] | None,
                     query: Callable[[str], pd.DataFrame] | None
                     ) -> tuple[dict[str, object], dict[str, str | None],
                                dict[str, tuple[list[str], str]],
                                dict[str, dict[str, object]], list[str]]:
    """A decisions cell, checked before write_decisions writes anything, each refusal in turn:
    its "keep" answers, by table; its "original" answers, each Original's DESCRIBE read
    through your query; each Partition to write, a "partition" answer's or one proposed from
    an Original (_partitions_to_write); its other answers; and the tables `tables` names. Each
    table a "keep" leaves out, or left out already, is set aside from the last two."""
    _refuse_answers_not_by_table(call, answers)
    if isinstance(tables, str):
        tables = [tables]
    _refuse_all_tables_with_no_tables(call, answers, tables)
    keeps, answers, tables = _keeps_and_other_answers(root, answers, tables or [])
    _refuse_answers_matching_nothing(call, root, answers, tables, keeps, query)
    # Partitions first, as a "partition" of "proposed" reads the "original" beside it.
    partitions, tables_accepting, others = _partitions_and_other_answers(root, answers)
    originals, others = _originals_and_other_answers(others)
    partitions_written = _partitions_to_write(call, root, originals, partitions,
                                              tables_accepting, query)
    _refuse_replace_partition_with_none(call, root, answers, partitions_written)
    return keeps, originals, partitions_written, others, tables


def _has_named_every_column(table: str, answered: decisions.Answered) -> bool:
    """Whether write_decisions has just answered the last column a table's Hive gives no name,
    so each name is to be written into what convert wrote (ticket 02)."""
    answers = [each for each in answered.written if each.startswith("columns: ")]
    return bool(answers) and not decisions.open_decisions(answered.text, table,
                                                          (decisions.COLUMN_NAME,))


def _write_columns_named(root: Path, table: str, text: str) -> list[str]:
    """Name each column a table's Hive gave no name, as its Table reference's text, `text`,
    answers each, with every column answered (ticket 02): its COLUMN_NAMES taken out of its
    Table reference; the names recorded in its batch's record, which the compare pairs them by;
    and the table, and each other table of its batch reading it, written again with them. A
    line saying each."""
    names = decisions.column_names_answered(text)
    REFERENCE.path(root, table_stem(table)).write_text(decisions.without_column_names(text),
                                                       encoding="utf-8")
    renamed, tables = {table: names}, [table]
    for batch, record in _batches_listing(root, [table]):
        recorded = {**record.get(COLUMNS_NAMED, {}), table: names}
        workflows.write_batch_record(root, batch, {**record, COLUMNS_NAMED: recorded})
        renamed.update(recorded)
        tables += [each for each in record.get("tables", []) if each not in tables]
    pairs = in_words([f"{key} as {name}" for key, name in names.items()])
    lines = [f"{table}: named each column its Hive gave no name: {pairs}."]
    for each in tables:
        lines += _write_table_with_columns_named(root, each, renamed)
    return lines


def _columns_named_recorded(root: Path, table: str) -> dict[str, dict[str, str]]:
    """The names answered for the columns each table of a table's batch gave no name, by the
    table, as its batch's record keeps them (ticket 02); none where none is answered yet."""
    recorded: dict[str, dict[str, str]] = {}
    for _, record in _batches_listing(root, [table]):
        recorded.update(record.get(COLUMNS_NAMED, {}))
    return recorded


def _write_table_with_columns_named(root: Path, table: str,
                                    renamed: dict[str, dict[str, str]]) -> list[str]:
    """Write a converted table again from the Hive it was converted from, each column it gave
    no name named as `renamed` answers it, and each column it reads of a table `renamed`
    names named so too: its conversion/ Hive, its notebook, its Table reference and its scan.
    A table whose own columns with no name aren't all answered yet waits for them; one whose
    Hive changes in nothing is left. A line saying it, or none."""
    stem = table_stem(table)
    folder = TABLE_FOLDER.path(root, stem) / CONVERSION
    reference = REFERENCE.path(root, stem)
    if not (folder / IN_DEV).is_file() or not reference.is_file():
        return []
    text = reference.read_text(encoding="utf-8")
    if decisions.open_decisions(text, table, (decisions.COLUMN_NAME,)):
        return []
    hive = (folder / IN_DEV).read_text(encoding="utf-8")
    own = renamed.get(table, {})
    named = converting.columns_named(hive, own, renamed)
    if named.hive == hive:
        return []
    (folder / IN_DEV).write_text(named.hive, encoding="utf-8")
    hive_read = _converted_query(f"project.write_decisions(...) on {table}", named.hive, root,
                                 split_table_name(table)[0])
    logic, built, _, stopped = _logic_with_opt_outs(root, hive_read)
    whole_hive = named.hive if hive_read.kept_whole else None
    batch, made_for = _batch_of(root, table)
    (root / table_notebook(stem)).write_bytes(notebook_bytes(
        _saved_table_cells(table, batch, made_for, hive_read, logic, whole_hive,
                           *_write_of_reference(text))))
    reference.write_text(decisions.with_columns_renamed(text, named.renamed), encoding="utf-8")
    scan = folder / SCAN_REPORT
    if scan.is_file():
        scan.write_text(_scan_with_hive_compared(scan.read_text(encoding="utf-8"),
                                                 _hive_compared(built, named.hive, stopped)),
                        encoding="utf-8")
    # Its old result compared the rows it wrote under the old names: the next compare writes it.
    (folder / COMPARED).unlink(missing_ok=True)
    return [f"{table}: wrote its logic, its Table reference and its {CONVERSION}/ Hive again "
            "with each column named."]


def _write_of_reference(text: str) -> tuple[bool, str | None]:
    """How a History table's write adds its rows, as its Table reference's text, `text`,
    answers it, else proposes it, as its notebook's write() is made: whether it is a New-rows
    write, and the Version column of a Newest-version write, or None."""
    write = decisions.table_write(text) or decisions.proposed_write(text)
    if write != decisions.TableWrite.NEWEST_VERSION:
        return write == decisions.TableWrite.NEW_ROWS, None
    return False, decisions.table_version(text) or decisions.proposed_version(text)


def _scan_with_hive_compared(text: str, compared: list[str]) -> str:
    """A table's scan.md with what compare_hive says of its Statement and its Hive in dev,
    `compared`, in place of what it said before, the scan's last items."""
    lines = text.rstrip("\n").split("\n")
    for number, line in enumerate(lines):
        if line.startswith(("- Its Hive and the original's:", "- Not compared:", "- Stopped:")):
            lines = lines[:number]
            break
    return "\n".join([*lines, *_scan_items(compared)]) + "\n"


def _write_answered_into_logic(root: Path, table: str, text: str) -> list[str]:
    """Write how a History table's write adds its rows, as its Table reference's text, `text`,
    answers it, into its Table notebook's write() (Toolbox 8.10, ticket 12): INSERT_INTO(...)
    to append, INSERT_INTO(..., only_new_rows=True) for a New-rows write, INSERT_OVERWRITE(...)
    to replace each Partition its rows land in, INSERT_OVERWRITE(..., newest_version=...) for a
    Newest-version write by its Version column (Toolbox 8.11, ticket 03); and what
    write_decisions says of it, a Version column of text warned of. A write() that doesn't
    call one of them once for the table is left to you, and said."""
    write = decisions.table_write(text)
    version = decisions.table_version(text)
    stem = table_stem(table)
    short = split_table_name(table)[1]
    notebook = TABLE_FOLDER.path(root, stem) / f"{stem}.ipynb"
    found = _logic_cell_of(notebook)
    rewritten = None
    if found is not None:
        rewritten = converting.with_write_answered(found[1], short, write, version)
    warned = _text_version_lines(root, table, write, version)
    if rewritten is None:
        return [f"{table}: write: {write} is written into its Table reference, but write() in "
                f"{table_notebook(stem)} doesn't call INSERT_INTO({short}, ...) or "
                f"INSERT_OVERWRITE({short}, ...) once, so change it by hand: "
                f"{_WRITE_BY_HAND[write].format(short=short, version=version)}", *warned]
    logic, written_call = rewritten
    if logic == found[1]:
        return warned
    write_cell_text(notebook, found[0], logic)
    return [f"{table}: write: wrote {written_call} into write() in {table_notebook(stem)}.",
            *warned]


def _text_version_lines(root: Path, table: str, write: decisions.TableWrite | None,
                        version: str | None) -> list[str]:
    """What write_decisions says of a Newest-version write whose Version column holds text,
    which Hive orders letter by letter (Toolbox 8.11, ticket 03), as its write() warns too."""
    if write != decisions.TableWrite.NEWEST_VERSION or version is None:
        return []
    kind = _reference_types(root).get(table, {}).get(version, "")
    if type_family(kind) != "string":
        return []
    return [f"{table}: version: {text_version_said(version, kind)} Make it a number if its "
            "versions are counted."]


# What write() calls for each answer of a History table's write, for one changed by hand.
_WRITE_BY_HAND = {
    decisions.TableWrite.APPEND: "INSERT_INTO({short}, ...) adds every row it gives",
    decisions.TableWrite.REPLACE_PARTITION: "INSERT_OVERWRITE({short}, ...) replaces each "
    "Partition its rows land in",
    decisions.TableWrite.NEW_ROWS: "INSERT_INTO({short}, ..., only_new_rows=True) adds only "
    "the rows the table doesn't hold yet",
    decisions.TableWrite.NEWEST_VERSION: "INSERT_OVERWRITE({short}, ..., "
    "newest_version={short}.{version}) keeps, for each Key, the row with the highest {version}",
}


def _answered_lines(root: Path, table: str, answer: dict[str, object],
                     answered: decisions.Answered, says_open: bool = True) -> list[str]:
    """What write_decisions says of one table once its answers are written, its checklist
    written again: each answer that changed one before, each left unwritten, each Hive
    variable's note, each TODO line left, and, when it `says_open`, each Decision still
    open."""
    lines = [f"{table}: {each}: if the table is written already, write it and compare it "
             "again." for each in answered.changed]
    lines += [f"{table}: {each}." for each in answered.unwritten]
    lines += _hivevar_notes(root, table, answer)
    _write_checklist_again(root, table)
    lines += _todo_lines_report(table, answered.text)
    if says_open:
        lines += _still_open_lines(table, answered.text)
    return lines


def _still_open_lines(table: str, text: str) -> list[str]:
    """What write_decisions says of each Decision a table's Table reference, `text`, leaves
    open, or that each is made."""
    still_open = decisions.open_decisions(text, table)
    if not still_open:
        return [f"Each Decision of {table} is made."]
    return [f"Still open in {table}: {decision.question()}." for decision in still_open]


def _all_tables_report_lines(answers: dict[str, dict[str, object]], before: dict[str, str],
                       written: dict[str, list[str]]) -> list[str]:
    """What write_decisions says of each answer of DECISIONS["all_tables"]: which tables it
    was written into, and which kept their own; `before` holding each table's Table reference
    as it was, and `written` the name of each answer written into it."""
    every = answers.get(decisions.ALL_TABLES)
    if not isinstance(every, dict):
        return []
    lines = []
    if every.get(decisions.ANSWERS[decisions.KEY]) == decisions.ACCEPT_PROPOSED:
        lines.append(_all_tables_key_line(answers, before, written))
    for name in every.get(decisions.ANSWERS[decisions.TAG], {}):
        lines.append(_all_tables_tag_line(name, answers, before, written))
    if decisions.SEED in every:
        lines.append(_all_tables_seed_line(answers, written))
    for kind in (decisions.TABLE_KIND, decisions.TABLE_WRITE):
        if decisions.ANSWERS[kind] in every:
            lines.append(_all_tables_line_answer(answers, before, written, kind))
    return lines


def _all_tables_line_answer(answers: dict[str, dict[str, object]], before: dict[str, str],
                            written: dict[str, list[str]], kind: str) -> str:
    """What write_decisions says of DECISIONS["all_tables"]'s "kind" or "write", by `kind`, its
    Decision: each table it was written into, each that keeps its own answer, and, for
    "proposed", each with nothing proposed, whose answer stays open."""
    name = decisions.ANSWERS[kind]
    given = answers[decisions.ALL_TABLES][name]
    if decisions.is_left_to_fill_in(given):
        return f"all_tables: {name} {decisions.still_to_fill_in('its answer')}."
    own = [table for table in written if name in answers.get(table, {})]
    into = [table for table in written if name in written[table] and table not in own]
    said = (f"all_tables: {name} {escaped_literal(given)}: written into "
            f"{in_words(into) or 'no table'}.{_kept_their_own_text(own, name)}")
    still_open = [table for table in written if table not in own and table not in into
                  and decisions.open_decisions(before[table], table, (kind,))]
    if still_open:
        has = singular_or_plural(len(still_open), "has", "have")
        stays = singular_or_plural(len(still_open), f"its {name} stays", f"their {name}s stay")
        said += (f" {in_words(still_open)} {has} nothing proposed, so {stays} open: answer "
                 f'"{name}" under {singular_or_plural(len(still_open), "its", "each")} name.')
    return said


def _all_tables_key_line(answers: dict[str, dict[str, object]], before: dict[str, str],
                         written: dict[str, list[str]]) -> str:
    """What write_decisions says of DECISIONS["all_tables"]'s "key": "proposed": each table
    whose proposed Key it accepted, each that keeps its own answer, and each with no proposal
    whose Key stays open."""
    key = decisions.ANSWERS[decisions.KEY]
    own = [table for table in written
           if answers.get(table, {}).get(key, decisions.ACCEPT_PROPOSED)
           != decisions.ACCEPT_PROPOSED]
    into = [table for table in written if key in written[table] and table not in own]
    still_open = [table for table in written if table not in own
                  and decisions.proposed_key(before[table]) is None
                  and decisions.open_decisions(before[table], table, (decisions.KEY,))]
    said = (f'all_tables: key "{decisions.ACCEPT_PROPOSED}": accepted the proposed Key of '
            f"{in_words(into) or 'no table'}")
    if into:
        said += f", {singular_or_plural(len(into), 'written', 'each written')} as if typed"
    said += f".{_kept_their_own_text(own, 'Key')}"
    if still_open:
        has = singular_or_plural(len(still_open), "has", "have")
        stays = singular_or_plural(len(still_open), "its Key stays", "their Keys stay")
        said += (f" {in_words(still_open)} {has} no proposed Key, so {stays} open: answer "
                 f'"key" under {singular_or_plural(len(still_open), "its", "each")} name.')
    return said


def _all_tables_seed_line(answers: dict[str, dict[str, object]],
                          written: dict[str, list[str]]) -> str:
    """What write_decisions says of DECISIONS["all_tables"]'s seed limits: each table they
    were written into, for the partition columns it has, and each that keeps its own; or that
    it is still <FILL IN>, as check() printed it."""
    if decisions.is_left_to_fill_in(answers[decisions.ALL_TABLES][decisions.SEED]):
        return f"all_tables: seed {decisions.still_to_fill_in('its answer')}."
    into = [table for table, names in written.items()
            if decisions.SEED in names and decisions.SEED not in answers.get(table, {})]
    own = [table for table in written if decisions.SEED in answers.get(table, {})]
    said = (f"all_tables: seed: written into {in_words(into) or 'no table'}, each for the "
            "partition columns it has; a Rebuilt table has no Seed")
    if own:
        said += f". {in_words(own)} {'keeps' if len(own) == 1 else 'keep'} its own"
    return said + "."


def _all_tables_tag_line(name: str, answers: dict[str, dict[str, object]],
                           before: dict[str, str], written: dict[str, list[str]]) -> str:
    """What write_decisions says of one tag of DECISIONS["all_tables"], by its NAME: each table
    it was written into, each that keeps its own answer, and each that holds no such tag."""
    if decisions.is_left_to_fill_in(answers[decisions.ALL_TABLES]["tags"][name]):
        return f"all_tables: tags: {name} {decisions.still_to_fill_in('its answer')}."
    own = [table for table in written if name in _own_tags(answers, table)]
    into = [table for table in written
            if f"tags: {name}" in written[table] and table not in own]
    missing = [table for table in written if name not in decisions.tag_names(before[table])]
    said = (f"all_tables: tags: {name}: written into {in_words(into) or 'no table'}."
            f"{_kept_their_own_text(own, 'answer')}")
    if missing:
        said += (f" {in_words(missing)} {singular_or_plural(len(missing), 'holds', 'hold')}"
                 f" no {name}, so {singular_or_plural(len(missing), 'is', 'are')} passed "
                 "over.")
    return said


def _kept_their_own_text(tables: list[str], what: str) -> str:
    """" a and b keep their own location.", naming the tables that keep their own `what`, or ""
    when none does."""
    if not tables:
        return ""
    keep = singular_or_plural(len(tables), "keeps its", "keep their")
    return f" {in_words(tables)} {keep} own {what}."


def _own_tags(answers: dict[str, dict[str, object]], table: str) -> dict[str, object]:
    """The tags a table's own answer in the decisions cell gives, by their NAME."""
    tags = answers.get(table, {}).get(decisions.ANSWERS[decisions.TAG])
    return tags if isinstance(tags, dict) else {}


def _hivevar_notes(root: Path, table: str, answer: dict[str, object]) -> list[str]:
    """A line for each Script tag `answer` gives as a ${hivevar:NAME}, which Hive fills in from
    a SET hivevar:NAME line sent first: whether the table's Session settings, the SET lines its
    scripts sent before it, which project.run_tables sends before the write, set it."""
    tags = answer.get(decisions.ANSWERS[decisions.TAG])
    if not isinstance(tags, dict):
        return []
    stem = table_stem(table)
    notebook = TABLE_FOLDER.path(root, stem) / f"{stem}.ipynb"
    logic = ""
    if notebook.is_file():
        logic = "\n".join(text for _, text in read_cells(notebook))
    notes = []
    for name, value in tags.items():
        if isinstance(value, Hivevar):
            notes.append(f"{table}: tags: {name} is the Hivevar {value.name}: the Toolbox "
                         f"sends SET hivevar:{value.name}=<value> before each Statement that "
                         "holds it. <value> is its default unless a Scheduled run's "
                         "hivevars= gives another. export_hive() writes it into a .hivevars "
                         "file beside the .hql.")
            continue
        for variable in re.findall(r"\$\{hivevar:([^}]+)\}", str(value)):
            said = f"{table}: tags: {name} is {value}"
            # Its Session settings' key in the notebook's logic, as HIVE_SETTINGS holds it.
            if f'"hivevar:{variable}": ' in logic:
                notes.append(f"{said}, which Hive fills in from the SET hivevar:{variable} "
                             "line its Table notebook's HIVE_SETTINGS keeps, which "
                             "project.run_tables sends before the write.")
            else:
                notes.append(f"{said}: written, but no SET line of its scripts sets "
                             f"hivevar:{variable}, so the write would send it as it is: "
                             "answer again with the value itself, such as \"'2026-10-31'\", "
                             f"or with hivevar(\"{variable}\", default=\"'2026-10-31'\"), "
                             "which sends its own SET line.")
    return notes


def _todo_lines_report(table: str, text: str) -> list[str]:
    """What write_decisions and reference_from_logic say of the TODO lines a table's Table
    reference, `text`, leaves that are no Decision: how many, then each by its line."""
    todos = decisions.todo_lines(text)
    if not todos:
        return []
    count = len(todos)
    said = (f"{table}: {counted(count, 'TODO line')} left in "
            f"{REFERENCE.shown(table_stem(table))}, which "
            f"{singular_or_plural(count, 'waits', 'wait')} on nothing: fill "
            f"{singular_or_plural(count, 'it', 'each')} in when you like.")
    return [said] + [f"  line {number}: {line}" for number, line in todos]


def _refuse_answers_not_by_table(call: str, answers: object) -> None:
    """Refuse a decisions cell that isn't a dict of a dict per table."""
    if isinstance(answers, dict) and all(isinstance(answer, dict)
                                         for answer in answers.values()):
        return
    refuse(
        what=f"{call} was given {answers!r}, which isn't an answer per table.",
        why="The decisions cell answers each table's Decisions by its name: a dict of a dict.",
        fix='Write DECISIONS as {"mart_dev.weekly_ops": {"location": "/data/...", "key": '
        '["job_id"]}}, a table\'s name, then its answers.',
        given=answers, call=call,
    )


def _refuse_all_tables_with_no_tables(call: str, answers: dict[str, dict[str, object]],
                                      tables: list[str] | None) -> None:
    """Refuse DECISIONS["all_tables"] when write_decisions isn't given the tables it answers
    for."""
    if decisions.ALL_TABLES not in answers or tables:
        return
    refuse(
        what=f"{call}: all_tables answers for every table the notebook names, but tables= "
        "names none.",
        why="The decisions cell alone doesn't say which tables its Workflow's notebook names, "
        "so write_decisions can't tell which tables all_tables' answers go into.",
        fix="Run it as the Workflow's step cell does: project.write_decisions(DECISIONS, "
        "tables=project.batch_tables(NAME)) in convert's notebook, "
        "tables=project.promoted_tables(TABLES) in promote's, and tables=TABLES in the others.",
        error=ValueError,
    )


def _refuse_answers_matching_nothing(call: str, root: Path,
                                     answers: dict[str, dict[str, object]],
                                     tables: list[str], keeps: dict[str, object],
                                     query: Callable[[str], pd.DataFrame] | None) -> None:
    """Refuse, before anything is written, a decisions cell holding an answer that matches no
    Decision of the Project's tables: a table with no Table reference, among them one of
    `tables`, a kind of answer the cell doesn't take, a column the table doesn't have, or a tag
    it doesn't hold, or, under "all_tables", that no table of `tables` holds; a "keep" of
    `keeps` for a table no Final query made, or one that is neither True nor False; and an
    "original" for a table no Final query made, or one that names no table; each named, with
    the nearest name where there is one."""
    problems = _unmatched_keeps(root, keeps)
    finals = _final_query_batches(root)
    references = {path.stem: path for path in table_references(root)}
    names = [REFERENCE.name_of(stem) for stem in references]
    # Each table's columns by its Table reference's file name, as `references` is keyed.
    types_by_stem = {table_stem(name): types for name, types in _reference_types(root).items()}
    texts = {}
    for table in tables:
        if table_stem(table) not in references:
            problems.append(f"tables: {table}: no table of the Project has that name"
                            f"{_nearest(table, names)}")
    for table, answer in answers.items():
        if table == decisions.ALL_TABLES:
            continue
        path = references.get(table_stem(table))
        if path is None:
            problems.append(f"{table}: no table of the Project has that name"
                            f"{_nearest(table, names)}")
            continue
        texts[table] = path.read_text(encoding="utf-8")
        problems += _unmatched_answers(table, answer, texts[table],
                                       types_by_stem.get(path.stem, {}))
        problems += _unmatched_workbook_answers(root, table, answer, texts[table])
        problems += _unmatched_column_names(root, table, answer, texts[table])
        problems += _unmatched_original(table, answer, finals)
        problems += _unmatched_partition(root, table, answer, finals,
                                         list(types_by_stem.get(path.stem, {})), texts[table],
                                         query)
    if decisions.ALL_TABLES in answers:
        for table in tables:
            if table_stem(table) in references:
                texts[table] = references[table_stem(table)].read_text(encoding="utf-8")
        problems += _unmatched_all_tables(answers[decisions.ALL_TABLES], texts)
    problems += _writes_saving_a_row_twice(root, answers, texts)
    if problems:
        _refuse_mistakes(call, problems)


def _writes_saving_a_row_twice(root: Path, answers: dict[str, dict[str, object]],
                               texts: dict[str, str]) -> list[str]:
    """A line for each table of `texts`, by its Table reference's text, whose "write", its own
    or under "all_tables", is "append" or "replace_partition", each saving every row its
    logic gives, where the Toolbox can't see that its logic gives no row twice, by its Key
    (Toolbox 8.10, ticket 20). Its write() would be refused at the write step, naming what
    its logic reads, such as a staging table folded into it, not the answer. A table whose
    own "write" _unmatched_write refuses is left to that refusal, and one with no WRITE line
    takes no "write" under "all_tables"."""
    lines = []
    finals = _final_query_batches(root)
    for table, text in texts.items():
        own = answers.get(table, {})
        if _unmatched_write(table, own, text) or (
                decisions.ANSWERS[decisions.TABLE_WRITE] not in own
                and not decisions.has_write_line(text)):
            continue
        answer = decisions.table_answer(answers, table, text)
        write = answer.get(decisions.ANSWERS[decisions.TABLE_WRITE])
        if write not in (decisions.TableWrite.APPEND, decisions.TableWrite.REPLACE_PARTITION):
            continue
        key = _key_its_rows_may_repeat(root, table, decisions.TableWrite(write), answer)
        if key is None:
            continue
        gives = "its Final query" if table in finals else "its logic"
        lines.append(f'{table}: write: "{write}" saves every row {gives} gives, and the '
                     "Toolbox can't see that no row comes twice: nothing in it, such as a "
                     f"GROUP BY or a DISTINCT on them, makes its rows one for each "
                     f"{in_words(key)}, its Key, so a row it gives twice would be saved twice. "
                     f'Answer "{decisions.TableWrite.NEW_ROWS}", which saves each row once, '
                     "leaving out a row the table holds already; or, if no row can come twice "
                     "for a reason the Toolbox can't see, add unproven_key=True to the "
                     "INSERT_INTO in write(), in its Table notebook's logic cell, then answer "
                     "again")
    return lines


def _key_its_rows_may_repeat(root: Path, table: str, write: decisions.TableWrite,
                             answer: dict[str, object]) -> list[str] | None:
    """The Key of a table whose logic gives rows the Toolbox can't see are one for each Key,
    were its write() to save each row, as `write` does. The Key is the "key" answered beside
    it in `answer`, else its Table reference's. None where its rows are one for each Key,
    where it has no Key, where its write() opts out with unproven_key=True, and where its
    logic doesn't build, which its notebook's cells say."""
    stem = table_stem(table)
    short = split_table_name(table)[1]
    found = _logic_cell_of(TABLE_FOLDER.path(root, stem) / f"{stem}.ipynb")
    if found is None:
        return None
    _, logic = found
    rewritten = converting.with_write_answered(logic, short, write)
    if rewritten is None:
        return None
    _, written_call = rewritten
    if "unproven_key=True" in written_call:
        return None
    call = "project.write_decisions(...)"
    try:
        # Its preview() said each warning already: building it says none again.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            namespace = _logic_namespace(root, table, table_notebook(stem), call)
            preview = _preview_of(namespace, table, call)
    # What stops its logic is the logic's to mend, as its notebook's cells say.
    except (GuardRefused, LoadRefused, ValueError, TypeError):
        return None
    saved = namespace.get(short)
    key = saved._key if isinstance(saved, Table) else None
    answered = answer.get(decisions.ANSWERS[decisions.KEY], key)
    if isinstance(answered, list) or answered is None:
        key = answered
    if not key or keys.has_a_key_within(keys.statement_keys(preview), key):
        return None
    return key


def _refuse_mistakes(call: str, problems: list[str]) -> NoReturn:
    """Refuse a decisions cell, before anything is written, for `problems`, each an answer that
    matches no Decision, a line each."""
    refuse(
        what=f"{call} wrote nothing: {counted(len(problems), 'mistake')} in the decisions "
        "cell, each an answer that matches no Decision:\n"
        + "\n".join(f"  {problem}" for problem in problems),
        why="An answer that matches nothing would sit in the decisions cell unused, while "
        "the Decision it was meant for stays open.",
        fix="Correct each in DECISIONS, by the name each line says it meant where it says "
        "one, then run the step's cell that writes the answers again.",
        error=ValueError,
    )


def _unmatched_workbook_answers(root: Path, table: str, answer: dict[str, object],
                                reference_text: str) -> list[str]:
    """A line naming each part of one table's answer to a workbook's Decisions that can't be
    written: a "name" for a table with no NAME, or one it can't be renamed to; and a "sources"
    naming no source's table of its SOURCES, or a table with no Table reference."""
    problems = []
    name = answer.get(decisions.ANSWERS[decisions.NAME])
    if name is not None and decisions.name_answered(reference_text) is None:
        problems.append(f"{table}: name: {table} has no name to decide: only a table made from "
                        "a workbook's final whose name was proposed has one")
    elif name not in (None, decisions.ACCEPT_PROPOSED) and not decisions.is_left_to_fill_in(
            name) and name != decisions.name_answered(reference_text):
        problems += _rename_problems(root, table, name)
    sources = answer.get(decisions.ANSWERS[decisions.SOURCE])
    if isinstance(sources, dict):
        proposed = decisions.sources_answered(reference_text)
        for source, given in sources.items():
            if source not in proposed:
                problems.append(f"{table}: sources: {source} is no table of its SOURCES"
                                f"{_nearest_or_all(source, list(proposed), 'tables')}")
            elif (given != decisions.ACCEPT_PROPOSED and not decisions.is_left_to_fill_in(given)
                  and not is_a_table_name(given)):
                problems.append(f"{table}: sources: {given} isn't a table's name, written as "
                                "database.table, such as ops.job_runs")
    return problems + _unmatched_pivot_filter_answers(root, table, answer, reference_text)


def _unmatched_column_names(root: Path, table: str, answer: dict[str, object],
                            reference_text: str) -> list[str]:
    """A line naming each part of one table's "columns" that can't be written (ticket 02): a
    key naming no column of its COLUMN_NAMES, a name that isn't a plain one or one Hive gives
    a column with no name, a name another column beside it has, and any answer once the table
    is created in dev, whose columns are named so already."""
    names = answer.get(decisions.ANSWERS[decisions.COLUMN_NAME])
    if not isinstance(names, dict):
        return []
    proposed = decisions.column_names_answered(reference_text)
    keys = list(proposed)
    problems = [f"{table}: columns: {key} is no column of its COLUMN_NAMES, which its Hive "
                f"gives no name{_nearest_or_all(str(key), keys, 'columns with no name')}"
                for key in names if key not in proposed]
    given = {key: name for key, name in names.items()
             if key in proposed and not _is_no_name_given(name)}
    for key, name in given.items():
        if not _is_a_column_name_to_give(name):
            problems.append(f"{table}: columns: {key}: give a plain lowercase name, letters, "
                            'digits and _, such as "total_mins", or '
                            f'"{decisions.ACCEPT_PROPOSED}", not {name!r}')
    if problems or not given:
        return problems
    if workflows.was_sent(root, "create", table):
        return [f"{table}: columns: {table} is created in dev already, as admin/sent.csv "
                "records, with its columns as they are: to name them, drop it first, with "
                "run_execute(admin.drop_table(<its Table>), execute)"]
    in_dev = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION / IN_DEV
    if not in_dev.is_file():
        return []
    named = converting.columns_named(in_dev.read_text(encoding="utf-8"), {**proposed, **given},
                                     _columns_named_recorded(root, table))
    return [f"{table}: columns: {taken.replace(': ', ': the name ', 1)} is another column's "
            "in the same SELECT already: give another name" for taken in named.taken]


def _is_no_name_given(name: object) -> bool:
    """Whether one answer of "columns" gives no name of its own: "proposed", which keeps the
    name proposed, or one left to fill in."""
    return isinstance(name, str) and (name == decisions.ACCEPT_PROPOSED
                                      or decisions.is_left_to_fill_in(name))


# A name a column may be given: lowercase letters, digits and _, not starting with a digit.
_PLAIN_COLUMN_NAME = re.compile(r"[a-z_][a-z0-9_]*")


def _is_a_column_name_to_give(name: object) -> bool:
    """Whether `name` may name a column its Hive gave no name: a plain lowercase name, and not
    one Hive gives a column with no name, _c and its place."""
    return (isinstance(name, str) and bool(_PLAIN_COLUMN_NAME.fullmatch(name))
            and not converting.UNNAMED_NAME.fullmatch(name))


def is_a_table_name(given: object) -> bool:
    """Whether `given` is a table's name written as database.table, such as ops.job_runs."""
    return isinstance(given, str) and bool(TABLE_NAME.fullmatch(given)) and "." in given


def _sources_given(answers: dict[str, dict[str, object]]) -> list[str]:
    """Each table the decisions cell's "sources" answers give, by its name, but "proposed" and
    an answer left <FILL IN>."""
    given = []
    for answer in answers.values():
        sources = answer.get(decisions.ANSWERS[decisions.SOURCE])
        if isinstance(sources, dict):
            given += [str(each) for each in sources.values()
                      if each != decisions.ACCEPT_PROPOSED
                      and not decisions.is_left_to_fill_in(each)]
    return list(dict.fromkeys(given))


def _unmatched_answers(table: str, answer: dict[str, object], reference_text: str,
                       columns: dict[str, str]) -> list[str]:
    """A line naming each part of one table's answer that matches no Decision of it,
    `reference_text` being its Table reference's text and `columns` its columns: a kind the
    cell doesn't take, a "types" or "tags" that isn't a dict, a column the table doesn't have,
    or a tag its TAGS doesn't hold."""
    types = answer.get(decisions.ANSWERS[decisions.GUESSED_TYPE])
    tags = answer.get(decisions.ANSWERS[decisions.TAG])
    problems = _unmatched_kinds(table, answer)
    if isinstance(types, dict):
        problems += [f"{table}: types: {column} is no column of {table}"
                     f"{_nearest_or_all(column, list(columns), 'columns')}"
                     for column in types if column not in columns]
    if isinstance(tags, dict):
        problems += _unmatched_tags(table, list(tags), decisions.tag_names(reference_text))
    seed = answer.get(decisions.SEED)
    if isinstance(seed, dict):
        partitions = decisions.seed_partitions(reference_text)
        problems += _unmatched_seed(table, seed, partitions)
    return [*problems, *_unmatched_kind(table, answer, reference_text),
            *_unmatched_write(table, answer, reference_text),
            *_unmatched_version(table, answer, reference_text, columns)]


def _why_no_write_to_decide(table: str, answer: dict[str, object], reference_text: str,
                            answered: str = "write") -> str | None:
    """Why a table has no write to decide, for a "write" answered for it, or a "version",
    `answered` (Toolbox 8.11, ticket 03), or None where it has one: a Rebuilt table, answered,
    proposed or answered so beside it, has none; nor has a table with no WRITE line that isn't
    answered History beside it."""
    kind = answer.get(decisions.ANSWERS[decisions.TABLE_KIND])
    if kind is None or kind == decisions.ACCEPT_PROPOSED:
        kind = decisions.table_kind(reference_text) or decisions.proposed_kind(reference_text)
    if kind == decisions.TableKind.REBUILT:
        return (f"{table}: {answered}: {table} is a Rebuilt table, which each write replaces "
                "whole, "
                'so it has no write to decide: answer its "kind" "history" beside it if each '
                "write keeps the rows already there")
    if not decisions.has_write_line(reference_text) and kind != decisions.TableKind.HISTORY:
        return (f"{table}: {answered}: {table} has no write to decide: only a History table "
                "the convert or new_table Workflow writes has one")
    return None


def _unmatched_write(table: str, answer: dict[str, object], reference_text: str) -> list[str]:
    """A line naming a table's own "write" that can't be written (Toolbox 8.10, ticket 12): one
    for a table with no write to decide (_why_no_write_to_decide); one that is none of the three
    writes nor "proposed"; "proposed" where nothing was; and "replace_partition" for a table
    with no Partition."""
    name = decisions.ANSWERS[decisions.TABLE_WRITE]
    given = answer.get(name)
    if name not in answer or decisions.is_left_to_fill_in(given):
        return []
    why_none = _why_no_write_to_decide(table, answer, reference_text)
    if why_none is not None:
        return [why_none]
    if given not in (*decisions.TableWrite, decisions.ACCEPT_PROPOSED):
        return [f"{table}: write: {given!r} is no write of a History table: answer "
                f'{decisions.WRITES_IN_WORDS}, or "{decisions.ACCEPT_PROPOSED}"']
    if given == decisions.TableWrite.NEWEST_VERSION:
        return _newest_version_problems(table, answer, reference_text)
    return _unmatched_proposed_or_replaced(table, given, answer, reference_text)


def _unmatched_proposed_or_replaced(table: str, given: object, answer: dict[str, object],
                                    reference_text: str) -> list[str]:
    """A line naming a "write" of "proposed" where nothing was, or of "replace_partition"
    for a table with no Partition."""
    if given == decisions.ACCEPT_PROPOSED and decisions.proposed_write(reference_text) is None:
        return [f"{table}: write: nothing was proposed for {table}, so there is nothing to "
                f"accept: answer {decisions.WRITES_IN_WORDS}"]
    # A Partition answered, or proposed from an Original, beside it is checked once worked
    # out, by _refuse_replace_partition_with_none (ticket 20).
    if (given == decisions.TableWrite.REPLACE_PARTITION and not _has_a_partition_beside(answer)
            and not decisions.partition_columns(reference_text)):
        return [_no_partition_to_replace(table)]
    return []


def _newest_version_problems(table: str, answer: dict[str, object],
                             reference_text: str) -> list[str]:
    """A line naming why a table's "write": "newest_version" can't be written (Toolbox 8.11,
    ticket 03): a table with no Key, answered beside it or in its Table reference, as the write
    keeps one row for each; and one with no Version column, neither answered beside it nor made
    in its Table reference."""
    problems = []
    key = _answered_or_written(answer, decisions.KEY, decisions.table_key(reference_text)
                               or decisions.proposed_key(reference_text))
    if not key:
        problems.append(f'{table}: write: "{decisions.TableWrite.NEWEST_VERSION}" keeps, '
                        "for each Key, the row with the highest Version column, and "
                        f'{table} has no Key: answer its "key" beside it, the columns whose '
                        "values name one row")
    version = answer.get(decisions.ANSWERS[decisions.TABLE_VERSION])
    if (version is None or decisions.is_left_to_fill_in(version)) and not (
            decisions.table_version(reference_text)):
        problems.append(f'{table}: write: "{decisions.TableWrite.NEWEST_VERSION}" keeps, for '
                        "each Key, the row with the highest Version column, and none is named: "
                        'answer "version" beside it, the column whose highest value marks the '
                        'newest version of a row, such as "version_n"')
    return problems


def _unmatched_version(table: str, answer: dict[str, object], reference_text: str,
                       columns: dict[str, str]) -> list[str]:
    """A line naming a table's own "version" that can't be written (Toolbox 8.11, ticket 03):
    one for a table whose write, answered beside it or in its Table reference, isn't
    "newest_version"; "proposed" where nothing was; one that is no column of the table; and one
    whose type Hive can't order, an array, a map or a struct."""
    name = decisions.ANSWERS[decisions.TABLE_VERSION]
    given = answer.get(name)
    if name not in answer or decisions.is_left_to_fill_in(given):
        return []
    why_none = _why_no_write_to_decide(table, answer, reference_text, answered=name)
    if why_none is not None:
        return [why_none]
    write = _answered_or_written(answer, decisions.TABLE_WRITE,
                                 decisions.table_write(reference_text)
                                 or decisions.proposed_write(reference_text))
    if write != decisions.TableWrite.NEWEST_VERSION:
        return [f"{table}: version: only a Newest-version write has a Version column, and "
                f"{table}'s write isn't one: answer "
                f'"write": "{decisions.TableWrite.NEWEST_VERSION}" beside it, if each write '
                "keeps only the newest version of each Key"]
    if given == decisions.ACCEPT_PROPOSED:
        if decisions.proposed_version(reference_text) is None:
            return [f"{table}: version: nothing was proposed for {table}, so there is nothing "
                    'to accept: answer the column, such as "version_n"']
        return []
    return _unusable_version(table, given, columns, decisions.partition_columns(reference_text))


def _answered_or_written(answer: dict[str, object], kind: str, written: object) -> object:
    """A table's answer of a kind, beside the one being checked, or, where it isn't answered,
    is "proposed" or is left to fill in, the one its Table reference holds, `written`."""
    given = answer.get(decisions.ANSWERS[kind])
    if given is None or given == decisions.ACCEPT_PROPOSED or decisions.is_left_to_fill_in(
            given):
        return written
    return given


def _unusable_version(table: str, given: object, columns: dict[str, str],
                      partitions: list[str]) -> list[str]:
    """A line naming a "version" that is no column of the table, a partition column, one
    value in each Partition, or one whose type Hive can't order, an array, a map or a
    struct."""
    if not isinstance(given, str) or given not in columns:
        return [f"{table}: version: {given!r} is no column of {table}"
                f"{_nearest_or_all(str(given), list(columns), 'columns')}"]
    if given in partitions:
        return [f"{table}: version: {given} is a partition column of {table}, one value in "
                "each Partition, so it can't tell the versions of a row in one apart: answer "
                "another column"]
    kind = hive_type_name(columns[given])
    if not is_ordered(kind):
        return [f"{table}: version: {given}'s type is {kind}, which Hive can't order, so no "
                "version of a row is the highest: answer a column of a number, a date, a "
                "timestamp or text"]
    return []


def _has_a_partition_beside(answer: dict[str, object]) -> bool:
    """Whether one table's answer holds a "partition" or an "original", which may give its
    table the Partition a "write" of "replace_partition" beside them replaces."""
    return decisions.PARTITION in answer or decisions.ORIGINAL in answer


def _no_partition_to_replace(table: str) -> str:
    """The line refusing "write": "replace_partition" for a table with no Partition."""
    return (f"{table}: write: {table} has no Partition to replace: answer "
            f'"{decisions.TableWrite.APPEND}" or "{decisions.TableWrite.NEW_ROWS}"')


def _refuse_replace_partition_with_none(call: str, root: Path,
                                        answers: dict[str, dict[str, object]],
                                        partitions: dict[str, tuple[list[str], str]]) -> None:
    """Refuse, before anything is written, each "write": "replace_partition" answered beside a
    "partition" or an "original" (Toolbox 8.10, ticket 20) where the table has no Partition
    once `partitions`, those write_decisions writes, are written in."""
    problems = []
    for table, answer in answers.items():
        if (table == decisions.ALL_TABLES or not _has_a_partition_beside(answer)
                or answer.get(decisions.ANSWERS[decisions.TABLE_WRITE])
                != decisions.TableWrite.REPLACE_PARTITION):
            continue
        if table in partitions:
            columns = partitions[table][0]
        else:
            columns = decisions.partition_columns(
                REFERENCE.path(root, table_stem(table)).read_text(encoding="utf-8"))
        if not columns:
            problems.append(_no_partition_to_replace(table))
    if problems:
        _refuse_mistakes(call, problems)


def _unmatched_kind(table: str, answer: dict[str, object], reference_text: str) -> list[str]:
    """A line naming a table's own "kind" that can't be written (Toolbox 8.10): one for a table
    whose Table reference has no KIND line, one that is neither "rebuilt", "history" nor
    "proposed", and "proposed" where nothing was proposed."""
    name = decisions.ANSWERS[decisions.TABLE_KIND]
    given = answer.get(name)
    if name not in answer or decisions.is_left_to_fill_in(given):
        return []
    if not decisions.has_kind_line(reference_text):
        return [f"{table}: kind: {table} has no kind to decide: only a Saved table the "
                "convert or new_table Workflow writes has one"]
    if given not in (*decisions.TableKind, decisions.ACCEPT_PROPOSED):
        return [f"{table}: kind: {given!r} is no kind of table: answer "
                f'"{decisions.TableKind.REBUILT}", "{decisions.TableKind.HISTORY}" or '
                f'"{decisions.ACCEPT_PROPOSED}"']
    if given == decisions.ACCEPT_PROPOSED and decisions.proposed_kind(reference_text) is None:
        return [f"{table}: kind: nothing was proposed for {table}, so there is nothing to "
                f'accept: answer "{decisions.TableKind.REBUILT}" or '
                f'"{decisions.TableKind.HISTORY}"']
    return []


def _unmatched_seed(table: str, limits: dict[str, object],
                    partitions: list[str] | None) -> list[str]:
    """A line naming each column a table's own seed limits name that isn't one of its
    partition columns, or the whole of them when its Table reference has no SEED, as a Rebuilt
    table, or one converted before 8.10 that doesn't read itself, has none: a limit on another
    column would still read every Partition. Its months form, {"months": N}, is a whole number
    of months, 1 or more."""
    if partitions is None:
        return [f"{table}: seed: {table}'s Table reference has no SEED to limit: a Rebuilt "
                "table has no Seed, and one converted before 8.10 that doesn't read itself has "
                "none either; convert it again for one"]
    return [*_months_problems(f"{table}: seed", limits),
            *[f"{table}: seed: {column} is no partition column of {table}"
              f"{_nearest_or_all(column, partitions, 'partition columns')}"
              for column in limits if column not in partitions
              and column != decisions.MONTHS]]


def _months_problems(said: str, limits: dict[str, object]) -> list[str]:
    """A line naming a seed limit's months form, {"months": N}, when N isn't a whole number of
    months, 1 or more; `said` starts it, such as "mart_dev.x: seed"."""
    months = limits.get(decisions.MONTHS)
    if decisions.MONTHS not in limits or (isinstance(months, int)
                                          and not isinstance(months, bool) and months >= 1):
        return []
    return [f'{said}: months is {months!r}: give a whole number of months, 1 or more, such as '
            '{"months": 1}, one month back from the newest Partition']


def _unmatched_kinds(table: str, answer: dict[str, object]) -> list[str]:
    """A line naming each kind of answer the decisions cell doesn't take, and each "types",
    "tags" or "seed" that isn't a dict, in one table's answer."""
    kinds = [*decisions.ANSWERS.values(), decisions.KEEP, decisions.ORIGINAL,
             decisions.PARTITION]
    problems = [f"{table}: {name!r} is no kind of answer; the decisions cell answers "
                f"{in_words(kinds)}{_nearest(name, kinds)}"
                for name in answer if name not in kinds]
    types, tags = decisions.ANSWERS[decisions.GUESSED_TYPE], decisions.ANSWERS[decisions.TAG]
    for kind, example in ((types, '{"fails": "bigint"}'),
                          (tags, '{"PERIOD_END": "\'2026-10-31\'"}'),
                          (decisions.ANSWERS[decisions.SOURCE], '{"ops.runs": "ops.job_runs"}'),
                          (decisions.ANSWERS[decisions.COLUMN_NAME], '{"_c1": "total_mins"}'),
                          (decisions.ANSWERS[decisions.PIVOT_FILTER], '{"status": "fold"}'),
                          (decisions.SEED, '{"dt": {"from": "2026-01-01"}}')):
        # A seed left <FILL IN>, as check() prints an open one, is no answer yet, named later.
        if kind == decisions.SEED and decisions.is_left_to_fill_in(answer.get(kind)):
            continue
        if kind in answer and not isinstance(answer[kind], dict):
            problems.append(f"{table}: {kind}: give a dict of each answer by its name, such "
                            f"as {example}, not {answer[kind]!r}")
    return problems


def _unmatched_all_tables(every: dict[str, object], texts: dict[str, str]) -> list[str]:
    """A line naming each part of DECISIONS["all_tables"], `every`, that matches no Decision
    of the tables it answers for, `texts` holding each one's Table reference by its name: a
    Key other than "proposed", and a type, which are each table's own, a location_root, which
    is a Database setting now, any other kind it doesn't take, a "tags" or "seed" that isn't a
    dict, or a tag no table holds."""
    kinds = list(decisions.ALL_TABLES_ANSWERS)
    tags = decisions.ANSWERS[decisions.TAG]
    key, types = decisions.ANSWERS[decisions.KEY], decisions.ANSWERS[decisions.GUESSED_TYPE]
    problems = []
    for name in every:
        if name == key and every[key] != decisions.ACCEPT_PROPOSED:
            tables = in_words(_tables_to_answer(name, texts))
            problems.append(f'all_tables: key takes only "{decisions.ACCEPT_PROPOSED}", which '
                            "accepts each table's proposed Key; any other Key is each table's "
                            f"own: answer it under the name of each table it is for, {tables}")
        elif name == types:
            tables = in_words(_tables_to_answer(name, texts))
            problems.append("all_tables: types: each guessed type is the table's own, never "
                            "answered for every table at once: answer it under the name of "
                            f"each table it is for, {tables}")
        elif name == workflows.LOCATION_ROOT:
            problems.append(f"all_tables: {name} is a Database setting now: give it as "
                            f'"{name}" in DEV and PROD, in {workflows.DATABASES.as_posix()}, '
                            "which places each table with no location of its own")
        elif name not in kinds:
            problems.append(f"all_tables: {name!r} is no kind of answer for every table; "
                            f"all_tables answers {in_words(kinds)}{_nearest(name, kinds)}")
    if tags in every and not isinstance(every[tags], dict):
        problems.append(f"all_tables: {tags}: give a dict of each answer by its name, such as "
                        f"{{\"PERIOD_END\": \"'2026-10-31'\"}}, not {every[tags]!r}")
    if isinstance(every.get(tags), dict):
        problems += _tags_no_table_holds(list(every[tags]), texts)
    return [*problems, *_unmatched_all_tables_seed(every, texts),
            *_unmatched_all_tables_kind(every), *_unmatched_all_tables_write(every)]


def _unmatched_all_tables_write(every: dict[str, object]) -> list[str]:
    """A line naming DECISIONS["all_tables"]'s "write" when it is none of the three writes nor
    "proposed" (Toolbox 8.10, ticket 12)."""
    write = every.get(decisions.ANSWERS[decisions.TABLE_WRITE])
    if write == decisions.TableWrite.NEWEST_VERSION:
        return [f'all_tables: write: "{write}" is answered for each table on its own, as '
                'each names its own Version column: answer it, with "version" beside it, '
                "under the name of each table it is for"]
    if write is None or decisions.is_left_to_fill_in(write) or write in (
            *decisions.TableWrite, decisions.ACCEPT_PROPOSED):
        return []
    return [f"all_tables: write: {write!r} is no write of a History table: answer "
            f'{decisions.WRITES_IN_WORDS}, or "{decisions.ACCEPT_PROPOSED}", which accepts '
            "each table's proposed write"]


def _unmatched_all_tables_seed(every: dict[str, object], texts: dict[str, str]) -> list[str]:
    """A line naming DECISIONS["all_tables"]'s "seed" when it isn't a dict, or is one whose
    months form isn't a whole number of months, 1 or more, or that names a partition column no
    table has; one left <FILL IN>, as check() prints an open one, is no answer yet, named
    later."""
    seed = every.get(decisions.SEED)
    if decisions.SEED not in every or decisions.is_left_to_fill_in(seed):
        return []
    if not isinstance(seed, dict):
        return [f"all_tables: {decisions.SEED}: give a dict of each answer by its name, such "
                f'as {{"dt": {{"from": "2026-01-01"}}}}, not {seed!r}']
    return [*_months_problems("all_tables: seed", seed),
            *_seed_columns_no_table_has(
                [column for column in seed if column != decisions.MONTHS], texts)]


def _unmatched_all_tables_kind(every: dict[str, object]) -> list[str]:
    """A line naming DECISIONS["all_tables"]'s "kind" when it is neither "rebuilt", "history"
    nor "proposed" (Toolbox 8.10)."""
    kind = every.get(decisions.ANSWERS[decisions.TABLE_KIND])
    if kind is None or decisions.is_left_to_fill_in(kind) or kind in (
            *decisions.TableKind, decisions.ACCEPT_PROPOSED):
        return []
    return [f"all_tables: kind: {kind!r} is no kind of table: answer "
            f'"{decisions.TableKind.REBUILT}", "{decisions.TableKind.HISTORY}" or '
            f'"{decisions.ACCEPT_PROPOSED}", which accepts each table\'s proposed kind']


def _seed_columns_no_table_has(named: list[str], texts: dict[str, str]) -> list[str]:
    """A line naming each partition column a seed limit under all_tables names that no table
    with a seed has, `texts` holding each one's Table reference by its name."""
    partitions: list[str] = []
    for text in texts.values():
        partitions += decisions.seed_partitions(text) or []
    partitions = list(dict.fromkeys(partitions))
    if named and not partitions:
        return ["all_tables: seed: no table it answers for has a SEED with a partition column "
                "to limit: a Rebuilt table has no Seed, and one with no Partitions copies "
                'every row; {"months": N} limits each History table that has a SEED']
    return [f"all_tables: seed: {column} is no partition column of any table with a seed"
            f"{_nearest_or_all(column, partitions, 'partition columns')}"
            for column in named if column not in partitions]


def _tags_no_table_holds(named: list[str], texts: dict[str, str]) -> list[str]:
    """A line naming each tag `named` under all_tables that no table it answers for holds,
    `texts` holding each one's Table reference by its name."""
    held: list[str] = []
    for text in texts.values():
        held += decisions.tag_names(text)
    held = list(dict.fromkeys(held))
    return [f"all_tables: tags: {name} is no Script tag of any table it answers for"
            f"{_nearest(name, held) or _their_tags(held)}"
            for name in named if name not in held]


def _tables_to_answer(name: str, texts: dict[str, str]) -> list[str]:
    """The tables a Key or a type given under all_tables is for, by `name`, "key" or "types":
    each of `texts`' tables that leaves one open, or every one of them when none does."""
    kind = decisions.KEY if name == decisions.ANSWERS[decisions.KEY] else decisions.GUESSED_TYPE
    still_open = [table for table, text in texts.items()
                  if decisions.open_decisions(text, table, (kind,))]
    return still_open or list(texts)


def _their_tags(held: list[str]) -> str:
    """What a refusal of a tag under all_tables adds when no tag is close: the tags the
    tables hold, or that they hold none."""
    if not held:
        return "; they hold no Script tag"
    return f"; their Script tags are {in_words(held)}"


def _unmatched_tags(table: str, named: list[str], table_tags: list[str]) -> list[str]:
    """A line naming each tag `named` that the table's TAGS, holding `table_tags`, doesn't
    hold."""
    if not table_tags:
        return [f"{table}: tags: {name}: {table} holds no Script tag, so none can be answered"
                for name in named]
    return [f"{table}: tags: {name} is no Script tag of {table}"
            f"{_nearest_or_all(name, table_tags, 'Script tags')}"
            for name in named if name not in table_tags]


def _nearest(name: str, names: list[str]) -> str:
    """"; did you mean X?" for the name closest to `name` among `names`, case set aside, as
    Hive sets it aside; or "" when none is close."""
    by_lower = {each.lower(): each for each in names}
    close = difflib.get_close_matches(name.lower(), list(by_lower), n=1)
    return f"; did you mean {by_lower[close[0]]}?" if close else ""


def _nearest_or_all(name: str, names: list[str], what: str) -> str:
    """_nearest's question, or, when no name is close, each name of `names`, which are the
    table's `what`."""
    return _nearest(name, names) or f"; its {what} are {in_words(names)}"


def _write_checklist_again(root: Path, table: str) -> None:
    """Write a converted table's checklist.md again, its notes kept, once its Decisions are
    written."""
    checklist = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION / CHECKLIST
    if checklist.is_file():
        text = checklist.read_text(encoding="utf-8")
        checklist.write_text(_checklist_text(root, table, _notes_of(text),
                                             _decisions_notebook_of(text)), encoding="utf-8")


# --- A workbook's Decisions: a table's name, and each source's database table (Toolbox 8.9)


def _name_answered_change(table: str, before: str, after: str) -> dict[str, str]:
    """The new full name a table's answer gives it, by its name, where its NAME line now names
    another table than before; nothing where it keeps its name."""
    old, new = decisions.name_answered(before), decisions.name_answered(after)
    if old is None or new is None or old == new:
        return {}
    return {table: f"{split_table_name(table)[0]}.{new}"}


def _point_sources_answered(root: Path, table: str, before: str, after: str) -> list[str]:
    """Point a converted table's logic, and the Hive it was converted from, at each database
    table its answer to SOURCES gives in place of the one it read before: each qualified name
    written again in its notebook and in its conversion/ Hive; a line saying each."""
    old, new = decisions.sources_answered(before), decisions.sources_answered(after)
    folder = TABLE_FOLDER.path(root, table_stem(table))
    notebook = folder / f"{table_stem(table)}.ipynb"
    lines = []
    for proposed, source in new.items():
        if old.get(proposed) == source:
            continue
        # The logic reads the table through a variable named for it, as runs = ops.runs.
        if notebook.is_file():
            notebook.write_bytes(_renamed_content(notebook, old[proposed], source))
            _import_the_database_of(notebook, old[proposed], source)
        for path in (folder / CONVERSION / IN_DEV, folder / CONVERSION / STATEMENT):
            if path.is_file():
                path.write_text(_qualified_name_renamed(path.read_text(encoding="utf-8"),
                                                        old[proposed], source, any_case=True),
                                encoding="utf-8")
        lines.append(f"{table}: its logic reads {source} now, in place of {old[proposed]}, the "
                     "database table proposed from its workbook.")
    if lines:
        lines += _add_opt_outs_needed(root, table, notebook)
    return lines


def _import_the_database_of(notebook: Path, old: str, new: str) -> None:
    """Import, in a Table notebook's logic, the database of the table `new` its logic reads in
    place of `old`, where the two are in different databases, as from references import crm,
    beside the import of `old`'s, or else first after its `# logic` line."""
    old_database, new_database = split_table_name(old)[0], split_table_name(new)[0]
    found = _logic_cell_of(notebook)
    if old_database == new_database or found is None:
        return
    number, logic = found
    wanted = f"from references import {new_database}"
    if re.search(rf"^{re.escape(wanted)}$", logic, flags=re.MULTILINE):
        return
    beside = re.compile(rf"^from references import {re.escape(old_database)}$", re.MULTILINE)
    if beside.search(logic):
        logic = beside.sub(f"\\g<0>\n{wanted}", logic, count=1)
    else:
        first, _, rest = logic.partition("\n")
        logic = f"{first}\n{wanted}\n{rest}"
    write_cell_text(notebook, number, logic)


def _add_opt_outs_needed(root: Path, table: str, notebook: Path) -> list[str]:
    """Add to a Table notebook's logic each opt-out its refusals now name, marked `#
    CONVERSION:`, as a Conversion adds them, such as reads_all_partitions=True for a table
    it reads now that has Partitions: a line saying each."""
    found = _logic_cell_of(notebook)
    if found is None:
        return []
    number, logic = found
    logic, _, added, _ = _with_opt_outs_needed(root, logic)
    if not added:
        return []
    write_cell_text(notebook, number, logic)
    return [f"{table}: added {opt_out} to its logic, marked # CONVERSION:: without it the "
            f"Toolbox refuses it, saying: {refused.rstrip('.')}." for opt_out, refused in
            added.items()]


def _qualified_name_renamed(text: str, old: str, new: str, *, any_case: bool = False) -> str:
    """Text with each `db.table` name `old` written `new`, never inside a longer name; in any
    case where `any_case`, as Hive reads a name, so a workbook's Table1 in its Hive is
    ops.table1's."""
    return re.sub(rf"(?<![\w.]){re.escape(old)}(?!\w)", new, text,
                  flags=re.IGNORECASE if any_case else 0)


def _rename_problems(root: Path, table: str, name: object) -> list[str]:
    """Why a converted table can't be renamed to the short name `name`, a line each: a name
    that isn't a plain lowercase one or is taken, a table made in dev already, or one another
    table's logic reads."""
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        return [f"{table}: name: give a plain lowercase name, letters, digits and _, starting "
                f'with a letter, such as "runs_by_job", or "{decisions.ACCEPT_PROPOSED}", not '
                f"{name!r}"]
    new = f"{split_table_name(table)[0]}.{name}"
    if new != table and REFERENCE.path(root, table_stem(new)).exists():
        return [f"{table}: name: {new} has a Table reference already: give another name"]
    if workflows.was_sent(root, "create", table):
        return [f"{table}: name: {table} is created in dev already, as admin/sent.csv records, "
                "so it keeps its name: drop it with admin.drop_table first to rename it"]
    readers = _tables_reading(root, table)
    if readers:
        return [f"{table}: name: {in_words(readers)} read {table}, so it keeps its name"]
    return []


def _tables_reading(root: Path, table: str) -> list[str]:
    """Each other table of the Project whose Table notebook imports `table`'s Table
    reference."""
    imported = f"references.{table_stem(table)} import"
    readers = []
    for stem in TABLE_FOLDER.found(root):
        notebook = TABLE_FOLDER.path(root, stem) / f"{stem}.ipynb"
        if stem != table_stem(table) and notebook.is_file() and imported in notebook.read_text(
                encoding="utf-8"):
            readers.append(TABLE_FOLDER.name_of(stem))
    return readers


def rename_converted_tables(root: Path, renamed: dict[str, str]) -> list[str]:
    """Rename each table a Conversion made, by its full name, to the full name `renamed` gives
    it, before it is created in dev: with it, the table made from its workbook final's Total
    Row, named for it. Its Table folder and its Table reference move, its
    name is written again in each of their files and in its batch's record, batch.md and
    scripts/, and its registry rows follow; a line saying each. The answer to a "name"
    Decision renames through it; so may any change that names a converted table afresh, as a
    table per value of a Pivot filter does (ticket 08). Refused where a table can't be
    renamed, as `_rename_problems` says."""
    lines = []
    for table, name in renamed.items():
        family = _tables_named_with(root, table, name)
        problems = []
        for old, new in family.items():
            problems += _rename_problems(root, old, split_table_name(new)[1])
        if problems:
            refuse(what=f"rename_converted_tables can't rename {table}: {'; '.join(problems)}.",
                   why="A table's name is in each of its files and in the tables that read it, "
                   "and in dev once it is created.",
                   fix="Rename it before it is created in dev, to a name no table has.",
                   error=ValueError)
        for old, new in family.items():
            _rename_converted_table(root, old, new)
            folder, reference = TABLE_FOLDER.shown(table_stem(new)), REFERENCE.shown(
                table_stem(new))
            lines.append(f"Renamed {old} to {new}: its Table folder is {folder} now, its Table "
                         f"reference {reference}, and its batch names it so.")
    if lines:
        _write_databases(root)
    return lines


def _tables_named_with(root: Path, table: str, name: str) -> dict[str, str]:
    """Each table renamed with `table` renamed to `name`, by its full name, and its new one:
    the table, and the table its batch made from the Total Row of the workbook final it came
    from, its name the new one and `_total_row`."""
    database, short = split_table_name(table)
    family = {table: f"{database}.{split_table_name(name)[1]}"}
    for batch in _batch_names(root):
        origins = workbook_conversion.final_origins_of_batch(root, batch)
        if table not in origins:
            continue
        base = origins[table].final.partition(" (")[0]
        for other, origin in origins.items():
            other_short = split_table_name(other)[1]
            same_final = origin.workbook == origins[table].workbook
            if (other != table and same_final and origin.final.startswith(f"{base} (")
                    and other_short.startswith(short)):
                family[other] = f"{family[table]}{other_short[len(short):]}"
    return family


def _batch_names(root: Path) -> list[str]:
    """Each batch the convert Workflow made, open or finished, by its name."""
    found = [path.parent.name for path in (root / BATCHES).glob(f"*/{BATCH_RECORD}")]
    return found + [path.parent.name
                    for path in (root / BATCHES / FINISHED).glob(f"*/{BATCH_RECORD}")]


def _rename_converted_table(root: Path, old: str, new: str) -> None:
    """Rename one converted table, a copy then a removal: its Table reference and Table
    folder written at `new`'s paths, each file's text naming it again, a location= placed
    under location_root placed in its own folder again, the old ones moved to admin/removed/;
    then its batch's record and registry rows."""
    moved = _write_table_files_as(root, old, new)
    reference = REFERENCE.path(root, table_stem(new))
    reference.write_text(_with_location_for_its_new_name(root, reference.read_text(
        encoding="utf-8"), new, keep_answered=True), encoding="utf-8")
    _archive_converted_table(root, old)
    _rename_in_batch_records(root, old, new, moved)
    Registry(root).add([(REFERENCE, new), (TABLE_FOLDER, new)], unchecked.now())
    _write_checklist_again(root, new)


def _write_table_files_as(root: Path, old: str, new: str) -> dict[str, str]:
    """Write a converted table's Table reference and each file of its Table folder again at
    `new`'s paths, each file's text naming it `new`, the old ones left: each path written, by
    the path it was written from, each as messages show it."""
    old_stem, new_stem = table_stem(old), table_stem(new)
    written = {REFERENCE.shown(old_stem): REFERENCE.shown(new_stem)}
    for path in sorted(TABLE_FOLDER.path(root, old_stem).rglob("*")):
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            written[relative] = relative.replace(old_stem, new_stem)
    contents = {after: _renamed_content(root / before, old, new)
                for before, after in written.items()}
    for after, content in contents.items():
        (root / after).parent.mkdir(parents=True, exist_ok=True)
        (root / after).write_bytes(content)
    return written


def _archive_converted_table(root: Path, table: str) -> None:
    """Move a converted table's Table folder and Table reference to admin/removed/, and mark
    their registry rows removed."""
    stem, now = table_stem(table), unchecked.now()
    registry = Registry(root)
    for kind in (TABLE_FOLDER, REFERENCE):
        if kind.path(root, stem).exists():
            kind.archive(root, stem, now)
        registry.mark_removed(kind, table, now)


def _renamed_content(path: Path, old: str, new: str) -> bytes:
    """A file's content with the table `old`'s name written `new`, as _table_renamed writes
    it: in a notebook, cell by cell, its variable too; in a Table reference, its variable too;
    in any other file, its full name and its stem."""
    if path.suffix == ".ipynb":
        return notebook_bytes([(kind, _table_renamed(text, old, new, True))
                               for kind, text in read_cells(path)])
    text = _table_renamed(path.read_text(encoding="utf-8"), old, new, path.suffix == ".py")
    return text.encode("utf-8")


def _table_renamed(text: str, old: str, new: str, names_its_variable: bool) -> str:
    """A file's text with a table's name written again: its full name, its stem, and, in a
    Table reference or a notebook, its Table reference's variable, its short name, never
    inside a longer name, an attribute or quotes."""
    text = _qualified_name_renamed(text, old, new)
    text = re.sub(rf"(?<!\w){re.escape(table_stem(old))}(?!\w)", table_stem(new), text)
    if names_its_variable:
        old_short, new_short = split_table_name(old)[1], split_table_name(new)[1]
        text = re.sub(rf"(?<![\w.\"']){re.escape(old_short)}(?![\w\"'])", new_short, text)
    return text


def _batches_listing(root: Path, tables: list[str]) -> list[tuple[str, dict[str, object]]]:
    """Each batch whose record lists one of `tables` among the tables it made, by its name,
    with its record."""
    found = []
    for batch in _batch_names(root):
        record = workflows.batch_record(root, batch)
        if any(table in record.get("tables", []) for table in tables):
            found.append((batch, record))
    return found


def _rename_in_batch_records(root: Path, old: str, new: str, moved: dict[str, str]) -> None:
    """Write each batch's record, batch.md and kept script naming the table `old` again as
    `new`, each file `moved` gives by its path recorded at its new path with the hash it had
    before, so converting again keeps it as a file changed since."""
    old_short, new_short = split_table_name(old)[1], split_table_name(new)[1]
    for batch, record in _batches_listing(root, [old]):
        record = _record_renamed(record, old, new)
        files = record["files"]
        for before, after in moved.items():
            if before in files:
                hash_before = files.pop(before)
                files[after] = hash_before
        index = workflows.batch_record_path(root, batch).parent
        script = index / BATCH_SCRIPTS / f"{old_short}.hql"
        if script.is_file():
            script.rename(index / BATCH_SCRIPTS / f"{new_short}.hql")
        batch_list = index / BATCH_LIST
        text = _table_renamed(batch_list.read_text(encoding="utf-8"), old, new, False)
        batch_list.write_text(text.replace(f"{BATCH_SCRIPTS}/{old_short}.hql",
                                           f"{BATCH_SCRIPTS}/{new_short}.hql")
                              .replace(f" {old_short}.hql", f" {new_short}.hql"),
                              encoding="utf-8")
        workflows.write_batch_record(root, batch, record)


def _record_renamed(record: dict[str, object], old: str, new: str) -> dict[str, object]:
    """A batch's record with the table `old` named `new` in each list and by each key."""
    renamed = dict(record)
    for key in ("tables", "seeded"):
        renamed[key] = [new if each == old else each for each in record.get(key, [])]
    for key in ("originals", PIVOT_FILTERS, WORKBOOK_FINALS):
        if key in record:
            renamed[key] = {new if each == old else each: value
                            for each, value in record[key].items()}
    for filters in renamed.get(PIVOT_FILTERS, {}).values():
        for each in filters:
            if each["final"] == old:
                each["final"] = new
    return renamed


# --- A Pivot filter's Decision (Toolbox 8.9, ticket 08) --------------------------------------

# What a table a Pivot filter's answers rewrote keeps in its conversion/: the table it was
# converted as, the Hive it was converted from, the value each "tables" answer holds it to,
# and the in_dev.hql the answers last wrote, which tells it from one convert wrote again.
PIVOT_FILTER_RECORD = "pivot_filters.json"
# The note a table per value's checklist opens its notes with.
MADE_BY_PIVOT_FILTERS = "Made by its Pivot filters' answers: "


@dataclasses.dataclass
class _PivotFilterTables:
    """The tables a Pivot filter's answers made of one converted table: `converted_as`, its
    name as converted; the Hive it was converted from, its conversion/statement.hql and
    in_dev.hql then, each naming it so; each table made of it now, by its full name, with the
    value each "tables" answer holds it to, by the Pivot filter's name; and its Pivot filters
    and their answers, each by its name in PIVOT_FILTERS; and each of the tables made whose
    in_dev.hql was changed since the answers wrote it, which answering again would write
    over."""

    converted_as: str
    statement: str
    in_dev: str
    made: dict[str, dict[str, object]]
    keyed: dict[str, ConvertedPivotFilter]
    answers: dict[str, decisions.PivotFilterAnswer]
    changed: list[str]


def _pivot_filter_report_lines(files: _BatchFiles) -> list[str]:
    """What convert's report says of the batch's Pivot filters: what keeping one means, each
    table holding one, and that each is a Decision that can keep every value instead."""
    held = []
    for table, filters in files.pivot_filters.items():
        if filters:
            said = in_words([pivot_filters.pivot_filter_in_words(each) for each in filters])
            held.append(f"{table}, where {said}")
    if not held:
        return []
    return ["Kept each Pivot filter as converted, so each of these tables holds only the rows "
            "the PivotTable's filter or slicer selected when the workbook was last saved: "
            f"{'; '.join(held)}. Each is a Decision of its table, which can keep every value "
            'instead: answer "pivot_filters" in the decisions cell, as each table\'s '
            "checklist says, with how many tables each answer makes."]


def _pivot_filters_blocks(filters: list[ConvertedPivotFilter]) -> list[list[str]]:
    """The PIVOT_FILTERS a table's Table reference holds, a line for each of its Pivot
    filters: none for a table with none."""
    if not filters:
        return []
    keyed = pivot_filters.pivot_filter_keys(filters)
    return [decisions.pivot_filters_block(
        {key: pivot_filters.pivot_filter_line_text(key, keyed) for key in keyed})]


def _pivot_filter_notes(table: str, filters: list[ConvertedPivotFilter],
                        text: str) -> list[str]:
    """The note of each Pivot filter's Decision in a table's checklist, `text` the Hive it was
    converted from: what it shows, and what each answer makes of it."""
    keyed = pivot_filters.pivot_filter_keys(filters)
    return [pivot_filters.pivot_filter_note(table, key, keyed, text) for key in keyed]


def _keyed_pivot_filters(root: Path, table: str) -> dict[str, ConvertedPivotFilter]:
    """Each Pivot filter of a converted table, by its name in PIVOT_FILTERS, as its batch's
    record keeps them: none for a table no batch made, or with none."""
    for batch in _batch_names(root):
        filters = pivot_filters.pivot_filters_of_batch(root, batch).get(table)
        if filters:
            return pivot_filters.pivot_filter_keys(filters)
    return {}


def _pivot_filter_record_of(root: Path, table: str) -> dict[str, object] | None:
    """What a table's conversion/pivot_filters.json keeps, as _write_pivot_filter_table
    wrote it, whatever its in_dev.hql holds now: None where it has none."""
    path = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION / PIVOT_FILTER_RECORD
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# What a table's conversion/in_dev.hql is, since its Pivot filters' answers wrote it.
_AS_ANSWERED = "as answered"
_CONVERTED_AGAIN = "converted again"
_CHANGED = "changed"


def _in_dev_since_answered(root: Path, table: str, record: dict[str, object]) -> str:
    """What a table's conversion/in_dev.hql is, `record` its pivot_filters.json: as its Pivot
    filters' answers wrote it; written afresh by a convert run again, as its batch's record
    says, which makes it the Hive the table was converted from; or changed since otherwise,
    as by hand, which an answer written from the Hive it was converted from would write
    over."""
    path = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION / IN_DEV
    if workflows.file_text(path) == record.get("written"):
        return _AS_ANSWERED
    relative = path.relative_to(root).as_posix()
    for batch in _batch_names(root):
        written = workflows.batch_record(root, batch).get("files", {})
        if relative in written and path.is_file():
            if written[relative] == _hash(path.read_bytes()):
                return _CONVERTED_AGAIN
            break
    return _CHANGED


def _pivot_filter_tables(root: Path, table: str) -> _PivotFilterTables:
    """The tables a Pivot filter's answers made of the table `table` is, or was made from, and
    its Pivot filters with the answers its Table reference holds: the table alone, and the
    Hive in its conversion/, where no answer rewrote it. Which tables were made, and each one's
    value, are read from each one's pivot_filters.json whatever its in_dev.hql holds now; the
    Hive it was converted from is the one in its conversion/ only where a convert run again
    wrote it afresh."""
    keyed = _keyed_pivot_filters(root, table)
    answers = {key: decisions.PivotFilterAnswer(answer) for key, answer in
               decisions.pivot_filter_answers(workflows.file_text(
                   REFERENCE.path(root, table_stem(table)))).items()}
    record = _pivot_filter_record_of(root, table)
    folder = TABLE_FOLDER.path(root, table_stem(table)) / CONVERSION
    if record is None:
        return _PivotFilterTables(table, workflows.file_text(folder / STATEMENT),
                                  workflows.file_text(folder / IN_DEV), {table: {}}, keyed,
                                  answers, [])
    converted_as = str(record["converted_as"])
    statement, in_dev = str(record["statement"]), str(record["in_dev"])
    if _in_dev_since_answered(root, table, record) == _CONVERTED_AGAIN:
        statement = _qualified_name_renamed(workflows.file_text(folder / STATEMENT), table,
                                            converted_as)
        in_dev = _qualified_name_renamed(workflows.file_text(folder / IN_DEV), table,
                                         converted_as)
    made, changed = {}, []
    for stem in TABLE_FOLDER.found(root):
        name = TABLE_FOLDER.name_of(stem)
        other = _pivot_filter_record_of(root, name)
        if other is not None and other["converted_as"] == converted_as:
            made[name] = {key: pivot_filters.value_of_json(value)
                          for key, value in other["slice"].items()}
            if _in_dev_since_answered(root, name, other) == _CHANGED:
                changed.append(name)
    return _PivotFilterTables(converted_as, statement, in_dev, made, keyed, answers, changed)


def _unmatched_pivot_filter_answers(root: Path, table: str, answer: dict[str, object],
                                    reference_text: str) -> list[str]:
    """A line naming each part of one table's "pivot_filters" that can't be written: a table
    with no Pivot filter, a filter it doesn't have, an answer that is none of the four or
    that its Hive can't take; and, for answers that change its tables, one created in dev
    already, a table per value's name another table has, or a table read by another that the
    answers take away."""
    given = answer.get(decisions.ANSWERS[decisions.PIVOT_FILTER])
    if not isinstance(given, dict):
        return []
    if not decisions.pivot_filter_answers(reference_text):
        return [f"{table}: pivot_filters: {table} has no Pivot filter to decide: only a table "
                "made from a PivotTable that leaves rows out has one"]
    tables = _pivot_filter_tables(root, table)
    problems, answers = [], dict(tables.answers)
    for key, value in given.items():
        if key not in tables.answers or key not in tables.keyed:
            problems.append(f"{table}: pivot_filters: {key} is no Pivot filter of {table}"
                            f"{_nearest_or_all(key, list(tables.answers), 'Pivot filters')}")
        elif decisions.is_left_to_fill_in(value):
            continue
        elif value not in (*decisions.PivotFilterAnswer, decisions.ACCEPT_PROPOSED):
            problems.append(f'{table}: pivot_filters: {key}: give "keep", "fold", "batch" or '
                            f'"tables", not {value!r}')
        else:
            answers[key] = decisions.PivotFilterAnswer.KEEP
            if value != decisions.ACCEPT_PROPOSED:
                answers[key] = decisions.PivotFilterAnswer(value)
            problem = pivot_filters.answer_problem(tables.in_dev, tables.keyed[key],
                                                   answers[key])
            if problem is not None:
                problems.append(f"{table}: pivot_filters: {key}: {problem}")
    if problems or answers == tables.answers:
        return problems
    return _pivot_filter_tables_problems(root, table, dataclasses.replace(tables,
                                                                         answers=answers))


def _changed_since_answered(table: str, changed: list[str]) -> str:
    """Why a table's Pivot filters can't be answered again while the in_dev.hql of a table
    their answers made, each of `changed`, was changed since they wrote it."""
    paths = [f"{TABLE_FOLDER.shown(table_stem(name))}{CONVERSION}/{IN_DEV}" for name in changed]
    return (f"{table}: pivot_filters: {in_words(paths)} "
            f"{singular_or_plural(len(paths), 'is', 'are')} no longer the Hive its Pivot "
            "filters' answers wrote, and answering them again writes each table they made "
            "again from the Hive it was converted from, over that change: convert the batch "
            "again first, answering \"overwrite\" for it when convert stops, which writes it "
            "afresh from its scripts and moves yours to admin/removed/, then answer again")


def _pivot_filter_tables_problems(root: Path, table: str,
                                  tables: _PivotFilterTables) -> list[str]:
    """Why a table's Pivot filters can't take answers that change its tables, `tables`
    holding them, a line each: a table made of it whose in_dev.hql was changed since the
    answers wrote it, a table made of it created in dev already, a table per value's name
    another table has, or a table another reads that the answers take away."""
    if tables.changed:
        return [_changed_since_answered(table, tables.changed)]
    said = f"{table}: pivot_filters"
    created = [made for made in tables.made if workflows.was_sent(root, "create", made)]
    if created:
        return [f"{said}: {in_words(created)} is created in dev already, as admin/sent.csv "
                "records, so its Pivot filters keep their answers: drop it with "
                "admin.drop_table first to answer them again"]
    slices = pivot_filters.table_slices(tables.converted_as, tables.keyed, tables.answers)
    problems = [f"{said}: {name} has a Table reference already, which a table per value needs"
                for name in slices if name not in tables.made
                and REFERENCE.path(root, table_stem(name)).exists()]
    for made in tables.made:
        readers = [each for each in _tables_reading(root, made) if each not in tables.made]
        if made not in slices and readers:
            problems.append(f"{said}: {in_words(readers)} read {made}, which these answers "
                            "take away")
    return problems


def _rename_and_write_pivot_filters(root: Path, renamed: dict[str, str],
                                    filters_answered: list[str]) -> list[str]:
    """Rename each table a "name" answer renames, then write again each table whose Pivot
    filters' answers changed, by the name it has then: a table renamed moves its Total Row's
    table with it. A line saying each."""
    moved = {}
    for table, name in renamed.items():
        moved.update(_tables_named_with(root, table, name))
    lines = rename_converted_tables(root, renamed)
    return lines + _write_pivot_filters_answered(root, [moved.get(table, table)
                                                        for table in filters_answered])


def _write_pivot_filters_answered(root: Path, tables: list[str]) -> list[str]:
    """Write again each table a Pivot filter's answer changed, and the tables its answers make
    of it, a table per value made or taken away: a line saying each."""
    lines, done = [], set()
    for table in tables:
        if table in done or not REFERENCE.path(root, table_stem(table)).is_file():
            continue
        made, written = _write_pivot_filter_tables(root, table)
        done |= set(made)
        lines += written
    if lines:
        _write_databases(root)
    return lines


def _write_pivot_filter_tables(root: Path, table: str) -> tuple[list[str], list[str]]:
    """Make the tables a Pivot filter's answers, as `table`'s Table reference holds them, give
    of the table it was converted as: renamed, copied for a table per value, or taken away,
    and each written again from the Hive it was converted from. The tables it made, and a line
    saying each change."""
    tables = _pivot_filter_tables(root, table)
    slices = pivot_filters.table_slices(tables.converted_as, tables.keyed, tables.answers)
    lines, template = [], table
    if table not in slices:
        template = list(slices)[0]
        if template in tables.made:
            lines += _remove_pivot_filter_table(root, template)
        _rename_converted_table(root, table, template)
    made = [name for name in slices if name != template]
    for name in made:
        if name in tables.made:
            _remove_pivot_filter_table(root, name)
        _copy_converted_table(root, template, name)
    lines += _tables_made_lines(table, template, made, slices[template])
    for name in tables.made:
        if name not in slices and REFERENCE.path(root, table_stem(name)).exists():
            lines += _remove_pivot_filter_table(root, name)
    _place_in_batch_records(root, list(slices))
    for name, held in slices.items():
        lines += _write_pivot_filter_table(root, tables, name, held)
    return list(slices), lines


def _tables_made_lines(table: str, template: str, made: list[str],
                       held: dict[str, object]) -> list[str]:
    """What write_decisions says of the tables a Pivot filter's answers made of `table`: the
    table become `template`, the first value's table, with `made` beside it, a table per
    value; or the one table again, where `table` was a table per value."""
    if template == table and not made:
        return []
    if not held:
        return [f"{table} became {template} again, one table, as its Pivot filters' answers "
                "make no table per value now."]
    values = in_words([pivot_filters.value_shown(value) for value in held.values()])
    lines = [f"{table} became {template}, the table of its first value, {values}"]
    if made:
        lines[0] += (f", and {counted(len(made), 'more table')} "
                     f"{singular_or_plural(len(made), 'was', 'were')} made beside it, one per "
                     f"value: {in_words(made)}")
    return [f"{lines[0]}."]


def _write_pivot_filter_table(root: Path, tables: _PivotFilterTables, name: str,
                              held: dict[str, object]) -> list[str]:
    """Write one table a Pivot filter's answers make again from the Hive it was converted
    from, each condition as its answer says, `held` the value each "tables" answer holds it
    to: its conversion/ Hive, its notebook's logic, its Table reference's columns, partition
    columns, Key and Script tags, and its checklist. The lines saying so, and each Decision
    of it open."""
    answered = [(written, tables.answers.get(key, decisions.PivotFilterAnswer.KEEP),
                 held.get(key)) for key, written in tables.keyed.items()]
    # Its query, which the compare step reads, gives every batch's rows: compared on one
    # Partition, they are the rows that one write inserts.
    statement_hive = pivot_filters.hive_answered(tables.statement, answered, pretty=True,
                                                 every_batch=True)
    if not statement_hive.rstrip().endswith(";"):
        statement_hive += ";\n"
    in_dev = _qualified_name_renamed(pivot_filters.hive_answered(tables.in_dev, answered),
                                     tables.converted_as, name)
    folder = TABLE_FOLDER.path(root, table_stem(name)) / CONVERSION
    (folder / STATEMENT).write_text(
        _qualified_name_renamed(statement_hive, tables.converted_as, name), encoding="utf-8")
    (folder / IN_DEV).write_text(in_dev, encoding="utf-8")
    (folder / COMPARED).unlink(missing_ok=True)
    hive_read = _converted_query(f"project.write_decisions(...) on {name}", in_dev, root,
                                 split_table_name(name)[0])
    _write_pivot_filter_logic(root, name, tables, hive_read, in_dev)
    record = {"converted_as": tables.converted_as, "statement": tables.statement,
              "in_dev": tables.in_dev, "written": in_dev,
              "slice": {key: pivot_filters.json_value(value) for key, value in held.items()}}
    (folder / PIVOT_FILTER_RECORD).write_text(json.dumps(record, indent=1, sort_keys=True),
                                              encoding="utf-8")
    _write_pivot_filter_checklist(root, name, tables, held)
    said = (f"{name}: wrote its logic, its Table reference and its {CONVERSION}/ Hive again "
            f"for its Pivot filters' answers: "
            f"{pivot_filters.answers_in_words(tables.keyed, tables.answers, held)}.")
    return [said, *_still_open_lines(name, workflows.file_text(
        REFERENCE.path(root, table_stem(name))))]


def _write_pivot_filter_logic(root: Path, name: str, tables: _PivotFilterTables,
                              hive_read: converting.ConvertedQuery, in_dev: str) -> None:
    """Write a table's notebook again from the Hive its Pivot filters' answers give, and its
    Table reference's columns, partition columns, Key and Script tags from the logic built,
    each batch's Script tag with the answer proposed for it."""
    logic, built, _, _ = _logic_with_opt_outs(root, hive_read)
    whole_hive = in_dev if hive_read.kept_whole else None
    batch, made_for = _batch_of(root, name)
    stem = table_stem(name)
    (root / table_notebook(stem)).write_bytes(notebook_bytes(
        _saved_table_cells(name, batch, made_for, hive_read, logic, whole_hive)))
    had = _reference_types(root).get(name, {})
    # A query kept whole as Hive gives no outputs: its columns are kept as they were.
    columns = dict(had)
    if isinstance(built, Statement):
        columns = {column_name: column._type or "" for column, column_name in built._outputs}
    partitions = list(hive_read.partition_columns)
    for column in partitions:
        columns.setdefault(column, _type_read(root, hive_read, column))
    proposed = _proposed_keys(built, partitions)
    grain_added = [pivot_filters.column_name(written.field)
                   for key, written in tables.keyed.items()
                   if tables.answers.get(key) in (decisions.PivotFilterAnswer.FOLD,
                                                  decisions.PivotFilterAnswer.BATCH)]
    given = decisions.LogicColumns(
        columns, partitions, proposed[0] if proposed else None,
        [column for column in grain_added if column not in had],
        _tags_proposed(root, tables, hive_read))
    reference = REFERENCE.path(root, stem)
    text = decisions.with_logic_columns(reference.read_text(encoding="utf-8"), given)
    reference.write_text(_with_name_of(text, split_table_name(name)[1]), encoding="utf-8")


def _tags_proposed(root: Path, tables: _PivotFilterTables,
                   hive_read: converting.ConvertedQuery) -> list[str]:
    """A table's TAGS lines, as converting.tags_block writes them, each Script tag a "batch"
    answer made saying it is the value each run writes, with the answer proposed for it:
    project.new_run_value's, a Run value giving the latest Partition, where its column is a
    partition column of a table the query reads; else a Hivevar, which your scheduler gives
    each run, its default the first value the filter kept."""
    lines = converting.tags_block(hive_read.tag_is_quoted)
    batches = {pivot_filters.tag_name(written.field): written
               for key, written in tables.keyed.items()
               if tables.answers.get(key) == decisions.PivotFilterAnswer.BATCH}
    for number, line in enumerate(lines):
        found = decisions.TAG_LINE.match(line)
        if found is None or decisions.tag_name_of(line) not in batches:
            continue
        proposal, set_up = _batch_proposal(root, hive_read,
                                           batches[decisions.tag_name_of(line)])
        lines[number] = (f"    {found['name']}: {found['value']},  # {found['how']}. Answer it "
                         "with the value each run writes"
                         f"{decisions.tag_proposal_comment(proposal, set_up)}")
    return lines


def _batch_proposal(root: Path, hive_read: converting.ConvertedQuery,
                    written: ConvertedPivotFilter) -> tuple[str, str]:
    """The answer proposed for a batch's Script tag, as Python, and the call that writes it
    first, or "": a Run value project.new_run_value writes, the latest Partition, where the
    filter's column is a partition column of a table the query reads, as a day is; else a
    Hivevar, its default the first value the filter keeps."""
    column = pivot_filters.column_name(written.field)
    for table in hive_read.tables:
        if column in _table_in(root, table)._partitioned_by:
            function = f"latest_{column}"
            return function, (f"project.new_run_value({python_literal(function)}, "
                              f"latest_partition={python_literal(f'{table}.{column}')})")
    default = pivot_filters.value_shown(pivot_filters.batch_default(written))
    return (f"hivevar({python_literal(pivot_filters.tag_name(written.field))}, "
            f"default={python_literal(default)})", "")


def _type_read(root: Path, hive_read: converting.ConvertedQuery, column: str) -> str:
    """A column's type, as the Table reference of the first table a query reads that has it
    gives it; "" where none does."""
    types = _reference_types(root)
    for table in hive_read.tables:
        if column in types.get(table, {}):
            return types[table][column]
    return ""


def _with_name_of(text: str, short: str) -> str:
    """A Table reference's text with its NAME line, where it has one naming another table,
    naming this one, `short`, made: a table per value of a Pivot filter is named for its
    value."""
    lines = text.split("\n")
    for number, line in enumerate(lines):
        found = decisions.NAME_LINE.match(line)
        if found and found["name"] != short:
            lines[number] = f'NAME = "{short}"  # {found["what"]}'
    return "\n".join(lines)


def _write_pivot_filter_checklist(root: Path, name: str, tables: _PivotFilterTables,
                                  held: dict[str, object]) -> None:
    """Write a table's checklist again, its notes kept but each Pivot filter's, written again
    of the table it was converted as, which its answers are about; with a note first saying
    which value of each Pivot filter answered "tables" it holds, where it is a table per
    value."""
    checklist = TABLE_FOLDER.path(root, table_stem(name)) / CONVERSION / CHECKLIST
    text = workflows.file_text(checklist)
    notes = [note for note in _notes_of(text)
             if not note.startswith((MADE_BY_PIVOT_FILTERS, pivot_filters.NOTE_START))]
    notes += _pivot_filter_notes(tables.converted_as, list(tables.keyed.values()),
                                 tables.in_dev)
    if held:
        values = [f"{tables.keyed[key].field} {pivot_filters.value_shown(value)}"
                  for key, value in held.items()]
        notes.insert(0, f"{MADE_BY_PIVOT_FILTERS}this table holds the rows of "
                        f"{in_words(values)} alone, a table per value of the table it was "
                        "converted as.")
    checklist.write_text(_checklist_text(root, name, notes, _decisions_notebook_of(text)),
                         encoding="utf-8")


def _batch_of(root: Path, table: str) -> tuple[str, str]:
    """The batch that made a table, by its name, and the Workflow it was made for, when not
    convert's; ("", "") where no batch did."""
    found = _batches_listing(root, [table])
    if not found:
        return "", ""
    batch, record = found[0]
    return batch, str(record.get("made_for", ""))


def _copy_converted_table(root: Path, old: str, new: str) -> None:
    """Copy a converted table's Table reference and Table folder as `new`'s, each file's text
    naming it again, its location= its own, as a new table's is; then its batch's record and
    the registry."""
    _write_table_files_as(root, old, new)
    reference = REFERENCE.path(root, table_stem(new))
    reference.write_text(_with_location_for_its_new_name(root, reference.read_text(
        encoding="utf-8"), new, keep_answered=False), encoding="utf-8")
    for batch, record in _batches_listing(root, [old]):
        workflows.write_batch_record(root, batch, _record_copied(record, old, new))
    Registry(root).add([(REFERENCE, new), (TABLE_FOLDER, new)], unchecked.now())


def _record_copied(record: dict[str, object], old: str, new: str) -> dict[str, object]:
    """A batch's record with the table `new` beside `old`, a copy of it: in each list and by
    each key, its Pivot filters' records naming it. The workbook final `old` came from stays
    its alone, so converting again names the final as before, and the Workbook check reads
    it, not each slice of it."""
    copied = dict(record)
    for key in ("tables", "seeded"):
        if old in record.get(key, []):
            copied[key] = [*record[key], new]
    for key in ("originals", PIVOT_FILTERS):
        if old in record.get(key, {}):
            copied[key] = {**record[key], new: json.loads(json.dumps(record[key][old]))}
    for each in copied.get(PIVOT_FILTERS, {}).get(new, []):
        each["final"] = new
    return copied


def _remove_pivot_filter_table(root: Path, table: str) -> list[str]:
    """Take away a table a Pivot filter's answers no longer make: its Table folder and Table
    reference moved to admin/removed/, its registry rows marked removed, and its batch's
    record naming it no more; a line saying so."""
    _archive_converted_table(root, table)
    for batch, record in _batches_listing(root, [table]):
        for key in ("tables", "seeded"):
            record[key] = [each for each in record.get(key, []) if each != table]
        for key in ("originals", PIVOT_FILTERS, WORKBOOK_FINALS):
            record.get(key, {}).pop(table, None)
        workflows.write_batch_record(root, batch, record)
    stem = table_stem(table)
    return [f"Moved {TABLE_FOLDER.shown(stem)} and {REFERENCE.shown(stem)} to admin/removed/: "
            f"its Pivot filters' answers no longer make {table}."]


def _place_in_batch_records(root: Path, tables: list[str]) -> None:
    """Put the tables a Pivot filter's answers make in the order given, in each batch's record
    of its tables, where the first of them stands."""
    for batch, record in _batches_listing(root, tables):
        listed = record.get("tables", [])
        at = min(listed.index(table) for table in tables if table in listed)
        rest = [each for each in listed if each not in tables]
        record["tables"] = [*rest[:at], *[table for table in tables if table in listed],
                            *rest[at:]]
        workflows.write_batch_record(root, batch, record)


def table_reference(name: str) -> Table:
    """A table's Table reference in your Project, by the table's name.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("references/mart__daily_runs.py").write_text(
    ...     'from sqlglot_composer import Table\\n\\n'
    ...     'daily_runs = Table("mart.daily_runs", columns={"job_id": "bigint"})\\n')
    >>> project.table_reference("mart.daily_runs")
    Table('mart.daily_runs', columns: job_id)

    It reads the table's file, references/<db>__<table>.py, as it is now, from anywhere in
    the Project, for a notebook that has a table's name, such as a Workflow's, and needs its
    Table reference, as an Admin statement does. Elsewhere, import it: from
    references.mart__daily_runs import daily_runs. It refuses a table with no file there.
    """
    call = f"project.table_reference({python_literal(name)})"
    root = _project_root(call)
    if not REFERENCE.path(root, table_stem(name)).is_file():
        refuse(
            what=f"{call}: there is no {REFERENCE.shown(table_stem(name))}.",
            why="It reads a table's Table reference from its file in references/.",
            fix="Check the name, or write its Table reference first, with "
            "project.add_references(...).",
            error=FileNotFoundError,
        )
    return _table_in(root, name)


def _table_in(root: Path, name: str) -> Table:
    """A table's Table reference, as its file in references/ holds it now."""
    short = split_table_name(name)[1]
    return run_logic(root, f"from references.{table_stem(name)} import {short}",
                     "table_reference")[short]


def _refuse_partition_given(call: str, removed: dict[str, object]) -> None:
    """Refuse the partition= of 8.4, one Partition compared in place of the latest, which 8.5
    replaced with partitions=, a list of them compared besides it: the message names the
    partitions= to pass in its place."""
    if "partition" not in removed:
        return
    given = removed["partition"]
    in_a_list = PARTITIONS_EXAMPLE
    if isinstance(given, dict):
        in_a_list = python_literal([given])
    instead = f"Pass partitions={in_a_list} instead"
    if given is None:
        instead = (f"Leave partition= out to compare the latest Partition alone, or pass "
                   f"partitions={in_a_list} to compare others too")
    refuse(
        what=f"{call} was given partition=, which Toolbox 8.5 replaced with partitions=.",
        why="It compares the latest Partition both tables hold, and then each Partition "
        "partitions= lists besides it, so it takes a list of them: one Partition is a list "
        "of one.",
        fix=f"{instead}. In the convert notebook, set PARTITIONS in the names cell, such as "
        f"PARTITIONS = {in_a_list}, which step 6's cell passes as partitions=PARTITIONS.",
    )


def _partitions_to_compare(call: str, partitions: object,
                        read: dict[str, Table]) -> list[dict[str, object]]:
    """The Partitions a compare_batch call lists, none when `partitions` is None, each
    refused that SHOW PARTITIONS could never list or that no table compared is partitioned
    by."""
    if partitions is None:
        return []
    if not isinstance(partitions, list):
        refuse(
            what=f"{call}: partitions= is {partitions!r}, not a list of Partitions.",
            why="It compares the latest Partition both tables hold, then each Partition the "
            "list holds, each a dict of its partition columns' values.",
            fix=f"Give it as a list, such as {PARTITIONS_EXAMPLE}, in the convert notebook's "
            "PARTITIONS, or [] to compare the latest Partition alone.",
            given=partitions, call=call,
        )
    for partition in partitions:
        _refuse_a_partition_not_a_dict(call, partition)
        _refuse_a_partition_in_quotes(call, partition)
        _refuse_a_partition_no_table_has(call, partition, read)
    return partitions


def _refuse_a_partition_not_a_dict(call: str, partition: object) -> None:
    """Refuse a Partition partitions= lists that isn't a dict of each partition column's
    value."""
    if isinstance(partition, dict):
        return
    refuse(
        what=f"{call}: partitions= holds {partition!r}, not a dict of each partition column's "
        "value.",
        why="A Partition is named by its columns' values, as SHOW PARTITIONS lists them.",
        fix=f"Give each as a dict, such as {PARTITIONS_EXAMPLE}, in the convert notebook's "
        "PARTITIONS, or [] to compare the latest Partition both tables hold alone.",
        given=partition, call=call,
    )


def _refuse_a_partition_in_quotes(call: str, partition: dict[str, object]) -> None:
    """Refuse a Partition partitions= lists whose value is written in quotes of its own: SHOW
    PARTITIONS lists dt=2026-09-24, so no Partition is dt='2026-09-24', and the compare would
    fail on a Partition that is there."""
    quoted = [column for column, value in partition.items()
              if isinstance(value, str) and _in_quotes_of_its_own(value)]
    if quoted:
        refuse(
            what=f"{call}: partitions= gives {in_words(quoted)} in quotes of its own, "
            f"{partition!r}.",
            why="A Partition's value is written as SHOW PARTITIONS lists it, dt=2026-09-23, "
            "with no quotes: one in quotes matches no Partition, and the table would fail.",
            fix=f"Give it with no quotes of its own, as {PARTITIONS_EXAMPLE}.",
            error=ValueError,
        )


# A partitions= as a refusal shows it.
PARTITIONS_EXAMPLE = '[{"dt": "2026-09-23"}]'


def _in_quotes_of_its_own(value: str) -> bool:
    """Whether a value is written in quotes of its own, single or double, as '2026-09-23'
    is."""
    return len(value) > 1 and value[0] in "'\"" and value[-1] == value[0]


def _refuse_a_partition_no_table_has(call: str, partition: dict[str, object],
                                     read: dict[str, Table]) -> None:
    """Refuse a Partition partitions= lists that names a column none of the tables compared is
    partitioned by, as a name spelt wrong: every compare would leave it out."""
    columns: list[str] = []
    for table in read.values():
        if set(partition) <= set(table._partitioned_by):
            return
        columns += table._partitioned_by
    refuse(
        what=f"{call}: partitions= names {in_words(list(partition))}, which no table it "
        "compares is partitioned by.",
        why="Each table would be compared on its latest Partition alone, without the one you "
        "asked for.",
        fix=f"Name their partition columns ({in_words(list(dict.fromkeys(columns))) or 'none'})"
        ", or take that Partition out of partitions=.",
        error=ValueError,
    )


def _compare_lines(root: Path, table: Table, original: str | None,
                   query: Callable[[str], pd.DataFrame],
                   listed: list[dict[str, object]]) -> list[str]:
    """What compare_batch says of one table: compared on the latest Partition both tables
    hold, or on every row, then on each Partition `listed` names that it is partitioned by,
    each result its own section of compare.md; a listed Partition that is the latest is
    compared once, and one it isn't partitioned by is named as left out."""
    dev = table._name
    columns = table._partitioned_by
    latest, said = _compare_one(root, table, original, query, None, listed)
    lines = [f"{dev}: {said}"]
    for partition in listed:
        if original is None or not set(partition) <= set(columns):
            lines.append(f"{dev}: {_partition_in_words(partition)} left out: "
                         f"{_why_left_out(original, columns)}")
        elif latest is None or _partition_in_words(partition) != _partition_in_words(latest):
            compared_on = _compare_one(root, table, original, query, partition, listed)
            lines.append(f"{dev}: {compared_on[1]}")
    return lines


def _why_left_out(original: str | None, columns: list[str]) -> str:
    """Why a table isn't compared on a Partition partitions= lists: it is compared with its
    query, or isn't partitioned by that Partition's columns."""
    if original is None:
        return "it is compared with its query, which no Partition is chosen for"
    if not columns:
        return "it has no Partitions"
    return f"it is partitioned by {in_words(columns)}"


def _compare_one(root: Path, table: Table, original: str | None,
                 query: Callable[[str], pd.DataFrame], partition: dict[str, object] | None,
                 listed: list[dict[str, object]]) -> tuple[dict[str, object] | None, str]:
    """Compare one dev table with its original, `original`, or its query when None, on
    `partition`, or the latest both hold when None, and write the result in its
    conversion/compare.md: the Partition compared, and what the report says of it. `listed`
    are the Partitions compared besides the latest, which its result doesn't name as left
    unchecked."""
    dev = table._name
    folder = TABLE_FOLDER.path(root, table_stem(dev)) / CONVERSION
    heading, hive, unfilled, answered = _what_is_compared(root, table, original)
    result = compare_table_rows(table, query, original, hive, unfilled, partition, listed)
    write_compare_md(dev, folder / COMPARED, heading, result, answered,
                     batch_writes=workflows.write_times(root, dev))
    return result.chosen, result.summary


class ComparedRows(NamedTuple):
    """The Partition checked, the short answer, and its section in the report."""

    chosen: dict[str, object] | None
    summary: str
    section: str
    text: str


def compare_table_rows(table: Table, query: Callable[[str], pd.DataFrame], original: str | None,
                       hive: str, unfilled: str, partition: dict[str, object] | None,
                       listed: list[dict[str, object]] | None = None) -> ComparedRows:
    """Compare a converted table with the rows of the original table or query, then check
    its Key. Both Project layouts use these checks. Only compare_batch has a list of extra
    Partitions in its notebook, passed as listed."""
    dev = table._name
    columns = table._partitioned_by
    if unfilled:
        return ComparedRows(None, f"not compared: {unfilled}", _compared_on(None, not columns),
                            _not_compared_text(unfilled))
    copy = statement(SELECT(all_columns(table)),
                     FROM(table, reads_all_partitions=bool(columns)))
    verdict, stopped = None, ""
    try:
        chosen, described = None, "every row: it has no Partitions"
        if columns:
            chosen, described = _partition_to_compare(query, dev, original, partition, listed)
        if chosen is not None or not columns:
            verdict = compare_with_original(copy, hive, query=query, partition=chosen)
    # Whatever stops the compare, such as a table not there yet, is its result.
    except Exception as error:  # noqa: BLE001
        stopped = str(error).strip() or type(error).__name__
        first = stopped.splitlines()[0].strip().removeprefix("What happened:").strip()
        described = f"couldn't compare: {first}"
    passed = verdict is not None and verdict.ok
    verdicts = [] if verdict is None else [verdict]
    if passed and table._key:
        # Its rows match the original's: the Key they are told apart by must hold on them too.
        key_verdict, stopped = _key_checked(table, query, chosen)
        passed = key_verdict is not None and key_verdict.ok
        if key_verdict is None:
            described += f"; but its Key ({', '.join(table._key)}) couldn't be checked"
        else:
            verdicts.append(key_verdict)
        if key_verdict is not None and not passed:
            described += f"; but its Key ({', '.join(table._key)}) repeats"
    summary = f"{_PASSED_OR_FAILED[passed]}, {described.removeprefix('compared ')}"
    whole = not columns or (listed is not None and original is None)
    return ComparedRows(chosen, summary, _compared_on(chosen, whole),
                        _compare_text(passed, described, verdicts, stopped))


def _what_is_compared(root: Path, table: Table, original: str | None
                      ) -> tuple[str, str, str, list[str]]:
    """What a dev table's compare.md is headed by, the Hive its original's rows are read
    with, why that Hive can't be sent ("" when it can), and the Script tags the table's TAGS
    answers, which a fail's warning names: for a table original, a SELECT of it; for a query
    alone, `original` None, its query, filled in as its dev table read it (Toolbox 8.10)."""
    dev = table._name
    if original is None:
        named = _columns_named_recorded(root, dev).get(dev, {})
        heading = original_query_heading(dev, f"{CONVERSION}/{STATEMENT}", named)
        hive, unfilled = _query_alone_filled(root, dev)
        return heading, hive, unfilled, []
    heading, hive = original_table_heading_and_query(table, original)
    return heading, hive, "", answered_tags(_tags_of(root, dev))


def original_query_heading(dev: str, file: str, named: dict[str, str]) -> str:
    """The report heading for a comparison with the table's original query."""
    heading = f"# {dev} against its query, in {file}\n\n"
    if file.endswith(".original.hql"):
        rows = (f"The Statement reads {possessive(dev)} rows as stored in the warehouse. "
                "The original is what the query returns when you compare.")
    else:
        rows = _legacy_comparison_rows(dev, "its query")
    return heading + rows + _column_pairs(named)


def _legacy_comparison_rows(dev: str, original: str) -> str:
    """Frozen 8.13 reports always use 's, even after a name ending in s."""
    return f"Below, the Statement is {dev}'s rows, and the original {original}'s."


def _column_pairs(named: dict[str, str]) -> str:
    """Pair only the outputs with their new names. Names inside WITH stay out."""
    pairs = [f"its {key} is {name}" for key, name in named.items() if "." not in key]
    if not pairs:
        return ""
    return (" Each column the query gives no name is compared with the one named "
            f"for it, as your answers named them: {in_words(pairs)}.")


def original_table_heading_and_query(table: Table, original: str,
                                     named: dict[str, str] | None = None) -> tuple[str, str]:
    """Read the original table's own column names, giving each the name the user chose."""
    dev = table._name
    if named is None:
        rows = _legacy_comparison_rows(dev, original)
    else:
        rows = (f"Below, the Statement is {possessive(dev)} rows, "
                f"and the original {possessive(original)}." + _column_pairs(named))
    heading = f"# {dev} against {original}\n\n{rows}"
    originals = {new: old for old, new in (named or {}).items()}
    names = []
    for column in all_columns(table):
        name = column._name
        if name in originals:
            name = f"{originals[name]} AS {name}"
        names.append(name)
    return heading, f"SELECT {', '.join(names)} FROM {original}"


def _query_alone_filled(root: Path, dev: str) -> tuple[str, str]:
    """A query alone's Hive, its dev table's conversion/statement.hql, filled in to read what
    the table read when last written, as run_values.filled_query fills it: the filled Hive and
    "", or "" and why it can't be."""
    folder = TABLE_FOLDER.path(root, table_stem(dev)) / CONVERSION
    text = (folder / STATEMENT).read_text(encoding="utf-8")
    hive, unfilled = filled_query(text, _tags_of(root, dev), run_values_written(folder),
                                  _hivevars_set(dev), dev)
    renamed = _columns_named_recorded(root, dev)
    if unfilled or not renamed:
        return hive, unfilled
    # Each column it gives no name named as its table's is, so the two pair (ticket 02).
    return converting.columns_named(hive, renamed.get(dev, {}), renamed).hive, unfilled


def _tags_of(root: Path, dev: str) -> dict[str, object]:
    """The TAGS of a table's Table reference, as its file holds them now: what each Script
    tag stands for; none when it has none."""
    stem = table_stem(dev)
    if "\nTAGS = {" not in workflows.file_text(REFERENCE.path(root, stem)):
        return {}
    return run_logic(root, f"from references.{stem} import TAGS", "table_reference")["TAGS"]


def answered_tags(tags: dict[str, object]) -> list[str]:
    """The NAME of each Script tag a table's TAGS answers: each but those still holding the
    tag itself."""
    return [name for name, answer in tags.items()
            if not (isinstance(answer, str) and tag_name(answer) is not None)]


def _hivevars_set(dev: str) -> dict[str, str]:
    """The value each SET hivevar line of a table's notebook's session_settings() gives, by the
    Hivevar's NAME: what its write was sent with."""
    logic = load(dev)
    if not hasattr(logic, "session_settings"):
        return {}
    return hivevars_set_by(logic.session_settings()._lines)


def hivevars_set_by(lines: list[str]) -> dict[str, str]:
    """The Hivevars a table's session settings give, without sending the SET lines."""
    found = {}
    for line in lines:
        setting, _, value = line.removeprefix("SET ").partition("=")
        if setting.startswith("hivevar:"):
            found[setting.removeprefix("hivevar:")] = value
    return found


def _not_compared_text(why: str) -> str:
    """The result in a table's conversion/compare.md of a compare not sent, and why."""
    return (f"{NOT_COMPARED}{why}.\n"
            f"{CHECKED_AT}{unchecked.now().strftime(unchecked.TIME_SHOWN)}.\n")


def queries_alone_as_sent(name: str) -> list[str]:
    """What the convert Workflow's compare step, in a dry run, says of each query alone of the
    batch `name`: the Hive it would send, filled in, or why it wouldn't compare it."""
    call = project_action_call("compare_batch", name)
    root = _project_root(call)
    originals = json.loads((_batch_index(root, name, call) / BATCH_RECORD).read_text(
        encoding="utf-8")).get("originals", {})
    lines = []
    for dev in [dev for dev, original in originals.items() if original is None]:
        hive, unfilled = _query_alone_filled(root, dev)
        if unfilled:
            lines.append(f"would not compare {dev}: {unfilled}")
        else:
            lines.append(f"would compare {dev} with its query, filled in as: "
                         + " ".join(hive.split()))
    return lines


# What a result in compare.md is headed by when it compared every row, and when it compared
# no Partition, having found none to compare on.
_EVERY_ROW = "Every row"
_NO_PARTITION = "No Partition compared"


def _compared_on(chosen: dict[str, object] | None, whole: bool) -> str:
    """What a result in compare.md is headed by: the Partition `chosen` names, every row when
    the table was compared `whole`, or that no Partition was compared."""
    if chosen:
        return _partition_in_words(chosen)
    if whole:
        return _EVERY_ROW
    return _NO_PARTITION


def write_compare_md(dev: str, path: Path, heading: str, result: ComparedRows,
                     answered: list[str], *, batch_writes: list[str] | None = None,
                     last_write: str = "") -> None:
    """Write a dev table's compare.md, `path`: its heading, a warning in plain words for
    each result that failed or wasn't compared, then each result it keeps, under the Partition
    each compared on, including the new result: those that failed first, then
    those not compared, then those that passed. `answered` names the Script tags its TAGS
    answers, which the warning of a failed result names."""
    previous = workflows.file_text(path)
    if last_write:
        # Two writes and compares can share a second. Keep the log entry with the report.
        marker = f"<!-- admin/log.csv {last_write} -->"
        heading += "\n\n" + marker
        if marker not in previous.splitlines():
            previous = ""
    kept = _results_kept(previous, batch_writes or [])
    kept[result.section] = result.text
    order = sorted(kept, key=lambda each: (_result_rank(kept[each]), each))
    blocks = [f"{workflows.RESULT_HEADING}{each}\n\n{kept[each]}" for each in order]
    warnings = _compare_warnings(dev, [kept[each] for each in order], answered,
                                 batch=batch_writes is not None)
    path.write_text("\n\n".join([heading, *warnings, *blocks]).rstrip("\n") + "\n",
                    encoding="utf-8")


def _result_rank(result: str) -> int:
    """Where a result of compare.md comes, by what it says: a fail first, then one not
    compared, then a pass."""
    for rank, status in enumerate((FAILED, NOT_COMPARED)):
        if result.startswith(status):
            return rank
    return 2


def _compare_warnings(dev: str, results: list[str], answered: list[str], *,
                      batch: bool) -> list[str]:
    """The warnings at the top of a dev table's compare.md, in plain words: one when a result
    it keeps failed, naming the Script tags it answered, `answered`, as a likely reason, and
    one for each reason a result wasn't compared. None when every result passed."""
    warnings = []
    failed = any(result.startswith(FAILED) for result in results)
    if failed and batch:
        warning = (f"Warning: {dev} failed its compare: the first result below says why. That "
                   "stops nothing: its batch is finished all the same, and promote promotes "
                   f"{dev}, naming it, as promoting is your call. Read the rows below before "
                   "you do.")
        if answered:
            warning += (" Its Script tags were answered in the decisions cell "
                        f"({in_words(answered)}): the original's last run may have used other "
                        "values for them, which give other rows.")
        warnings.append(warning)
    elif failed:
        warning = ("Warning: the comparison failed. This does not block Promotion. Check "
                   "the first result before you decide whether to promote this table.")
        if answered:
            warning += (f" The original's last run may have used different values for the "
                        f"Script tags {in_words(answered)}.")
        warnings.append(warning)
    reasons = [result.split("\n")[0].removeprefix(NOT_COMPARED).rstrip(".")
               for result in results if result.startswith(NOT_COMPARED)]
    if not batch:
        if reasons:
            warnings.append("Warning: no rows were checked for the result marked Not compared. "
                            "Check the Decisions below and run onboarding.compare again.")
        return warnings
    warnings += [f"Warning: {dev} wasn't compared: {reason}. Nothing checked its rows: check "
                 "them yourself before you promote it. That stops nothing: promote promotes "
                 "it all the same, naming it." for reason in dict.fromkeys(reasons)]
    return warnings


def _results_kept(previous: str, written: list[str]) -> dict[str, str]:
    """The results a dev table's report keeps for a new compare to sit beside, by
    the Partition each compared on: not one from before the table was last written, one that
    compared no Partition, nor one from before 8.2, which names no Partition."""
    kept = {}
    for compared_on, said in workflows.compare_results(previous).items():
        if compared_on in ("", _NO_PARTITION):
            continue
        compared_times = workflows.compared_times(said)
        if compared_times and all(time <= compared_times[0] for time in written):
            kept[compared_on] = said
    return kept


def _key_checked(table: Table, query: Callable[[str], pd.DataFrame],
                 chosen: dict[str, object] | None) -> tuple[Verdict | None, str]:
    """check_key on a dev table, on the Partition `chosen` names, or every row when None: its
    Verdict, or None and what stopped it."""
    where = None
    if chosen:
        where = all_of(*[equals(getattr(table, column), value)
                         for column, value in chosen.items()])
    try:
        return check_key(table, query=query, where=where,
                         reads_all_partitions=bool(table._partitioned_by) and not chosen), ""
    # Whatever stops the check fails the table's compare, as it stops a compare.
    except Exception as error:  # noqa: BLE001
        return None, str(error).strip()


# What a compare's result and its report say, by whether it passed.
_PASSED_OR_FAILED = {True: "passed", False: "failed"}


def _compare_text(passed: bool, described: str, verdicts: list[Verdict], stopped: str) -> str:
    """One result of a table's conversion/compare.md: whether it passed and how it was
    compared, when, then each Verdict, its rows' and its Key's, and what stopped it, whole."""
    status = FAILED
    if passed:
        status = PASSED
    end = "."
    if described.endswith("."):
        end = ""
    lines = [f"{status}{described}{end}",
             f"{COMPARED_AT}{unchecked.now().strftime(unchecked.TIME_SHOWN)}.", ""]
    lines += [repr(verdict) for verdict in verdicts]
    if stopped:
        lines.append(stopped)
    return "\n".join(lines).rstrip("\n") + "\n"


def _partition_to_compare(query: Callable[[str], pd.DataFrame], dev: str, original: str | None,
                          given: dict[str, object] | None,
                          listed: list[dict[str, object]] | None
                          ) -> tuple[dict[str, object] | None, str]:
    """The Partition a dev table is compared on, and how it was chosen: the one `given`
    names, else the last SHOW PARTITIONS lists for both the dev table and its original; None,
    saying why, when they don't both hold it. The latest's names how many others both hold
    that neither it nor `listed`, the Partitions compared besides it, compares. With no
    `original`, a table made from a query alone that each write inserts one Partition of, as
    a Pivot filter's "batch" answer has it (Toolbox 8.9), the dev table's own Partitions are
    read, each compared with its query's rows of it."""
    ours = _partitions_listed(query, dev)
    sides = [(dev, ours)]
    if original is not None:
        sides.append((original, _partitions_listed(query, original)))
    if given is not None:
        return _given_partition_to_compare(given, sides, original, batch=listed is not None)
    common = sorted(set(ours) & set(sides[-1][1]))
    if not common and original is None:
        if listed is None:
            return None, (f"no Partition in {dev} yet. Run onboarding.compare again once "
                          "the Dev table holds a Partition")
        return None, f"no Partition in {dev} yet: write one first"
    if not common:
        return None, (f"no Partition in common: {possessive(dev)} last is {_last_of(ours)}, "
                      f"and {possessive(original)} {_last_of(sides[1][1])}")
    latest = dict(pair.split("=", 1) for pair in common[-1].split("/"))
    described = (f"compared on {_partition_in_words(latest)}, the latest Partition "
                 f"{_holders(original, 'both hold', dev)}")
    # The others both hold, each named as left unchecked unless PARTITIONS lists it.
    others = 0
    for each in common[:-1]:
        if not _is_listed(each, listed or []):
            others += 1
    if others:
        described += (f"; {counted(others, 'other Partition')} "
                      f"{_holders(original, 'both tables hold', dev)} "
                      f"{singular_or_plural(others, 'was', 'were')} not compared")
    if others > 0 and listed is not None:
        described += (f': to compare one, add it to PARTITIONS, such as PARTITIONS = [{{"'
                      f'{next(iter(latest))}": "..."}}], in the convert notebook\'s names '
                      "cell, run it, and run step 6 again")
    return latest, described


def _given_partition_to_compare(given: dict[str, object], sides: list[tuple[str, list[str]]],
                                original: str | None, *, batch: bool
                                ) -> tuple[dict[str, object] | None, str]:
    """A batch lists Partitions in the notebook. For onboarding.compare the original
    INSERT picks the Partition, sometimes through a Script tag Decision."""
    chosen = _partition_in_words(given)
    lacking = [table for table, held in sides if not _holds(held, given)]
    if not lacking:
        if batch:
            return given, f"compared on {chosen}, the Partition you gave"
        return given, f"compared on {chosen}, as the original INSERT specifies"
    missing = f"{_NOT_HELD} {chosen} in {in_words(lacking)}"
    if batch:
        return None, f"{missing}: list one {_holders(original, 'both hold')}"
    dev, ours = sides[0]
    retry = "Run onboarding.compare again when the Dev table holds that Partition"
    if not ours:
        return None, f"{missing}. {retry}"
    short = split_table_name(dev)[1]
    return None, (f"{missing}. {retry}. If a Script tag selects the Partition, you can "
                  f"set its Decision in {short}.py to match an existing Partition such as "
                  f"{_last_of(ours)}. Restart Python, reload the table and run "
                  "onboarding.compare again")


def _holders(original: str | None, both: str, dev: str = "it") -> str:
    """Who holds a Partition compared, as a compare's result says it: `both`, a dev table and
    its original; or, with no original, the dev table, `dev`, alone."""
    if original is None:
        return f"{dev} holds"
    return both


# What a compare's result says when the Partition you gave isn't held by both sides: it
# names them, and partition= is no longer to be said left out.
_NOT_HELD = "there is no Partition where"


def _holds(partitions: list[str], given: dict[str, object]) -> bool:
    """Whether a table's Partitions, as SHOW PARTITIONS lists them, hold one with each value
    `given` names, such as dt=2026-09-24."""
    wanted = {f"{column}={value}" for column, value in given.items()}
    return any(wanted <= set(partition.split("/")) for partition in partitions)


def _is_listed(shown: str, listed: list[dict[str, object]]) -> bool:
    """Whether a Partition as SHOW PARTITIONS lists it, such as dt=2026-09-23, is one of
    those `listed` names."""
    return any(_holds([shown], partition) for partition in listed)


def _partitions_listed(query: Callable[[str], pd.DataFrame], table: str) -> list[str]:
    """A table's Partitions as SHOW PARTITIONS lists them, through your query, such as
    dt=2026-09-24."""
    return [str(each) for each in query(f"SHOW PARTITIONS {table}").iloc[:, 0]]


def _partition_in_words(partition: dict[str, object]) -> str:
    """A Partition as a result says it, such as dt = '2026-09-24'."""
    return " and ".join(f"{column} = '{value}'" for column, value in partition.items())


def _last_of(partitions: list[str]) -> str:
    """The last Partition of a list, or that it holds none."""
    if not partitions:
        return "none: it holds no Partition"
    return sorted(partitions)[-1]


# --- promote ----------------------------------------------------------------------------------


def promote(tables: str | list[str], *, rename: dict[str, str] | None = None) -> ProjectReport:
    """Write a prod copy of dev Saved tables, each reading the others' prod copies.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> databases = Path("admin/databases.py")  # only to stand in for filling in DEV and PROD
    >>> _ = databases.write_text(databases.read_text().replace('"<DEV_DATABASE>"', '"mart_dev"')
    ...                          .replace('"<PROD_DATABASE>"', '"mart"'))
    >>> _ = project.new_table("mart_dev.daily_runs")
    >>> try:
    ...     project.promote("mart_dev.daily_runs")
    ... except ValueError as refused:
    ...     print(str(refused).strip().splitlines()[0])
    What happened:  project.promote("mart_dev.daily_runs") can't promote yet:
    mart_dev.daily_runs: references/mart_dev__daily_runs.py has a Decision open, <COLUMNS>,
    which project.reference_from_logic writes from its logic, once that runs;
    mart_dev.daily_runs: references/mart_dev__daily_runs.py has a Decision open, location: the
    folder its files go in; mart_dev.daily_runs: its notebook's logic
    doesn't build its write() yet: project.load("mart_dev.daily_runs").write() says why.

    A table new_table just made isn't finished, so it isn't promoted: once its Table reference
    and notebook are filled in and its write runs in dev, promote copies it to prod.

    Your Dev Database, DEV in admin/databases.py, is where you build and check; your Prod
    Database, PROD, where tables other people rely on are written. A table reaches prod only by
    this call: each dev table's Table folder and Table reference get a prod copy, named for
    PROD with its name kept, such as mart_dev.weekly_events_ops_reports, which a Conversion
    named for its original, ops_reports.weekly_events, becoming mart.weekly_events_ops_reports.
    rename= gives a prod copy a name of its own, by its dev name, the name alone, without a
    database:

        project.promote(tables, rename={"mart_dev.weekly_events_ops_reports": "weekly_events"})

    A table promoted before keeps its prod name when promoted again without rename=. Every
    promoted notebook that reads another promoted table reads its prod copy; a renamed one is
    imported under its dev name, so the code that uses it reads as it did. Its Table reference
    keeps its columns and Key; its location= is the one it had when promoted before, else its
    own folder under PROD's "location_root" in admin/databases.py,
    <location_root>/<database>.db/<table>, or None for you to fill in when PROD has none, as
    the report says. Each Building block a promoted table imports, in its notebook or its
    Table reference, such as a Run value's building_blocks/run_values.py, and each block those
    import, gets a prod copy in building_blocks/prod/, which the prod copies import in its
    place: dev's blocks change freely, prod's only when promoted again.

    It refuses, naming each, before it writes anything: a table not in your Dev Database or
    with no Table reference; one whose Table reference has a <...> left to fill in, or whose
    notebook's logic doesn't build its write() yet; one whose
    Table reference leaves a Decision open; one that reads a dev table not promoted with it;
    and one whose Building block, or one it imports, reads the Dev Database. A table a
    Conversion made whose compare (project.compare_batch) failed, or that wasn't compared, is
    promoted all the same, since promoting is your call: its report names each first, as
    "Warning: promoting mart_dev.x, which failed its compare", with where to read why. Dev stays
    the source:
    change the dev copy and promote it again, which archives the prod copy, and each Building
    block's, into admin/removed/ first, and the one under its old name when rename= gives it a
    new one. project.check() reports a prod copy edited by hand, its notebook, a Building
    block's prod copy or its Table reference but its location= and SEED, as promote would
    write over it. `tables` is one name or a list, each a dev
    table's.
    """
    frame = callers_frame()
    call = project_action_call("promote", tables)
    root = _project_root(call)
    dev_db = dev_database(root, call)
    prod_db = _prod_database(root, call)
    if isinstance(tables, str):
        tables = [tables]
    if rename is None:
        rename = {}
    names = _prod_names(root, call, tables, rename, (dev_db, prod_db))
    _refuse_a_full_name(call, rename)
    problems = _promotion_problems(root, names, dev_db)
    if problems:
        refuse(
            what=f"{call} can't promote yet: " + "; ".join(problems) + ".",
            why="A table reaches prod only once each Decision is made, and promoted with "
            "each dev table it reads, so prod never reads dev.",
            fix="Answer each open Decision and write it in, and promote each table a "
            "promoted one reads with it, then promote again.",
            error=ValueError,
        )
    # Each table whose compare didn't pass, named first: promoting it is the user's call.
    warnings = [_promote_warning(root, dev) for dev in names if _compare_shortfall(root, dev)]
    now = unchecked.now()
    before = _references_promoted_before(root, names)
    # A table promoted before under another name is promoted under this one alone now: its old
    # prod copy is archived.
    written = _archive_renamed_copies(root, names, now)
    record = {prod: entry for prod, entry in workflows.promoted_record(root).items()
              if entry["dev"] not in names}
    lines = list(warnings)
    for dev, prod in names.items():
        record[prod], done, line = _promote_one(root, (dev, prod), names, (dev_db, prod_db),
                                                before[dev], now)
        written += done
        lines.append(line)
    done, line = _write_prod_blocks(root, names, record, now)
    written += done
    if line:
        lines.append(line)
    _write_databases(root)
    workflows.write_promoted_record(root, record)
    _log(root, call, list(names.values()), written, frame)
    lines.append(_promote_next_line(root, list(names.values())))
    return ProjectReport([*lines, *_unrecorded_lines(root, call)])


def _promote_warning(root: Path, dev: str) -> str:
    """What promote's report says first of a dev table it promotes whose compare didn't pass,
    and where to read why."""
    stem = table_stem(dev)
    where = f"{TABLE_FOLDER.shown(stem)}{CONVERSION}/{COMPARED} says why."
    if not (TABLE_FOLDER.path(root, stem) / CONVERSION / COMPARED).is_file():
        where = "its Workflow's compare step, project.compare_batch, compares it."
    return f"Warning: promoting {dev}, which {_compare_shortfall(root, dev)}: {where}"


def _promote_next_line(root: Path, prods: list[str]) -> str:
    """What promote's report says to do next: run the promote Workflow's next steps, once each
    prod copy whose Table reference has no location= is given one, naming each."""
    unplaced = [prod for prod in prods
                if decisions.NO_LOCATION in workflows.file_text(
                    REFERENCE.path(root, table_stem(prod)))]
    first = "Next: run"
    if unplaced:
        first = (f"Next: fill in location= in {in_words(unplaced)}'s Table reference, which "
                 "has none, then run")
    return (f"{first} the promote Workflow's next steps, in "
            "admin/workflows/promote/promote.ipynb: create each table in prod, then write "
            "each, each History table's Seed first.")


def _write_prod_blocks(root: Path, names: dict[str, str], record: dict[str, dict[str, object]],
                       now: datetime.datetime) -> tuple[list[str], str]:
    """Write a prod copy of each Building block a promoted table uses, `names` each dev table
    and its prod copy's name, archiving the one promoted before into admin/removed/ first, and
    register each; give each prod table's `record` entry the hash of each it uses, and any
    other entry that uses one the hash written now. Gives what it did, for the Admin log, and
    its report's line, nothing when no table uses a block."""
    blocks_of = {dev: _blocks_used(root, dev) for dev in names}
    blocks: list[str] = []
    for used in blocks_of.values():
        blocks += used
    blocks = list(dict.fromkeys(blocks))
    registry = Registry(root)
    done, hashes = [], {}
    for block in blocks:
        if PROD_BLOCK.path(root, block).exists():
            done.append(f"moved {PROD_BLOCK.shown(block)} to "
                        f"{PROD_BLOCK.archive(root, block, now)}")
        hashes[PROD_BLOCK.shown(block)] = _write_prod_block(root, block, registry, now)
    for dev, prod in names.items():
        record[prod]["blocks"] = {PROD_BLOCK.shown(block): hashes[PROD_BLOCK.shown(block)]
                                  for block in blocks_of[dev]}
    for entry in record.values():
        entry["blocks"] = {shown: hashes.get(shown, written)
                           for shown, written in entry.get("blocks", {}).items()}
    if not blocks:
        return done, ""
    shown = [PROD_BLOCK.shown(block) for block in blocks]
    done.append(f"wrote {in_words(shown)}")
    return done, (f"Copied {counted(len(blocks), 'Building block')} to prod, which the prod "
                  f"tables import: {in_words(shown)}.")


def _write_prod_block(root: Path, block: str, registry: Registry,
                      now: datetime.datetime) -> str:
    """Write building_blocks/prod/<block>.py, a prod copy of the Building block, its own
    block imports pointed at their prod copies, and register it: its hash."""
    path = PROD_BLOCK.path(root, block)
    dev_text = BUILDING_BLOCK.path(root, block).read_text(encoding="utf-8")
    text = (f"# A prod copy project.promote made of {BUILDING_BLOCK.shown(block)}: change "
            "that one and promote it again.\n" + _with_prod_blocks(dev_text))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if not registry.listed(PROD_BLOCK, block):
        registry.add([(PROD_BLOCK, block)], now)
    return _hash(path.read_bytes())


def prod_run_values_pointed(tables: list[str]) -> list[str]:
    """Point each Run value's import in the prod copies' Table references, `tables`, at its
    Building block's prod copy, building_blocks.prod.<name>, written when promote wrote none,
    as a Run value given only in promote's decisions cell, for a prod seed limit, has none.
    Its lines for write_decisions' report, nothing when it changed nothing."""
    root = _project_root("project.write_decisions(...)")
    now, record, registry = unchecked.now(), workflows.promoted_record(root), Registry(root)
    said = []
    for prod in tables:
        path = REFERENCE.path(root, table_stem(prod))
        lines = workflows.file_text(path).split("\n")
        imports = [line for line in lines if line.endswith(decisions.RUN_VALUE_MARK)]
        for block in _blocks_imported("\n".join(imports)):
            if BUILDING_BLOCK.path(root, block).is_file() and not PROD_BLOCK.path(
                    root, block).exists():
                written = _write_prod_block(root, block, registry, now)
                record.get(prod, {}).setdefault("blocks", {})[PROD_BLOCK.shown(block)] = written
                said.append(f"Copied {BUILDING_BLOCK.shown(block)} to "
                            f"{PROD_BLOCK.shown(block)}, for {prod}'s Run value.")
        pointed = [_with_prod_blocks(line) if line in imports else line for line in lines]
        if pointed != lines:
            path.write_text("\n".join(pointed), encoding="utf-8")
            said.append(f"{prod}: its Run value's import reads its Building block's prod copy.")
    workflows.write_promoted_record(root, record)
    return said


def _blocks_used(root: Path, dev: str) -> list[str]:
    """Each Building block a dev table uses, by its name, such as run_values: each its
    notebook's code or its Table reference imports, a Run value's file among them, then each
    those import, in turn."""
    code = (_logic_text(root, dev) + "\n"
            + workflows.file_text(REFERENCE.path(root, table_stem(dev))))
    found: list[str] = []
    waiting = _blocks_imported(code)
    while waiting:
        block = waiting.pop(0)
        if block in found or not BUILDING_BLOCK.path(root, block).is_file():
            continue
        found.append(block)
        waiting += _blocks_imported(workflows.file_text(BUILDING_BLOCK.path(root, block)))
    return found


def _blocks_imported(code: str) -> list[str]:
    """Each Building block `code` imports by its module, building_blocks.<name>, but a prod
    copy, building_blocks.prod.<name>."""
    named = dict.fromkeys(re.findall(r"\bbuilding_blocks\.(\w+)", code))
    return [block for block in named if block != PROD_BLOCKS_PACKAGE]


# The package of Building blocks' prod copies, in building_blocks/ (Toolbox 8.5).
PROD_BLOCKS_PACKAGE = "prod"


def _with_prod_blocks(text: str) -> str:
    """A prod copy's code importing each Building block's prod copy where it imported the
    block, building_blocks.prod.<name> for building_blocks.<name>."""
    return re.sub(rf"\bbuilding_blocks\.(?!{PROD_BLOCKS_PACKAGE}\.)(\w+)",
                  rf"building_blocks.{PROD_BLOCKS_PACKAGE}.\1", text)


def _references_promoted_before(root: Path, names: dict[str, str]) -> dict[str, str]:
    """The text of each dev table's prod Table reference promoted before, under the name it is
    promoted under now, else under the one it had; nothing for one never promoted."""
    before = {dev: workflows.file_text(REFERENCE.path(root, table_stem(prod)))
              for dev, prod in names.items()}
    for prod, entry in workflows.promoted_record(root).items():
        if entry["dev"] in names and not before[entry["dev"]]:
            before[entry["dev"]] = workflows.file_text(REFERENCE.path(root, table_stem(prod)))
    return before


def _promote_one(root: Path, tables: tuple[str, str], names: dict[str, str],
                 databases: tuple[str, str], promoted_before: str, now: datetime.datetime
                 ) -> tuple[dict[str, object], list[str], str]:
    """Promote one dev table, `tables` it and its prod copy, `databases` the Dev and Prod
    Database: archive its prod copy promoted before, write its prod Table reference, keeping
    the location= of `promoted_before`, the one promoted before, and its Table folder when it
    has one, and register them. Gives its record, what it did for the Admin log, and its
    report's line."""
    dev, prod = tables
    done = _archive_prod_copy(root, prod, now)
    said = _write_prod_reference(root, dev, prod, promoted_before)
    folder = TABLE_FOLDER.path(root, table_stem(dev)).is_dir()
    files = {}
    if folder:
        files = _write_prod_folder(root, dev, prod, names, databases)
    reference = REFERENCE.path(root, table_stem(prod)).read_text(encoding="utf-8")
    entry = {"dev": dev, "seeded": "def seed(" in _logic_text(root, dev), "files": files,
             "reference": _reference_hash(reference), "dev_code": _dev_code_hash(root, dev),
             "writes_when_promoted": len(workflows.write_times(root, prod))}
    _register_table(root, prod, folder=folder)
    copies = [REFERENCE.shown(table_stem(prod))]
    if folder:
        copies.insert(0, TABLE_FOLDER.shown(table_stem(prod)))
    done.append(f"wrote {in_words(copies)}")
    line = f"Promoted {dev} to {prod}: {in_words(copies)}."
    if said:
        line = f"Promoted {dev} to {prod}: {in_words(copies)}; {said}."
    return entry, done, line


def promoted_tables(tables: str | list[str], seeded: bool = False) -> list[str]:
    """The prod copies project.promote made of dev tables, by their names in prod.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> try:
    ...     project.promoted_tables("mart_dev.daily_runs")
    ... except ValueError as refused:
    ...     print(str(refused).strip().splitlines()[0])
    What happened:  project.promoted_tables("mart_dev.daily_runs"): mart_dev.daily_runs is not
    promoted.

    Once mart_dev.daily_runs is promoted, it gives ["mart.daily_runs"], or the name rename=
    gave it. It reads admin/workflows/promote/promoted.json, which promote writes, so the
    promote Workflow's notebook creates and writes them with project.run_tables(tables=
    project.promoted_tables(TABLES), execute=execute). With seeded=True, it gives only those
    that need a seed, as their write reads their own table. It refuses a table not promoted.
    """
    call = project_action_call("promoted_tables", tables)
    root = _project_root(call)
    if isinstance(tables, str):
        tables = [tables]
    record = workflows.promoted_record(root)
    prod_of = {entry["dev"]: prod for prod, entry in record.items()}
    missing = [table for table in tables if table not in prod_of]
    if missing:
        refuse(
            what=f"{call}: {in_words(missing)} "
            f"{singular_or_plural(len(missing), 'is', 'are')} not promoted.",
            why="It gives the prod copies project.promote made, from its record, "
            "admin/workflows/promote/promoted.json.",
            fix="Promote it first with project.promote(...), or check the name: it takes each "
            "table's name in dev.",
            error=ValueError,
        )
    prods = [prod_of[table] for table in tables]
    if seeded:
        return [prod for prod in prods if record[prod]["seeded"]]
    return prods


# --- What promote's TABLES, left [], promotes (Toolbox 8.5, ticket 03) ------------------------


def tables_to_promote(root: Path) -> dict[str, str]:
    """Each dev table the promote Workflow promotes when its TABLES is left [], with why: each
    finished table, of a finished convert batch or a finished new_table, not promoted yet or
    changed in dev since it was; each promoted whose promotion isn't finished; and each dev
    table one of those reads, which promote takes with it."""
    promoted = {entry["dev"]: entry for entry in workflows.promoted_record(root).values()}
    chosen = {}
    for table in _finished_tables(root):
        if table not in promoted:
            chosen[table] = "not promoted yet"
        elif changed_since_promoted(root, table):
            chosen[table] = "changed in dev since it was promoted"
    for table, why in unfinished_promotions(root).items():
        chosen.setdefault(table, why)
    dev_db = workflows.database_name(root, "DEV")
    # Each table a chosen one reads, and each that one reads in turn, is promoted with it.
    to_read = list(chosen)
    while to_read:
        table = to_read.pop(0)
        for read in _dev_names_in(_logic_text(root, table), dev_db, table):
            if read not in chosen:
                chosen[read] = f"{table} reads it, so it is promoted with it"
                to_read.append(read)
    return chosen


def unfinished_promotions(root: Path) -> dict[str, str]:
    """Each dev table promoted, and not changed in dev since, whose promotion isn't finished,
    with the promote Workflow's step it is at: what project.check() names of promote while
    its TABLES is left []."""
    found = {}
    for entry in workflows.promoted_record(root).values():
        dev = entry["dev"]
        if not REFERENCE.path(root, table_stem(dev)).is_file() or changed_since_promoted(
                root, dev):
            continue
        step = workflows.next_step(root, workflows.PROMOTE, {"TABLES": [dev]})
        if step is not None:
            number = workflows.PROMOTE.steps.index(step) + 1
            found[dev] = f"promoted, and not finished: its next step is {number}. {step.name}"
    return found


def changed_since_promoted(root: Path, dev: str) -> bool:
    """Whether a dev table's code, its Table reference and its notebook's code cells, changed
    since project.promote last promoted it: never for one not promoted, nor one promoted
    before 8.5, whose record keeps no hash of it."""
    for entry in workflows.promoted_record(root).values():
        if entry["dev"] == dev and "dev_code" in entry:
            return entry["dev_code"] != _dev_code_hash(root, dev)
    return False


def _dev_code_hash(root: Path, dev: str) -> str:
    """A dev table's code's hash: its Table reference and its notebook's code cells, which a
    run of the notebook leaves as they were."""
    reference = workflows.file_text(REFERENCE.path(root, table_stem(dev)))
    return _hash(f"{reference}\n{_logic_text(root, dev)}".encode())


def _finished_tables(root: Path) -> list[str]:
    """Each dev table finished: each table of a finished convert batch, a new_table made from
    its query among them, in the batch's order; then each other dev Table folder no batch
    made whose new_table steps are done, its Decisions made and written in dev."""
    found: list[str] = []
    batched: list[str] = []
    for record in sorted((root / BATCHES).glob(f"**/{BATCH_RECORD}")):
        tables = json.loads(record.read_text(encoding="utf-8")).get("tables", [])
        batched += tables
        if record.parent.parent == root / BATCHES / FINISHED:
            found += tables
    dev_db = workflows.database_name(root, "DEV")
    for stem in sorted(TABLE_FOLDER.found(root)):
        table = TABLE_FOLDER.name_of(stem)
        made = {"TABLES": [table]}
        if (split_table_name(table)[0] == dev_db and table not in batched
                and workflows.every_new_table_decision_made(root, made)
                and workflows.every_table_written(root, made)):
            found.append(table)
    return list(dict.fromkeys(found))


def _prod_database(root: Path, call: str) -> str:
    """The Prod Database admin/databases.py names; refused until it is filled in."""
    prod = workflows.database_name(root, "PROD")
    if not prod or workflows.PLACEHOLDER.fullmatch(prod):
        refuse(
            what=f"{call}: PROD in admin/databases.py isn't filled in.",
            why="Promotion copies each table to your Prod Database, the one PROD names.",
            fix="Write your Prod Database's name in admin/databases.py, as PROD's "
            '"database", such as PROD = {"database": "mart", ...}, and save it.',
            error=ValueError,
        )
    return prod


def _prod_names(root: Path, call: str, tables: list[str], rename: dict[str, str],
                databases: tuple[str, str]) -> dict[str, str]:
    """Each dev table promote copies and its prod copy's name, `databases` the Dev and Prod
    Database: refused when none is given, one isn't in the Dev Database or has no Table
    reference, or rename= names a table not promoted."""
    dev_db, prod_db = databases
    if not tables:
        refuse(
            what=f"{call} names no table.",
            why="It promotes the dev tables it is given. TABLES left [] in the promote "
            "notebook is for its run cells, which find each finished table to promote.",
            fix='Name each dev table, such as project.promote(["mart_dev.daily_job_runs"]), '
            'or leave TABLES [] and run the notebook\'s "Run up to your Decisions" cell.',
            error=ValueError,
        )
    names = {}
    for table in tables:
        database, short = split_table_name(table)
        if database != dev_db or not REFERENCE.path(root, table_stem(table)).is_file():
            refuse(
                what=f"{call}: {table} isn't a table in your Dev Database, {dev_db}, with a "
                "Table reference.",
                why="Promotion copies a dev table's Table reference to prod, and its Table "
                "folder when it has one.",
                fix=f"Name a table in {dev_db} that has its Table reference in references/.",
                error=ValueError,
            )
        names[table] = _prod_name_of(root, table, rename, prod_db)
    unknown = [table for table in rename if table not in names]
    if unknown:
        refuse(
            what=f"{call}: rename= names {in_words(unknown)}, which it doesn't promote.",
            why="rename= names the prod copy of a table promoted in the same call.",
            fix=f"Name one of {in_words(list(names))}, by its name in dev.",
            error=ValueError,
        )
    return names


def _prod_name_of(root: Path, table: str, rename: dict[str, str], prod_db: str) -> str:
    """A dev table's prod copy's name: as rename= names it; else as it was promoted before;
    else its own name, in the Prod Database."""
    if table in rename:
        return f"{prod_db}.{rename[table]}"
    for prod, entry in workflows.promoted_record(root).items():
        if entry["dev"] == table:
            return prod
    return f"{prod_db}.{split_table_name(table)[1]}"


def _refuse_a_full_name(call: str, rename: dict[str, str]) -> None:
    """Refuse a rename= value that names a database, as the Prod Database is its own."""
    full = [name for name in rename.values() if "." in name]
    if full:
        refuse(
            what=f"{call}: rename= gives {in_words(full)}, with a database.",
            why="rename= gives the prod copy's name alone: its database is your Prod "
            "Database, PROD in admin/databases.py.",
            fix='Give the name alone, such as rename={"mart_dev.weekly_events_ops_reports": '
            '"weekly_events"}.',
            error=ValueError,
        )


def _promotion_problems(root: Path, names: dict[str, str], dev_db: str) -> list[str]:
    """Why each table can't be promoted yet: a Decision open, a dev table it reads not
    promoted with it, a Building block it uses that reads the Dev Database. A compare that
    didn't pass is no reason (Toolbox 8.10): promote names it, as promoting is the user's
    call."""
    problems = []
    for dev in names:
        table_folder = TABLE_FOLDER.path(root, table_stem(dev))
        reference = workflows.file_text(REFERENCE.path(root, table_stem(dev)))
        for decision in decisions.open_decisions(reference, dev):
            problems.append(f"{dev}: {REFERENCE.shown(table_stem(dev))} has a Decision "
                            f"open, {decision.question()}")
        if table_folder.is_dir() and not logic_loads(root, dev):
            problems.append(f"{dev}: its notebook's logic doesn't build its write() yet: "
                            f'project.load("{dev}").write() says why')
        code = _logic_text(root, dev)
        problems += [f"{dev}: it reads {read}, which isn't promoted with it"
                     for read in _dev_names_in(code, dev_db, dev) if read not in names]
        problems += [f"{dev}: its Building block {block} reads the Dev Database, which its "
                     "prod copy, in building_blocks/prod/, would read too, so have it take "
                     "the table, given by the notebook"
                     for block in _blocks_reading(root, _blocks_used(root, dev), dev_db)]
    return problems


def _logic_text(root: Path, dev: str) -> str:
    """The code of a Table notebook, each code cell, joined; nothing for a table with no
    Table folder."""
    stem = table_stem(dev)
    if not TABLE_FOLDER.path(root, stem).is_dir():
        return ""
    cells = read_cells(root / table_notebook(stem))
    return "\n".join(text for kind, text in cells if kind == "code")


def _dev_names_in(code: str, dev_db: str, own: str) -> list[str]:
    """Each table of the Dev Database `code` names, as a Database's table or through its Table
    reference's file, but `own`."""
    found = re.findall(rf"\b{re.escape(dev_db)}(?:\.|__)(\w+)", code)
    read = [f"{dev_db}.{short}" for short in found]
    return [table for table in dict.fromkeys(read) if table != own]


def _blocks_reading(root: Path, blocks: list[str], dev_db: str) -> list[str]:
    """Each Building block of `blocks`, by its name, that names a table of the Dev Database."""
    return [block for block in blocks
            if _dev_names_in(workflows.file_text(BUILDING_BLOCK.path(root, block)), dev_db, "")]


def _prod_text(text: str, names: dict[str, str], databases: tuple[str, str]) -> str:
    """A promoted notebook's code or Hive naming each promoted table's prod copy: by its name,
    its files' name and its Database; a renamed one imported under its dev name, so the code
    that uses it reads as it did; and each Building block's prod copy."""
    dev_db, prod_db = databases
    text = _with_prod_blocks(text)
    for dev, prod in names.items():
        text = re.sub(rf"\b{re.escape(dev)}\b", prod, text)
        text = re.sub(rf"\b{re.escape(table_stem(dev))}\b", table_stem(prod), text)
        text = _renamed_in_imports(text, f"references.{table_stem(prod)}",
                                   split_table_name(dev)[1], split_table_name(prod)[1],
                                   keep_old=True)
    return _renamed_in_imports(text, "references", dev_db, prod_db, keep_old=False)


def _renamed_in_imports(text: str, module: str, old: str, new: str, keep_old: bool) -> str:
    """`text` with each `from <module> import ...`, on one line or in brackets, importing
    `new` where it imported `old`: as `old` when `keep_old`, so the code reads as it did."""
    if old == new:
        return text
    bare = new
    if keep_old:
        bare = f"{new} as {old}"
    pieces, at = [], 0
    for found in re.finditer(rf"(from {re.escape(module)} import )(\([^)]*\)|[^\n]*)", text):
        imported = re.sub(rf"\b{re.escape(old)}\b(?= as\b)", new, found.group(2))
        imported = re.sub(rf"\b{re.escape(old)}\b(?! as\b)", bare, imported)
        pieces += [text[at:found.start(2)], imported]
        at = found.end(2)
    return "".join(pieces) + text[at:]


def _archive_renamed_copies(root: Path, names: dict[str, str],
                            now: datetime.datetime) -> list[str]:
    """Archive each prod copy promoted before under another name than the one each dev table
    is promoted under now, and mark its registry rows removed: what moved where."""
    moved = []
    registry = Registry(root)
    for prod, entry in workflows.promoted_record(root).items():
        if entry["dev"] in names and names[entry["dev"]] != prod:
            moved += _archive_prod_copy(root, prod, now)
            for kind in (TABLE_FOLDER, REFERENCE):
                if registry.listed(kind, prod):
                    registry.mark_removed(kind, prod, now)
    return moved


def _archive_prod_copy(root: Path, prod: str, now: datetime.datetime) -> list[str]:
    """Archive a prod copy promoted before, its Table folder and its Table reference, into
    admin/removed/, as promoting again writes them afresh: what moved where."""
    moved = []
    for kind in (TABLE_FOLDER, REFERENCE):
        if kind.path(root, table_stem(prod)).exists():
            shown = kind.shown(table_stem(prod))
            moved.append(f"moved {shown} to {kind.archive(root, table_stem(prod), now)}")
    return moved


def _write_prod_reference(root: Path, dev: str, prod: str, promoted_before: str) -> str:
    """Write a prod copy's Table reference: the dev one naming prod, its location= and its
    SEED kept from `promoted_before`, the text of the one promoted before, when you answered
    them, else its location= placed under PROD's location_root and its dev copy's SEED, which
    a prod Seed loads within (Toolbox 8.10). Gives what
    promote's report says of its location=: nothing, but that it is None to fill in, when
    PROD has no root."""
    dev_text = REFERENCE.path(root, table_stem(dev)).read_text(encoding="utf-8")
    text = re.sub(rf"\b{re.escape(dev)}\b", prod, dev_text)
    text = re.sub(rf"\b{re.escape(table_stem(dev))}\b", table_stem(prod), text)
    # The table's own name, never a column's, which is in quotes.
    text = re.sub(rf"(?<![\"'\w.]){split_table_name(dev)[1]}\b(?![\"'])",
                  split_table_name(prod)[1], text)
    found = re.search(r"^    location=.*$", text, flags=re.MULTILINE)
    if found is not None:
        line = _kept_prod_location(promoted_before)
        text = text[:found.start()] + line + text[found.end():]
    text = _with_location_placed(root, text, prod)
    # A prod copy's Seed loads what its dev copy's SEED names (Toolbox 8.10), unless promote's
    # decisions cell answered "seed" for it before, which is kept.
    kept = decisions.seed_line(promoted_before)
    if kept is not None:
        text = re.sub(r"^SEED = .*$", kept, text, count=1, flags=re.MULTILINE)
    # A Run value's function, imported from its Building block's prod copy.
    text = decisions.with_run_value_imports_kept(_with_prod_blocks(text), promoted_before)
    text = (f"# A prod copy project.promote made of {REFERENCE.shown(table_stem(dev))}: change "
            "that one and promote it again. Its\n# location= and SEED are the lines yours to "
            "change here.\n" + text)
    REFERENCE.path(root, table_stem(prod)).write_text(text, encoding="utf-8")
    if _NO_LOCATION in text:
        return "its location= is None: fill it in"
    return ""


def _reference_hash(text: str) -> str:
    """A prod Table reference's hash, its location= and SEED lines left out, which are yours
    to answer, and each Run value's import, which an answer of promote's decisions cell writes
    above SEED."""
    left_out = re.sub(r"^(    location=|SEED = ).*$", "", text, flags=re.MULTILINE)
    left_out = re.sub(rf"^.*{re.escape(decisions.RUN_VALUE_MARK)}$", "", left_out,
                      flags=re.MULTILINE)
    return _hash(left_out.encode("utf-8"))


# The location= line a prod Table reference gets when nothing tells its folder.
_NO_LOCATION = ('    location=None,  # TODO: its own folder, such as '
                '"/data/your_team/mart.db/this_table"')


def _kept_prod_location(promoted_before: str) -> str:
    """A prod Table reference's location= line: the one it had when it was promoted before,
    `promoted_before` its text then, filled in or placed, since its files are there now; else
    None, which promote places under PROD's location_root, or leaves to fill in. Dev's own
    location is never carried to prod, as two tables never share a folder."""
    before = re.search(r"^    location=\"[^\"]*\",.*$", promoted_before, re.MULTILINE)
    if before is None:
        return _NO_LOCATION
    return before.group(0)


def _write_prod_folder(root: Path, dev: str, prod: str, names: dict[str, str],
                       databases: tuple[str, str]) -> dict[str, str]:
    """Write a prod copy's Table folder from the dev one, `databases` the Dev and Prod
    Database: its notebook naming prod, saying it is a copy, and the statements it was
    converted from, their Hive in dev naming prod; the rest, its checklist, scan, compare and
    lineage, are dev's. Each file written, by its path in the Project, with its hash."""
    source = TABLE_FOLDER.path(root, table_stem(dev))
    target = TABLE_FOLDER.path(root, table_stem(prod))
    files = {}
    for path in sorted(source.rglob("*.ipynb")) + [source / CONVERSION / STATEMENT,
                                                   source / CONVERSION / IN_DEV]:
        if not path.is_file():
            continue
        name = path.relative_to(source).as_posix()
        content = path.read_bytes()
        if path.name == IN_DEV:
            content = _prod_text(content.decode("utf-8"), names, databases).encode("utf-8")
        if path.suffix == ".ipynb":
            content = notebook_bytes(_prod_cells(read_cells(path), dev, names, databases))
            name = name.replace(table_stem(dev), table_stem(prod))
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(content)
        files[f"{TABLE_FOLDER.shown(table_stem(prod))}{name}"] = _hash(content)
    (target / "lineage").mkdir(exist_ok=True)
    return files


def _prod_cells(cells: list[tuple[str, str]], dev: str, names: dict[str, str],
                databases: tuple[str, str]) -> list[tuple[str, str]]:
    """A promoted notebook's cells: its code naming prod, its first text cell saying it is a
    copy, which is changed in dev and promoted again, never here."""
    copied = []
    said = False
    for kind, text in cells:
        if kind == "code" and "ORIGINAL" in text:
            continue  # its rows against the original's: dev's to compare, before promoting
        text = _prod_text(text, names, databases)
        if kind == "markdown" and not said:
            text = (f"A prod copy project.promote made of {dev}: change "
                    f"{table_notebook(table_stem(dev))} and promote it again, never this "
                    f"one.\n\n{text}")
            said = True
        copied.append((kind, text))
    return copied


def _edited_by_hand_lines(root: Path) -> list[str]:
    """What check() says of each file of a prod copy changed or deleted since promote wrote it,
    a Building block's prod copy among them, each once; nothing of one archived since, as
    remove_table does."""
    lines = []
    for prod, entry in workflows.promoted_record(root).items():
        has_folder = TABLE_FOLDER.path(root, table_stem(prod)).is_dir()
        reference = workflows.file_text(REFERENCE.path(root, table_stem(prod)))
        if not has_folder and not reference:
            continue  # archived, as remove_table and remove_reference do
        dev_folder = TABLE_FOLDER.shown(table_stem(entry["dev"]))
        if _reference_hash(reference) != entry.get("reference"):
            lines.append(f"Edited by hand, which project.promote writes over: "
                         f"{REFERENCE.shown(table_stem(prod))}, but its location= and SEED "
                         "(change "
                         f"{REFERENCE.shown(table_stem(entry['dev']))} and promote it again)")
        lines += _prod_blocks_edited_lines(root, entry.get("blocks", {}))
        if not has_folder:
            continue
        for relative, written in entry["files"].items():
            path = root / relative
            if not path.is_file() or _hash(path.read_bytes()) != written:
                lines.append(f"Edited by hand, which project.promote writes over: {relative} "
                             f"(change its dev copy, in {dev_folder}, and promote it again)")
    return list(dict.fromkeys(lines))


def _prod_blocks_edited_lines(root: Path, blocks: dict[str, str]) -> list[str]:
    """What check() says of each Building block's prod copy of `blocks`, by its path in the
    Project, with the hash promote wrote it with, changed or deleted since."""
    lines = []
    for relative, written in blocks.items():
        path = root / relative
        if not path.is_file() or _hash(path.read_bytes()) != written:
            dev = BUILDING_BLOCK.shown(Path(relative).stem)
            lines.append(f"Edited by hand, which project.promote writes over: {relative} "
                         f"(change {dev} and promote it again)")
    return lines


def remove_conversion(name: str | list[str]) -> ProjectReport:
    """Remove a batch you gave up, with everything it made, into admin/removed/.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> databases = Path("admin/databases.py")  # only to stand in for filling in DEV
    >>> _ = databases.write_text(databases.read_text().replace('"<DEV_DATABASE>"',
    ...                                                        '"mart_dev"'))
    >>> _ = project.convert("spare",
    ...                     "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'",
    ...                     query=query, database="ops")
    >>> project.remove_conversion("spare")
    Moved admin/workflows/convert/spare/ to admin/removed/...-spare/.
    Moved tables/mart_dev__spare/ to admin/removed/...-mart_dev__spare/.
    Moved references/mart_dev__spare.py to admin/removed/...-mart_dev__spare.py.
    Moved references/ops__job_runs.py to admin/removed/...-ops__job_runs.py, which convert
    added for spare to read.
    Removed references/mart_dev.py, since no Table reference left names the Database mart_dev.
    Removed references/ops.py, since no Table reference left names the Database ops.

    A fresh start, which you can undo: it moves admin/workflows/convert/<name>/, the batch's
    scripts and its lists, or admin/workflows/convert/finished/<name>/ once compare_batch has
    finished the batch, into admin/removed/, named by the time, and with it each Table folder
    and Table reference the batch made, and each Table reference convert added for a table it
    reads, and marks their registry rows removed. A query alone, as here, made one Saved table
    in your Dev Database named for the batch, mart_dev.spare. Nothing you wrote is deleted,
    and the batch's name is free again; a Database module, such as references/mart_dev.py,
    goes once no Table reference names its Database, as it is written from them. A table
    something outside the batch reads, another table's logic, a Building block or a Scheduled
    run, is kept, with what reads it named, and so is what it reads. One the registry lists
    but that was deleted by hand only has its row marked.

    Nothing here calls the warehouse. For each table it removes that was created in your Dev
    Database, as admin/sent.csv says, it prints the Hive of admin.drop_table, for you to send
    where you run Hive. Each name it removes, the batch's and each table's, is taken out of each
    Workflow notebook's names cell and decisions cell, so project.check() names nothing of the
    batch: reload a notebook you have open, such as the convert notebook, before you save it.
    A batch converted before Toolbox 8.11 kept no list of the Table references convert added:
    archive each you don't want with remove_reference.

    `name` may also be a list of names, each done in turn, in one report. A name refused
    stops the rest, and its refusal says which were done before it, which stay done, and
    how to run the rest.
    """
    frame = callers_frame()

    report = run_for_each_name(name, "project.remove_conversion", _remove_conversion_one,
                               frame)
    return _report_once_recorded(report, "remove_conversion", name)


def _remove_conversion_one(name: str, frame: FrameType) -> ProjectReport:
    """remove_conversion(...) for one name: `frame` is its caller's, for the Admin log."""
    call = project_action_call("remove_conversion", name)
    root = _project_root(call)
    _check_conversion_name(name, call)
    registry = Registry(root)
    finished = root / BATCHES / FINISHED / name
    if not finished.is_dir():
        _check_there_or_listed(root, registry, CONVERSION_FOLDER, name, call)
    record = workflows.batch_record(root, name)
    made = [str(table) for table in record.get("tables", [])]
    added = [str(table) for table in record.get(REFERENCES_ADDED, []) if table not in made]
    kept = _kept_of_the_batch(root, made)
    going = [table for table in made if table not in kept]
    drops = {table: _drop_lines(root, table) for table in going}
    if finished.is_dir() and not CONVERSION_FOLDER.path(root, name).exists():
        # A finished batch is archived from where its registry row says it is.
        finished.rename(CONVERSION_FOLDER.path(root, name))
    now = unchecked.now()
    report_line, log_line = _archive_or_mark(root, registry, CONVERSION_FOLDER, name, now)
    tables_lines, tables_log = _batch_tables_removed(root, registry, going, kept, drops, now)
    lines, log = [report_line, *tables_lines], [log_line, *tables_log]
    taken_references = []
    for table in added:
        report_line, log_line, archived = _added_reference_removed(root, registry, table, name,
                                                                   now)
        lines.append(report_line)
        log.append(log_line)
        if archived:
            taken_references.append(table)
    changed, databases_report = _write_databases(root)
    taken = workflows.take_names_out(root, [*going, *taken_references], batches=[name])
    _log(root, call, [name, *going], [*log, *changed, *_taken_out_log(taken)], frame)
    return ProjectReport([*lines, *databases_report, *_taken_out_lines(taken)])


def _batch_tables_removed(root: Path, registry: Registry, going: list[str],
                          kept: dict[str, list[str]], drops: dict[str, list[str]],
                          now: datetime.datetime) -> tuple[list[str], list[str]]:
    """Archive the Table folder and Table reference of each table of a batch `going`, each
    followed by its `drops`, and say of each `kept` what reads it: what the report says, and
    what the Admin log does."""
    lines, log = [], []
    for table in going:
        for kind in (TABLE_FOLDER, REFERENCE):
            if _is_there_or_listed(root, registry, kind, table):
                report_line, log_line = _archive_or_mark(root, registry, kind, table, now)
                lines.append(report_line)
                log.append(log_line)
        lines += drops[table]
    for table, readers in kept.items():
        stem = table_stem(table)
        lines.append(f"Kept {TABLE_FOLDER.shown(stem)} and {REFERENCE.shown(stem)}: "
                     f"{_read_by_line(readers, table)} Remove it with "
                     f"{project_action_call('remove_table', table)} once nothing does.")
        log.append(_kept_log(f"{TABLE_FOLDER.shown(stem)} and {REFERENCE.shown(stem)}",
                             readers))
    return lines, log


def _kept_of_the_batch(root: Path, made: list[str]) -> dict[str, list[str]]:
    """Each table of `made`, a batch's, that something outside the batch reads, by its name,
    with each file reading it, as messages show it: a file in another table's Table folder,
    a Building block or a Scheduled run, or in the Table folder of a table of the batch kept
    so, as each table a kept one reads is kept too."""
    kept: dict[str, list[str]] = {}
    going = list(made)
    while True:  # until a pass keeps none more: one kept can keep those it reads
        newly: dict[str, list[str]] = {}
        for table in going:
            readers = _readers_of(root, table, going)
            if readers:
                newly[table] = readers
        if not newly:
            return kept
        kept |= newly
        going = [table for table in going if table not in newly]


def _added_reference_removed(root: Path, registry: Registry, table: str, batch: str,
                             now: datetime.datetime) -> tuple[str, str, bool]:
    """Archive the Table reference convert added for `table`, a table the batch `batch` read,
    or keep it, naming what reads it: what the report says of it, what the Admin log does,
    and whether it was archived, or its row marked."""
    stem = table_stem(table)
    shown = REFERENCE.shown(stem)
    if not _is_there_or_listed(root, registry, REFERENCE, table):
        return (f"{shown}, which convert added for {batch} to read, was archived already.",
                f"{shown} was archived already", False)
    readers = _readers_of(root, table)
    if readers:
        return (f"Kept {shown}, which convert added for {batch} to read: "
                f"{_read_by_line(readers, table)}",
                _kept_log(shown, readers), False)
    report_line, log_line = _archive_or_mark(root, registry, REFERENCE, table, now)
    return (f"{report_line.removesuffix('.')}, which convert added for {batch} to read.",
            f"{log_line}, which convert added for {batch} to read", True)


def _check_conversion_name(name: object, call: str) -> None:
    """Refuse a batch's name that isn't a plain lowercase name, as its folder is named by it."""
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name) or (
            keyword.iskeyword(name)):
        refuse(
            what=f"{call}: {name!r} isn't a plain lowercase name.",
            why="A batch's folder is named by it, and a query alone's Saved table, in your "
            "Dev Database, apart from a table's name, which holds a dot.",
            fix='Use lowercase letters, digits and _, starting with a letter, such as '
            '"team_runs".',
            error=ValueError,
        )
    if name == FINISHED:
        refuse(
            what=f"{call}: a batch can't be named {FINISHED}.",
            why=f"admin/workflows/convert/{FINISHED}/ holds each batch whose tables all passed "
            "the compare step.",
            fix='Use another name, such as "team_runs".',
            error=ValueError,
        )


def hive_given(call: str, hive: object, file: object) -> str:
    """The Hive to convert: `hive` from its first line of Hive, ending on one line break, or
    the text of `file`, a path from the folder you're working in; refused when neither or both
    are given, or it isn't text."""
    if (hive is None) == (file is None):
        given = "no Hive"
        if hive is not None:
            given = "both the Hive and file="
        refuse(
            what=f"{call} was given {given}.",
            why="It reads one Hive query: the text you pass, or the file you name.",
            fix='Pass the Hive as text, pasted between triple quotes, or file="report.hql", '
            "not both.",
            error=ValueError,
        )
    if file is not None:
        path = _working_folder() / Path(file)
        if not path.is_file():
            refuse(
                what=f"{call}: there is no file {path}.",
                why="file= names a .hql or .sql file, from the folder you're working in.",
                fix="Check the path, or paste the Hive in as text instead.",
                error=FileNotFoundError,
            )
        # utf-8-sig, since an editor that saves a byte-order mark puts one at its start.
        return path.read_text(encoding="utf-8-sig")
    if not isinstance(hive, str) or not hive.strip():
        refuse(
            what=f"{call} was given {hive!r} where the Hive goes.",
            why="It reads Hive text, a query someone wrote.",
            fix="Paste the Hive between triple quotes: HIVE = \"\"\"SELECT ...\"\"\".",
            given=hive, call=call,
        )
    # From its first line of Hive: pasted after HIVE = """ and a line break, its first line is
    # empty, and each line number the batch gives would be one off from the person's. It ends
    # on one line break, as a file does, however its closing quotes were placed.
    return re.sub(r"\A(?:[ \t]*\r?\n)+", "", hive).rstrip() + "\n"


def _converted_query(call: str, text: str, root: Path,
                     database: str) -> converting.ConvertedQuery:
    """The Hive read as the Toolbox's Python, the columns of each table taken from the
    Project's Table references; refused, saying what to do, where a Conversion can't take it."""
    columns = {name: list(known) for name, known in _reference_types(root).items()}
    try:
        return converting.convert_query(text, columns.get, database)
    except converting.ConversionRefused as why:
        refuse(
            what=f"{call}: a Conversion can't take this Hive: {why}.",
            why="It reads one query and writes your own code for it; a batch of several is "
            "convert's.",
            fix="Do as it says; or keep it as an Unchecked statement, "
            "unchecked_hive(...).",
            error=ValueError,
        )


def _reference_types(root: Path) -> dict[str, dict[str, str]]:
    """Each Table reference's columns and types, by its table's name."""
    types = {}
    for path in table_references(root):
        read = _read_reference(path)
        if read is not None:
            _, _, _, values = read
            types[values["name"]] = dict(values["columns"])
    return types


def _scan_lines(text: str, hive_read: converting.ConvertedQuery, written: str | None = None,
                query_alone: bool = False) -> list[str]:
    """What a scan says: the size of the Hive, `written` as its script wrote it, else `text`;
    the tables it reads, and those with no Table reference; then each finding. A finding
    names its line of `text` when `text` has more than one. With `query_alone`, the Hive is
    a query alone, whose write no script wrote."""
    lines = [f"{counted(len((written or text).splitlines()), 'line')} of Hive, one "
             f"query reading {in_words(hive_read.tables) or 'no table'}."]
    if hive_read.missing:
        lines.append(f"No Table reference yet for {in_words(hive_read.missing)}: "
                     "project.convert(...) adds "
                     f"{singular_or_plural(len(hive_read.missing), 'it', 'them')} "
                     "through your query.")
    found = sorted((finding for finding in hive_read.findings if finding.kind != "table"),
                   key=lambda finding: finding.line or 0)
    if found:
        lines.append("Found:")
        numbered = len(text.splitlines()) > 1
        if query_alone:
            found = [_as_a_querys_write(finding) for finding in found]
        lines += [f"  {finding if numbered else finding.text}" for finding in found]
    return lines


def _as_a_querys_write(finding: converting.Finding) -> converting.Finding:
    """A finding of a table made from its query alone: the INSERT its write was given is the
    query's write, not one its script wrote. Its wording is converting's, which
    tests/test_run_workflow.py holds."""
    if finding.kind == "dropped" and finding.text.startswith(converting.WRITE_FINDING):
        return converting.Finding(finding.line, finding.kind, "the query becomes your own "
                                  "Saved table's write, INSERT_OVERWRITE(...)")
    return finding


def _what_happened(refusal: str) -> str:
    """A refusal's What happened line, or its first line."""
    found = re.search(r"What happened:\s+(.+)", refusal)
    if found:
        return found.group(1)
    lines = refusal.strip().splitlines()
    if not lines:
        return ""
    return lines[0]


# --- The Reference sheet ----------------------------------------------------------------------


def refresh_reference_sheet(name: str | list[str] | None = None) -> ProjectReport:
    """Rebuild the Reference sheet: a row per column of every Table reference.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.add_references(["ops.run_alerts"], query=query)
    Wrote references/ops__run_alerts.py: fill in its TODO lines.
    ops.run_alerts: its Key proposed, (alert_id), checked with check_key:
      ops.run_alerts: the key (alert_id) holds where run_alerts.dt IN ('2026-09-23',
      '2026-09-24').
    To accept it, write in the decisions cell: "ops.run_alerts": {"key": ["alert_id"]}
    Wrote references/ops.py: from references import ops gives ops.run_alerts.
    Restart the kernel of a notebook that imported references, to see a table added since.
    >>> project.refresh_reference_sheet()
    Wrote references/reference_sheet.csv: 4 rows, 1 table.

    Each row gives the table, the column, its type, "yes" when it is a partition column or in
    the Key, its Aliases (each line below the Table(...) call that reads that column alone,
    such as minutes = job_runs.duration_mins, or failed = equals(job_runs.status, "FAILED"),
    shown as "failed (a condition)"), its description, and when the sheet was written. The
    sheet is read from the files in references/, never from the warehouse. Given a table's
    name, it replaces only that table's rows. A file that doesn't run yet, such as one with a
    <...> still to fill in, is left out (or, given its name, keeps its rows from before), and
    the report says so. It also writes each Database module again, such as references/ops.py,
    which from references import ops reads, so run it once a Table reference is filled in.
    Then it records the Project's Lineage state (help(project.record_lineage_state)), as
    every Project action that changes a table or Table reference does. It changes no other
    file, and isn't logged: its exported_at column says when it was written. `name` may be a
    list of tables' names too, each replaced in turn.
    """
    if name is None or isinstance(name, str):
        report = _refresh_reference_sheet_one(name)
    else:
        report = run_for_each_name(name, "project.refresh_reference_sheet",
                                   _refresh_reference_sheet_one)
    call = "project.refresh_reference_sheet()"
    if name is not None:
        call = f"project.refresh_reference_sheet({_names_as_written(name)})"
    return ProjectReport([*report.lines, *_unrecorded_lines(_project_root(call), call)])


def _refresh_reference_sheet_one(name: str | None) -> ProjectReport:
    """refresh_reference_sheet(...) for every table, given None, or for one."""
    given = ""
    if name is not None:
        given = python_literal(name)
    call = f"project.refresh_reference_sheet({given})"
    root = _project_root(call)
    if name is None:
        paths = table_references(root)
    else:
        _, _, stem = _table_name_parts(name, call)
        path = REFERENCE.path(root, stem)
        if not path.is_file():
            refuse(
                what=f"{call}: there is no {REFERENCE.shown(stem)} to read.",
                why="The Reference sheet is read from the Table references in references/.",
                fix="Check the name, or leave it out to rebuild the whole sheet.",
                error=FileNotFoundError,
            )
        paths = [path]
    report = write_reference_sheet(root, REFERENCE_SHEET, paths, name)
    _, databases = _write_databases(root)
    return ProjectReport(report + databases)


def write_reference_sheet(root: Path, sheet: Path, paths: list[Path], name: str | None, *,
                          table_files: bool = False) -> list[str]:
    """Write the Reference sheet from the given paths, replacing just one table's rows
    when named. In 9, read table files (Table or SavedTable) in place of Table references."""
    now = unchecked.now().strftime(unchecked.TIME_SHOWN)
    rows_before = [] if name is None else _reference_sheet_rows(root / sheet)
    had_rows = any(row["table"] == name for row in rows_before)
    rows, left_out = [], []
    for path in paths:
        table_rows = _reference_rows(path, now, table_file=table_files)
        if not table_rows:
            left_out.append(path.relative_to(root).as_posix())
        else:
            # The table's rows before, by the name it is called by or the one its file gives.
            names = (name, table_rows[0]["table"])
            rows_before = [row for row in rows_before if row["table"] not in names]
            rows += table_rows
    rows = sorted(rows_before + rows, key=lambda row: row["table"])
    with open(root / sheet, "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, SHEET_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tables = len({row["table"] for row in rows})
    report = [f"Wrote {sheet.as_posix()}: {counted(len(rows), 'row')}, "
              f"{counted(tables, 'table')}."]
    if left_out:
        report.append(_left_out_of_sheet(left_out, table_files, had_rows))
    return report


def _left_out_of_sheet(files: list[str], table_files: bool, had_rows: bool) -> str:
    """What to check in files whose columns the Reference sheet couldn't read."""
    if table_files:
        kept = " The sheet kept this table's previous rows." if had_rows else ""
        return (f"The Reference sheet left out {in_words(files)}.{kept} "
                "Fill in every <...> and check that both names match the file. "
                'For example, in tables/ops/jobs.py write jobs = Table("ops.jobs", ...) '
                'or jobs = SavedTable("ops.jobs", ...). Then refresh again.')
    until_then = "."
    if had_rows:
        until_then = ", and its rows from before are kept until then."
    return ("Left out, since "
            f"{singular_or_plural(len(files), 'it', 'each')} can't be read "
            f"yet: {', '.join(files)}. Fill in every <...> in it, and check it "
            f"holds a Table(...) call, then refresh again{until_then}")


def _reference_sheet_rows(path: Path) -> list[dict[str, str]]:
    """The Reference sheet's rows, or none when it hasn't been written yet."""
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as sheet:
        reader = csv.DictReader(sheet)
        columns = reader.fieldnames
        rows = list(reader)
    # A partial refresh must be able to keep every other table's rows before writing.
    if (not columns or sorted(columns) != sorted(SHEET_COLUMNS)
            or any(None in row or None in row.values() for row in rows)):
        refuse(what="The Reference sheet's columns have changed. The refresh stopped "
               "before writing the CSV.",
               why="To keep the other tables' rows, the Project needs each original "
               "column heading exactly once and one field per column in every row.",
               fix="Save any edits elsewhere, then run project.refresh_reference_sheet() "
               "to rebuild the whole sheet.", error=ValueError)
    return rows


def table_name_from_file(path: Path) -> str:
    """The table named by a file in tables/, as tables/ops/jobs.py names ops.jobs."""
    return f"{path.parent.name}.{path.stem}"


def _read_reference(path: Path, *, table_file: bool = False
                    ) -> tuple[ast.Module, str, dict[str, ast.expr], dict[str, object]] | None:
    """Read a Table reference or table file without running it. Give its tree, the name
    assigned the table, the call's arguments and its values written out. In 9 the assignment
    and table must match the file, so an unfinished copy can't replace another table's rows.
    Return None if the file doesn't parse or the name and columns aren't written out."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError):
        return None
    found = _table_call(tree, path.stem if table_file else None)
    if found is None:
        return None
    variable, table_call = found
    arguments = dict(zip(("name", "columns"), table_call.args))
    arguments |= {given.arg: given.value for given in table_call.keywords
                  if given.arg is not None}
    try:
        values = {argument: ast.literal_eval(node) for argument, node in arguments.items()
                  if argument in ("name", "columns", "partitioned_by", "key", "descriptions")}
    except ValueError:
        return None
    if not isinstance(values.get("name"), str) or not isinstance(values.get("columns"), dict):
        return None
    if table_file and values["name"] != table_name_from_file(path):
        return None
    return tree, variable, arguments, values


def _table_call(tree: ast.Module, table: str | None) -> tuple[str, ast.Call] | None:
    """The first top-level Table assignment, or the named Table or SavedTable in 9."""
    calls = ("Table", "SavedTable") if table is not None else ("Table",)
    for target, value in _simple_assignments(tree):
        if table is not None and target != table:
            continue
        if isinstance(value, ast.Call) and _function_called(value) in calls:
            return target, value
    return None


def reference_columns(path: Path) -> tuple[str, dict[str, str]] | None:
    """A Table reference file's table, by its name, and its columns with their types, read
    without running it, as the Reference sheet reads them: None for a file the sheet leaves
    out, one that doesn't parse, has no Table(...), or whose columns are still new_table's
    <COLUMNS>. The Lineage state reads it (Toolbox 8.8, ticket 01)."""
    read = _read_reference(path)
    if read is None or not decisions.has_columns_written(path.read_text(encoding="utf-8")):
        return None
    values = read[3]
    return values["name"], {column: kind or "" for column, kind in values["columns"].items()}


def _reference_rows(path: Path, now: str, *, table_file: bool
                    ) -> list[dict[str, object]] | None:
    """The Reference sheet's rows for one file, read without running it. Take the columns
    from Table(...) or, in 9, SavedTable(...) and the Aliases that read one column.
    Return None for a file that doesn't parse or doesn't give its columns yet."""
    read = _read_reference(path, table_file=table_file)
    if read is None:
        return None
    tree, variable, _, values = read
    if not decisions.has_columns_written(path.read_text(encoding="utf-8")):
        return None
    assigned = _simple_assignments(tree)
    aliases: dict[str, list[str]] = {}
    for target, value in assigned:
        columns_read = {node.attr for node in ast.walk(value)
                        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                        and node.value.id == variable}
        if len(columns_read) == 1:  # an Alias of one column, or a condition on it alone
            shown = target if isinstance(value, ast.Attribute) else f"{target} (a condition)"
            aliases.setdefault(columns_read.pop(), []).append(shown)
    key = values.get("key") or []
    key = [key] if isinstance(key, str) else list(key)
    partitions = values.get("partitioned_by") or []
    partitions = [partitions] if isinstance(partitions, str) else list(partitions)
    descriptions = values.get("descriptions") or {}
    rows = []
    for column, kind in values["columns"].items():
        rows.append({"table": values["name"], "column": column, "type": kind or "",
                     "partition": "yes" if column in partitions else "",
                     "in_key": "yes" if column in key else "",
                     "aliases": "; ".join(aliases.get(column, [])),
                     "description": descriptions.get(column, ""), "exported_at": now})
    return rows


def _simple_assignments(tree: ast.Module) -> list[tuple[str, ast.expr]]:
    """Each top-level `name = value` line of a file, as (name, value), in order."""
    return [(node.targets[0].id, node.value) for node in tree.body
            if isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)]


def _function_called(call: ast.Call) -> str | None:
    """The name a call calls, such as Table for Table(...) or sqlglot_composer.Table(...)."""
    function = call.func
    if isinstance(function, ast.Name):
        return function.id
    return getattr(function, "attr", None)


# --- Databases --------------------------------------------------------------------------------

# A placeholder a Template leaves to fill in, such as <LOCATION>.
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")
# A Database module, such as references/ops.py, with @DATABASE@ and the rest filled in. Its
# __getattr__ and __dir__ are what Python calls for a name the module doesn't have and for
# the names tab completion lists.
DATABASE_TEXT = '''"""@DATABASE@@TITLE@

@WHY@

@LISTED@

The Project actions and refresh_reference_sheet write this file again from the Table
references in references/, so a change made here is lost. A Table reference with a <...> still
in it, as new_table writes one, is left out until it is filled in.
"""

import difflib
from typing import NoReturn

@IMPORTS@

# Its tables, by the names tab completion lists and a wrong name's message gives: the names
# `from references.@DATABASE@ import *` gives, too.
__all__ = [@NAMES@]
_TABLES = __all__


def __getattr__(name: str) -> NoReturn:
    """A name that isn't one of its tables: say which tables it has, and the closest."""
    if name.startswith("_"):
        raise AttributeError(name)
    close = difflib.get_close_matches(name, _TABLES, n=1)
    hint = f" Did you mean {close[0]!r}?" if close else ""
    raise AttributeError(f"@DATABASE@ has no table {name!r}.{hint} Its tables are: "
                         f"{', '.join(_TABLES)}.", obj=None)


def __dir__() -> list[str]:
    """Its tables, so tab completion lists them."""
    return list(_TABLES)
'''


def _database_entry(path: Path) -> tuple[str, str, str | None] | None:
    """A Table reference's Database, the variable its file gives the table, and its first
    column that is a Python name, read without running it. None for a file a Database module
    leaves out: one that isn't Python yet, has no Table(...) call, names a table with no
    Database, or holds a <...> to fill in (in any text but its docstring and its columns'
    types, which may hold < and >, as array<string> does)."""
    read = _read_reference(path)
    if read is None:
        return None
    tree, variable, arguments, values = read
    database, _ = split_table_name(str(values["name"]))
    if not database:
        return None
    # The texts that may hold < and >: the columns' types, and the docstring.
    skipped: set[int] = set()
    if isinstance(arguments["columns"], ast.Dict):
        skipped = {id(node) for node in arguments["columns"].values}
    if ast.get_docstring(tree, clean=False) is not None:
        skipped.add(id(tree.body[0].value))
    for node in ast.walk(tree):
        is_text = isinstance(node, ast.Constant) and isinstance(node.value, str)
        if is_text and id(node) not in skipped and PLACEHOLDER.search(node.value):
            return None
    return database, variable, _first_python_name(values["columns"])


def _first_python_name(columns: dict[object, object]) -> str | None:
    """The first of a Table reference's columns that is a Python name, or None if none is."""
    for column in columns:
        name = str(column)
        if name.isidentifier() and not keyword.iskeyword(name):
            return name
    return None


def _database_name_problem(root: Path, database: str) -> str | None:
    """Why a Database module can't be written for `database`, or None when it can."""
    if not database.isidentifier():
        return f"{database} starts with a digit, so Python can't import it by name"
    if keyword.iskeyword(database):
        return f"{database} is a word Python keeps for itself, so it can't be imported by name"
    if database.startswith("__") and database.endswith("__"):
        return (f"{database} starts and ends with two underscores, as the names Python keeps "
                "for itself do")
    module = root / REFERENCE.folder / f"{database}.py"
    if module.exists() and not is_database_module(module):
        return (f"{REFERENCE.folder}/{database}.py is a file of yours, which the Project "
                "actions never write over")
    if (root / REFERENCE.folder / database).exists():
        return (f"{REFERENCE.folder}/{database}/ is a folder of yours, which Python would "
                "import in its place")
    return None


def _database_text(database: str, tables: dict[str, tuple[str, str | None]]) -> str:
    """A Database module's text: `tables` maps each variable to its file's name in references/
    and its first column that is a Python name."""
    names = sorted(tables)
    first, (_, column) = names[0], tables[names[0]]
    example = f"{database}.{first}" + (f".{column}" if column else ".<column>")
    listed = ", ".join(f"{name} (references/{tables[name][0]}.py)" for name in names)
    fills = {
        "@WHY@": textwrap.fill(f"Why: `from references import {database}` gives each of its "
                               "Table references by its name, so a column is reached as "
                               f"{example}.", 95),
        "@LISTED@": textwrap.fill(f"Its tables: {listed}.", 95),
        "@DATABASE@": database, "@TITLE@": DATABASE_TITLE,
        "@IMPORTS@": "\n".join(f"from references.{tables[name][0]} import {name}"
                               for name in names),
        "@NAMES@": ", ".join(f'"{name}"' for name in names),
    }
    text = DATABASE_TEXT
    for placeholder, value in fills.items():
        text = text.replace(placeholder, value)
    return text


def _write_databases(root: Path) -> tuple[list[str], list[str]]:
    """Write each Database module in references/ again, one per Database the Table references
    name, holding those that can be imported, and remove one whose Database has none left.
    Gives what changed, for the Admin log, and the lines the action's report adds: each module
    written or removed, and each that couldn't be, with how to import its tables instead."""
    databases: dict[str, dict[str, tuple[str, str | None]]] = {}
    report, left_out = [], []
    for path in table_references(root):
        entry = _database_entry(path)
        if entry is None:
            continue
        database, variable, column = entry
        tables = databases.setdefault(database, {})
        if variable in tables:
            left_out.append(f"references/{path.name}, which calls its table {variable}, as "
                            f"references/{tables[variable][0]}.py does too")
            continue
        tables[variable] = (path.stem, column)
    changed = []
    for database, tables in sorted(databases.items()):
        problem = _database_name_problem(root, database)
        if problem is not None:
            variable = sorted(tables)[0]
            stem = tables[variable][0]
            # A file named for a Database that starts with a digit can't be named in an import.
            example = (f"from references.{stem} import {variable}" if stem.isidentifier() else
                       f'importlib.import_module("references.{stem}").{variable}')
            report.append(f"Didn't write references/{database}.py, for the Database "
                          f"{database}: {problem}. Import each of its tables from its own file "
                          f"instead, such as {example}.")
            continue
        module = root / REFERENCE.folder / f"{database}.py"
        text = _database_text(database, tables)
        if module.is_file() and module.read_text(encoding="utf-8") == text:
            continue
        module.write_text(text, encoding="utf-8")
        changed.append(f"wrote references/{database}.py")
        named = in_words([f"{database}.{name}" for name in sorted(tables)])
        report.append(f"Wrote references/{database}.py: from references import {database} "
                      f"gives {named}.")
    if changed:
        # Python keeps a module it has imported, so running the import again reads it no more.
        report.append("Restart the kernel of a notebook that imported references, to see a "
                      "table added since.")
    _remove_databases(root, set(databases), changed, report)
    if left_out:
        report.append(f"Left out of its Database's file: {'; '.join(left_out)}. Give one of "
                      "them another name, so each table of a Database has its own.")
    if changed:
        # A notebook that imported references before sees the new files only once Python
        # looks at the folder again.
        importlib.invalidate_caches()
    return changed, report


def _remove_databases(root: Path, databases: set[str], changed: list[str],
                      report: list[str]) -> None:
    """Remove each Database module in references/ whose Database no Table reference names
    any more, adding to what changed, for the Admin log, and to the action's report."""
    for module in sorted((root / REFERENCE.folder).glob("*.py")):
        if is_database_module(module) and module.stem not in databases:
            module.unlink()
            changed.append(f"removed {REFERENCE.folder}/{module.name}")
            report.append(f"Removed references/{module.name}, since no Table reference left "
                          f"names the Database {module.stem}.")


# --- load and run_tables ----------------------------------------------------------------------

# The folders of a Project whose modules a logic cell imports, read again by each load.
OWN_MODULES = ("references", "building_blocks")
# What load names the module a logic cell runs as, before the table's name: a function the
# cell defines says it is from "logic of mart.daily_job_runs".
LOGIC_OF = "logic of "


# What a Statement a logic function gave is marked with while project.build_run calls a
# Scheduled run's statements() (Toolbox 8.6): the function's name, which names a SELECT in its
# list. _MARKING holds an entry while it does.
LOGIC_FUNCTION = "_logic_function"
_MARKING: list[bool] = []


@contextlib.contextmanager
def logic_functions_marked() -> Iterator[None]:
    """While the block runs, each function of the logic load gives marks each Statement it
    gives with its name, LOGIC_FUNCTION; outside it, load gives each function as it is."""
    _MARKING.append(True)
    try:
        yield
    finally:
        _MARKING.pop()


class TableLogic:
    """A Table notebook's or a Conversion's logic, as load gives it: each function its logic
    cell defines, by its name, such as write; while a Scheduled run is built, each marking
    the Statements it gives with its name."""

    def __init__(self, name: str, functions: dict[str, Callable[..., object]]) -> None:
        self._name = name
        self._functions = functions
        for function_name, function in functions.items():
            if _MARKING and inspect.isfunction(function):
                function = marking_what_it_gives(function_name, function)
            setattr(self, function_name, function)

    def __repr__(self) -> str:
        return f"The logic of {self._name}: {', '.join(self._functions)}."


def marking_what_it_gives(function_name: str,
                          function: Callable[..., object]) -> Callable[..., object]:
    """`function`, each Statement it gives marked with `function_name`, it alone or each in
    the list it gives; anything else it gives is left as it is."""

    @functools.wraps(function)
    def marking(*arguments: object, **keywords: object) -> object:
        given = function(*arguments, **keywords)
        for each in items_of(given):
            if kinds.kind(each) is not None:
                setattr(each, LOGIC_FUNCTION, function_name)
        return given

    return marking


def load(name: str) -> TableLogic:
    r"""A Table notebook's or Conversion's logic, its functions by name, from anywhere.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> from pathlib import Path
    >>> _ = Path("admin/templates/plain.py").write_text(
    ...     "# %%\n# logic\ndef write() -> str:\n    return 'what writes it'\n")
    >>> _ = project.new_table("mart.daily_job_runs", template="plain")
    >>> logic = project.load("mart.daily_job_runs")
    >>> logic
    The logic of mart.daily_job_runs: write.
    >>> logic.write()
    'what writes it'

    It reads tables/<db>__<table>/<db>__<table>.ipynb and runs only its logic cell, the cell
    whose first line is # logic. That cell only imports and defines, and it defines write(),
    which takes nothing and gives what writes the table: a Statement, an Unchecked statement,
    a Python step, or a list of them. In a notebook made from the saved_table Template, it
    defines create, rows, preview and write, and load gives each of them (the functions and
    classes only, not other names the cell sets). So another table's notebook can use this
    table's write, for lineage across your tables, and run_tables can write every table in
    order. It reads the notebook file as last saved, and your references/ and building_blocks/
    as they are on disk now. It refuses a notebook with no logic cell, a logic cell that calls
    run_query or run_execute, which would send Hive just by loading, one with a <...> still to
    fill in, and one that defines no write() taking nothing.

    In the example above, a one-line Template stands in for a notebook of yours.
    """
    call = f"project.load({python_literal(name)})"
    root = _project_root(call)
    shown = table_notebook(_table_name_parts(name, call)[2])
    namespace = _logic_namespace(root, name, shown, call)
    module_name = f"{LOGIC_OF}{name}"
    functions = {key: value for key, value in namespace.items()
                 if callable(value) and getattr(value, "__module__", None) == module_name}
    functions["write"] = namespace["write"]  # also when it is imported from elsewhere
    return TableLogic(name, functions)


def reference_from_logic(name: str | list[str], *,
                         query: Callable[[str], pd.DataFrame] | None = None) -> ProjectReport:
    """Write a Saved table's Table reference from its logic.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = project.add_references(["ops.job_runs"], query=query)
    >>> _ = project.new_table("mart_dev.daily_runs")
    >>> # Only to stand in for writing its logic in its notebook, and saving it:
    >>> notebook = Path("tables/mart_dev__daily_runs/mart_dev__daily_runs.ipynb")
    >>> text = notebook.read_text(encoding="utf-8")
    >>> for placeholder, value in [
    ...         ("<SOURCE_NAME>", "ops__job_runs"), ("<SOURCE_TABLE>", "job_runs"),
    ...         ("<READS>", "equals(job_runs.dt, '2026-09-24')"), ("<GROUP_COLUMN>", "job_id"),
    ...         ("<COUNT_NAME>", "'runs'"), ("<PARTITION_COLUMN>", "dt")]:
    ...     text = text.replace(placeholder, value)
    >>> _ = notebook.write_text(text, encoding="utf-8")
    >>> project.reference_from_logic("mart_dev.daily_runs", query=query)
    Wrote references/mart_dev__daily_runs.py from its logic: job_id, runs and dt, partitioned by
    dt.
    Its Key, proposed from its logic: job_id and dt.
    mart_dev.daily_runs: 2 TODO lines left in references/mart_dev__daily_runs.py, which wait
    on nothing: fill each in when you like.
      line 1: mart_dev.daily_runs - TODO: say in one line what one row is.
      line 14: does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct
      counts
    Answer each open Decision in the new_table Workflow's decisions cell: mart_dev.daily_runs:
    location: the folder its files go in; mart_dev.daily_runs: kind: Rebuilt or History table,
    nothing proposed, as its write() doesn't build yet, so nothing says what it does to the
    rows already there: answer "rebuilt" if each write replaces the whole table, "history" if
    it keeps the rows already there; mart_dev.daily_runs: write: how each write adds its rows,
    if it is a History table, nothing proposed, as its write() doesn't build yet, so nothing
    says what it does to the rows already there: answer "append" to add every row each write
    gives, "replace_partition" to replace each Partition its rows land in, "new_rows" to add
    only the rows the table doesn't hold yet, or "newest_version" to keep, for each Key, only
    the row with the highest Version column, its "version" answered beside it.

    It runs the table's logic cell, as project.load does, and builds its preview(): the
    Table reference lists each column preview() gives, in its order, typed as the tables it
    reads type them ("string", noted as a guess, where nothing tells); its partition columns,
    PARTITIONED_BY in the logic, which must name columns preview() gives; and the Key its logic
    makes, proposed, as project.convert proposes one from a query. location= is placed in its
    own folder under its Database's location_root, in admin/databases.py; with no root it is a
    Decision left to you, which the new_table Workflow's decisions cell answers. So is its
    kind, KIND, a Rebuilt table or a History table, proposed from what its write() does to the
    rows already there, as project.convert proposes one; a write() filling its Partitions from
    its rows' own values, as the Template's does, has none proposed. Its seed limits, SEED,
    which past rows its Seed loads if it is a History table, are proposed too, read through
    your `query`: {"months": 1}, one month back from the newest Partition of the first table its
    preview() reads whose one partition column holds dates alone; with no query, or no such
    table, they are a Decision left to you. It writes
    over only the file new_table wrote, whose columns are still <COLUMNS>: a Table reference
    whose columns you wrote is kept, and the report says so. Either way, it names each TODO
    line the Table reference leaves, such as its docstring's first line, which waits on
    nothing: fill each in by hand. It refuses a logic cell that doesn't run, one
    that defines no preview() or no write(), and one with no PARTITIONED_BY, or one naming
    columns preview() doesn't give last. `name` may be a list of tables' names, each written
    in turn.
    """
    frame = callers_frame()
    return run_for_each_name(name, "project.reference_from_logic", _reference_from_logic_one,
                             frame, query)


def _reference_from_logic_one(name: str, frame: FrameType,
                              query: Callable[[str], pd.DataFrame] | None) -> ProjectReport:
    """reference_from_logic for one table."""
    call = f"project.reference_from_logic({python_literal(name)})"
    root = _project_root(call)
    stem = table_stem(name)
    path = REFERENCE.path(root, stem)
    shown = REFERENCE.shown(stem)
    written = path.read_text(encoding="utf-8") if path.is_file() else ""
    if written and decisions.has_columns_written(written):
        kept = [f"Kept {shown}: its columns are written already, so it is yours. To write it "
                'from the logic again, make its columns= {"<COLUMNS>": "string"}.']
        return ProjectReport(kept + _todo_lines_report(name, written))
    namespace = _logic_namespace(root, name, table_notebook(stem), call)
    preview = _preview_of(namespace, name, call)
    columns = {column_name: column._type or "" for column, column_name in preview._outputs}
    partitions = _partitions_of(namespace, columns, name, call)
    proposed = _proposed_keys(preview, partitions)
    text = table_reference_text(name, _untyped_as_string(columns), partitions,
                                f"{REFERENCE.folder}.{stem}", guessed=_guessed(columns),
                                proposed=proposed, proposed_mark=decisions.PROPOSED_FROM_LOGIC)
    text = _with_location_placed(root, text, name)
    path.write_text(text, encoding="utf-8")
    hive = _write_hive_of_logic(root, name, call)
    blocks = [decisions.kind_block(*_proposed_kind_of_write_hive(hive, name))]
    # A table proposed Rebuilt has no write to decide and no Seed unless you answer it
    # History (Toolbox 8.10).
    if decisions.proposed_kind("\n".join(blocks[0])) != decisions.TableKind.REBUILT:
        write = _proposed_write_of_write_hive(hive, name)
        blocks.append(decisions.write_block(*write))
        if write[0] == decisions.TableWrite.NEWEST_VERSION and hive is not None:
            # Its Version column, as its write() names it (Toolbox 8.11, ticket 03).
            version = converting.newest_version_of_hive(hive)
            blocks.append(decisions.version_block(version, "its write() names it"))
        reads = [table._name for table in tables_read_by(preview)]
        blocks.append(decisions.seed_block(*seeding.proposed_seed(query, reads, partitions,
                                                                  original=False)))
    text = _with_blocks_before_aliases(text, blocks)
    path.write_text(text, encoding="utf-8")
    _log(root, call, [name], [f"wrote {shown} from its logic"], frame)
    said = f"Wrote {shown} from its logic: {in_words(list(columns))}"
    if partitions:
        said += f", partitioned by {in_words(partitions)}"
    lines = [said + "."]
    if proposed:
        lines.append(f"Its Key, proposed from its logic: {in_words(proposed[0])}.")
    lines += _todo_lines_report(name, text)
    still_open = decisions.open_decisions(text, name)
    if still_open:
        lines.append("Answer each open Decision in the new_table Workflow's decisions cell: "
                     + "; ".join(f"{name}: {each.question()}" for each in still_open) + ".")
    return ProjectReport(lines)


# Why nothing is proposed for a table whose logic's write() doesn't build yet.
_WRITE_DOESNT_BUILD = ("its write() doesn't build yet, so nothing says what it does to the "
                       "rows already there")


def _write_hive_of_logic(root: Path, name: str, call: str) -> str | None:
    """The Hive a Saved table's logic's write() gives, its Statements, as one per region, read
    as one script; None where write() doesn't build yet, as before its location is answered.
    Its logic is run again, its Table reference just written from it, so write() builds on the
    columns that reference lists."""
    try:
        # Its preview() said each warning already: building write() says none again.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            namespace = _logic_namespace(root, name, table_notebook(table_stem(name)), call)
            return ";\n".join(to_hive(each) for each in items_of(namespace["write"]()))
    # What stops write() is the logic's to mend, as its notebook's cells say.
    except (GuardRefused, LoadRefused, ValueError, TypeError):
        return None


def _proposed_kind_of_write_hive(hive: str | None, name: str
                                 ) -> tuple[decisions.TableKind | None, str]:
    """The kind proposed from a write()'s Hive, `hive`, and why; nothing where it is None."""
    if hive is None:
        return None, _WRITE_DOESNT_BUILD
    return converting.proposed_kind_of_hive(hive, name)


def _proposed_write_of_write_hive(hive: str | None, name: str
                                  ) -> tuple[decisions.TableWrite | None, str]:
    """The write proposed from a write()'s Hive, `hive`, and why; nothing where it is None."""
    if hive is None:
        return None, _WRITE_DOESNT_BUILD
    return converting.proposed_write_of_hive(hive, name)


def _preview_of(namespace: dict[str, object], name: str, call: str) -> Statement:
    """The Statement a logic cell's preview() builds, refusing a logic cell with none."""
    preview = namespace.get("preview")
    built = preview() if callable(preview) else None
    if not isinstance(built, Statement):
        refuse(what=f"{call}: the logic cell of {table_notebook(table_stem(name))} defines no "
               "preview() that gives a Statement.",
               why="Its Table reference is written from the columns preview() gives, the rows "
               "write() would save.",
               fix="Define preview(), as the Template's logic does: return statement(*rows()).",
               error=ValueError)
    return built


def _partitions_of(namespace: dict[str, object], columns: dict[str, str], name: str,
                   call: str) -> list[str]:
    """The partition columns a logic cell's PARTITIONED_BY names, refusing a logic cell with
    none, and one naming columns its preview() doesn't give last, in order: an older Template's
    logic has no PARTITIONED_BY, and a partitioned table read as unpartitioned would be
    wrong."""
    partitions = namespace.get("PARTITIONED_BY")
    is_a_list = isinstance(partitions, list)
    if not is_a_list or list(columns)[len(columns) - len(partitions):] != partitions:
        refuse(what=f"{call}: PARTITIONED_BY in the logic cell of "
               f"{table_notebook(table_stem(name))} is {python_literal(partitions)}.",
               why="It lists this table's partition columns, the last columns preview() "
               "gives, in their order.",
               fix=f"Write PARTITIONED_BY = [...] beside READS, naming the last of "
               f"{in_words(list(columns))} that are its partition columns, or [] for none.",
               error=ValueError)
    return partitions


def preview_builds(root: Path, name: str) -> bool:
    """Whether a Table notebook's logic, in the Project at `root`, runs and its preview()
    builds its Statement: the new_table Workflow's logic step is done then."""
    return _logic_builds(root, name, "preview")


def logic_loads(root: Path, name: str) -> bool:
    """Whether a Table notebook's logic, in the Project at `root`, runs and its write() builds
    its Statement, as project.load(name).write() does."""
    return _logic_builds(root, name, "write")


def _logic_builds(root: Path, name: str, function: str) -> bool:
    """Whether a Table notebook's logic runs and its `function`, preview or write, builds."""
    shown = table_notebook(table_stem(name))
    try:
        namespace = _logic_namespace(root, name, shown, f"project.load({python_literal(name)})")
        return namespace[function]() is not None
    # Whatever stops it, a refusal, a name spelt wrong, a column the table hasn't, means its
    # logic isn't written yet.
    except Exception:  # noqa: BLE001
        return False


def _logic_namespace(root: Path, name: str, shown: str, call: str) -> dict[str, object]:
    """Run a Table notebook's logic cell, the notebook at `shown`, and give the names it
    defines, refused, as `call` says, when it has none, calls run_query or run_execute, or
    defines no write() that takes nothing."""
    namespace = run_logic(root, _checked_logic(root, shown, call), f"{LOGIC_OF}{name}")
    _check_write(namespace, shown, call)
    return namespace


def _arguments_needed(function: Callable[..., object]) -> list[str]:
    """The names of the arguments a function can't be called without: those with no default,
    but *args and **kwargs."""
    needed = []
    for parameter in inspect.signature(function).parameters.values():
        is_catch_all = parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD)
        if parameter.default is parameter.empty and not is_catch_all:
            needed.append(parameter.name)
    return needed


def run_logic(root: Path, source: str, module_name: str) -> dict[str, object]:
    """Run a logic cell's source, as `module_name`, with the Project on Python's path and its
    references as they are on disk now: the names it defines."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    for module in [module for module in sys.modules
                   if module.split(".")[0] in OWN_MODULES]:
        del sys.modules[module]  # each run reads your references as they are now
    namespace: dict[str, object] = {"__name__": module_name}
    exec(source, namespace)
    return namespace


def logic_notebook(module: str) -> str | None:
    """The Table notebook, from the Project's folder, whose logic cell load ran as `module`,
    such as tables/mart__daily_job_runs/mart__daily_job_runs.ipynb; None for any other module,
    and for the logic convert runs before its notebook is written."""
    if not module.startswith(LOGIC_OF):
        return None
    name = module.removeprefix(LOGIC_OF)
    if "." not in name:
        return None  # a Conversion's Statement, built before its notebook is written
    return table_notebook(table_stem(name))


def _check_write(namespace: dict[str, object], shown: str, call: str) -> None:
    """Refuse a logic cell that defines no write(), or one that needs something given to it."""
    write = namespace.get("write")
    if not callable(write):
        since = (" It defines write_day(day), from before 7.0, when run_tables gave each "
                 "notebook a day: since 7.0 its write() takes nothing, and a value it needs, "
                 "such as a day, is a constant in its logic cell."
                 if callable(namespace.get("write_day")) else "")
        refuse(
            what=f"{call}: the logic cell of {shown} defines no write().{since}",
            why="write() is what writes the table: run_tables sends it, and another table's "
            "notebook reads it for lineage across your tables.",
            fix="Define write() in the logic cell, taking nothing and giving the Statement "
            "that writes the table, as the saved_table Template does. CHANGES.md, under 7.0, "
            "says how to turn a write_day(day) into it.",
            error=ValueError,
        )
    needed = _arguments_needed(write)
    if needed:
        refuse(
            what=f"{call}: the write() in the logic cell of {shown} needs "
            f"{in_words(needed)} given to it.",
            why="run_tables calls each table's write() with nothing, so a write that needs a "
            "value can't be sent.",
            fix="Make write() take nothing: put a value it needs, such as a day, in a "
            "constant at the top of the logic cell, such as DAY = \"2026-09-24\".",
            error=ValueError,
        )


def _checked_logic(root: Path, shown: str, call: str) -> str:
    """The logic cell of a Table notebook, or a Conversion's, at `shown` in the Project at
    `root`, refused if it isn't there, isn't Python yet, or calls run_query or run_execute,
    under any name it is imported as."""
    notebook = root / shown
    if not notebook.is_file():
        _refuse_missing_notebook(shown, call)
    source = logic_cell(notebook, shown=shown, call=call)
    if source is None:
        refuse(
            what=f"{call}: {shown} has no cell whose first line is {LOGIC}.",
            why="load runs only the logic cell, the one that imports and defines the "
            "table's functions, so it never runs the cells that send Hive.",
            fix=f"Put {LOGIC} as the first line of the cell that defines write() and the "
            "others, as the saved_table Template does.",
            error=ValueError,
        )
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        refuse(
            what=f"{call}: the logic cell of {shown} isn't Python yet, at its line "
            f"{error.lineno or 1}: {(error.text or '').strip()}",
            why="A placeholder such as <SOURCE_TABLE> stops Python until it is filled in.",
            fix="Fill in every <...> in the logic cell, run it in its notebook to check it, "
            "then load it again.",
            error=ValueError,
        )
    called = _sender_called(tree)
    if called is not None:
        refuse(
            what=f"{call}: the logic cell of {shown} calls {called}.",
            why="Loading the logic would send its Hive to your warehouse, from wherever it is "
            "loaded, before you chose to.",
            fix="Keep the logic cell to imports and functions that build Statements, and call "
            "run_query or run_execute in another cell, as the saved_table Template's cell 3 "
            "does.",
            error=ValueError,
        )
    return source


def _refuse_missing_notebook(shown: str, call: str) -> NoReturn:
    """Refuse to load a Table notebook that isn't there."""
    refuse(what=f"{call}: there is no {shown}.",
           why="load runs the logic cell of a Table folder's notebook.",
           fix="Check the name: the Table folders are in tables/, each named <db>__<table>. "
           "Make one with project.new_table(...).",
           error=FileNotFoundError)


# The calls that send Hive to the warehouse, which a logic cell may not make.
SENDERS = ("run_query", "run_execute")


def _sender_called(tree: ast.Module) -> str | None:
    """The first call in a logic cell of run_query or run_execute, by the name it is called
    by, its own or one it is imported as; None if it calls neither."""
    senders = set(SENDERS)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in SENDERS and alias.asname:
                    senders.add(alias.asname)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _function_called(node) in senders:
            return _function_called(node)
    return None


def run_tables(*, execute: Callable[[str], None] | None = None,
               tables: list[str] | str | None = None, **removed: object) -> ProjectReport:
    """Write every table, each before the tables that read it.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.run_tables()
    No Table folder to run: make one with project.new_table(...).

    Each table's write() comes from its notebook's logic cell, through load; one that gives a
    list, such as a write per region, sends each in turn. Each write() gives Statements that
    write, an Admin statement among them, Unchecked statements or Python steps: anything else is
    refused before anything is sent, Session settings too, which belong in the logic's
    session_settings(), below. A Python step (help(python_step)) sends nothing, so it is passed
    over, and its table isn't written: run its own notebook, whose call saves the rows. They run
    in the order lineage draws them: a table is written before any table that reads it, and a
    loop, two tables each reading the other, is refused. A table whose write reads its own rows,
    a Self-read, reads those held before the write, and is never a loop. `tables` names some,
    such as ["mart.team_day"]; left out, it is every Table folder the registry lists. With no
    `execute` it prints each one's Hive in that order, headed like -- 1 of 2:
    mart.daily_job_runs, and sends nothing: a dry run, to read before you send. With your
    execute, it sends the Session setting "dynamic_partitions" first when a write fills
    Partitions from its rows, then each in turn, printing a line as each one works, and stops at
    the first that fails: the tables after it aren't written. A table whose logic defines
    session_settings(), as a Conversion's does for the SET lines its original sent, has them
    sent before its first write, and again before a later one when another table's write came
    between; a dry run prints them where they would be sent. It adds no entry of its own to the
    Admin log, since what it writes is in the warehouse, not your files; a write() that gives an
    Admin or Unchecked statement is logged by run_execute, as anywhere else. Everything a
    write() gives is sent through your execute, so one that gives a read is refused before
    anything is sent.
    """
    refuse_removed_arguments("project.run_tables", removed, run_tables)
    from .lineage.graph import in_order  # lineage imports what imports this
    from .running import run_execute, settings_needed

    call = ("project.run_tables(execute=...)" if execute is not None
            else "project.run_tables()")
    root = _project_root(call)
    if tables is None:
        tables = Registry(root).in_force(TABLE_FOLDER)
    if isinstance(tables, str):
        tables = [tables]
    if not tables:
        return ProjectReport(["No Table folder to run: make one with project.new_table(...)."])
    named = []
    settings: dict[str, SessionSettings] = {}
    for name in tables:
        logic = load(name)
        named += [(write, name) for write in writes_of(name, logic, call)]
        if hasattr(logic, "session_settings"):
            settings[name] = logic.session_settings()
    ordered = in_order(named, call=call)
    if execute is None:
        return _print_dry_run(ordered, settings)
    # A write filling Partitions from its rows needs Hive's dynamic partitioning: sent once.
    if any(kinds.kind(write) == kinds.WRITE and settings_needed(write)
           for write, _ in ordered):
        run_execute(hive_settings("dynamic_partitions"), execute)
    _send_in_order(ordered, settings, execute)
    return ProjectReport(_run_tables_report(ordered))


def seed_tables(tables: str | list[str], *, query: Callable[[str], pd.DataFrame] | None = None,
                execute: Callable[[str], None] | None = None) -> ProjectReport:
    """Load the past days of each table that keeps its rows, before its first write.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.seed_tables([], query=query)
    No table to seed.

    A History table is a Saved table whose writes keep the rows already there, each adding
    rows or replacing some, such as one day's Partition; a Rebuilt table is one each write
    replaces whole. A new copy of a History table, in dev or prod, holds only what its writes
    have added since it was made, so its Seed loads its past rows first, so it is usable from
    its first day. The step of each Workflow that writes the table runs it for you, before its
    write, in convert's, promote's and new_table's notebooks, so no cell of yours sends it. A
    table is seeded only while it holds no Partition, or, for a table with no partition
    columns, no row, read through your query, so a step run again never loads twice; and only
    a History table, as its KIND line answers it: a Rebuilt table has no Seed.

    Its SEED, in its Table reference, which the decisions cell answers under "seed", picks
    which past rows: {"months": 1}, proposed, loads one calendar month back from the newest
    Partition, both ends included, so from a newest of 2026-09-24 the days 2026-08-24 to
    2026-09-24, by the one partition column whose every value reads as a date, 2026-09-24 or
    20260924, each kept as written; or, by partition column, a date, that day or later, any
    other value, that value alone, a range {"from": ..., "to": ...}, or a list, those values
    alone; {} loads every Partition.

    A table converted from another's Hive copies those Partitions from its Original. A table
    with no Original, as new_table makes, runs its own write once for each past day, oldest
    first, as of that day: the day goes wherever the write reads today, CURRENT_DATE in its
    Hive, or today() in its logic, which last_n_days and a Run value starting from today()
    count from, as the Seed loads its logic again for each day; so a write that targets
    yesterday is run as of the day after. Its logic is never changed, so each run writes the
    Partition a scheduled write would. It never runs the write as of today, as the write after
    the Seed is that run, so no day is written twice. A write that reads no today, such as one
    reading a day typed in, has no Seed: each day's run would write the same rows. A History
    table with no partition columns copies its Original whole, or, with no Original, runs its
    write as of each day of the months before today. A prod copy copies its dev copy's
    Original, or, where the dev copy has none, the dev copy, within the same SEED.

    It prints nothing itself: its report says what each table's Seed loaded, each day loaded,
    each run of days in a row as one range, each day not loaded, with the warehouse's error,
    and each that wrote no rows, "no rows", its empty Partition kept. A day that fails
    doesn't stop it. For a table whose write reads yesterday, it starts
    "mart.job_day_events: its Seed, its write run as of each past day, oldest first, dt from
    2026-08-24 to 2026-09-23, each run as of the day after:", and ends "Seeded
    mart.job_day_events: 29 days loaded of 31, ...". Each Statement is sent through your
    execute, with an entry in the Admin log; with no execute it sends nothing, and the report
    shows each Statement it would send, a dry run, as how-to "Load a History table's past
    days" shows. A table seeded before 8.10 keeps its seed(), sent as it was.
    """
    call = seeding.SEED_ACTION
    root = _project_root(call)
    need_warehouse_call(call, "query", query, "It reads what each table holds, and the "
                        "Partitions of what it copies or reads, through your query.")
    lines = []
    for name in items_of(tables):
        lines += seeding.seed_lines(root, str(name), query, execute)
    return ProjectReport(lines or ["No table to seed."])


def _send_in_order(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                   settings: dict[str, SessionSettings],
                   execute: Callable[[str], None]) -> None:
    """Send each write in order, printing a line as each one works: a table's own Session
    settings first, and again whenever the write before was another table's, so each setting
    it names holds its value; a setting another table set and it doesn't name still holds. A
    Python step is passed over. The first that fails stops the rest."""
    # running imports this file, so it is read here, when a write is sent.
    from .running import run_execute

    width = max(len(name) for _, name in ordered)
    last = ""
    for position, (write, name) in enumerate(ordered, start=1):
        shown = f"{position} of {len(ordered)}: {name:<{width}}"
        if kinds.kind(write) == kinds.PYTHON:
            print(f"{shown}  passed over: a Python step, whose rows your own call saves")
            continue
        try:
            if name != last and name in settings:
                run_execute(settings[name], execute)
            run_execute(write, execute)
        except Exception:
            print(f"{shown}  failed: see below. The tables after it weren't written.")
            raise
        last = name
        print(f"{shown}  worked")


def _print_dry_run(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                   settings: dict[str, SessionSettings]) -> ProjectReport:
    """Print each write's Hive in order, a table's Session settings before its first, sending
    nothing: run_tables with no execute."""
    from .running import show_hive  # imported here, as run_tables imports run_execute

    last = ""
    for position, (write, name) in enumerate(ordered, start=1):
        print(f"-- {position} of {len(ordered)}: {name}")
        # A Python step is passed over, as a run passes it over: nothing is sent for it.
        if kinds.kind(write) != kinds.PYTHON:
            if name != last and name in settings:
                show_hive(settings[name])
            last = name
        show_hive(write)
    return ProjectReport([f"Printed {counted(len(ordered), 'write')} in "
                          "order, and sent nothing. Pass execute= to run them."])


def _run_tables_report(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]]
                       ) -> list[str]:
    """What run_tables says it did: the tables it wrote, and the Python steps it passed over."""
    tables = len({name for write, name in ordered if kinds.kind(write) != kinds.PYTHON})
    lines = [f"Wrote {counted(tables, 'table')}, in order."]
    passed = [name for write, name in ordered if kinds.kind(write) == kinds.PYTHON]
    if passed:
        steps = counted(len(passed), "Python step")
        lines.append(f"Passed over {steps}, of {', '.join(dict.fromkeys(passed))}: run "
                     "each one's notebook, whose own call saves its rows.")
    return lines


def writes_of(name: str, logic: TableLogic | tables_9.Logic, call: str
               ) -> list[Statement | UncheckedStatement | PythonStep]:
    """The checked writes of a Saved table, from its file or its Table notebook."""
    written = logic.write()
    # A write() may give several writes, sent in the order it gives them.
    several = isinstance(written, (list, tuple))
    writes = items_of(written)
    kind = type(written).__name__
    if not writes:
        _refuse_a_write(call, name, f"an empty {kind}, with no write in it", written, logic)
    for write in writes:
        if kinds.kind(write) not in _WRITES:
            gave = (f"a {kind}, and {write!r} in it isn't" if several
                    else f"{write!r}, which isn't")
            _refuse_a_write(call, name, f"{gave} a Statement that writes, an Unchecked "
                            "statement or a Python step", write, logic)
    return writes


# What a write() may give: everything run_tables sends goes through your execute.
_WRITES = (kinds.WRITE, kinds.CREATE, kinds.UPKEEP, kinds.ADMIN, kinds.UNCHECKED, kinds.PYTHON)


def _refuse_a_write(call: str, name: str, gave: str, given: object,
                    logic: TableLogic | tables_9.Logic) -> NoReturn:
    """Refuse what `name`'s write() gave, which run_tables can't send."""
    if not isinstance(logic, TableLogic):
        refuse(
            what=f"{call}: write() in {name}'s file gave {gave}.",
            why="Each Saved table's write() must give a Statement that writes, an Unchecked "
            "statement, a Python step or a list of these.",
            fix="Open the table's file and check that write() returns the Statement that "
            "writes the table. Return a SELECT from preview() and Session settings from "
            "session_settings() in the same file.",
            given=given, call=call,
        )
    refuse(
        what=f"{call}: write(), in the logic cell of {name}'s Table notebook, gave {gave}.",
        why="run_tables sends what each write() gives through your execute, in order of the "
        "tables each one reads and writes, so each write() gives a Statement that writes, an "
        "Unchecked statement, a Python step, or a list of them: a read gives back rows, "
        "which only run_query brings back.",
        fix="Make write() return the Statement that writes the table, as the saved_table "
        "Template's does; one that gives None has lost its return. For Hive you wrote by "
        "hand, return unchecked_hive(...). Session settings aren't a write: give them from "
        "a session_settings() in the same logic cell, which run_tables sends before its "
        "writes. They hold only while your execute keeps one session (help(hive_settings)).",
        given=given, call=call,
    )


# --- build_run --------------------------------------------------------------------------------


def build_run(statements: Callable[[], dict[str, object] | list[object]], *,
              run_values: dict[str, object] | None = None,
              leave_out: list[str] | None = None,
              hivevars: dict[str, object] | None = None) -> BuiltRun:
    """Build a Scheduled run's Statements in order and print their Hive, sending none.

    >>> import os
    >>> from sqlglot_composer import FROM, SELECT, WHERE, equals, project, statement
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("weekly")
    Made scheduled_runs/weekly/: weekly.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> os.chdir("scheduled_runs/weekly")  # where the notebook runs
    >>> START_FROM = ""  # stands in for the parameters cell, as if it had run
    >>> def statements():  # as the scheduled cell defines it: here one SELECT
    ...     return {"failed_runs": statement(
    ...         SELECT(job_runs.run_id),
    ...         FROM(job_runs),
    ...         WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
    ...     )}
    >>> built = project.build_run(statements)
    Parameters, as this run uses them:
      START_FROM = ""
    -- 1 of 1: failed_runs
    SELECT
      job_runs.run_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24' AND job_runs.status = 'FAILED';
    Built 1 Statement in order, and sent nothing: results = built.run(query, execute) sends
    them.

    That line, outside a `with log.day(day):` block as here, names results; inside one, it
    names results[day].

    It is called in the Loop cell of a Scheduled run's notebook, which project.new_scheduled_run
    makes, once for each Run day, and runs in that notebook, as a scheduler runs it, from its
    folder. Give it the function of the # scheduled cell, statements, not what it gives, with no
    brackets: it reads the parameters first, then calls it.

    1. The parameters: each name in the notebook's # parameters cell is read by its type
       hint, as the notebook holds it, and given back to it: "2026-11-01", as a scheduler
       passes it for a datetime.date, is that date. A value that can't be read, a parameter
       with no hint or a hint it doesn't read, and one left empty whose hint has no | None
       are refused, naming it. It prints each as used, first.
    2. The Statements: statements() gives a dict of them by name, or a list, each a SELECT, a
       write, an Admin statement, an Unchecked statement or a Python step; anything else is
       refused. A SELECT's rows come back by its name: its key in a dict, and in a list the
       logic function it came from, such as week_totals. It is called now, so each Run value
       is worked out now: one reading the warehouse needs connect(...) first.
       run_values={"period_end": RUN_DATE} gives each Run value whose function is named
       period_end that value for this build, in place of calling the function, in every
       Statement built, the writes the build adds among them. Their write() takes no
       arguments, so run_values= is how a parameter reaches the days they write. The value is
       read by the hint of what period_end gives back, as a parameter is read by its own, so
       RUN_DATE's text, "2026-11-01", is a datetime.date where period_end gives one; a
       function with no hint takes it as it is.
       A value that can't be read, and a name no Statement's Run value has, are refused.
       hivevars={"PERIOD_END": RUN_DATE} gives each Hivevar named PERIOD_END, a Script tag
       answered hivevar("PERIOD_END", default=...) (help(hivevar)), that value for this
       build, in place of its default: a datetime.date, a number, or Hive text written as
       the default is. A date as text, such as "2026-11-01" as a scheduler passes it, is that
       date. A parameter left empty is None, or "", which sends the default. Each Statement
       holding it is printed after its SET hivevar line: built.run sends that line first
       before a write, and writes the value in its place in a SELECT. A name no Statement's
       Hivevar has is refused, naming those they have.
    3. The tables they read: each table of this Project with a Table folder that a Statement
       reads, and each its writes read, all the way up, has its Table notebook's write()
       added, through project.load, before what reads it; a table outside the Project is only
       read. leave_out=["mart.daily_job_runs"] leaves out that table's write, and the write
       of each table added only because mart.daily_job_runs reads it; a name it wouldn't add
       is refused, naming those it would.
    4. The order: all in lineage order, a writer before each that reads its table, as
       run_tables orders them; a loop is refused, naming its tables, and a table whose write
       reads its own rows, a Self-read, is never one. A table's session_settings() are printed
       before its first write. A START_FROM parameter that names a table, as a run that failed
       prints it, passes over each Statement before that table's first write; one that names a
       SELECT, as a run whose SELECT failed prints it, passes over each Statement before that
       SELECT.
    5. The Guards: while statements() runs, a Guard tripped by a Statement this notebook's own
       code composes only warns, with its what, why and fix and its opt-out named, so a quick
       Statement needs no opt-out; the build lists each one it let through, with its line, and
       builds the Statement as you wrote it. These are the Guards Hive runs past as written:
       adding up what doesn't add up, a WHERE on a LEFT_JOIN's or a FULL_JOIN's table, a write
       whose Key is unproven, and ORDER_BY in a Derived table. Still refused here: each Load
       limit; a Guard Hive would refuse anyway, as a column GROUP_BY leaves out; one whose
       Statement can't be written as you wrote it: a calculation with no name, a comparison
       with None, NaN or infinity, a control character, a time of day for a day, a join with
       no ON= or a write whose columns don't line up; and every refusal of a mistake, such as
       a column not in its table or a value of the wrong type. A Statement from a Table
       notebook's logic, through project.load, keeps every Guard, as code anywhere else does.

    It prints each heading, such as -- 3 of 7: mart.team_days (read by week_totals), and its
    Hive, and gives back the built run, which built.run(query, execute) sends.
    """
    return build_run_in(None, statements, run_values, leave_out, hivevars)


def build_run_in(project: project_9.Project | None, statements: Callable[[], object],
                 run_values: dict[str, object] | None, leave_out: list[str] | None,
                 hivevars: dict[str, object] | None) -> BuiltRun:
    """Check the call before building in a Project, or from the registry in 8.13."""
    call = _build_run_call(statements, run_values, leave_out, hivevars)
    if not callable(statements) or _arguments_needed(statements):
        refuse(
            what=f"{call} was given {statements!r}, where the function statements goes.",
            why="build_run takes the function itself, and calls it once it has read the "
            "parameters, so the Statements are built with the values read.",
            fix="Pass statements with no brackets after it, as project.build_run(statements), "
            "and define it in the # scheduled cell, taking nothing.",
            error=TypeError,
        )
    # scheduled_runs imports this file, so it is read here, when a run is built.
    from .scheduled_runs import build_scheduled_run

    return build_scheduled_run(statements, run_values or {}, hivevars or {}, leave_out or [],
                               callers_frame(), call, project)


def _build_run_call(statements: object, run_values: dict[str, object] | None,
                    leave_out: list[str] | None, hivevars: dict[str, object] | None) -> str:
    """build_run's call as the Loop cell writes it, its keywords shown when given."""
    shown = getattr(statements, "__name__", "statements")
    if run_values:
        shown += ", run_values={...}"
    if leave_out:
        shown += f", leave_out={leave_out!r}"
    if hivevars:
        shown += ", hivevars={...}"
    return f"project.build_run({shown})"


# --- export_project_lineage -------------------------------------------------------------------


def export_project_lineage() -> ProjectReport:
    """Draw every Saved table, what reads it and which Scheduled runs write it.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("weekly")
    Made scheduled_runs/weekly/: weekly.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> project.export_project_lineage()  # weekly is just made: its <...> aren't filled in
    Wrote admin/lineage/...-project.html and its Markdown twin, ...-project.md: 0 tables and
    1 Scheduled run.
    Not built, as the page shows: weekly: project.export_project_lineage(): cell 4 of
    scheduled_runs/weekly/weekly.ipynb isn't Python yet, at its line 13: ...

    Here the new run still holds the Template's <...>, so it isn't built, and the page and the
    last line say where: cell 4, its # scheduled cell, counting every cell from the top, the
    text cell as 1, and line 13 of that cell, its "<RESULT_NAME>" line. Once its <...> are
    filled in, it is built and drawn, the tables it writes named on the page.

    Run it by hand, from admin/scheduled_runs.ipynb, never from a Scheduled run's notebook: it
    builds every run, so it is work no Scheduled run need do each time. It writes an HTML
    page and its Markdown twin into admin/lineage/, named by the time, such as
    admin/lineage/20261109-093000-project.html, and changes no other file.

    Each table is a box: each Table folder the registry lists, each table a write of the Project
    writes, and each table they read that the Project doesn't write, marked so. An arrow runs
    from a table to each table whose write reads it. Each Table folder's write() comes through
    project.load, as run_tables reads it. Each Scheduled run is built as its
    project.build_run(...) call builds it, as of today, with its parameters' defaults, sending
    nothing: its parameters cell, the imports above its # scheduled cell, that cell and that
    call run, from the run's folder. Each table a run writes, those the build adds included,
    names the run on its box, and a table more than one run writes is marked: two runs may write
    one table, so it is shown, never refused. A loop, tables each waiting on another, so that
    none can be written first, is drawn red, its tables listed at the top; project.check() names
    the logic cell to mend. A table whose write reads its own rows, a Self-read, is never a
    loop: its Reads line says so.

    Of the cells above a run's # scheduled cell, the # parameters cell runs, but of the others
    only the imports, never their connect(...) nor your own lines, so a constant or a function
    one of those others defines isn't there when the run is built: a # scheduled cell that
    uses one shows, on the page, the refusal naming it, to move into the # scheduled cell.

    A Run value is worked out as each Statement is built, so one that reads the warehouse
    needs connect(...) first, as the notebook's first cell has it; one that fails changes
    nothing drawn. A run that doesn't build, as one with a <...> left, and a Table folder whose
    logic doesn't load are shown on the page with why, and named here.
    """
    call = "project.export_project_lineage()"
    root = _project_root(call)
    # project_lineage imports this file, so it is read here, when the lineage is written.
    from .lineage.project_lineage import write_project_lineage

    return ProjectReport(write_project_lineage(root, call))


# --- record_lineage_state ---------------------------------------------------------------------


def record_lineage_state() -> ProjectReport:
    """Record the logic of each column of the Project, to find a change to it later.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.record_lineage_state()  # a Project just started: nothing to record yet
    Lineage state: the first recording, 0 columns of 0 tables, in
    admin/lineage/lineage_state.csv.

    It works out the Effective logic of every column: each Saved table's write(), each
    Scheduled run's Statements and each Table reference's columns for a table the Project
    doesn't write, each column followed through every Saved table it reads. It adds a row to
    admin/lineage/lineage_state.csv for each column that changed since the last recording,
    and none for one that didn't, so it may run as often as you like. The first recording
    writes a row for every column, marked first. After it, a row says what changed: own (its
    own logic or the rows that count for it), inherited (only something it reads, up its
    chain, changed, named in its because column), retyped, added, removed, opaque (an
    Unchecked statement, Unchecked derived table or Python step that writes it), or toolbox
    (only the Toolbox's new way of writing Hive changed it, which only an Upgrade's recording
    finds). An own change that came with a change to a Building block its table imports names
    the block.

    A table whose logic doesn't load, or a Scheduled run with a <...> left, isn't recorded:
    its rows from before stand, and the report names it, with why. Only a table or run the
    registry marks removed, as remove_table and remove_scheduled_run mark them, is recorded
    as removed.

    It reads only the Project's files: each Statement is built with each Run value standing
    in for its value, never called, so it needs no connect(...) and never reaches the
    warehouse. It writes
    only admin/lineage/lineage_state.csv, and logs itself in the Admin log. Open the file in
    Excel, or read it with pandas.read_csv, to look at what changed and when.
    """
    frame = callers_frame()
    call = "project.record_lineage_state()"
    root = _project_root(call)
    # effective_logic reads this file's Table references, so both are imported here, when the
    # state is recorded, as export_project_lineage imports project_lineage.
    from .lineage import effective_logic, lineage_state

    lines = lineage_state.record(root, effective_logic.project_logic(root), call)
    files = [f"added to {lineage_state.STATE_FILE.as_posix()}"]
    if lines[0] == lineage_state.NO_CHANGE:
        files = []
    _log(root, call, [], files, frame)
    return ProjectReport(lines)


def export_lineage_difference(since: str | None = None,
                              tables: str | list[str] | None = None) -> ProjectReport:
    """Write what changed in the Lineage state as a page, to find what moved a column.

    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.record_lineage_state()
    Lineage state: the first recording, 0 columns of 0 tables, in
    admin/lineage/lineage_state.csv.
    >>> project.export_lineage_difference()  # one recording: nothing to compare it with yet
    Wrote admin/lineage/...-difference.html and its Markdown twin, ...-difference.md: Nothing
    to compare yet: no recording was made since the first recording, which found no column.
    Record again once something has changed.

    The page shows each Own change and Inherited change, and when it reached your tables. It
    reads admin/lineage/lineage_state.csv, which project.record_lineage_state() and each
    Table notebook's export_hive() add to, and writes an HTML page and its Markdown twin into
    admin/lineage/, named by the time, such as admin/lineage/20261120-093000-difference.html.
    Left out, since= compares the newest recording with the one before it; given a time, such
    as "2026-11-20" or "2026-11-20 06:00", or a commit, such as "1a2b3c4", it shows every
    change recorded after it. tables= takes a table's name or a list of them, such as
    "mart.team_days", and shows only those and the chains of reads that reach them: "why did
    mart.team_days change?".

    For each changed table, the page shows each column with an own change, its own logic and
    the rows that count for it before and after; each column with an inherited change only,
    its own logic the same but a column it reads, up its chain, changed, with that chain down
    to the change it comes from; columns added, removed and retyped; and each column's
    Effective logic before and after, written out down to the tables the Project doesn't
    write. A Saved table says when admin/sent.csv shows it was first written with its new
    logic, or that it wasn't yet: the moment the numbers changed. What an Upgrade's recording
    found, the Toolbox writing the same logic as other Hive, is shown apart, never as your
    change.

    It works out every table's logic, as project.record_lineage_state() does, only to name
    each table or Scheduled run that isn't recorded now, with why; it needs no connect(...)
    and never reaches the warehouse. A time before the first recording starts from the first
    recording, and the page says so: a table made since then shows as added, its columns'
    later changes within that, so give a time after the tables you ask about were made. A
    commit no recording was made at, or a table the state holds nothing of, is refused,
    naming the nearest. It logs itself in the Admin log.
    """
    frame = callers_frame()
    call = "project.export_lineage_difference()"
    root = _project_root(call)
    # Both import what imports this file, so they are imported here, when the page is
    # written, as record_lineage_state imports them.
    from .lineage import effective_logic
    from .lineage.lineage_difference import write_difference

    not_built = effective_logic.project_logic(root).not_built
    lines, written = write_difference(root, call, since, tables, not_built)
    files = [f"wrote {path}" for path in written]
    named = []
    if tables is not None:
        named = [str(table) for table in items_of(tables)]
    _log(root, call, named, files, frame)
    return ProjectReport(lines)


# The first words of the line a Project action adds when its recording of the Lineage state
# failed, which no other line it prints starts with.
NOT_RECORDED = "Lineage state not recorded"


def record_after_a_change(root: Path, recorded_by: str, by_upgrade: bool = False) -> list[str]:
    """Record the Lineage state of the Project at `root`, as `recorded_by`, at the end of
    what changed a table or Table reference: the lines the recording gives; `by_upgrade` marks
    each change an Upgrade's recording finds the Toolbox's. A recording that fails, such as
    one whose admin/lineage/lineage_state.csv is open in Excel, never fails what called it: it
    gives one line saying so, and which call records."""
    # effective_logic reads this file's Table references, so both are imported here, when the
    # state is recorded, as export_project_lineage imports project_lineage.
    from .lineage import effective_logic, lineage_state

    try:
        return lineage_state.record(root, effective_logic.project_logic(root), recorded_by,
                                    by_upgrade=by_upgrade)
    # Whatever stops the recording, what called it is done, and stays done.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. Record "
                "it with project.record_lineage_state(), in admin/lineage.ipynb."]


def _unrecorded_lines(root: Path, recorded_by: str) -> list[str]:
    """The line a Project action adds when the recording of the Lineage state at its end, as
    `recorded_by`, failed, in a list; none when it worked, since a recording that works adds
    nothing to what an action prints."""
    return [line for line in record_after_a_change(root, recorded_by)
            if line.startswith(NOT_RECORDED)]


def _report_once_recorded(report: ProjectReport, action: str, name: str | list[str]
                          ) -> ProjectReport:
    """`report`, the Project action `action`'s on `name`, once the Lineage state is recorded
    at its end, as project.<action>(<name>): as it was, or with the line saying the recording
    failed."""
    call = f"project.{action}({_names_as_written(name)})"
    return ProjectReport([*report.lines, *_unrecorded_lines(_project_root(call), call)])


# --- export_run_lineage and export_run_hive ---------------------------------------------------


def export_run_lineage(name: str | list[str]) -> ProjectReport:
    r"""Draw one Scheduled run's lineage, built as its notebook's defaults give it.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("admin/templates/short.py").write_text(
    ...     "# %%\n# logic\n"
    ...     "from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Table, statement\n"
    ...     "jobs = Table('ops.jobs', columns={'job_id': 'bigint', 'team': 'string'})\n"
    ...     "names = Table('mart.job_teams', columns={'job_id': 'bigint', 'team': 'string'},\n"
    ...     "              location='/data/your_team/mart.db/job_teams')\n"
    ...     "def write():\n"
    ...     "    return statement(INSERT_OVERWRITE(names), SELECT(jobs.job_id, jobs.team),\n"
    ...     "                     FROM(jobs))\n")
    >>> _ = project.new_table("mart.job_teams", template="short")
    >>> _ = project.new_scheduled_run("weekly")
    >>> # Only to stand in for filling in its # scheduled cell, and saving it:
    >>> notebook = Path("scheduled_runs/weekly/weekly.ipynb")
    >>> text = notebook.read_text(encoding="utf-8")
    >>> for placeholder, value in [("<RESULT_NAME>", "teams"),
    ...                            ("<SAVED_TABLE>", "mart.job_teams"),
    ...                            ("<LOGIC_FUNCTION>", "write()")]:
    ...     text = text.replace(placeholder, value)
    >>> _ = notebook.write_text(text, encoding="utf-8")
    >>> project.export_run_lineage("weekly")
    Wrote scheduled_runs/weekly/lineage/...-weekly.html and its Markdown twin,
    ...-weekly.md: the lineage of 1 Statement, mart.job_teams, built as its
    project.build_run(...) call builds it, as of today, with the defaults of its # parameters
    cell, sending nothing.

    Run it by hand, from admin/scheduled_runs.ipynb, never from a Scheduled run's notebook:
    a run writes no lineage as it runs, since that would be work for nothing each time. It
    builds the run as project.export_project_lineage does, sending nothing: its parameters
    cell, so each parameter has its default, the imports above its # scheduled cell, that
    cell, and its project.build_run(...) call, with its run_values= and leave_out=,
    from the run's folder. A Run value is worked out now, so one that reads the warehouse
    needs connect(...) first, as admin/scheduled_runs.ipynb's first cell has it.

    It draws every Statement the run sends, the writes its build adds included, as
    export_lineage draws them, and writes the HTML page and its Markdown twin into the run's
    folder's lineage/, named by the time and the run, such as
    scheduled_runs/weekly/lineage/20261109-093000-weekly.html, so each export adds to the
    run's past lineage. Each table's session_settings() are in the footer. A Statement that
    makes no column from another, such as create_table(...)'s, isn't drawn, and the report
    names it. It changes no other file and adds no Admin log entry, as export_lineage adds
    none. A run whose build is refused, as one with a <...> left, is refused as the build
    refuses it; a name with no Scheduled run is refused, naming the close ones. `name` may be
    a list of the runs' names, each written in turn.

    Here a short Template stands in for a Table notebook of yours, and the Scheduled run's
    one Statement is its write().
    """
    # project_lineage imports this file, so it is read here, when the lineage is written.
    from .lineage.project_lineage import write_run_lineage

    return run_for_each_name(name, "project.export_run_lineage", _export_run_one,
                             "export_run_lineage", write_run_lineage)


def _export_run_one(name: str, function: str,
                    write: Callable[[Path, str, str], list[str]]) -> ProjectReport:
    """export_run_lineage or export_run_hive, `function`, for one Scheduled run: `write`
    writes its file, given the Project's folder, the run's name and the call, and gives what
    the report says."""
    call = project_action_call(function, name)
    root = _project_root(call)
    check_there_is_one(root, SCHEDULED_RUN, name, call)
    return ProjectReport(write(root, name, call))


def export_run_hive(name: str | list[str]) -> ProjectReport:
    r"""Write one Scheduled run's built Hive, in order, into its folder, to read.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("admin/templates/short.py").write_text(
    ...     "# %%\n# logic\n"
    ...     "from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Table, statement\n"
    ...     "jobs = Table('ops.jobs', columns={'job_id': 'bigint', 'team': 'string'})\n"
    ...     "names = Table('mart.job_teams', columns={'job_id': 'bigint', 'team': 'string'},\n"
    ...     "              location='/data/your_team/mart.db/job_teams')\n"
    ...     "def write():\n"
    ...     "    return statement(INSERT_OVERWRITE(names), SELECT(jobs.job_id, jobs.team),\n"
    ...     "                     FROM(jobs))\n")
    >>> _ = project.new_table("mart.job_teams", template="short")
    >>> _ = project.new_scheduled_run("weekly")
    >>> # Only to stand in for filling in its # scheduled cell, and saving it:
    >>> notebook = Path("scheduled_runs/weekly/weekly.ipynb")
    >>> text = notebook.read_text(encoding="utf-8")
    >>> for placeholder, value in [("<RESULT_NAME>", "teams"),
    ...                            ("<SAVED_TABLE>", "mart.job_teams"),
    ...                            ("<LOGIC_FUNCTION>", "write()")]:
    ...     text = text.replace(placeholder, value)
    >>> _ = notebook.write_text(text, encoding="utf-8")
    >>> project.export_run_hive("weekly")
    Wrote scheduled_runs/weekly/weekly.hql: the Hive of 1 Statement, in the order the run sends
    it, built as its project.build_run(...) call builds it, as of today, with the defaults of
    its # parameters cell, sending nothing. It is to read, never to edit: the notebook builds
    its Hive again each time it runs.
    >>> print(Path("scheduled_runs/weekly/weekly.hql").read_text(encoding="utf-8"))
    -- The Hive of the Scheduled run weekly, generated by project.export_run_hive("weekly")
    -- from weekly.ipynb, beside this file, built as its project.build_run(...) call builds
    -- it, as of today, with the defaults of its # parameters cell, sending nothing. It is to
    -- read, never to edit or to send: the notebook builds its Hive again each time it runs,
    -- its Run values worked out then, so this file is never what is sent. To change it, edit
    -- the notebook, save it and call project.export_run_hive("weekly") again. It holds 1
    -- Statement.
    --
    -- Parameters, as this run uses them:
    --   START_FROM = ""
    <BLANKLINE>
    -- 1 of 1: mart.job_teams
    INSERT OVERWRITE TABLE mart.job_teams
    SELECT
      jobs.job_id,
      jobs.team
    FROM ops.jobs AS jobs;
    <BLANKLINE>

    Run it by hand, from admin/scheduled_runs.ipynb, never from a Scheduled run's notebook.
    It builds the run as project.export_run_lineage does, sending nothing, with each
    parameter's default, and writes scheduled_runs/<name>/<name>.hql beside its notebook:
    first, as comment lines, what the build printed before its first Statement, such as each
    parameter as used and the Run values run_values= gave; then each Statement in the order
    the run sends it, headed as the build prints it, such as -- 3 of 7: mart.team_days (read
    by week_totals), a table's session_settings() before its first write, and its Hive, as
    show_hive shows it, less each SET hivevar line. The file is to read and to commit, never
    to edit or to send: the run builds its Hive fresh each time, from its logic, so a Run
    value is worked out as it runs. A Run value is worked out here too, as the file is
    written, so one that reads the warehouse needs connect(...) first, as
    admin/scheduled_runs.ipynb's first cell has it. Written again, it is the same text when
    nothing changed. When the run's Hive holds a Hivevar (help(hivevar)), it also writes
    <name>.hivevars beside the .hql: the value the run sends for each, in its SET hivevar
    lines, as worked out now, to read as the .hql is; when it holds none, it deletes one an
    export before wrote. It changes no other file and adds no Admin log entry, as export_hive
    adds none. A run whose build is refused is refused as the build refuses it; a name with no
    Scheduled run is refused, naming the close ones. `name` may be a list of the runs' names,
    each written in turn.

    Here a short Template stands in for a Table notebook of yours, and the Scheduled run's
    one Statement is its write().
    """
    # project_lineage imports this file, so it is read here, when the file is written.
    from .lineage.project_lineage import write_run_hive

    return run_for_each_name(name, "project.export_run_hive", _export_run_one,
                             "export_run_hive", write_run_hive)


def check_there_is_one(root: Path, kind: FileKind, name: object, call: str) -> None:
    """Refuse a name with no Table folder or Scheduled run, `kind`, in the Project at `root`,
    naming the close ones, or else each one there is."""
    names = [kind.name_of(stem) for stem in kind.found(root)]
    close: list[str] = []
    if isinstance(name, str):
        if name in names:
            return
        close = difflib.get_close_matches(name, names, n=3)
    if close:
        fix = f"Did you mean {in_words(close, last='or')}?"
    elif names:
        fix = f"Check the name: the {kind.label}s are {in_words(names)}."
    else:
        fix = f"There is no {kind.label} in this Project yet, in {kind.folder}/."
    refuse(
        what=f"{call}: there is no {kind.label} named {python_literal(name)}, in "
        f"{kind.folder}/.",
        why=f"It reads the notebook of a {kind.label}, in {kind.folder}/, as last saved.",
        fix=fix,
        error=FileNotFoundError,
    )


# --- collate_run_logs -------------------------------------------------------------------------


def collate_run_logs() -> None:
    """Collate every Run log into admin/run_log.csv, and print the days that failed.

    >>> import os
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("daily")
    Made scheduled_runs/daily/: daily.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> os.chdir("scheduled_runs/daily")  # the run's notebook runs its loop here
    >>> from sqlglot_composer import days_between, run_log
    >>> log = run_log()
    >>> for day in days_between("2026-09-23", "2026-09-24"):
    ...     with log.day(day):
    ...         if day.isoformat() == "2026-09-24":
    ...             raise RuntimeError("The warehouse lost a node.")
    Run day 2026-09-23:
    Run day 2026-09-23 ran.
    Run day 2026-09-24:
    Scheduled run daily, Run day 2026-09-24, failed: RuntimeError: The warehouse lost a node.
    >>> os.chdir("../..")  # back to the Project's folder, where admin/run_logs.ipynb runs it
    >>> project.collate_run_logs()
    Wrote admin/run_log.csv: 2 lines, from 1 Scheduled run; 1 failed:
      Scheduled run daily, Run day 2026-09-24, failed: RuntimeError: The warehouse lost a
      node. (the run started ...)

    It reads each scheduled_runs/<name>/run_log.csv, which each run's loop adds a line to for
    each Run day, and writes them all into admin/run_log.csv, each line with the name of its
    Scheduled run in a scheduled_run column, sorted by Run day, then by Scheduled run, then
    by when the run started. A Scheduled run with no Run log yet is passed over. It writes
    the file anew each time, from the Run logs, and changes no other file: it adds nothing
    to the Admin log, and never reaches the warehouse. admin/run_logs.ipynb runs it.
    """
    root = _project_root("project.collate_run_logs()")
    logs.collate_run_logs(root)


# --- describe_logic ---------------------------------------------------------------------------


def describe_logic(names: str | list[str]) -> ProjectReport:
    """List each table's logic functions, their hints and docstrings, for Copilot.

    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("admin/templates/plain.py").write_text(
    ...     "# %%\\n# logic\\nimport datetime\\n\\n"
    ...     "def write() -> str:\\n    '''What writes the table.'''\\n    return 'it'\\n\\n"
    ...     "def week_totals(week_start: datetime.date, teams: list[str]) -> str:\\n"
    ...     "    '''Each team's runs in the week from week_start. And more.'''\\n"
    ...     "    return 'its totals'\\n")
    >>> _ = project.new_table("mart.team_days", template="plain")
    >>> project.describe_logic("mart.team_days")
    # mart.team_days: project.load("mart.team_days"), from the # logic cell of
    tables/mart__team_days/mart__team_days.ipynb
    def write() -> str:
        \"\"\"What writes the table.\"\"\"
    def week_totals(week_start: datetime.date, teams: list[str]) -> str:
        \"\"\"Each team's runs in the week from week_start.\"\"\"

    Run it by hand, from admin/scheduled_runs.ipynb, and paste what it gives under Copilot
    file 18, so Copilot fills in a Scheduled run's # scheduled cell from your tables' logic:
    project.load("mart.team_days").week_totals(FIRST_DAY, LAST_DAY). For each table it reads
    the # logic cell of its Table notebook, as last saved, and gives each function that cell
    defines, at its top level: def (async def for one written so), its name and its
    arguments, with their type hints and defaults, and its return hint, as written there,
    then its docstring's first sentence, on one line, or "... # no docstring". A function the
    cell imports, such as one from a Building block, is left out, as is one defined inside
    another, so the list is the table's own logic. It reads the cell and runs nothing, so it
    needs no connection, and changes no file.

    `names` is one table's name, or a list of them, each described in turn, a blank line
    between. A name with no Table folder is refused, naming the close ones, before any is
    described; so is a logic cell that isn't Python yet, as project.load refuses it.

    In the example above, a one-line Template stands in for a notebook of yours.
    """
    call = f"project.describe_logic({_names_as_written(names)})"
    table_names = [names]
    if isinstance(names, (list, tuple)):
        table_names = _names_in_list(names, "project.describe_logic")
    root = _project_root(call)
    for name in table_names:
        check_there_is_one(root, TABLE_FOLDER, name, call)
    lines: list[str] = []
    for name in table_names:
        if lines:
            lines.append("")
        lines += _logic_function_lines(root, name, call)
    return ProjectReport(lines)


def _logic_function_lines(root: Path, name: str, call: str) -> list[str]:
    """One table's logic functions, as describe_logic gives them: a line naming the table and
    its notebook, then each function the logic cell defines at its top level, an async def
    among them, its def line and its docstring's first sentence."""
    notebook = table_notebook(table_stem(name))
    tree = ast.parse(_checked_logic(root, notebook, call))
    lines = [f"# {name}: project.load({python_literal(name)}), from the {LOGIC} cell of "
             f"{notebook}"]
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        returns = ""
        if node.returns is not None:
            returns = f" -> {ast.unparse(node.returns)}"
        async_word = ""
        if isinstance(node, ast.AsyncFunctionDef):
            async_word = "async "
        lines.append(f"{async_word}def {node.name}({ast.unparse(node.args)}){returns}:")
        docstring = ast.get_docstring(node)
        if docstring:
            lines.append(f'    """{_first_sentence(docstring)}"""')
        else:
            lines.append("    ...  # no docstring")
    return lines


def _first_sentence(docstring: str) -> str:
    """A docstring's first sentence, on one line: up to the first ., ! or ? that ends a
    sentence in its first paragraph, or the whole paragraph when none does."""
    paragraph = " ".join(docstring.split("\n\n")[0].split())
    found = re.match(r"(.+?[.!?])(\s|$)", paragraph)
    if found is None:
        return paragraph
    return found[1]


# --- Pieces they share ------------------------------------------------------------------------


def project_folder(folder: Path) -> Path | None:
    """The Project `folder` is in, or is: the nearest folder up holding admin/registry.csv,
    or the copy an Upgrade stopped partway left to put the Project back from."""
    for place in [folder, *folder.parents]:
        if (place / REGISTRY).is_file() or (place / upgrades.UNFINISHED).is_file():
            return place
    return None


def project_log(project: Path) -> Path:
    """A Project's Admin log, where its Project actions and Admin statements are logged."""
    return project / "admin" / "admin_log.md"


def _log(project: Path, call: str, tables: list[str], files: list[str], frame: FrameType,
         skipped: tuple[str, ...] | list[str] = (), result: str = "worked") -> None:
    """Add a Project action's entry to the Project's Admin log: when, the call, the tables it
    names, what it did to which files, what it skipped and why, the script and its commit, and
    whether it worked. An action refused before it changes anything isn't logged;
    add_references logs what it wrote and skipped, then refuses."""
    from .lineage.graph import calling_file  # lineage imports what imports this

    when = unchecked.now().strftime(unchecked.TIME_SHOWN)
    lines = ["", f"## {when}, Project action", "", f"- Call: {inline_code(call)}"]
    if tables:
        lines.append(f"- Tables named: {', '.join(tables)}")
    lines.append(f"- Files: {'; '.join(files) or 'none changed'}")
    if skipped:
        lines.append(f"- Skipped: {'; '.join(skipped)}")
    lines += [script_line(calling_file(frame)), f"- Result: {result}", ""]
    write_entry(project_log(project), lines)


def _names_in_list(names: object, call: str) -> list[str]:
    """The names in a list or tuple a Project action was given, each text; refused when one
    isn't, or when the list is empty."""
    if not names:
        refuse(
            what=f"{call} was given an empty list, where a name or a list of names goes.",
            why="It does its job for each name, in turn: one name as text, or several in a "
            "list.",
            fix=f"Give {call} one name, as text in quotes, or a list of names in square "
            "brackets, each in quotes.",
            given=names, call=call,
        )
    for name in names:
        if not isinstance(name, str):
            refuse(
                what=f"{call} was given a list holding {name!r}, where each item is a name.",
                why="It does its job for each name, in turn, and a name is text.",
                fix="Write each name in the list as text, in quotes.",
                given=name, call=call,
            )
    return list(names)


def run_for_each_name(names: object, call: str, action: Callable[..., ProjectReport],
                      *fixed: object, more: str = "") -> ProjectReport:
    """Run `action` for one name, or for each of a list of them in turn, with the `fixed`
    arguments after it, and give one report: each line once, in the order first given. A name
    refused stops the rest: the refusal gains a note naming the names done before it, which
    stay done, and the call that runs the rest, `more` (the call's other arguments) included.
    Anything but a list or tuple goes to `action` as it is, which refuses what isn't a name in
    its own words."""
    if not isinstance(names, (list, tuple)):
        return action(names, *fixed)
    listed = _names_in_list(names, call)
    lines: list[str] = []
    for number, name in enumerate(listed):
        try:
            report = action(name, *fixed)
        except Exception as error:
            error.add_note(_stopped_batch_note(call, listed[:number], listed[number:], more))
            raise
        lines += report.lines
    return ProjectReport(list(dict.fromkeys(lines)))


def _stopped_batch_note(call: str, done: list[str], rest: list[str], more: str) -> str:
    """What a refusal in the middle of a batch adds: what was done before it, and the call that
    runs the rest once its fix is made."""
    if done:
        kept = f"Done before it, and kept: {in_words(done)}."
    else:
        kept = "Nothing was done before it."
    remaining = ", ".join(python_literal(name) for name in rest)
    return (f"{call} stopped at {python_literal(rest[0])}. {kept} Run the rest: "
            f"{call}([{remaining}]{more})")


def project_action_call(function: str, name: object, more: str = "") -> str:
    """A Project action's call, as its notebook writes it, such as
    project.remove_table("mart.daily_job_runs")."""
    return f"project.{function}({python_literal(name)}{more})"


def _working_folder() -> Path:
    """The folder you're working in, Python's own: a notebook's is the notebook's folder."""
    return Path.cwd()


def _project_root(call: str) -> Path:
    """The Project the caller works in; refused when it isn't in one."""
    root = project_folder(_working_folder())
    if root is None:
        refuse(
            what=f"{call} was run outside a Project: neither the folder you're working in "
            "nor one above it holds admin/registry.csv.",
            why="A Project action changes a Project's folders and logs it in the Project's "
            "admin/.",
            fix="Run it from a notebook in the Project, such as admin/check_project.ipynb. If "
            "you have no Project yet, make one with project.start().",
            error=FileNotFoundError,
        )
    return root


def _table_name_parts(name: object, call: str) -> tuple[str, str, str]:
    """The database, the table, and the two as one name for files, such as mart__daily_runs."""
    if not is_a_table_name(name):
        refuse(
            what=f"{call}: {name!r} isn't a table's name with its database.",
            why="Its files and folders are named for the database and the table, such as "
            "mart__daily_job_runs.",
            fix='Write it like "mart.daily_job_runs".',
            error=ValueError,
        )
    database, table = split_table_name(name)
    return database, table, table_stem(name)


def _filled_template(text: str, fills: dict[str, str]) -> str:
    """A Template's text with each placeholder `fills` names replaced."""
    for placeholder, value in fills.items():
        text = text.replace(placeholder, value)
    return text


def _is_notebook_template(path: Path) -> bool:
    """Whether a file in admin/templates/ is a Table notebook's Template: one in cells, but
    the Scheduled run's, which is in cells too."""
    if path.stem == SCHEDULED_RUN_TEMPLATE:
        return False
    return path.is_file() and any(line.startswith("# %%") for line in
                                  path.read_text(encoding="utf-8").splitlines())
