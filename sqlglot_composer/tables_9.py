"""Table and SavedTable: a table's own file, `tables/<db>/<table>.py`, and what it does.

A source table's file holds its `Table(...)`. A Saved table's file holds a `SavedTable(...)`,
its Decision lines (`KIND = ...`, `WRITE = ...`, the lines a Project action rewrites), then
its logic, the functions `create`, `preview` and `write`. Each file is imported plainly, as
`from tables.mart_dev.job_days import job_days`, so nothing reads a file's text and runs it.

Each table has methods for what it does. Any table reads what is there:
`latest_partition(query)` and `rows(query)`. A Saved table adds the methods on its logic:
`hive()`, `preview(query)`, `write(execute)`, `lineage()`, `export()` and `promote()`.

Import them as `from sqlglot_composer.tables_9 import SavedTable, Table`: this Table, not
sqlglot_composer's, is the one with these methods. Both names are working ones, and a later
version of the Toolbox renames them.
"""

from __future__ import annotations

import ast
import datetime
import importlib
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

import pandas as pd

from . import effective_logic, lineage_state, unchecked
from .core import kinds
from .core.clauses import FROM, SELECT, WHERE, Statement, statement
from .core.conditions import equals
from .core.refusals import refuse
from .core.run_values import latest_partition, stand_ins
from .core.shared import python_literal, split_table_name
from .core.tables import Column
from .core.tables import Table as TableReference
from .decisions import location_under
from .lineage import in_order, lineage_footer, scripts_commit, write_lineage
from .notebooks import read_cells_if_readable
from .project import NOT_RECORDED, PROD_BLOCKS_PACKAGE, one_line_message, writes_of
from .project_9 import Project, table_file_path
from .python_steps import PythonStep
from .running import (
    _HIVE_FILE_END, _steps_held, _steps_sent, _values_worked_out, hive_file_header,
    hive_to_show, hivevar_values_of_each, run_execute, run_query, settings_needed, show_hive,
    write_hivevars_file,
)
from .unchecked import UncheckedStatement, hive_settings


class Table(TableReference):
    """A table in its own file, `tables/<db>/<table>.py`: a Table reference that also reads
    what is in the table.

    It takes the same arguments as sqlglot_composer's Table(...) (see
    help(sqlglot_composer.Table)). Its columns are reached as `job_runs.status`, as today, and
    it adds two methods, each sending through your query:

    - `job_runs.latest_partition(query)`, the newest value of its first partition column, as
      the function latest_partition(job_runs.dt, query) gives it, such as
      datetime.date(2026, 9, 24);
    - `job_runs.rows(query)`, every column of the rows whose first partition column holds
      that newest value (for partitioned_by=["dt", "region"], the newest dt, every region),
      or of all its rows when it has no partition column, as run_query gives them.

    A column named as one of these methods, such as `rows`, is still reached as `t.rows`, a
    Column; the method is then reached through the class, with the table first:
    `Table.rows(t, query)`, or `SavedTable.rows(t, query)` for a Saved table. Called as
    `t.rows(query)`, it is refused, saying so.
    """

    def __getattribute__(self, attribute: str) -> Any:  # noqa: ANN401 - any attribute
        """A column named as one of the table's calls, such as `rows` or `logic`, before the
        call, so a table's columns are reached as `t.<name>` whatever their names."""
        if not attribute.startswith("_"):
            columns = object.__getattribute__(self, "__dict__").get("_columns", {})
            if attribute in columns:
                column = object.__getattribute__(self, "_column")(attribute)
                if callable(getattr(type(self), attribute, None)):
                    # Called, it says how to reach the call it hides.
                    column.__class__ = _ColumnNamedAsACall
                return column
        return super().__getattribute__(attribute)

    def latest_partition(self, query: Callable[[str], pd.DataFrame]
                         ) -> datetime.date | int | str:
        """The newest value of the table's first partition column, from the warehouse's
        SHOW PARTITIONS, sent through your query; see help(latest_partition)."""
        return latest_partition(self._first_partition_column(), query)

    def rows(self, query: Callable[[str], pd.DataFrame]) -> pd.DataFrame:
        """Every column of the table's rows in its newest Partition, or all its rows when it
        has no partition column, read through your query."""
        every_column = [self._column(name) for name in self._columns]
        if not self._partitioned_by:
            return run_query(statement(SELECT(*every_column), FROM(self)), query)
        newest = Table.latest_partition(self, query)
        if isinstance(newest, datetime.date):
            newest = newest.isoformat()
        return run_query(statement(SELECT(*every_column), FROM(self),
                                   WHERE(equals(self._first_partition_column(), newest))),
                         query)

    def _first_partition_column(self) -> Column:
        """The table's first partition column, whose newest value picks its newest Partition;
        refused for a table with none."""
        if not self._partitioned_by:
            refuse(
                what=f"{self._name} has no partition column, so it has no newest Partition.",
                why="latest_partition reads the values of a table's first partition column, "
                "its partitioned_by=[...].",
                fix=f"Read all its rows with {self._alias}.rows(query) instead.",
                error=ValueError,
            )
        return self._column(self._partitioned_by[0])


class _ColumnNamedAsACall(Column):
    """A column named as one of its table's calls, such as `rows`: a Column, refused with a
    fix when it is called as the call it hides."""

    def __call__(self, *arguments: object, **keywords: object) -> NoReturn:
        """Refused: the table's call of this name is reached through its class."""
        table = self._table
        alias, call = table._alias, self._name
        refuse(
            what=f"{alias}.{call} is {alias}'s column `{call}`, not its method {call}(...), "
            "so it can't be called.",
            why="A column named as one of a table's calls is reached as t.<name>, as every "
            "column is, so the call is reached through the table's class.",
            fix=f"Call {type(table).__name__}.{call}({alias}, ...) in its place: {alias} "
            f"first, then what {call}(...) takes.",
            error=TypeError,
        )


class SavedTable(Table):
    """A Saved table: a Table whose own file holds the logic that writes it.

    Write it in the table's file, `tables/<db>/<table>.py`, with the same arguments as
    Table(...), then its Decision lines, then `create`, `preview` and `write` below it. The
    whole of `tables/mart_dev/job_days.py`, reading the source table `tables/ops/job_events.py`:

        '''mart_dev.job_days - one row per job and day: its events and minutes.'''
        from sqlglot_composer import (
            AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Statement, count_rows,
            create_table, equals, statement, sum_of,
        )
        from sqlglot_composer.tables_9 import SavedTable
        from tables.ops.job_events import job_events

        job_days = SavedTable(
            "mart_dev.job_days",
            columns={"job_id": "bigint", "events": "bigint", "minutes": "bigint",
                     "dt": "string"},
            partitioned_by=["dt"],
            key=["job_id", "dt"],
            location="/data/your_team/mart_dev.db/job_days",
        )

        KIND = "rebuilt"
        WRITE = None

        DAY = "2026-09-24"


        def create() -> Statement:
            return create_table(job_days, may_exist=True)


        def preview() -> Statement:
            return statement(
                SELECT(job_events.job_id, AS(count_rows(), "events"),
                       AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
                FROM(job_events),
                WHERE(equals(job_events.dt, DAY)),
                GROUP_BY(job_events.job_id, job_events.dt),
            )


        def write() -> Statement:
            return statement(
                INSERT_OVERWRITE(job_days),
                SELECT(job_events.job_id, AS(count_rows(), "events"),
                       AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
                FROM(job_events),
                WHERE(equals(job_events.dt, DAY)),
                GROUP_BY(job_events.job_id, job_events.dt),
            )

    `write` may give one Statement or a list of them, sent in that order. `create` may be
    left out: hive() and export() then start at the first write. Then, from a notebook in
    the Project's folder:

    - `job_days.hive()` prints the Hive of create() and each write, as
      show_hive([create(), *write()]) does, and returns it;
    - `job_days.preview(query)` gives the rows preview() reads, as run_query does;
    - `job_days.write(execute)` sends each write through your execute, the Session setting
      "dynamic_partitions" first when a write fills Partitions from its rows;
    - `job_days.lineage()` draws where each column comes from, into tables/mart_dev/lineage/,
      and returns the paths of the HTML page and its Markdown twin, HTML first;
    - `job_days.export()` writes the Hive of each step into job_days.hql beside job_days.py,
      and records the Project's Lineage state in admin/lineage/lineage_state.csv;
    - `job_days.promote()` copies tables/mart_dev/job_days.py to tables/mart_prod/job_days.py,
      with your Prod Database's name written in place of your Dev one's, and says, for each
      Scheduled run that imports the dev file, the import line to change.

    The method `job_days.write(execute)` sends to the warehouse; the file's `write()`, which
    `job_days.logic.write()` calls, only gives its steps, and `job_days.hive()` shows
    their Hive.

    `to_hive(job_days.logic.write())` gives the write's Hive:

        INSERT OVERWRITE TABLE mart_dev.job_days PARTITION(dt)
        SELECT
          job_events.job_id,
          COUNT(*) AS events,
          SUM(job_events.minutes) AS minutes,
          job_events.dt
        FROM ops.job_events AS job_events
        WHERE
          job_events.dt = '2026-09-24'
        GROUP BY
          job_events.job_id,
          job_events.dt

    `job_days.logic.write` is that file's `write`, looked up by its name each time you ask: a
    `write` the file defines after `SavedTable(...)` is found, and if the file later sets
    `write = another_function`, that is the one you get.

    SavedTable(...) takes `create`, `preview` and `write` from the file whose code calls it,
    so you write nothing more than a Table(...) would take. Call it in the table's own file:
    called from a function another file defines, it would take that other file's `create`,
    `preview` and `write`.

    A column named as one of these methods, or `logic`, is still reached as `t.<name>`, a
    Column; a method it hides is then reached through the class, with the table first, as
    `SavedTable.hive(t)`.
    """

    def __init__(self, name: str, columns: dict[str, str | None], **arguments: Any) -> None:
        """Takes Table(...)'s arguments: `name`, `columns`, and its keywords, such as
        `partitioned_by`, `key` and `location`; see help(Table)."""
        super().__init__(name, columns, **arguments)
        # The file that wrote SavedTable(...) is the one calling this: its names are where its
        # logic is found. B1 lays the file out with no more than Table's arguments, so the
        # file isn't passed in.
        self._logic = Logic(name, sys._getframe(1).f_globals)

    @property
    def logic(self) -> Logic:
        """The table's `create`, `preview` and `write`, from its own file."""
        return self._logic

    def hive(self) -> str:
        """Print the Hive of create(), when the file has one, and of each write, as
        show_hive([create(), *write()]) prints it, and return that same text too: end a
        notebook cell with `job_days.hive();` to see it once.

        Each step is headed by its number alone, as "-- 2 of 3"; the .hql export() writes also
        names it, as "-- 2 of 3: write()[0]". A write that fills Partitions from its rows shows
        the Session setting "dynamic_partitions" in its own step, so the Hive can be run step
        by step; write(execute) sends it once, before the first write."""
        steps = [self._logic.create()] if hasattr(self._logic, "create") else []
        # No variable here holds a Statement, so show_hive heads each by its number alone, as
        # the Table notebook's show_hive([create(), write()]) did.
        return show_hive([*steps, *self._writes("hive()")])

    def preview(self, query: Callable[[str], pd.DataFrame]) -> pd.DataFrame:
        """The rows the file's preview() reads, through your query, as run_query gives them."""
        return run_query(self._logic.preview(), query)

    def write(self, execute: Callable[[str], None]) -> None:
        """Send each write the file's write() gives through your execute, in order: first the
        Session setting "dynamic_partitions", once, when a write fills Partitions from its
        rows. A Python step is not sent: it saves its rows with your own Python, which you
        run yourself."""
        writes = self._writes("write(execute)")
        if any(kinds.kind(each) == kinds.WRITE and settings_needed(each) for each in writes):
            run_execute(hive_settings("dynamic_partitions"), execute)
        for each in writes:
            if kinds.kind(each) != kinds.PYTHON:
                run_execute(each, execute)

    def lineage(self) -> tuple[Path, Path]:
        """Draw where each column the file's write() saves comes from, as an HTML page and a
        Markdown twin, into the lineage/ folder beside the table's file, named by the time
        and the table, such as tables/mart_dev/lineage/20260925-143000-job_days.html: the
        two paths, HTML first."""
        writes = self._writes("lineage()")
        file = self._logic.file_path()
        when = unchecked.now()
        html_path = (file.parent / "lineage"
                     / f"{when.strftime(unchecked.TIME_IN_A_NAME)}-{file.stem}.html")
        made_by = f"{file.stem}.lineage()"
        footer = lineage_footer(when, scripts_commit(file.parent), [], made_by=made_by)
        named = list(zip(writes, _write_names(len(writes))))
        return write_lineage(in_order(named), self._name, html_path, footer,
                             [[] for _ in writes], made_by=made_by)

    def export(self) -> None:
        """Write the Hive of each step of the table's logic into <table>.hql beside its file,
        then record the Project's Lineage state, printing what each did.

        The steps are those export_hive() writes from a Table notebook, in the order they are
        sent: create(), then each write, each headed by its number and its step. The file
        starts with lines saying it is generated: edit the table's .py, not it. When a step
        holds a Hivevar, a `${hivevar:NAME}` the warehouse fills in each run, its value goes
        in <table>.hivevars beside it. Exported again with nothing changed, the file is the
        same text and the Lineage state says so.

        The state is recorded from every table file the notebook has imported, so import each
        of the Project's table files before export(): a file not imported is listed as not
        recorded, and its rows from the last recording stay as they were."""
        file = self._logic.file_path()
        steps = _steps_sent(self._name, self._logic)
        path = file.with_suffix(_HIVE_FILE_END)
        # Worked out first: a NAME given two values is refused before any file is written.
        hivevar_values = hivevar_values_of_each([sent for _, _, sent in steps], "export()")
        steps_in_words = _steps_held(steps)
        header = (f"The Hive of {self._name}, generated by export() from {file.name}, beside "
                  "this file. Edit the logic there, not this file: each export() writes it "
                  f"again. It holds {steps_in_words}.")
        pieces_of_the_file = [hive_file_header(header)]
        for position, (_, heading, sent) in enumerate(steps, start=1):
            pieces_of_the_file.append(f"-- {position} of {len(steps)}: {heading}\n"
                                      f"{hive_to_show(sent, None, with_hivevars=False)}")
        # \n line endings on every computer, so a file written again matches the one committed.
        path.write_text("\n\n".join(pieces_of_the_file) + "\n", encoding="utf-8", newline="\n")
        hivevars_note = (f"{_values_worked_out(path)} {path.name} is never run whole: pass "
                         "each line below to Hive when your scheduler runs its write() steps.")
        lines_printed = [
            f"Wrote {path.name} beside {file.name}, the Hive of {steps_in_words}.",
            *write_hivevars_file(path, hivevar_values, "export()", use=hivevars_note,
                                 said="for your scheduler to pass to Hive."),
        ]
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        recorded_by = f"tables/{file.parent.name}/{file.name} export()"
        print("\n".join([*lines_printed,
                         *_record_the_tables_lineage_state(root, recorded_by)]))

    def promote(self) -> None:
        """Copy tables/mart_dev/job_days.py to tables/mart_prod/job_days.py, as prod's copy.

        admin/databases.py gives the two Databases. promote() then records the Project's
        Lineage state and prints what it did.

        The prod copy is the dev file with each name of the Dev Database, such as mart_dev,
        written as the Prod one's, such as mart_prod, and DEV's "location_root" as PROD's. So
        the prod copy writes mart_prod.job_days, and where the dev file reads another dev
        table, such as mart_dev.job_events, the prod copy reads mart_prod.job_events: promote
        each of those tables first. A location= outside DEV's location_root is placed under
        PROD's, as <PROD's location_root>/mart_prod.db/job_days. Each Building block the file
        imports, and each one that block imports, gets a prod copy in building_blocks/prod/,
        and the prod copies import those in place of the dev blocks. The dev files are kept as
        they were, and a prod copy promoted before is written over.

        A Scheduled run that imports the dev file still writes the dev table: promote() names
        each one and the import line to change in it, and edits none."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        project = Project(root)
        dev, prod = project.dev, project.prod
        _check_promoted_from_dev(self._name, dev, prod)
        short = split_table_name(self._name)[1]
        prod_name = f"{prod['database']}.{short}"
        prod_location = None
        if (self._location is not None and prod.get("location_root")
                and not _is_under(self._location, dev)):
            prod_location = location_under(prod["location_root"], prod_name)
        copies = {root / table_file_path(prod_name):
                  _prod_copy_text(file, dev, prod, self._location, prod_location)}
        blocks = root / effective_logic.BLOCKS
        for block in _blocks_read(root, file):
            copies[blocks / PROD_BLOCKS_PACKAGE / block.relative_to(blocks)] = (
                _prod_copy_text(block, dev, prod, None, None))
        for path, text in copies.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            # Bytes, so the copy keeps the dev file's line endings.
            path.write_bytes(text.encode("utf-8"))
        lines_printed = [f"Wrote {path.relative_to(root).as_posix()}." for path in copies]
        lines_printed += _scheduled_runs_to_change(root, self._name, prod_name)
        print("\n".join([*lines_printed,
                         *_record_the_prod_copys_lineage_state(project, prod_name, copies)]))

    def _writes(self, call: str) -> list[Statement | UncheckedStatement | PythonStep]:
        """What the file's write() gives, as a list, each one checked as run_tables checks
        it."""
        return writes_of(self._name, self._logic, call)


def _write_names(count: int) -> list[str]:
    """Each write's name in a lineage, as export_hive() heads it: write(), or write()[0] and
    on, for several."""
    if count == 1:
        return ["write()"]
    return [f"write()[{index}]" for index in range(count)]


def _record_the_tables_lineage_state(root: Path, recorded_by: str) -> list[str]:
    """Record the Lineage state of the Project at `root`, from its table files, as
    `recorded_by`: the lines the recording gives. A recording that fails never fails what
    called it: it gives one line saying so."""
    try:
        return lineage_state.record(root, _tables_logic(root), recorded_by)
    # Whatever stops the recording, the export is done, and stays done.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. Export "
                "the table again once it is fixed."]


def _check_promoted_from_dev(name: str, dev: dict[str, str], prod: dict[str, str]) -> None:
    """Refuse to promote the table `name` unless it is in the Dev Database and the Prod one is
    filled in, before any file is written."""
    database = split_table_name(name)[0]
    dev_database = dev.get("database", "<DEV_DATABASE>")
    prod_database = prod.get("database", "<PROD_DATABASE>")
    if database != dev_database:
        refuse(what=f"{name} is not in your Dev Database, {dev_database}, so promote() can't "
               "copy it.",
               why="promote() copies a table from your Dev Database to your Prod one, as "
               "admin/databases.py's DEV and PROD give them.",
               fix=f"Promote a table of {dev_database}, or, if {database} is your Dev "
               "Database, write it as DEV's \"database\" in admin/databases.py.",
               error=ValueError)
    if prod_database.startswith("<") or prod_database == dev_database:
        refuse(what=f"admin/databases.py's PROD gives the Database {prod_database}, which "
               "is not filled in or is your Dev Database.",
               why="promote() writes the table's prod copy in your Prod Database's folder, "
               "which can't be your Dev Database's.",
               fix="Write your Prod Database's name as PROD's \"database\" in "
               "admin/databases.py, then promote() again.",
               error=ValueError)


def _is_under(location: str, settings: dict[str, str]) -> bool:
    """Whether `location` is in the folder a Database's settings give as its "location_root"."""
    location_root = settings.get("location_root", "").rstrip("/")
    return bool(location_root) and location.startswith(f"{location_root}/")


def _prod_copy_text(file: Path, dev: dict[str, str], prod: dict[str, str],
                    location: str | None, prod_location: str | None) -> str:
    """The text of `file`'s prod copy: its `location`, when `prod_location` is given, written as
    that; each name of the Dev Database as the Prod one's, DEV's location_root as PROD's; and
    each Building block it imports as its prod copy, building_blocks.prod.<name>."""
    text = file.read_bytes().decode("utf-8")
    if location is not None and prod_location is not None:
        # The file may quote the location in either kind of quote.
        for quote in ('"', "'"):
            text = text.replace(f"{quote}{location}{quote}", python_literal(prod_location))
    dev_root = dev.get("location_root", "").rstrip("/")
    prod_root = prod.get("location_root", "").rstrip("/")
    if dev_root and prod_root:
        text = re.sub(rf"{re.escape(dev_root)}(?=[/\"'])", prod_root, text)
    text = re.sub(rf"\b{re.escape(dev['database'])}\b", prod["database"], text)
    return re.sub(rf"\b{effective_logic.BLOCKS}\.(?!{PROD_BLOCKS_PACKAGE}\.)(\w+)",
                  rf"{effective_logic.BLOCKS}.{PROD_BLOCKS_PACKAGE}.\1", text)


def _blocks_read(root: Path, file: Path) -> list[Path]:
    """Each Building block file `file` imports, and each one that block imports, in the order
    found: the dev files below building_blocks/, not their prod copies."""
    found: list[Path] = []
    to_read = [file]
    while to_read:
        source_text = to_read.pop(0).read_text(encoding="utf-8")
        for module in _modules_imported(source_text):
            parts = module.split(".")
            path = root.joinpath(*parts[:-1], f"{parts[-1]}.py")
            if (parts[0] == effective_logic.BLOCKS and parts[1:2] != [PROD_BLOCKS_PACKAGE]
                    and path.is_file() and path not in found):
                found.append(path)
                to_read.append(path)
    return found


def _modules_imported(text: str) -> list[str]:
    """Each module a Python file imports from, or imports, by its dotted name: from a.b import c
    gives a.b, and a.b.c too, since c may be a module; whether it is, its caller looks."""
    found = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
            found += [f"{node.module}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
    return found


def _scheduled_runs_to_change(root: Path, dev_name: str, prod_name: str) -> list[str]:
    """For each Scheduled run's notebook, scheduled_runs/<name>/<name>.ipynb, that imports the
    table `dev_name`'s file, its path and each import line to change, with the line that
    imports `prod_name`'s file in its place."""
    dev_module = f"tables.{dev_name}"
    importing = re.compile(rf"^\s*(from|import)\s+{re.escape(dev_module)}\b")
    found = []
    for notebook in sorted((root / "scheduled_runs").glob("*/*.ipynb")):
        code = [text for kind, text in read_cells_if_readable(notebook) or [] if kind == "code"]
        for line in "\n".join(code).splitlines():
            if importing.match(line):
                prod_line = line.strip().replace(dev_module, f"tables.{prod_name}", 1)
                found.append(f"{notebook.relative_to(root).as_posix()} still writes "
                             f"{dev_name}: change its line\n    {line.strip()}\nto\n"
                             f"    {prod_line}")
    if not found:
        found.append(f"No Scheduled run imports tables/{dev_name.replace('.', '/')}.py.")
    return found


def _record_the_prod_copys_lineage_state(project: Project, prod_name: str,
                                         copies: dict[Path, str]) -> list[str]:
    """Import the prod copy `prod_name` as written now, then record the Lineage state of the
    Project from its table files: the lines the recording gives. Whatever stops it never stops
    promote(), which is done: it gives one line saying so."""
    written = {path.resolve() for path in copies}
    for module in [name for name in sys.modules if _module_file(name) in written]:
        del sys.modules[module]
    # Python keeps what it found in each folder: a new folder, such as tables/mart_prod/,
    # is found only once it looks again.
    importlib.invalidate_caches()
    try:
        project.table(prod_name)
    # Whatever stops the prod copy's import, its files are written, and stay written.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. If it "
                "names a prod table not there yet, promote that table's dev file first, then "
                "this one again."]
    database, short = split_table_name(prod_name)
    return _record_the_tables_lineage_state(project.root,
                                            f"tables/{database}/{short}.py promote()")


def _module_file(name: str) -> Path | None:
    """The file the imported module `name` was read from, or None for one with no file."""
    file = getattr(sys.modules.get(name), "__file__", None)
    if file is None:
        return None
    return Path(file).resolve()


def _tables_logic(root: Path) -> effective_logic.ProjectLogic:
    """Every recorded column of the Project at `root`, from each table file in its tables/
    the notebook has imported: each Saved table's writes, and each source table's columns
    where every chain ends. A file not imported, or a write() refused, is in `not_built` with
    why, and its rows from before stand. Toolbox-9-build ticket 18 moves the Lineage state
    onto tables/ whole."""
    columns: dict[tuple[str, str], effective_logic.ColumnLogic] = {}
    tables, not_built = _imported_tables(root)
    references = {table._name: dict(table._columns) for table in tables
                  if not isinstance(table, SavedTable)}
    written: set[str] = set()
    with stand_ins():
        for table in [each for each in tables if isinstance(each, SavedTable)]:
            try:
                writes = table._writes("export()")
            # Whatever stops a table's write(), the rest of the Project is still recorded.
            except Exception as error:  # noqa: BLE001
                not_built[table._name] = one_line_message(error)
                continue
            for each in writes:
                written.update(effective_logic._tables_written(each))
                effective_logic._add_columns(
                    columns, effective_logic._written_columns(each, references))
    for name, table_columns in references.items():
        if name not in written:
            effective_logic._add_columns(
                columns, effective_logic._reference_columns(name, table_columns))
    return effective_logic.ProjectLogic(effective_logic._with_effective_hashes(columns),
                                        not_built)


def _imported_tables(root: Path) -> tuple[list[Table], dict[str, str]]:
    """Each Table in the files of the Project's tables/<db>/ that Python has imported, and
    each file it hasn't, by <db>.<table>, with why. Nothing is imported here: the notebook's
    own imports, and each file's imports of what it reads, load them."""
    folder = (root / "tables").resolve()
    found: dict[int, Table] = {}
    imported: set[Path] = set()
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if file is None or Path(file).resolve().parent.parent != folder:
            continue
        imported.add(Path(file).resolve())
        for value in vars(module).values():
            if isinstance(value, Table):
                found[id(value)] = value
    not_imported = {f"{path.parent.name}.{path.stem}": "its file isn't imported where "
                    "export() ran, so it isn't read: import it there and export() again"
                    for path in sorted(folder.glob("*/*.py"))
                    if path.resolve() not in imported and path.name != "__init__.py"}
    return list(found.values()), not_imported


class Logic:
    """A Saved table's `create`, `preview` and `write`, read from its own file when asked.

    You don't build one: reach it as a Saved table's `.logic`, as `job_days.logic.write`."""

    def __init__(self, table_name: str, file_names: dict[str, Any]) -> None:
        self._table_name = table_name
        self._file_names = file_names

    @property
    def create(self) -> Callable[[], Statement]:
        """The file's `create`, the Statement that creates the table."""
        return self._function("create")

    @property
    def preview(self) -> Callable[[], Statement]:
        """The file's `preview`, the Statement that reads what `write` would write."""
        return self._function("preview")

    @property
    def write(self) -> Callable[[], Statement | UncheckedStatement | PythonStep
                                   | list[Statement | UncheckedStatement | PythonStep]]:
        """The file's `write`, the Statement that writes the table, or a list of them, each a
        Statement, an Unchecked statement or a Python step."""
        return self._function("write")

    def file_path(self) -> Path:
        """The table's own file, the one that called SavedTable(...)."""
        return Path(self._file_names["__file__"]).resolve()

    def _function(self, name: str) -> Callable[[], Any]:
        """The file's function `name`, giving whatever the file's code gives; refused when the
        file has none."""
        found: Callable[[], Any] | None = self._file_names.get(name)
        if not callable(found):
            refuse(
                what=f"{self._table_name}'s file, {self._file_path()}, has no function {name}.",
                why=f"SavedTable takes create, preview and write from its own file, so "
                f"logic.{name} needs a function {name} there.",
                fix=f"In {self._file_path()}, define `def {name}() -> Statement:`, or point "
                f"the name at a function the file has, as `{name} = your_function`.",
                error=AttributeError,
            )
        return found

    def _file_path(self) -> str:
        """The table's file, `tables/<db>/<table>.py`, from its name; with no Database in
        the name, the words "its file"."""
        database, _, table = self._table_name.rpartition(".")
        return f"tables/{database}/{table}.py" if database else "its file"
