"""Project: a Project on disk, its tables found by their folders and its Decision lines.

Each table is a file, `tables/<db>/<table>.py`, in its Database's folder, so the folders are the
list of tables: nothing else, such as a `registry.csv`, keeps one. A Decision line is one of the
named `UPPER_CASE = ...` lines at the top level of a table's file, such as `KIND = "rebuilt"` or
`WRITE = None`: the lines a Project action rewrites, and the only ones. A name in UPPER_CASE
inside one of your functions is yours, not a Decision line. `admin/databases.py` gives the Dev
and Prod Database settings, read as the Workflows read them. `check()` names what waits on
you in the Project, a line for each, naming its file.

`Project.start()` makes a Project in the folder you're working in, and `admin/log.csv` is its
one log: a line for each Project action, written by `log_action(...)`, and a line for each
Statement a table sends.

Use it as `Project(".").table("mart_dev.job_days")`, with
`from sqlglot_composer import Project`. The module itself,
`from sqlglot_composer import project`, is for code written before 9: an 8.10 Project's own
upgrade.ipynb, which runs `project.upgrade()`, and the Scheduled runs made then, whose calls
older_calls.py holds. In new code everything is a method of Project.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import importlib
import re
import sys
import tokenize
import warnings
from collections.abc import Callable, Iterable, Iterator
from io import StringIO
from keyword import iskeyword
from pathlib import Path
from types import ModuleType
from typing import NamedTuple

import pandas as pd

from . import TOOLBOX_VERSION, _PRODUCT, lineage, scheduled_runs, unchecked
from .sql_builder import checks
from .core import kinds
from .core.describe import describe_table
from .core.refusals import refuse
from .core.run_values import stand_ins
from .sql_builder.core.shared import (counted, escaped_literal, in_words, python_literal,
                                      singular_or_plural, split_table_name)
from .core.tables import Table, Verdict, check_table_reference
from .decision_types import PLACEHOLDER_WORD, TableKind, TableWrite
from .notebooks import cell_as_written, write_notebook
from .project_files import (
    BUILDING_BLOCK, SCHEDULED_RUN, blocks_read, bytes_to_write, found_or_refused, python_text,
    table_notebook, table_stem, text_to_edit, working_folder,
)
from .project_log import (  # noqa: F401 - other files read the log's names from here too
    ACTION, KNOWN_BY, LOG, LOG_COLUMNS, SENT, WHERE_A_PROJECT_IS, LoggedSend,
    check_is_a_projects_folder, enclosing_project_folder, log_action, logged_rows, logged_sends,
    project_on_either_layout,
)
from .project_templates import ONBOARDING_CELLS, TEMPLATES, WORKBENCH_CELLS
from .schedule import logs
from . import column_changes, saved_tables, upgrades
from .lineage import project_lineage
from .lineage.graph import names_in_a_loop, tables_in_a_loop
from .running import statement_tree
from .project_databases import DATABASES, DATABASES_TEXT, read_database_settings
from .project_making import (
    WAREHOUSE, WAREHOUSE_TEXT, check_block_name, check_no_block_imports,
    check_scheduled_run_name, write_building_block, write_scheduled_run_notebook,
)
from .project_shared import (
    NOT_RECORDED, ProjectReport, is_a_table_name, one_line_message, project_action_call,
    run_for_each_name, table_name_from_file, this_toolbox_version,
)
from .table_files import function_called, values_named, write_reference_sheet
from .upgrade_driver import (
    older_conversion_lines, other_version_line, put_back_unfinished_upgrade, upgrade_in,
)
from .upgrade_notebooks import ADMIN_NOTEBOOKS
from .upgrade_runs import run_trees
from .upgrade_tables import modules_read, tables_loaded

# How a warehouse says a table isn't there: Hive's "Table not found", also its error 10001,
# Spark's TABLE_OR_VIEW_NOT_FOUND, Impala's "Could not resolve path" and SQLite's
# "no such table".
NO_SUCH_TABLE = re.compile(
    r"(table|view|database|schema)\b.*?"
    r"(not found|cannot be found|does not exist|doesn't exist)"
    r"|has no table\b|(table|view|database|schema)_not_found|no such (table|database)"
    r"|nosuch(table|database)|could not resolve path|\b10001\b", re.IGNORECASE)
# The folder each Database's tables are in, one folder per Database below it.
TABLES = "tables"
REFERENCE_SHEET = Path(TABLES) / "reference_sheet.csv"
# The folder of a Project's Building blocks, as their modules are named from.
BLOCKS = "building_blocks"
# What makes a name a Decision line's: UPPER_CASE, as KIND and WRITE are.
DECISION_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
# What keeps a Decision line open: a marked None, an older TODO: or a placeholder, such
# as KIND = "<rebuilt or history>".
OPEN_DECISION = "# Decision:"
# What convert_workbook ends a proposal with, and what it was converted with, on each Decision
# line about the workbook: check() reads both, and the call at the end of the line.
ACCEPT_PROPOSAL = 'Replace None with "keep" to accept this proposal.'
CONVERTED_WITH = "Converted with "
_WORKBOOK_DECISION = re.compile(r"NAME|SOURCE_\d+|PIVOT_FILTER_\d+")
_CONVERTED_VALUE = re.compile(rf'{CONVERTED_WITH}("(?:[^"\\]|\\.)*")\.')
# The call that converts with another choice, that choice the last text in it.
_CONVERT_AGAIN = re.compile(r"\brun (convert_workbook\(.*\))\s*$")
_TODO = re.compile(r"TODO:")
_PLACEHOLDER = re.compile(r"<[^<>\n]+>")
# A text's tokens: from Python 3.12 on, an f-string's text has a kind of its own.
_TEXT_TOKENS = {tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}
# The tokens that end a number or a text.
_VALUE_TOKENS = {tokenize.NUMBER, tokenize.STRING,
                 getattr(tokenize, "FSTRING_END", tokenize.STRING)}
# The values KIND and WRITE take. WRITE is None for a Rebuilt table.
_VALUES_TAKEN: dict[str, list[str | None]] = {
    "KIND": [kind.value for kind in TableKind],
    "WRITE": [None, *(write.value for write in TableWrite)],
}
# The Toolbox's folder, when you pasted a copy of it into the Project.
_TOOLBOX_FOLDER = "sqlglot_composer"
# How many seconds a .hql may be older than its .py before check() names it. Git keeps no
# file's time: a clone or a checkout writes both files moments apart, in any order.
_HQL_MAY_BE_OLDER_BY = 60
# How check() says a table's write() doesn't build, and how older_conversion_lines says a
# converted one couldn't be read beside its script, each after the name of the table's file.
_NOT_BUILT = ": its write() doesn't build: "
_NOT_CHECKED = " wasn't checked against the script "
# A change() of a table's columns, as admin/log.csv holds it.
_COLUMNS_CHANGED = re.compile(r"change: (add|rename|make) ")
# Where Python looks for compiled files while files_read_afresh() has it read each file itself.
_NO_SUCH_FOLDER = "no compiled files are read here"
# The four folders start() makes, admin/ first.
FOLDERS = ("admin", TABLES, BLOCKS, "scheduled_runs")
# The folders start() makes in admin/: what 9 drops goes in removed/, the Project's lineage
# pages in lineage/, and the Templates you may edit in templates/.
ADMIN_FOLDERS = ("removed", "lineage", "templates")
START_FOLDERS = [*FOLDERS, *(f"admin/{name}" for name in ADMIN_FOLDERS)]
# With a file of this name, tables/ is the Project's own package. Without it, Python would
# import an installed package named tables, such as PyTables, in its place.
TABLES_PACKAGE = Path(TABLES) / "__init__.py"
TABLES_PACKAGE_TEXT = (
    '"""This file lets Python import your tables, as in from tables.ops.jobs import jobs, even '
    'where\na library named tables is installed. Keep it, and leave it as it is."""\n')
# admin/workbench.ipynb, the one daily notebook (B9).
WORKBENCH = Path("admin") / "workbench.ipynb"
ONBOARDING = Path("admin") / "onboarding.ipynb"
# Collating the Run logs reads files alone and needs no warehouse connection.
RUN_LOGS_ABOUT = """# Check the Run logs

Run both cells in order. They read each Scheduled run's `run_log.csv` and write all
attempts to `admin/run_log.csv`, sorted by Run day, Scheduled run and start time.
You need no warehouse connection.

**Every failed attempt prints, even after a successful retry.** Check the last line
for that Run day and Scheduled run in `admin/run_log.csv`. If its `result` is `ok`,
the retry worked. If it is `failed`, check that run's Loop output for the error.
Before retrying, check which writes succeeded. An `append` can add the same rows again."""
RUN_LOGS_SETUP = """import pathlib
import sys

sys.path.insert(0, str(pathlib.Path.cwd().parent))
from sqlglot_composer import Project

project = Project("..")"""


class Project:
    """A Project on disk: its tables, and the actions that change its files.

    `root` is the Project's folder, the one that holds tables/ and admin/. Start a Project once,
    from a notebook in a folder that holds only sqlglot_composer and that notebook:

    >>> Project.start()
    Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
    ...

    Then open it from any notebook, by the path to its folder: Project(".") from the folder
    itself, or Project("..") from a notebook in admin/. A new Project has no tables yet:

    >>> project = Project(".")
    >>> project.tables
    []

    Once tables/mart_dev/job_days.py is there, project.table("mart_dev.job_days") gives its
    table. project.new_block("runs_per_job") makes a Building block, code your tables share.
    project.check() names what waits on you, and help(Project.check), or the help of any other
    method below, says what that method does.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    @staticmethod
    def start() -> ProjectReport:
        """Make a Project in the folder you're working in, from a notebook there.

        >>> from sqlglot_composer import Project
        >>> Project.start()
        Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
        scheduled_runs/ and warehouse.py.
        Open admin/onboarding.ipynb to add a source table. In the add_table cell,
        fill in connect(...) and the table name, then run that cell.
        To draw a query from CSV files or pasted rows, run its SQLBuilder() cell.
        To preview rows, fill in connect(...) in admin/workbench.ipynb.

        In admin/onboarding.ipynb, choose one cell to add a table, convert Hive or a
        Formula workbook, or compare a converted table. Before converting, fill in DEV
        in admin/databases.py. You can leave PROD unchanged.

        In admin/, open workbench.ipynb to see a table's Hive, rows and lineage. Each
        notebook needs its own connection to read the warehouse. Open run_logs.ipynb to see
        how each Scheduled run went.

        admin/ also gets project_version.txt, removed/, lineage/ and templates/ with the
        Templates you can edit for a Saved table, a Building block and a Scheduled run.
        The Project records this first action in log.csv.

        Run again in a Project's own folder, it adds only what the Project lacks and writes over
        nothing. It refuses a folder that isn't a Project but holds any of these already, and a
        folder inside a Project.
        """
        return start()

    def upgrade(self) -> ProjectReport:
        """Bring this Project from Toolbox 8.10 or later to the new Toolbox version.

        After copying the new sqlglot_composer folder into the Project, restart the
        kernel and run project.upgrade() once. It keeps originals in admin/removed/.
        Read each step's admin/upgrade_<version>.md in order. Run project.check()
        to find any # UPGRADE comments left in your files.

        Scheduled runs keep their paths. The Upgrade sends nothing to the warehouse.
        If a step fails, the Project's files go back to how they were before the call. If the
        kernel dies partway, run project.upgrade() again: it puts the files back,
        then upgrades.
        """
        return upgrade_in(self.root, TOOLBOX_VERSION)

    @property
    def tables(self) -> list[Table]:
        """Every table in the Project: the one each `tables/<db>/<table>.py` holds, by its
        Database's folder and then its name. Other files beside them, such as a `.hql`, are
        not tables, and neither is a copy of a table's file under another name."""
        return [self.table(name) for name in table_names_in(self)]

    def table(self, name: str) -> Table:
        """The table named `name`, such as "mart_dev.job_days": the same object
        `from tables.mart_dev.job_days import job_days` gives. Capitals make no difference,
        as in Hive. A Saved table's hive(), preview(query), create(execute), write(execute),
        lineage(), export(), promote() and change(execute, ...) each read its file again, so
        they use what you saved in it since you imported it."""
        name = self._name_with_a_file(name)
        # The table's own file, imported by its name: tools/offline_policy.py's ALLOWED lists
        # this site (the user's OK, 2026-12-20). The Project's folder goes first on the path,
        # so `tables` is its own tables/ folder.
        _forget_another_projects_modules(self.root)
        if str(self.root) not in sys.path:
            sys.path.insert(0, str(self.root))
        database, table = split_table_name(name)
        module = importlib.import_module(f"tables.{database}.{table}")
        relative = table_file_path(name)
        other_table = ("" if hasattr(module, table)
                       else _other_table_in(self.root / relative))
        if other_table:
            refuse(what=f"{relative} holds {other_table}, and no table {name}.",
                   why="Each table is the file in its Database's folder, named for it.",
                   fix=f"To have {other_table}, write its own name. {_WHAT_TO_DO_WITH_A_COPY}",
                   error=ValueError)
        return getattr(module, table)

    def _name_with_a_file(self, name: str) -> str:
        """The table's name as its file spells it, whatever its capitals; refused, naming the
        file looked for, when there is none."""
        known = name_its_file_has(self, name)
        if known:
            return known
        relative = table_file_path(name)
        refuse(what=f"The Project has no table {name}: there is no {relative}.",
               why="Each table is the file in its Database's folder, named for it.",
               fix=f"Check the name, or add the table's file, {relative}.",
               error=ValueError)

    def refresh_reference_sheet(self, name: str | list[str] | None = None) -> ProjectReport:
        """Write tables/reference_sheet.csv from the files in tables/.

        project.refresh_reference_sheet() rebuilds the whole sheet. It leaves out
        unfinished files, including any rows they had on the previous sheet.

        project.refresh_reference_sheet("ops.jobs") replaces only that table's rows.
        If its file is unfinished, this call keeps the table's previous rows. Give a
        list of names to refresh several tables in turn.

        Each row describes one column of a source or Saved table. It gives the type,
        description and time the row was written. The `in_key` field marks the columns
        that together identify one row (the Key). The `partition` field marks columns
        that divide the table into groups of rows (Partitions), such as one per day.
        Aliases are names you gave the column or a condition on it.

        The Project logs the refresh in admin/log.csv and records changes to the
        tables' columns and logic in admin/lineage/lineage_state.csv. The report names
        files left out and tables whose Lineage state could not be recorded.
        """
        check_is_a_projects_folder(self.root)
        report = run_for_each_name(name, "project.refresh_reference_sheet",
                                   self._refresh_sheet_rows)
        call = "project.refresh_reference_sheet()"
        if name is not None:
            call = project_action_call("refresh_reference_sheet", name)
        recorded = saved_tables.record_the_tables_lineage_state(
            self.root, call, fix="Refresh the sheet again once it is fixed.")
        warnings = [line for line in recorded
                    if line.startswith((NOT_RECORDED, "Not recorded,"))]
        return ProjectReport(report.lines + warnings)

    def _refresh_sheet_rows(self, name: str | None) -> ProjectReport:
        """Refresh every table or just the one named, keeping the other rows as they are."""
        if name is None:
            paths = self._table_files()
        else:
            if not is_a_table_name(name):
                refuse(what=f"{name!r} isn't a table's name with its Database.",
                       why="The Database names the folder and the table names the file.",
                       fix='Write the name as "ops.job_events".', error=ValueError)
            relative = table_file_path(name)
            path = self.root / relative
            if not path.is_file():
                refuse(what=f"There is no {relative} to read.",
                       why="The Reference sheet reads each table from its file in tables/.",
                       fix="Check the name, or leave it out to rebuild the whole sheet.",
                       error=FileNotFoundError)
            paths = [path]
        report = write_reference_sheet(self.root, REFERENCE_SHEET, paths, name)
        log_action(self.root, "refresh_reference_sheet", name or "", " ".join(report))
        return ProjectReport(report)

    def new_block(self, name: str | list[str]) -> ProjectReport:
        """Make a Building block, a Python file with code you can reuse across tables.

        project.new_block("runs_per_job") makes building_blocks/runs_per_job.py from
        admin/templates/building_block.py. Fill in the <...> and TODO lines there, or
        replace the example with your own code. In a Saved table's file, import the
        function with `from building_blocks.runs_per_job import runs_per_job`.

        Give a list of names to make several files. A name Python can't import or a file
        already there stops the list. The files already made stay as they are.
        """
        check_is_a_projects_folder(self.root)
        return run_for_each_name(name, "project.new_block", self._make_block)

    def _make_block(self, name: str) -> ProjectReport:
        """Make and log one Building block."""
        call = project_action_call("new_block", name)
        check_block_name(name, call)
        report = write_building_block(self.root, name, call)
        log_action(self.root, "new_block", "", f"made {BUILDING_BLOCK.shown(name)}")
        return report

    def remove_block(self, name: str | list[str]) -> ProjectReport:
        """Archive a Building block, or a list of them, in admin/removed/.

        project.remove_block("runs_per_job") moves building_blocks/runs_per_job.py to a
        file whose name starts with the time. The report gives its path. To bring it back,
        move it back to building_blocks/ and restore its original name.

        If a table, Scheduled run or other Building block still imports it, the action
        stops and names those files. Any earlier moves in the list stay done.
        """
        check_is_a_projects_folder(self.root)
        return run_for_each_name(name, "project.remove_block", self._archive_block)

    def _archive_block(self, name: str) -> ProjectReport:
        """Archive one Building block once nothing imports it, and log the move."""
        call = project_action_call("remove_block", name)
        check_block_name(name, call)
        shown = BUILDING_BLOCK.shown(name)
        if not BUILDING_BLOCK.path(self.root, name).is_file():
            refuse(what=f"{call} found no {shown} to archive.",
                   why="Removing a Building block moves its file into admin/removed/.",
                   fix="Check the file name in building_blocks/ and give it without .py.",
                   error=FileNotFoundError)
        check_no_block_imports(self.root, name, call)
        moved = BUILDING_BLOCK.archive(self.root, name, unchecked.now())
        log_action(self.root, "remove_block", "", f"moved {shown} to {moved}")
        return ProjectReport([f"Moved {shown} to {moved}."])

    def new_scheduled_run(self, name: str | list[str]) -> ProjectReport:
        """Make a Scheduled run from admin/templates/scheduled_run.py.

        project.new_scheduled_run("daily") makes scheduled_runs/daily/daily.ipynb. Open it,
        fill in your connection, import the tables you read and choose the days to run.
        Give a list of names to make several notebooks. Each gets its own new folder.
        """
        check_is_a_projects_folder(self.root)
        return run_for_each_name(name, "project.new_scheduled_run",
                                 self._make_run_notebook)

    def _make_run_notebook(self, name: str) -> ProjectReport:
        """Make one Scheduled run after checking its name and folder."""
        call = project_action_call("new_scheduled_run", name)
        check_scheduled_run_name(name, call)
        folder = SCHEDULED_RUN.path(self.root, name)
        shown = SCHEDULED_RUN.shown(name)
        if folder.exists():
            refuse(what=f"{call} found {shown} already in this Project.",
                   why="Each Scheduled run has its own folder and keeps its Run log there.",
                   fix=f"Open {shown}{name}.ipynb or choose a new name for this run.",
                   error=FileExistsError)
        write_scheduled_run_notebook(self.root, name, call)
        log_action(self.root, "new_scheduled_run", "", f"made {shown}{name}.ipynb")
        return ProjectReport([f"Made {shown}{name}.ipynb.",
                              "Fill in your connection, Statements and Run days."])

    def build_run(self, statements: Callable[[], dict[str, object] | list[object]], *,
                  run_values: dict[str, object] | None = None,
                  leave_out: list[str] | None = None,
                  hivevars: dict[str, object] | None = None) -> scheduled_runs.BuiltRun:
        """Build and print the Statements for one Run day, sending none.

        In the Loop cell, built = project.build_run(statements) calls statements().
        It adds a write for each Saved table read, starting with the tables those
        writes read. If another run supplies mart.daily_job_runs, use
        leave_out=["mart.daily_job_runs"] to read its existing rows. The build skips
        that write and any writes needed only for it. If a second table needs the
        same source, the build keeps the source's write.

        Python fills in a Run value as it builds the Statement. Call run_value(period_end)
        inside statements() or write() so period_end() sees the Run day. Each build reads
        the table files again, so a run_value(period_end) or today() at the top of one
        sees the Run day too. To use RUN_DATE in place of what period_end() returns, pass
        run_values={"period_end": RUN_DATE}.
        Hive fills in a Hivevar when the Statement runs. For example, pass
        hivevars={"region": REGION} for `${hivevar:region}` in the Hive.

        Send the Statements with results[day] = built.run(query, execute). Each SELECT's
        name in the dict statements() gives is its name in results[day].
        """
        with saved_tables.building_a_run():
            return scheduled_runs.build_run_in(self, statements, run_values, leave_out,
                                               hivevars)

    def collate_run_logs(self) -> None:
        """Write every attempt to admin/run_log.csv, sorted by Run day, Scheduled run
        and start time. Print every failed attempt, even after a successful retry.
        Check the latest run_started for that Run day and Scheduled run in the CSV.
        """
        check_is_a_projects_folder(self.root)
        logs.collate_run_logs(self.root)
        log_action(self.root, "collate_run_logs", "", f"wrote {logs.COLLATED_RUN_LOG}")

    @property
    def dev(self) -> dict[str, str]:
        """The Dev Database's settings, as admin/databases.py's DEV gives them, such as
        {"database": "mart_dev", "location_root": "/data/your_team/dev"}: each value reads
        "<DEV_DATABASE>" until you fill it in, and the Database's name is in small letters."""
        return _with_name_in_small_letters(read_database_settings(self.root)["DEV"])

    @property
    def prod(self) -> dict[str, str]:
        """The Prod Database's settings, as admin/databases.py's PROD gives them, in the same
        form as `dev`'s."""
        return _with_name_in_small_letters(read_database_settings(self.root)["PROD"])

    def change_column(self, column: str, column_type: str | None = None, *,
                      from_table: str, to: str | list[str], remove: bool = False,
                      leave_out: list[str] | None = None) -> column_changes.ColumnChange:
        """Preview a column change from the first table through the final tables.

        The change includes from_table, each final table in to= and the tables on
        the paths between them. Give to= a list for several final tables. You can
        skip a middle table with leave_out=["mart.other"] only if a path to each
        final table remains. Give the new column's type or use remove=True to take
        a column out.

        Suppose the warehouse added status to ops.job_runs. Leave its local file
        alone. The Project will update that Table reference for you. It changes
        the Saved tables in the warehouse and leaves the source there as it is.

        The first cell shows the proposed file edits and each ALTER, the command
        that changes a table's columns in the warehouse. It changes nothing.

            change = project.change_column("status", "string", from_table="ops.job_runs",
                                           to="mart.all_runs")

        In the second cell, apply the edits and rewrite rows for the dates you choose.

            change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))

        If the second cell adds a Decision line, it pauses before sending any ALTER.
        Open the file it names. Edit the SELECT in both preview() and write(). For
        example, to count runs separately for each status, add the input's status to
        SELECT and GROUP_BY in both functions. Set the Decision to True to confirm
        both give the rows you want. Save the file and repeat the two cells shown
        by project.check(), even in a new session.

        Hive can't take a column out of a table stored as ORC, the format a table has
        unless its file gives another in stored_as=. For an ORC table, remove=True is
        refused, and the message says how to keep the column with NULL in it. For a table
        stored another way, the first cell also lists each other table and Scheduled run
        that reads the column.

        To give up a change that waits, run project.cancel_column_change().
        """
        check_is_a_projects_folder(self.root)
        return column_changes.preview_change(self.root, column, column_type, from_table, to,
                                             remove, leave_out)

    def cancel_column_change(self) -> ProjectReport:
        """Give up the column change that waits, so another can start.

            project.cancel_column_change()

        For each table whose ALTER wasn't sent, it puts the file back. A table whose ALTER was
        sent has its new columns in the warehouse, so its file keeps the change. The report
        names both, with any Run days whose rows weren't written again.

        The change's record moves to admin/removed/, with a copy of each file it put back.
        It sends nothing to the warehouse. The Project logs it in admin/log.csv.
        """
        check_is_a_projects_folder(self.root)
        return column_changes.cancel_change(self.root)

    def export_project_lineage(self) -> ProjectReport:
        """Draw every table of the Project, what it reads and which Scheduled runs write it.

            project.export_project_lineage()

        It writes an HTML page and its Markdown twin into admin/lineage/, and says where. Each
        file is read as you last saved it, and nothing is sent to the warehouse. A file that
        doesn't import, or whose write() is refused, is shown on the page with why.
        """
        check_is_a_projects_folder(self.root)
        return ProjectReport(lineage.export_project_lineage(self.root))

    def export_lineage_difference(self, since: str | None = None,
                                  tables: str | list[str] | None = None) -> ProjectReport:
        """Show which columns changed between two recordings of the Project's Lineage state.

        The Lineage state, admin/lineage/lineage_state.csv, keeps what each column of each table
        holds. A table's export(), and each action that changes a table, records it.

            project.export_lineage_difference()
            project.export_lineage_difference(since="2026-11-20", tables="mart_dev.job_days")

        since= is where to compare from: a time, such as "2026-11-20", or a commit. Left out,
        it is the recording before the newest. tables= names the tables to show, one or a
        list, with the tables their changes came through. Left out, it shows every table.

        It writes an HTML page and its Markdown twin into admin/lineage/, and says where.
        Nothing is sent to the warehouse.
        """
        check_is_a_projects_folder(self.root)
        return ProjectReport(
            lineage.export_lineage_difference(self.root, since, tables))

    def check(self, query: Callable[[str], pd.DataFrame] | None = None) -> Verdict:
        """List what needs your attention in this Project and where to find it.

        It reads each table's file, and the Building blocks it imports, as you last saved
        them, so an edit needs no restart.

        If an Upgrade was stopped partway, the check first puts the Project back as it was
        before that Upgrade, and says so on its first line. Run project.upgrade() again then.
        The check changes no other file but, given query, a note in `admin/removed/` of the
        columns the warehouse gave. It refuses only when it can't read
        `admin/upgrade_unfinished.zip`, the copy it puts the Project back from.

        Next it says when an older Toolbox last wrote this Project, naming the call that
        upgrades it, or when a newer one did, naming the sqlglot_composer folder to copy in.
        Then come an unfinished column change and any `# UPGRADE` comments left in
        your files. The check skips the copies in `admin/removed/`. It also lists:

        - each table a Toolbox before 9 converted that doesn't do what its script does, with
          what goes wrong and the call that makes it again, and each it couldn't check. Once
          made again, its line gives the code that writes its rows again, and stays until
          admin/log.csv holds a write of it: for a History table, the copy of its original that
          the line prints, or, with no original, the emptying it prints, then a write. Where
          the line drops the table too, the log must hold that first. A file that says
          RIGHT_AS_IT_IS = True has none.
          Those whose script doesn't say the order or the types of their columns are one line,
          and your `query` settles them. One you are changing the columns of, whose write()
          doesn't build until you edit its SELECT, has the line that says that alone;
        - open Decision lines, the settings in a table's file that wait for your answer, and a
          KIND or WRITE that isn't one of its values, with the values it takes;
        - a blank such as <LOCATION> left in a table's settings, or one such as
          <NUMBER_COLUMN> left in a Building block that a table imports;
        - a Decision line you changed after its workbook was converted;
        - a `.hql` older than its table's `.py`, or than a Building block the table reads, that
          isn't the table's Hive now;
        - a prod copy edited by hand since `promote()` wrote it;
        - a pasted Toolbox folder that differs from its download;
        - a file that is a copy of another table's under a new name, which is no table;
        - each file of a Scheduled run that imports or loads a table with no file, where the
          run would stop;
        - an unchecked_column(...) or unchecked_condition(...) whose text needs brackets round
          it, as Hive reads the operator in it with what stands beside it;
        - each table file that doesn't import, or whose `write()` stops with an error before
          it gives its Hive, with the error;
        - tables that read each other in a loop, so none can be written first. A table that
          reads itself is no loop.

        >>> project.check()
        Nothing to do: 2 tables checked.

        What it finds is a line each, such as "tables/mart_dev/a.py: line 1 still holds the
        blank <LOCATION>. Write what it stands for in its place, then check again."

        Given your `query`, it also sends DESCRIBE for each source table, each Table that isn't
        a SavedTable, and compares its columns with the warehouse's, as check_table_reference
        does. It also sends DESCRIBE FORMATTED for each Saved table, and gives a line for each
        whose columns or file format aren't those of its .py file, with what to do. A column you
        added, renamed or gave a wider type in dev, then promoted, is one: the line gives the
        ALTERs to run on the prod table. It says to drop a table only where no ALTER would do.
        One you haven't created yet is no problem. A file that doesn't import is one of the
        lines, and the other tables are still checked.

        For each converted table whose script doesn't say the order or the types of its
        columns, it sends DESCRIBE of the original, once, keeps the answer in
        `admin/removed/`, and checks that table too. It sends DESCRIBE of each converted table
        as well, and says where the warehouse has other columns than its file, or the same in
        another order: a write puts each value in a column by its place.

        For a new source column, the suggested change is optional. To carry it to
        Saved tables, leave the local file alone and use the two cells this prints. The Project
        adds the column to the Table reference for you.
        """
        upgrade_lines = put_back_unfinished_upgrade(self.root)
        if not (self.root / TABLES).is_dir():
            return Verdict(False, [
                *upgrade_lines,
                f"{self.root.name}/ isn't a Project's folder, as it has no {TABLES}/ in it, so "
                f"nothing was checked. {WHERE_A_PROJECT_IS}"])
        decision_lines: list[str] = []
        changed_choices: list[_ChangedChoice] = []
        for path in self._table_files():
            relative = path.relative_to(self.root).as_posix()
            decision_lines += [*open_decision_lines(path, relative),
                               *_blank_lines(path, relative), *_bad_value_lines(path, relative)]
            changed_choices += _changed_workbook_choices(path, relative)
        decision_lines += self._block_blank_lines()
        # A write() may import a Building block as it runs, so it is built within this too.
        with files_read_afresh(self.root):
            files = project_lineage.table_files(self.root)
            unbuilt_and_loop_lines = self._unbuilt_and_loop_lines(files)
            hql_lines = self._older_hql_lines(files)
            converted_lines, _ = older_conversion_lines(self.root, files.tables, query)
        converted_lines = self._without_those_being_changed(converted_lines,
                                                            unbuilt_and_loop_lines)
        # Whatever stops a table's file, the other tables are still checked.
        import_lines = [_not_imported_line(name, error)
                        for name, error in files.not_imported.items()]
        version_line = other_version_line(self.root)
        if version_line is not None:
            upgrade_lines.append(version_line)
        # What is left half done comes first.
        lines = (upgrade_lines + column_changes.pending_lines(self.root)
                 + upgrades.marks_in(self.root, upgrades.MARK_LINE) + converted_lines
                 + decision_lines + _changed_workbook_lines(changed_choices) + hql_lines
                 + saved_tables.edited_prod_copy_lines(self.root)
                 + self._copied_file_lines() + import_lines + self._run_lines()
                 + unbuilt_and_loop_lines
                 + _pasted_toolbox_lines(self.root / _TOOLBOX_FOLDER))
        ok = not lines
        if query is not None:
            matches, warehouse_lines = self._compared_with_the_warehouse(
                files.tables, query, converted_lines)
            ok = ok and matches
            lines += warehouse_lines
        if ok:
            lines.append(f"Nothing to do: {counted(len(files.tables), 'table')} checked.")
        return Verdict(ok, lines)

    def _block_blank_lines(self) -> list[str]:
        """A line for each blank left in a Building block that a table's file imports, or that
        another such block does. One no table imports yet waits on no one."""
        template = self.root / "admin" / "templates" / "building_block.py"
        texts = [TEMPLATES["building_block"]]
        if template.is_file():
            texts.append(python_text(template))
        template_blanks = set(PLACEHOLDER_WORD.findall("\n".join(texts)))
        blocks: list[Path] = []
        for path in self._table_files():
            blocks += blocks_read(self.root, path)
        lines = []
        for block in dict.fromkeys(blocks):
            relative = block.relative_to(self.root).as_posix()
            text = python_text(block)
            lines += [_blank_line(relative, number, blank)
                      for number, blank in _blanks_in_code(text, template_blanks)]
        return lines

    def _unbuilt_and_loop_lines(self, files: project_lineage.TableFiles) -> list[str]:
        """A line for each Saved table whose write() doesn't build, such as one that reads a
        column its source no longer has, one for each value its file gives that would match
        no row, and one for each Unchecked piece that needs brackets round its text; then the
        lines naming a loop: among the writes that do build, or among the
        files whose imports stop each other. Stand-ins take each Run value's place, so nothing
        is read from the warehouse. A table that waits on you has its own line already."""
        waiting = column_changes.tables_waiting(self.root)
        lines = []
        writes: list[project_lineage.NamedStatement] = []
        with stand_ins(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for table in files.tables:
                relative = table_file_path(table._name)
                if not isinstance(table, saved_tables.SavedTable) or table._name in waiting:
                    continue
                logic = table._logic
                problems = logic.answer_problems()
                try:
                    built = table._writes("write()")
                    writes += [project_lineage.NamedStatement(write, table._name)
                               for write in built]
                    settings = logic.session_settings
                    problems += logic.hivevar_problems(
                        built, settings() if settings is not None else None)
                    for write in built:
                        if kinds.is_a_query(write):
                            problems += unchecked.missing_brackets(statement_tree(write))
                # Whatever stops one table's write(), the others are still checked.
                except Exception as error:  # noqa: BLE001
                    # An open Decision line may be all that stops it, and has its own line.
                    if not open_decision_lines(self.root / relative, relative):
                        lines.append(f"{relative}{_NOT_BUILT}{type(error).__name__}: "
                                     f"{one_line_message(error).rstrip('.')}. Fix the file, "
                                     "then check again.")
                lines += [f"{relative}: {problem}." for problem in problems]
            imports = {name: _tables_imported(self.root / table_file_path(name))
                       for name in files.not_imported}
            return lines + _loop_lines(writes, imports)

    def _without_those_being_changed(self, converted_lines: list[str],
                                     unbuilt_lines: list[str]) -> list[str]:
        """The lines about converted tables, but for one that says a table wasn't checked
        against its script while you change its columns: after change(), its write() builds only
        once you edit its SELECT, and the files of a column change that waits don't agree yet.
        Each has a line that says so. Made again from its script, the table would lose the
        change."""
        changing = [table_file_path(name) for name in column_changes.tables_waiting(self.root)]
        changed = {row["table"] for row in logged_rows(self.root)
                   if row["kind"] == ACTION and _COLUMNS_CHANGED.match(row["what"])}
        for line in unbuilt_lines:
            relative, not_built, _ = line.partition(_NOT_BUILT)
            name = table_name_from_file(Path(relative))
            if not_built and not changed.isdisjoint({name, dev_table_of(self.root, name)}):
                changing.append(relative)
        unchecked_starts = tuple(f"{relative}{_NOT_CHECKED}" for relative in changing)
        return [line for line in converted_lines if not line.startswith(unchecked_starts)]

    def _run_lines(self) -> list[str]:
        """A line for each file of a Scheduled run, its notebook or a .py file beside one, that
        imports a table with no file, or loads one by name."""
        lines = []
        for relative, tree in run_trees(self.root):
            # A name with no Database has no file to look for: the run's own load refuses it.
            named = [name for name, _ in tables_loaded(tree) if split_table_name(name)[0]]
            for module in modules_read(list(ast.walk(tree)), upgrades.module_of(relative)):
                package, *names = module.split(".")
                if package == TABLES and len(names) > 1:
                    named.append(".".join(names[:2]))
            gone = [name for name in dict.fromkeys(named) if not self._has_a_file(name)]
            if gone:
                files = in_words([table_file_path(name) for name in gone])
                lines.append(
                    f"{relative} needs {in_words(gone)}, and "
                    f"{files} {singular_or_plural(len(gone), 'is', 'are')} not there, so the "
                    "run would stop before it sends anything. Read another table there, or "
                    "put the file back: remove() and convert move one to admin/removed/.")
        return lines

    def _has_a_file(self, name: str) -> bool:
        """Whether a table a run names has its file, or, in a Project of 8.x, its notebook."""
        return any((self.root / path).is_file()
                   for path in (table_file_path(name), table_notebook(table_stem(name))))

    def _older_hql_lines(self, files: project_lineage.TableFiles) -> list[str]:
        """A line naming each `.hql` that isn't its table's Hive as the files have it now: the
        table's file, or a Building block it reads, was saved more than a minute after it, and
        export() would write something else. Git keeps no file's time, so the times alone can't
        tell: a pull that changes the `.py` alone, such as its comments, makes the `.hql` look
        old."""
        tables = {table_file_path(table._name): table for table in files.tables}
        lines = []
        for path in self._table_files():
            hql = path.with_suffix(".hql")
            if not hql.is_file():
                continue
            read = [path, *blocks_read(self.root, path, with_prod_copies=True)]
            newest = max(read, key=lambda file: file.stat().st_mtime)
            relative = path.relative_to(self.root).as_posix()
            if (newest.stat().st_mtime - hql.stat().st_mtime <= _HQL_MAY_BE_OLDER_BY
                    or is_its_hive(hql, tables.get(relative))):
                continue
            newer = newest.relative_to(self.root).as_posix()
            if newest != path:
                newer = f"{newer}, a Building block its table reads"
            export = saved_tables.export_call(table_name_from_file(path))
            lines.append(f"{hql.relative_to(self.root).as_posix()} is older than {newer}, so "
                         f"it may not be the table's Hive now: run {export} to write it again.")
        return lines

    def _compared_with_the_warehouse(self, tables: list[Table],
                                     query: Callable[[str], pd.DataFrame],
                                     converted_lines: list[str]) -> tuple[bool, list[str]]:
        """Whether each source's columns, and each Saved table's columns and file format, are
        the warehouse's, and the lines saying how they differ, the sources' first. One of
        `converted_lines` about what a table holds stands for its columns too."""
        ok, lines = True, []
        for table in tables:
            if not isinstance(table, saved_tables.SavedTable):
                verdict = self._source_check(table, query)
                ok = ok and verdict.ok
                lines += verdict.lines
        named = {line.partition(" ")[0].removesuffix(":") for line in converted_lines
                 if _NOT_CHECKED not in line}
        # A write() may import a Building block as it runs, so it is built within this.
        with files_read_afresh(self.root):
            for table in tables:
                if isinstance(table, saved_tables.SavedTable):
                    saved_lines = self._saved_table_lines(
                        table, query,
                        compares_columns=table_file_path(table._name) not in named)
                    ok = ok and not saved_lines
                    lines += saved_lines
        return ok, lines

    def _saved_table_lines(self, table: saved_tables.SavedTable,
                           query: Callable[[str], pd.DataFrame], *, compares_columns: bool
                           ) -> list[str]:
        """What to do where the warehouse holds the Saved table `table` with other columns than
        its file gives, if it `compares_columns`, or in another file format, or can't say; none
        for a table it doesn't hold yet."""
        relative = table_file_path(table._name)
        try:
            described = describe_table(table._name, query, "project.check(query)",
                                       formatted=True)
        # Your query can raise any type for a table that isn't there, so its words tell.
        except Exception as error:  # noqa: BLE001
            if NO_SUCH_TABLE.search(str(error)):
                return []
            return [f"{relative}: its columns and file format weren't compared with the "
                    "warehouse's: "
                    f"{type(error).__name__}: {one_line_message(error).rstrip('.')}. Fix what "
                    "that names, then check again."]
        lines = []
        if compares_columns:
            what_to_do = column_changes.line_of_warehouse_columns(table, described)
            if what_to_do:
                lines.append(f"{relative}: {what_to_do}")
        if described.stored_as not in (None, table._stored_as):
            lines.append(saved_tables.other_format_line(table, relative, described.stored_as))
        return lines

    def _source_check(self, table: Table, query: Callable[[str], pd.DataFrame]) -> Verdict:
        """Keep the DESCRIBE answer for the suggested change, without sending it twice."""
        answers = []

        def describe(hive: str) -> pd.DataFrame:
            answer = query(hive)
            answers.append(answer)
            return answer

        verdict = check_table_reference(table, query=describe)
        if answers and isinstance(answers[0], pd.DataFrame):
            verdict.lines += column_changes.source_suggestions(self.root, table, answers[0])
        return verdict

    def _files_in_tables(self) -> list[Path]:
        """Each file where a table's belongs, `tables/<db>/<table>.py`, by its Database's folder
        and then its name. A file of yours in a Table folder from before 9 is none."""
        return [path for path in sorted((self.root / TABLES).glob("*/*.py"))
                if path.name != "__init__.py" and not _is_left_in_a_table_folder(path)]

    def _table_files(self) -> list[Path]:
        """Each table's file, but for a copy of another table's, which is no table of its
        own."""
        return [path for path in self._files_in_tables() if not _other_table_in(path)]

    def _copied_file_lines(self) -> list[str]:
        """A line for each file named as a table's that holds another table."""
        lines = []
        for path in self._files_in_tables():
            other_table = _other_table_in(path)
            if other_table:
                lines.append(f"{path.relative_to(self.root).as_posix()} holds {other_table}, "
                             f"not {table_name_from_file(path)}, so the Project makes no table "
                             f"of it. {_WHAT_TO_DO_WITH_A_COPY}")
        return lines

    def write_decision(self, table: str, name: str, value: object) -> None:
        """Rewrite the Decision line `name` in `table`'s file to give `value`, such as
        write_decision("mart_dev.job_days", "KIND", "history"): `table` is the table's name,
        as text, not the object `table()` gives. Only the value is rewritten:
        every other byte of the file is kept, your spacing, comments and own lines with it,
        but for a byte order mark at its start, which Python doesn't need.

        Give a fixed value such as "history" or True. For a Run value, edit the table's
        .py directly. For example, define period_end() above the Script tag's Decision
        line and write PERIOD_END = run_value(period_end) on that line. Quoting the call
        here would save it as text."""
        check_is_a_projects_folder(self.root)
        relative = table_file_path(self._name_with_a_file(table))
        if not DECISION_NAME.fullmatch(name):
            refuse(what=f"{name} is not a Decision line's name.",
                   why="A Decision line is named in UPPER_CASE, such as KIND or WRITE: the "
                   "Project rewrites only those lines.",
                   fix=f"Write the name in UPPER_CASE, such as {name.upper()}, if that is the "
                   f"line you meant; a line of your own in {relative} you change yourself.",
                   error=ValueError)
        path = self.root / relative
        text = text_to_edit(path)
        value_node = decision_value(ast.parse(text), name)
        if value_node is None:
            refuse(what=f"{relative} has no Decision line {name}.",
                   why=f"A Project action rewrites a Decision line, such as {name} = ..., "
                   "and adds none.",
                   fix=f"Add the line {name} = None at the top level of {relative}, below "
                   "the table, then run it again.",
                   error=ValueError)
        # ast gives each line's offsets in UTF-8 bytes.
        data = text.encode("utf-8")
        lines = data.splitlines(keepends=True)
        start = sum(len(line) for line in lines[:value_node.lineno - 1]) + value_node.col_offset
        end_line = value_node.end_lineno or value_node.lineno
        end = sum(len(line) for line in lines[:end_line - 1]) + (value_node.end_col_offset or 0)
        edited = data[:start] + python_literal(value).encode("utf-8") + data[end:]
        path.write_bytes(bytes_to_write(edited.decode("utf-8")))


def start() -> ProjectReport:
    """What Project.start() does: help(Project.start) says it."""
    here = Path.cwd()
    enclosing_project = enclosing_project_folder(here)
    if enclosing_project == here:
        added = add_what_start_makes(here)
        if added:
            log_action(here, "start", "", f"added {in_words(added)}")
            return ProjectReport([f"This folder is a Project already. Added what it lacked: "
                                  f"{in_words(added)}."])
        return ProjectReport(["This folder is a Project already, and lacks nothing start() "
                              "makes."])
    if enclosing_project is not None:
        refuse(what=f"Project.start() was run inside a Project: the folder "
               f"{str(enclosing_project)!r} is one.",
               why="A Project is made once, and one inside another would split its tables "
               "and its log in two.",
               fix="Use the Project there is. To start another, run Project.start() from a "
               "notebook in a folder of its own.",
               error=FileExistsError)
    names_already_in_folder = [f"{name}/" for name in FOLDERS if (here / name).exists()]
    if (here / WAREHOUSE).exists():
        names_already_in_folder.append(WAREHOUSE)
    if names_already_in_folder:
        found = in_words(names_already_in_folder)
        verb = singular_or_plural(len(names_already_in_folder), "is", "are")
        refuse(what=f"Project.start(): {found} {verb} already in the folder you're "
               "working in, so nothing was made.",
               why="Project.start() makes each of them new, and never writes over a file or "
               "folder of yours.",
               fix="Run it from a folder holding only sqlglot_composer and this notebook, or "
               "move those out first.",
               error=FileExistsError)
    added = add_what_start_makes(here)
    log_action(here, "start", "", f"made {in_words(added)}")
    return ProjectReport([
        "Started a Project in the folder you're working in: admin/, tables/, building_blocks/,",
        f"scheduled_runs/ and {WAREHOUSE}.",
        "Open admin/onboarding.ipynb to add a source table. In the add_table cell,",
        "fill in connect(...) and the table name, then run that cell.",
        "To draw a query from CSV files or pasted rows, run its SQLBuilder() cell.",
        "To preview rows, fill in connect(...) in admin/workbench.ipynb.",
    ])


def upgrade() -> ProjectReport:
    """What Project.upgrade() does, on the Project the folder you're working in is in:
    help(Project.upgrade) says it. An 8.10 Project's own upgrade.ipynb calls this."""
    root = found_or_refused(
        project_on_either_layout(working_folder()), "project.upgrade()", KNOWN_BY,
        why="An Upgrade changes a Project's files, and records it in the Project's admin/.",
        fix="Run it from a notebook in your Project, such as "
        "admin/workflows/upgrade/upgrade.ipynb in a Project from before Toolbox 9. If you have "
        "no Project yet, make one with Project.start().")
    return upgrade_in(root, this_toolbox_version())


def _start_texts() -> dict[str, str]:
    return {TABLES_PACKAGE.as_posix(): TABLES_PACKAGE_TEXT,
            DATABASES.as_posix(): DATABASES_TEXT, WAREHOUSE: WAREHOUSE_TEXT,
            upgrades.PROJECT_VERSION.as_posix():
            upgrades.PROJECT_VERSION_TEXT.format(version=TOOLBOX_VERSION),
            **{f"admin/templates/{name}.py": text for name, text in TEMPLATES.items()}}


def _start_notebooks() -> dict[Path, list[tuple[str, str]]]:
    _, code = ADMIN_NOTEBOOKS["run_logs"]
    run_logs = [("markdown", RUN_LOGS_ABOUT), ("code", RUN_LOGS_SETUP)]
    run_logs += [("code", cell) for cell in code]
    return {WORKBENCH: WORKBENCH_CELLS, ONBOARDING: ONBOARDING_CELLS,
            Path("admin/run_logs.ipynb"): run_logs}


def builder_page_files(root: Path) -> list[str]:
    """Each file of the page Toolbox 9 first drew queries in, admin/builder.html and
    admin/builder_files/, and each <table>.drawing.json beside a table's file, which only it
    read, that the Project still holds. SQLBuilder() took its place, so an Upgrade moves them
    out."""
    admin = root / "admin"
    paths = [admin / "builder.html", *sorted((admin / "builder_files").rglob("*")),
             *sorted((root / "tables").glob("*/*.drawing.json"))]
    return [path.relative_to(root).as_posix() for path in paths if path.is_file()]


def start_files() -> list[Path]:
    """Every file start() offers to add, so an Upgrade can check their paths first."""
    return [*map(Path, _start_texts()), *_start_notebooks(), LOG]


def add_what_start_makes(root: Path, log_rows: Iterable[list[str]] = ()) -> list[str]:
    """Make each folder and file start() makes that the Project at `root` lacks, writing over
    nothing. Give back the paths made. Write the Admin log last, with any earlier entries
    an Upgrade brings from an older Project, so a folder that has it is a Project."""
    added = []
    for name in START_FOLDERS:
        if not (root / name).exists():
            (root / name).mkdir()
            added.append(f"{name}/")
    for relative, text in _start_texts().items():
        if not (root / relative).exists():
            (root / relative).write_text(text, encoding="utf-8")
            added.append(relative)
    for path, cells in _start_notebooks().items():
        if not (root / path).exists():
            write_notebook(root / path, [cell_as_written(kind, text) for kind, text in cells])
            added.append(path.as_posix())
    if not (root / LOG).exists():
        with open(root / LOG, "w", encoding="utf-8", newline="") as log:
            writer = csv.writer(log)
            writer.writerow(LOG_COLUMNS)
            writer.writerows(log_rows)
        added.append(LOG.as_posix())
    return added


@contextlib.contextmanager
def files_read_afresh(root: Path, *, beside_other_threads: bool = False
                      ) -> Iterator[dict[str, ModuleType]]:
    """While the block runs, each import of a table file or a Building block reads it from
    disk again, from the Project at `root` and no other the notebook has open. Gives what
    Python had imported of them before, by module name, and puts it back after, so a
    notebook's own tables are as they were. With `beside_other_threads`, the Project's folders,
    such as tables.mart_dev, stay imported, and so does a file another thread is importing now:
    Python looks both up by name halfway through an import."""
    before = {name: sys.modules[name] for name in _own_modules()}
    for name, module in before.items():
        if beside_other_threads and (
                _is_a_folder_of(root, module) or is_being_imported(module)):
            continue
        del sys.modules[name]
        folder, _, own_name = name.rpartition(".")
        if folder in before:
            vars(before[folder]).pop(own_name, None)  # `from tables.ops import jobs` reads it.
    importlib.invalidate_caches()  # a folder may hold a file it didn't when Python looked
    # Python can take a same-size edit in the same second for the file it compiled before. So
    # have it look for its compiled files in a folder that isn't there, and write none.
    compiled_before = sys.pycache_prefix, sys.dont_write_bytecode
    sys.pycache_prefix, sys.dont_write_bytecode = _NO_SUCH_FOLDER, True
    sys.path.insert(0, str(root))
    try:
        yield before
    finally:
        sys.path.remove(str(root))
        sys.pycache_prefix, sys.dont_write_bytecode = compiled_before
        for name in _own_modules():
            if name not in before and not (
                    beside_other_threads and is_being_imported(sys.modules[name])):
                del sys.modules[name]
        sys.modules.update(before)
        for name, module in before.items():
            folder, _, own_name = name.rpartition(".")
            if folder in before:
                setattr(before[folder], own_name, module)


def is_being_imported(module: ModuleType) -> bool:
    """Whether Python is still running a module's file, for this thread or another."""
    return bool(getattr(module.__spec__, "_initializing", False))


def _is_a_folder_of(root: Path, module: ModuleType) -> bool:
    """Whether a module is a folder of the Project at `root`, and not PyTables, whose name is
    tables too."""
    return any(Path(folder).is_relative_to(root) for folder in getattr(module, "__path__", []))


def _forget_another_projects_modules(root: Path) -> None:
    """When Python has imported `tables` from another Project's folder, as with two Projects
    open in one notebook, forget what it imported there, and put `root` first on its path. The
    tables the notebook holds from that Project still work."""
    imported = sys.modules.get(TABLES)
    folders = [Path(folder).resolve() for folder in getattr(imported, "__path__", [])]
    if imported is None or folders[:1] == [root / TABLES]:
        return
    for name in _own_modules():
        del sys.modules[name]
    importlib.invalidate_caches()
    sys.path[:] = [str(root), *(folder for folder in sys.path if folder != str(root))]


def _own_modules() -> list[str]:
    """What Python has imported of a Project's tables/ and building_blocks/."""
    return [name for name in sys.modules if name.split(".")[0] in (TABLES, BLOCKS)]


@contextlib.contextmanager
def imported_tables_read_afresh(project: Project) -> Iterator[None]:
    """While the block runs, the tables a notebook has imported work from their files run
    again, so a today() or run_value(...) at the top of one, or of a Building block it
    imports, is worked out as of the Run day.

    The notebook holds its tables, such as job_days, from its first import, and may call
    job_days.logic.write() itself. That call finds each name in its module, so each module
    takes the names of its file run again, and gets its own back after."""
    in_files = table_names_in(project)
    with files_read_afresh(project.root) as before:
        for name in before:
            table = name.removeprefix(f"{TABLES}.")
            if table in in_files:
                project.table(table)
        names_before = {}
        for name, module in before.items():
            if name in sys.modules:
                names_before[name] = dict(vars(module))
                vars(module).update(vars(sys.modules[name]))
        try:
            yield
        finally:
            for name, names in names_before.items():
                vars(before[name]).clear()
                vars(before[name]).update(names)


def in_small_letters(name: str) -> str:
    """A table's or a Database's name as Hive reads it, whatever its capitals, so each Hive
    table has one file. Anything but text comes back as it is, for table_path to refuse."""
    return name.lower() if isinstance(name, str) else name


def _with_name_in_small_letters(settings: dict[str, str]) -> dict[str, str]:
    """A Database's settings with its name as Hive reads it. A <PLACEHOLDER> stays as it is."""
    name = settings.get("database", "")
    if name.startswith("<"):
        return settings
    return {**settings, "database": in_small_letters(name)}


def table_names_in(project: Project) -> list[str]:
    """The tables a run can look up without importing unrelated table files."""
    return [table_name_from_file(path) for path in project._table_files()]


def name_its_file_has(project: Project, name: str) -> str:
    """The table's name as its file in the Project spells it, whatever its capitals; "" with no
    such file."""
    for known in map(table_name_from_file, project._files_in_tables()):
        if in_small_letters(known) == in_small_letters(name):
            return known
    return ""


def dev_table_of(root: Path, name: str) -> str:
    """The dev table that promote() makes the prod table `name` from, by its name; "" for a
    table of another Database, or while admin/databases.py doesn't give both Databases."""
    project = Project(root)
    try:
        dev, prod = project.dev["database"], project.prod["database"]
    except (KeyError, TypeError, ValueError):
        return ""
    database, table = split_table_name(name)
    return f"{dev}.{table}" if in_small_letters(database) == prod else ""


def _is_left_in_a_table_folder(path: Path) -> bool:
    """Whether a file is your own in tables/<db>__<table>/, an 8.x Table folder, and no table.
    A Database's name can hold two underscores too, so its text must name the table."""
    if "__" not in path.parent.name:
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return f"{path.parent.name}.{path.stem}" not in text


# What to do with a copy of a table's file under another name.
_WHAT_TO_DO_WITH_A_COPY = (
    "If you don't need the file, move it out of tables/. To make it a table of its own, rename "
    "the table in it, its variable and the name in SavedTable(...) or Table(...), as the file "
    "is named.")


def _other_table_in(path: Path) -> str:
    """The table a file holds in place of the one it is named for, as a copy of another
    table's file does; "" where it holds its own, or none whose name is written out."""
    own = table_name_from_file(path)
    text = python_text(path)
    if re.search(rf"(?<![\w.]){re.escape(own)}(?!\w)", text, re.IGNORECASE):
        return ""
    tree = _parsed_or_none(text)
    for _, value in [] if tree is None else values_named(tree):
        if isinstance(value, ast.Call) and function_called(value) in ("Table", "SavedTable"):
            for argument in value.args[:1]:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    return argument.value
    return ""


def table_file_path(name: str) -> str:
    """The file a table named `name` is in, relative to the Project's root: "mart_dev.job_days"
    gives "tables/mart_dev/job_days.py". A Database's folder is in small letters, as Hive reads
    its name, so OPS.jobs and ops.runs are in one folder on every computer."""
    database, table_name = split_table_name(name)
    if not database:
        refuse(what=f"{name} names no Database.",
               why="Each table is in its Database's folder, so its name says which, as "
               "mart_dev.job_days does.",
               fix=f"Write the name as <database>.{name}.", error=ValueError)
    return f"{TABLES}/{in_small_letters(database)}/{table_name}.py"


def script_tag_decision(name: str, number: int, taken: set[str]) -> str:
    """The Script tag's own name in capitals, or a free Decision name for it."""
    decision = name.upper()
    if (not DECISION_NAME.fullmatch(decision)
            or re.fullmatch(r"COLUMN_\d+_(NAME|TYPE)", decision) or decision in taken):
        decision = f"SCRIPT_TAG_{number}"
        while decision in taken:
            decision += "_"
    return decision


def decision_tag(name: str) -> str:
    """The Script tag as the Decision line spells it, including any escaped letters."""
    return f"<PARM={escaped_literal(name)}/>"


def script_tag_answer_lines(entries: list[tuple[str, str]]) -> list[str]:
    """Keep each Decision under the original Script tag name the logic looks up."""
    lines = ["TAGS = script_tag_answers({"]
    for name, decision in entries:
        lines.append(f"    {escaped_literal(name)}: {decision},")
    return [*lines, "})"]


def decision_lines(tree: ast.Module) -> list[tuple[str, ast.stmt, ast.expr]]:
    """Each Decision line of the module: its name, its statement and its value, for each
    `NAME = ...` or `NAME: type = ...` at its top level, NAME in UPPER_CASE."""
    found = []
    for node in tree.body:
        target = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            target = node.target
        if isinstance(target, ast.Name) and DECISION_NAME.fullmatch(target.id):
            found.append((target.id, node, node.value))
    return found


def decision_value(tree: ast.Module, name: str) -> ast.expr | None:
    """The value of the module's own `name = ...` line, or `name: type = ...`, or None when it
    has none."""
    for found, _, value in decision_lines(tree):
        if found == name:
            return value
    return None


def _template_tree(text: str) -> ast.Module | None:
    """Read an unfinished Template, standing a name in for each bare <NAME> Python stops at.
    Keep the same columns so each name still points to what the user wrote. Python skips over
    quoted text and comparisons on its own."""
    lines = text.splitlines(keepends=True)
    while True:
        try:
            return ast.parse("".join(lines))
        except SyntaxError as error:
            if not error.lineno or not error.offset:
                return None
            line = lines[error.lineno - 1]
            start = error.offset - 1
            marker = re.match(r"<([A-Z][A-Z_0-9]*)>", line[start:])
            if marker is None:
                return None
            end = start + marker.end()
            lines[error.lineno - 1] = line[:start] + f"_{marker[1]}_" + line[end:]


def template_names(text: str) -> set[str]:
    """The Decision lines, functions and imports that need their names in this Template."""
    tree = _template_tree(text)
    if tree is None:
        return set()
    names = {name for name, _, _ in decision_lines(tree)}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            names.add(node.name)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for imported in node.names:
                if imported.asname:
                    names.add(imported.asname)
                elif not (ast.get_source_segment(text, imported) or "").startswith("<"):
                    names.add(imported.name.split(".")[0])
    return names


def with_stored_as(text: str, line: str) -> str:
    """A Template's text with `line`, which gives stored_as=, added to its SavedTable(...)
    before location=. As it was when the call gives stored_as= already, when it has no
    location=, which a table with stored_as= needs, or when there is no such call to read."""
    tree = _template_tree(text)
    calls = [] if tree is None else [
        node for node in ast.walk(tree) if isinstance(node, ast.Call)
        and ast.unparse(node.func).split(".")[-1] == "SavedTable"]
    if not calls:
        return text
    places = {keyword.arg: keyword for keyword in calls[0].keywords}
    if "stored_as" in places or "location" not in places:
        return text
    before = places["location"]
    lines = text.splitlines(keepends=True)
    # Python counts a column in UTF-8 bytes.
    whole = lines[before.lineno - 1].encode("utf-8")
    start = whole[:before.col_offset].decode("utf-8")
    rest = whole[before.col_offset:].decode("utf-8")
    indent = start
    if not start.isspace():  # the call is on one line: break it here
        indent = "    "
        start = f"{start.rstrip()}\n{indent}"
    lines[before.lineno - 1] = f"{start}{line}\n{indent}{rest}"
    return "".join(lines)


def _has_placeholder(value: ast.expr, text: str) -> bool:
    """A quoted placeholder or a bare <NAME> in a Decision line's value."""
    for part in ast.walk(value):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            written = part.value
        elif isinstance(part, ast.Name) and part.id.startswith("_"):
            written = ast.get_source_segment(text, part) or ""
        else:
            continue
        if _PLACEHOLDER.fullmatch(written):
            return True
    return False


def open_decision_lines(path: Path, relative: str) -> list[str]:
    """A line naming each Decision line of the table file at `path` still open: one holding a
    None marked with # Decision:, an older TODO: or a placeholder, such as
    "<rebuilt or history>". A new Saved table still has names like <SOURCE_TABLE> to
    fill in. Read those as names just for this check, keeping quoted values as written."""
    text = python_text(path)
    answer = "Edit that line. Use project.write_decision(...) only for fixed values."
    try:
        tree = ast.parse(text)
    except SyntaxError:
        # Keep the line numbers and the text the user sees, including the placeholders.
        answer = "Answer it in that line."
        tree = _template_tree(text)
        if tree is None:
            return []  # The import's line names the error.
    source_lines = text.splitlines()
    found = []
    for name, node, value in decision_lines(tree):
        if _is_open(node, value, text):
            line = (f"{relative}: its Decision line {name} waits on you "
                    f"({source_lines[node.lineno - 1].strip()}). {answer}")
            if _holds_a_proposal(node, value, text):
                line += " To accept its value, delete each # TODO: comment on it."
            found.append(line)
    return found


def open_kind_note(reason: str) -> str:
    """The comment of a KIND line that waits on the user, `reason` why nothing is proposed."""
    return f'{OPEN_DECISION} Choose "rebuilt" or "history" because {reason}.'


def open_write_note() -> str:
    """The comment of a WRITE line that waits on the user."""
    choices = in_words([python_literal(choice) for choice in TableWrite], "or")
    return (f"{OPEN_DECISION} Choose {choices}. Changing WRITE leaves write() unchanged. "
            "Edit write() to match.")


def _is_open(node: ast.stmt, value: ast.expr, text: str) -> bool:
    """Whether a Decision line still waits on the user."""
    written = text.splitlines()[node.lineno - 1:node.end_lineno or node.lineno]
    unanswered = (isinstance(value, ast.Constant) and value.value is None
                  and any(OPEN_DECISION in line for line in written))
    return (unanswered or _has_placeholder(value, text)
            or any(_TODO.search(line) for line in written))


def is_decision_open(tree: ast.Module, name: str, text: str) -> bool:
    """Whether the Decision line `name` of a file, its Python and its text, still waits on
    you."""
    return any(_is_open(node, value, text) for found, node, value in decision_lines(tree)
               if found == name)


def _holds_a_proposal(node: ast.stmt, value: ast.expr, text: str) -> bool:
    """Whether an open Decision line has a value already, as 8.x proposed one, and only its
    TODO: keeps it open."""
    written = text.splitlines()[node.lineno - 1:node.end_lineno or node.lineno]
    is_none = isinstance(value, ast.Constant) and value.value is None
    return (not is_none and not _has_placeholder(value, text)
            and any(_TODO.search(line) for line in written))


def _parsed_or_none(text: str) -> ast.Module | None:
    """A table file's Python, or None when it isn't Python yet: its import's line says so."""
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


def _tables_imported(path: Path) -> set[str]:
    """The tables a table's file imports at its top, as `from tables.ops.jobs import jobs`
    does. An import inside write() stops no other file's import."""
    tree = _parsed_or_none(python_text(path))
    if tree is None:
        return set()
    imported = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            package, _, name = (node.module or "").partition(".")
            if package == TABLES and "." in name:
                imported.add(name)
    return imported


def _loop_lines(writes: list[project_lineage.NamedStatement],
                imports: dict[str, set[str]]) -> list[str]:
    """The lines naming a loop: among the tables' writes, or among `imports`, the tables each
    file that doesn't import takes from the others at its top. Each table in it is named with
    what of the loop it reads, then its file; [] when there is none. A table that reads itself
    is no loop."""
    loop = names_in_a_loop(writes) + tables_in_a_loop(imports)
    if not loop:
        return []
    reads = {**project_lineage.reads_of_each_table(writes),
             **{table: sorted(imported) for table, imported in imports.items()}}
    return [f"{project_lineage.what_loops(loop, reads)}. Change the write() of one of them, so "
            "it no longer reads the table it waits on, and take out its import of that table:",
            *[f"  {table_file_path(table)}" for table in loop]]


def _blank_lines(path: Path, relative: str) -> list[str]:
    """A line for each blank such as <LOCATION> left in quotes in the table's own settings, its
    Table(...) or SavedTable(...) call: the file imports, and create() would send the blank.
    Text elsewhere is yours: '<BR>' in a WHERE is no blank."""
    text = python_text(path)
    tree = _parsed_or_none(text)
    if tree is None:
        return []
    found = []
    for call in ast.walk(tree):
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id in ("Table", "SavedTable")):
            continue
        for part in ast.walk(call):
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                found += [(part.lineno, blank)
                          for blank in PLACEHOLDER_WORD.findall(part.value)]
    return [_blank_line(relative, number, blank) for number, blank in dict.fromkeys(found)]


def _blank_line(relative: str, number: int, blank: str) -> str:
    """What check() says of a blank left on line `number` of a file."""
    return (f"{relative}: line {number} still holds the blank {blank}. Write what it stands "
            "for in its place, then check again.")


def _blanks_in_code(text: str, template_blanks: set[str]) -> list[tuple[int, str]]:
    """Each blank left in a Building block's code, with its line: a bare one, such as
    job_runs.<NUMBER_COLUMN>, or one of `template_blanks`, those the Template holds, in a
    text. Another quoted word in brackets, such as "<BR>", is the user's, and so is every
    docstring and comment. The file may not be Python yet, so it is read token by token."""
    tokens: list[tokenize.TokenInfo] = []
    # What comes before the token Python can't read is still looked through.
    with contextlib.suppress(tokenize.TokenError, SyntaxError):
        for token in tokenize.generate_tokens(StringIO(text).readline):
            if token.type not in (tokenize.COMMENT, tokenize.NL):
                tokens.append(token)
    found = []
    starts_a_line = True
    for place, token in enumerate(tokens):
        follows_a_value = place > 0 and _ends_a_value(tokens[place - 1])
        is_docstring = starts_a_line and token.type == tokenize.STRING
        if token.type == tokenize.OP and token.string == "<":
            bare = _PLACEHOLDER.match(token.line, token.start[1])
            # After a value, as in a <B> c, it is a comparison.
            if bare is not None and not follows_a_value:
                found.append((token.start[0], bare.group()))
        elif token.type in _TEXT_TOKENS and not is_docstring:
            for blank in PLACEHOLDER_WORD.finditer(token.string):
                if blank.group() in template_blanks:
                    lines_above = token.string[:blank.start()].count("\n")
                    found.append((token.start[0] + lines_above, blank.group()))
        starts_a_line = token.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
    return list(dict.fromkeys(found))


def _ends_a_value(token: tokenize.TokenInfo) -> bool:
    """Whether a token can end a value, so a < after it compares."""
    if token.type == tokenize.NAME:
        return not iskeyword(token.string)
    return token.type in _VALUE_TOKENS or token.string in (")", "]", "}")


def _bad_value_lines(path: Path, relative: str) -> list[str]:
    """A line for each KIND or WRITE that holds none of the values it takes. One still open
    has its own line."""
    text = python_text(path)
    tree = _parsed_or_none(text)
    if tree is None:
        return []
    found = []
    for name, node, value in decision_lines(tree):
        if (name not in _VALUES_TAKEN or not isinstance(value, ast.Constant)
                or value.value in _VALUES_TAKEN[name] or _is_open(node, value, text)):
            continue
        takes = in_words([python_literal(taken) for taken in _VALUES_TAKEN[name]], "or")
        when_none = " None is for a rebuilt table." if None in _VALUES_TAKEN[name] else ""
        found.append(f"{relative}: its Decision line {name} can't be "
                     f"{python_literal(value.value)}. It takes {takes}.{when_none}")
    return found


def unanswered_tag_decisions(path: Path, tags: list[str]) -> list[str]:
    """The name of each Decision line in the table file at `path` that still holds None for a
    Script tag in `tags`, each tag as decision_tag spells it."""
    text = python_text(path)
    source_lines = text.splitlines()
    names = []
    for name, node, value in decision_lines(ast.parse(text)):
        line = source_lines[node.lineno - 1]
        unanswered = isinstance(value, ast.Constant) and value.value is None
        if unanswered and any(tag in line for tag in tags):
            names.append(name)
    return names


def tag_is_quoted_by_name(path: Path) -> dict[str, bool]:
    """Each Script tag the table file at `path` reads from TAGS, by its name: True where it
    stands inside quotes, as tag_text(TAGS["DAY"]) writes it, and False where it stands bare."""
    found = {}
    for node in ast.walk(ast.parse(python_text(path))):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id not in ("script_tag", "tag_text") or not node.args:
            continue
        read = node.args[0]
        if (isinstance(read, ast.Subscript) and isinstance(read.value, ast.Name)
                and read.value.id == "TAGS" and isinstance(read.slice, ast.Constant)):
            bare = node.func.id == "script_tag" or bool(node.keywords)
            found[str(read.slice.value)] = not bare
    return found


class _ChangedChoice(NamedTuple):
    """A Decision line about a Formula workbook edited since the workbook was converted."""

    relative: str
    decision: str
    code: str  # the value now on the line, as written there
    answer: object
    converted_with: str  # the value converted with, as Python
    workbook: str  # "" when no other choice can be converted
    # Each choice in the line's call by its keyword and keys, such as
    # ("sources", "ops.jobs"): "raw.jobs". The line's own is last.
    choices: dict[tuple[str, ...], object]

    @property
    def names_another_table(self) -> bool:
        """Whether converting with the answer writes under another table name."""
        return self.decision == "NAME" or "tables" in (
            self.answer, ast.literal_eval(self.converted_with))


def _changed_workbook_choices(path: Path, relative: str) -> list[_ChangedChoice]:
    """Each Decision about a Formula workbook in the table file at `path` that no longer says
    what the workbook was converted with."""
    text = python_text(path)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []  # The import's line names the error.
    source_lines = text.splitlines()
    changed = []
    for name, node, value in decision_lines(tree):
        line = source_lines[node.lineno - 1]
        converted_match = _CONVERTED_VALUE.search(line)
        if not _WORKBOOK_DECISION.fullmatch(name) or not (
                converted_match or ACCEPT_PROPOSAL in line):
            continue
        converted_with = converted_match[1] if converted_match else '"keep"'
        code = ast.get_source_segment(text, value) or ""
        answer = value.value if isinstance(value, ast.Constant) else code
        # For a filter, "keep" is a choice of its own. For the others it accepts what is there.
        accepted = answer == "keep" and not name.startswith("PIVOT_FILTER")
        if answer is None or accepted or answer == ast.literal_eval(converted_with):
            continue
        workbook, choices = _call_on_the_line(line)
        changed.append(_ChangedChoice(relative, name, code, answer, converted_with, workbook,
                                      choices))
    return changed


def _call_on_the_line(line: str) -> tuple[str, dict[tuple[str, ...], object]]:
    """The workbook and the choices of the convert_workbook call that ends a Decision line, or
    "" and none when it has no such call, or one edited into something else."""
    call_match = _CONVERT_AGAIN.search(line)
    if not call_match:
        return "", {}
    try:
        call = ast.parse(call_match[1], mode="eval").body
        workbook = ast.literal_eval(call.args[0])
        keywords = {each.arg: ast.literal_eval(each.value) for each in call.keywords}
    except (SyntaxError, ValueError, AttributeError, IndexError):
        return "", {}
    return workbook, _choices_by_keys(keywords)


def _choices_by_keys(answers: dict[str, object], outer_keys: tuple[str, ...] = ()
                     ) -> dict[tuple[str, ...], object]:
    """The choices in a call's nested dictionaries, each by all of its keys together."""
    choices = {}
    for key, value in answers.items():
        keys = (*outer_keys, key)
        if isinstance(value, dict):
            choices.update(_choices_by_keys(value, keys))
        else:
            choices[keys] = value
    return choices


def _changed_workbook_lines(changed: list[_ChangedChoice]) -> list[str]:
    """A line naming each changed Decision, with the call that converts its workbook again with
    every change made to it. Only converting again changes the rows."""
    lines = []
    for choice in changed:
        restore = f"{choice.converted_with} there again."
        fix = f"Write {restore}"
        if choice.workbook:
            of_the_workbook = [each for each in changed if each.workbook == choice.workbook]
            use = "To use it"
            if len(of_the_workbook) > 1:
                use = "To use it and each other change to this workbook's Decisions"
            fix = (f"{use}, run {_call_with_the_changes(choice, of_the_workbook)}"
                   f"{_then_the_files(choice, of_the_workbook)} To leave the rows as they are, "
                   f"write {restore}")
        lines.append(f"{choice.relative}: {choice.decision} = {choice.code} isn't what the "
                     f"workbook was converted with, {choice.converted_with}. Editing that line "
                     f"changes no rows. {fix}")
    return lines


def _call_with_the_changes(choice: _ChangedChoice,
                           of_the_workbook: list[_ChangedChoice]) -> str:
    """The convert_workbook call with every changed Decision of one workbook. Where two tables
    answer the same Decision differently, `choice` is the one it takes."""
    choices = {}
    for each in of_the_workbook:
        choices.update(each.choices)
    for each in [*of_the_workbook, choice]:
        choices[list(each.choices)[-1]] = each.answer
    keywords = {}
    for keys, value in choices.items():
        answers = keywords
        for key in keys[:-1]:
            answers = answers.setdefault(key, {})
        answers[keys[-1]] = value
    return f"onboarding.{convert_workbook_call(choice.workbook, keywords)}"


def _then_the_files(choice: _ChangedChoice, of_the_workbook: list[_ChangedChoice]) -> str:
    """What to do with the table's present files: a table under another name leaves them."""
    if any(each.names_another_table for each in of_the_workbook
           if each.relative == choice.relative):
        old = table_name_from_file(Path(choice.relative))
        return (". That writes new files under another table name, so then run "
                f"project.table({python_literal(old)}).remove() to move the old ones to "
                "admin/removed/.")
    return " and overwrite the .py and the .hql, with overwrite=OVERWRITE."


def convert_workbook_call(workbook: str, keywords: dict[str, object]) -> str:
    """The convert_workbook call for these keywords, leaving out each empty one."""
    arguments = [python_literal(workbook)]
    for keyword, value in keywords.items():
        if not value:
            continue
        if keyword == "database" and value == "default":
            continue
        arguments.append(f"{keyword}={_answers_literal(value)}")
    return f"convert_workbook({', '.join(arguments)})"


def _answers_literal(answers: object) -> str:
    """A keyword's value as Python, its text in double quotes inside a dictionary too."""
    if not isinstance(answers, dict):
        return python_literal(answers)
    items = [f"{python_literal(key)}: {_answers_literal(value)}"
             for key, value in answers.items()]
    return "{" + ", ".join(items) + "}"


def is_its_hive(hql: Path, table: Table | None) -> bool:
    """Whether the `.hql` file `hql` holds what the table's export() would write now, so only
    the times of the two files differ. Stand-ins take each Run value's place, so nothing is
    read from the warehouse. False for a table whose Hive doesn't build."""
    if not isinstance(table, saved_tables.SavedTable):
        return False
    with stand_ins(), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            text, _, _ = saved_tables.exported_hive(table)
        # What stops it has its own line.
        except Exception:  # noqa: BLE001
            return False
    return text == hql.read_text(encoding="utf-8")


def _not_imported_line(name: str, error: Exception) -> str:
    """What check() says of a table whose file doesn't import. One that asks the warehouse as
    it is imported, before connect(...), needs no change: `warehouse.py` says so first."""
    said = one_line_message(error).rstrip(".")
    fix = "Fix the file, then check again."
    if said.startswith("No connection"):
        fix = ("It asks the warehouse as it is imported, so the file needs no change: call "
               "connect(...), as admin/workbench.ipynb does, then check again.")
    return (f"{table_file_path(name)} doesn't import, so nothing in it was checked: "
            f"{type(error).__name__}: {said}. {fix}")


def _pasted_toolbox_lines(folder: Path) -> list[str]:
    """A line naming each file of the Toolbox folder pasted into the Project at `folder` that
    isn't as its download has it: one its version.txt doesn't list, one it lists that is
    missing, and one whose hash differs. None when there is no such folder, or its
    version.txt lists no files, as dev's doesn't."""
    if not (folder / checks.VERSION_FILE).is_file():
        return []
    fix = ("Delete the sqlglot_composer folder in your Project, then copy the whole folder in "
           "again from the download.")
    try:
        hashes = checks.read_version_file(str(folder), _PRODUCT, _TOOLBOX_FOLDER).hashes
    except ImportError:
        return [f"{_TOOLBOX_FOLDER}/{checks.VERSION_FILE} doesn't say which Toolbox it is. "
                f"{fix}"]
    if hashes is None:
        return []
    present = checks.file_paths_in(str(folder))
    found = [f"{_TOOLBOX_FOLDER}/{name} isn't one of the download's files. {fix}"
             for name in present if name not in hashes and name != checks.VERSION_FILE]
    for name, listed in hashes.items():
        # On disk, as `present` passes over a hidden file, such as the folder's .gitignore.
        if not (folder / name).is_file():
            found.append(f"{_TOOLBOX_FOLDER}/{name} is missing. {fix}")
        elif checks.git_hash((folder / name).read_bytes()) != listed:
            found.append(f"{_TOOLBOX_FOLDER}/{name} isn't as the download has it. {fix}")
    return found


# The calls a Scheduled run, a helper or a script written before 9 makes on this module. Last,
# as that file needs the names above.
from . import older_calls  # noqa: E402
from .older_calls import *  # noqa: E402, F403

__all__ = ["start", "upgrade", *older_calls.__all__]
