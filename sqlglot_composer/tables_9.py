"""Table and SavedTable: a table's own file, `tables/<db>/<table>.py`, and what it does.

A source table's file holds its `Table(...)`. A Saved table's file holds a `SavedTable(...)`,
its Decision lines (`KIND = ...`, `WRITE = ...`, the lines a Project action rewrites), then
its logic, the functions `create`, `preview` and `write`. Each file is imported plainly, as
`from tables.mart_dev.job_days import job_days`, so nothing reads a file's text and runs it.

Each table has methods for what it does. Any table reads what is there:
`latest_partition(query)` and `rows(query)`. A Saved table adds the methods on its logic:
`hive()`, `preview(query)`, `write(execute)`, `lineage()`, `export()` and `promote()`; and
the methods that change or remove the table itself: `change(execute, ...)` and `remove()`.

Import them as `from sqlglot_composer.tables_9 import SavedTable, Table`: this Table, not
sqlglot_composer's, is the one with these methods. Both names are working ones, and a later
version of the Toolbox renames them.
"""

from __future__ import annotations

import ast
import contextlib
import copy
import datetime
import functools
import importlib.util
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any, NamedTuple, NoReturn

import pandas as pd

from . import admin, checks, project_log, unchecked
from .core import kinds
from .core.clauses import FROM, SELECT, WHERE, Statement, statement
from .core.conditions import Condition, equals
from .core.refusals import refuse
from .core.run_values import HIVEVAR_IN_HIVE, Hivevar, latest_partition
from .core.shared import (
    counted, escaped_literal, in_words, items_of, python_literal, split_table_name,
)
from .core.tables import PURGE, Column, python_text
from .core.tables import Table as TableReference
from .core.writing import tag_value_problem
from .lineage import record_lineage_state
from .lineage.graph import in_order, lineage_footer, scripts_commit, write_lineage
from .notebooks import read_cells_if_readable
from . import project_9
from .project_files import TABLE_FILE_ENDS, new_archive_path, put_back_if_refused
from .python_steps import PythonStep
from .running import (
    _HIVE_FILE_END, _steps_held, _steps_sent, _values_worked_out, hive_file_header,
    hive_to_show, hivevar_values, hivevar_values_of_each, run_execute, run_query,
    settings_needed, show_hive, to_hive, write_hivevars_file,
)
from .unchecked import SessionSettings, UncheckedStatement, hive_settings
from .decision_types import location_under
from .onboarding_comparison import answered_tags, hivevars_set_by
from .project_making import PROD_BLOCKS_PACKAGE
from .project_shared import NOT_RECORDED, one_line_message, table_name_from_file
from .table_files import column_constants
from .table_logic import writes_of


# A prod copy in the log's line of the promote() or change() that wrote it, as _with_git_hash
# gives it, such as tables/mart_prod/job_days.py (git hash 0123456789ab): what it held then.
_PROD_COPY_LOGGED = re.compile(r"(\S+\.py) \(git hash ([0-9a-f]{12})\)")
# A file in the log's line of a project.change_column() that edited it, which gives no hash.
_COLUMN_CHANGE_LOGGED = re.compile(r"change_column: edited (\S+\.py)")
PENDING_COLUMN = "<fill in COLUMNS>"


def needs_columns(table: SavedTable) -> bool:
    """Whether convert had no columns for this file and only its preview can be built."""
    return table._columns == {PENDING_COLUMN: None}


def check_columns(table: SavedTable) -> None:
    """Stop a converted table with no known columns before its create or write."""
    if needs_columns(table):
        refuse(what=f"{table._name} still needs its columns before you create or write it.",
               why="The Unchecked statement gave no column list for this table.",
               fix=f"In {table._logic.file_path().name}, fill in COLUMNS and check the Hive. "
               "Start a fresh session before you run it.", error=ValueError)


def script_tag_function(function: Callable[[], object]) -> Callable[[], object]:
    """In a table file's Decision line, run_value(period_end) keeps the function itself.
    script_tag and tag_text call it when they build each Statement, on its Run day."""
    return function


def script_tag_answers(answers: dict[str, str | Callable[[], object] | Hivevar | None]
                       ) -> dict[str, str | Callable[[], object] | Hivevar]:
    """Keep each unanswered Script tag visible in the Hive until its Decision is made."""
    return {name: f'<PARM="{name}"/>' if value is None else value
            for name, value in answers.items()}


def text_answer_problem(value: str, quoted: bool) -> str | None:
    """Why a tag's answer given as text can't be written where the tag stood, or None when it
    can."""
    if not value.strip():
        return "is given empty text: give the Hive the program put where the tag stood"
    if not quoted:
        return _bare_answer_problem(value)
    return _quoted_answer_problem(value)


def _quoted_answer_problem(value: str) -> str | None:
    """Why a quoted tag's answer, text not empty, can't stand where the tag stood, or None when
    it can: it has no quotes of its own."""
    if len(value) > 1 and value.startswith("'") and value.endswith("'"):
        return (f"stands inside quotes already, so its answer has none of its own: "
                f"write {escaped_literal(value[1:-1])}, without the single quotes")
    return None


def _bare_answer_problem(value: str) -> str | None:
    """Why a bare tag's answer, text not empty, can't stand where the tag stood, or None when
    it can, as writing.tag_value_problem says."""
    problem = tag_value_problem(value)
    if problem is None:
        return None
    return f"stands bare, so {problem}"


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
    - `job_days.create(execute)` sends create() through your execute, to make the table in
      the warehouse before its first write;
    - `job_days.write(execute)` sends each write through your execute, the Session setting
      "dynamic_partitions" first when a write fills Partitions from its rows;
    - `job_days.lineage()` draws where each column comes from, into tables/mart_dev/lineage/,
      and returns the paths of the HTML page and its Markdown twin, HTML first;
    - `job_days.export()` writes the Hive of each step into job_days.hql beside job_days.py,
      and records the Project's Lineage state in admin/lineage/lineage_state.csv;
    - `job_days.promote()` copies tables/mart_dev/job_days.py to tables/mart_prod/job_days.py,
      with your Prod Database's name written in place of your Dev one's, and says, for each
      Scheduled run that imports the dev file, the import line to change;
    - `job_days.change(execute, add_columns={"fails": "bigint"})` changes the table in the
      warehouse and its columns in its file; it also takes rename=, retype=, add_partitions=
      and drop_table=True;
    - `job_days.remove()` moves the table's files into admin/removed/, deleting nothing.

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
        """Print the Hive of create() and session_settings() when the file has them, then
        each write, as show_hive prints them, and return that same text too. End a
        notebook cell with `job_days.hive();` to see it once.

        Each step is headed by its number alone, as "-- 2 of 3"; the .hql export() writes also
        names it, as "-- 2 of 3: write()[0]". A write that fills Partitions from its rows shows
        the Session setting "dynamic_partitions" in its own step, so the Hive can be run step
        by step; write(execute) sends it once, before the first write."""
        steps = [self._logic.create()] if hasattr(self._logic, "create") else []
        # No variable here holds a Statement, so show_hive heads each by its number alone, as
        # the Table notebook's show_hive([create(), write()]) did.
        settings = self._logic.session_settings
        if settings is not None:
            steps.append(settings())
        return show_hive([*steps, *self._writes("hive()")])

    def preview(self, query: Callable[[str], pd.DataFrame]) -> pd.DataFrame:
        """The rows the file's preview() reads, through your query, as run_query gives them. A
        Script tag's answer that would match no row, or a Hivevar nothing sets, stops it before
        anything is sent. A Script tag you have yet to answer doesn't stop it: the tag, such as
        <PARM="DAY"/>, is sent as the text it is."""
        self._logic.check_answers()
        read = self._logic.preview()
        settings = self._logic.session_settings
        self._logic.check_hivevars_set([read], settings() if settings is not None else None)
        sent = project_log.logged_sends(self._logic.file_path(), self._name, query)
        return run_query(read, sent)

    def create(self, execute: Callable[[str], None]) -> None:
        """Make the table in the warehouse, before its first write, then say what to run next.

            job_days.create(execute)

        This method sends to the warehouse; the file's own create() only gives the Statement
        it sends, such as create_table(job_days, may_exist=True).

        create_table(..., may_exist=True) gives CREATE EXTERNAL TABLE IF NOT EXISTS, so a table
        already there keeps its rows and columns as they are. create(execute) adds the send and
        the action to admin/log.csv and records the Project's Lineage state.

        It refuses a table of any Database but the Dev and Prod ones in admin/databases.py,
        one whose create() doesn't give CREATE EXTERNAL TABLE, and one with a Script tag still
        to answer, sending nothing."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        _check_dev_or_prod(self._name, project_9.Project(root))
        check_columns(self)
        self._logic.check_tags_answered()
        made = self._logic.create()
        self._logic.check_hivevars_set([made], None)
        _check_makes_the_external_table(self._name, shown, made)
        run_execute(made, project_log.logged_sends(file, self._name, execute))
        _log_action(root, "create", self._name, f"sent create() of {shown}")
        print("\n".join([
            f"Sent create() of {shown}. If {self._name} was there already, it is as it was.",
            "Next, check the table's rows with its preview(query), then save them with its "
            "write(execute).",
            *record_the_tables_lineage_state(root, f"{shown} create(execute)")]))

    def write(self, execute: Callable[[str], None]) -> None:
        """Send the file's session_settings() when it has them, then each write through
        your execute in order. Send "dynamic_partitions" once before a write that fills
        Partitions from its rows. Run any Python step yourself to save its rows. A Script tag
        still to answer stops it before anything is sent."""
        writes = self._writes("write(execute)")
        settings = self._logic.session_settings
        self._send_writes(writes, settings() if settings is not None else None, execute)

    def _send_writes(self, writes: list[Statement | UncheckedStatement | PythonStep],
                     settings: SessionSettings | None, execute: Callable[[str], None]) -> None:
        """Send exactly the writes built and checked for this table and Run day."""
        self._logic.check_tags_answered()
        self._logic.check_hivevars_set(writes, settings)
        execute = project_log.logged_sends(self._logic.file_path(), self._name, execute)
        if settings is not None:
            run_execute(settings, execute)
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

        The steps are create(), session_settings() if the file gives it, and each write,
        in order. Each step starts with its number and name. The file
        starts with lines saying it is generated: edit the table's .py, not it. When a step
        holds a Hivevar, a `${hivevar:NAME}` the warehouse fills in each run, its value goes
        in <table>.hivevars beside it. Exported again with nothing changed, the file is the
        same text and the Lineage state says so.

        The state is recorded from every table file of the Project, each read as it is on
        disk now, whether the notebook has imported it or not: a file that doesn't import is
        listed as not recorded, and its rows from the last recording stay as they were."""
        file = self._logic.file_path()
        path = file.with_suffix(_HIVE_FILE_END)
        text, hivevar_values, steps_in_words = exported_hive(self)
        # \n line endings on every computer, so a file written again matches the one committed.
        path.write_text(text, encoding="utf-8", newline="\n")
        lines_printed = [
            f"Wrote {path.name} beside {file.name}, the Hive of {steps_in_words}.",
            *write_table_hivevars(path, hivevar_values),
        ]
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        recorded_by = f"tables/{file.parent.name}/{file.name} export()"
        print("\n".join([*lines_printed,
                         *record_the_tables_lineage_state(root, recorded_by)]))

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
        they were. If a prod copy is there already and differs from the new one, because you
        edited it by hand or changed the dev file since, promote() moves it to admin/removed/
        first and says where. promote() adds a line to admin/log.csv.

        A Scheduled run that imports the dev file still writes the dev table: promote() names
        each one and the import line to change in it, and edits none."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        project = project_9.Project(root)
        dev, prod = project.dev, project.prod
        _check_promoted_from_dev(self._name, dev, prod)
        short = split_table_name(self._name)[1]
        prod_name = f"{prod['database']}.{short}"
        prod_location = None
        if (self._location is not None and prod.get("location_root")
                and not _is_under(self._location, dev)):
            prod_location = location_under(prod["location_root"], prod_name)
        copies = {root / project_9.table_file_path(prod_name):
                  _prod_copy_text(file, dev, prod, self._location, prod_location)}
        blocks = root / project_9.BLOCKS
        for block in _blocks_read(root, file):
            copies[blocks / PROD_BLOCKS_PACKAGE / block.relative_to(blocks)] = (
                _prod_copy_text(block, dev, prod, None, None))
        lines_printed = _write_prod_copies(root, prod_name, copies)
        lines_printed += _scheduled_runs_to_change(root, self._name, prod_name)
        print("\n".join([*lines_printed,
                         *_record_the_prod_copys_lineage_state(project, prod_name, copies)]))

    def change(self, execute: Callable[[str], None], *,
               add_columns: dict[str, str] | None = None,
               rename: dict[str, str] | None = None,
               retype: dict[str, str] | None = None,
               add_partitions: Condition | list[Condition] | None = None,
               drop_table: bool = False) -> None:
        """Change the table in the warehouse and its columns in its file, as one action.

            job_days.change(execute, add_columns={"fails": "bigint"})
            job_days.change(execute, rename={"events": "event_count"})
            job_days.change(execute, retype={"minutes": "bigint"})
            job_days.change(execute, add_partitions=equals(job_days.dt, "2026-09-25"))
            job_days.change(execute, drop_table=True)

        (equals comes from `from sqlglot_composer import equals`.)

        add_columns= adds each column, by its name and its Hive type, after the table's other
        columns and before its partition columns; rename= gives a column its new name, and
        retype= its new type, each sent as CHANGE COLUMN. A new type can't be undone: Hive 3
        refuses to make it the old one again. For a table with partitioned_by=, each of these
        ends in CASCADE, so each Partition already there changes too: no column change drops
        the table or a Partition. The rows already written read NULL in a new column until
        they are written again. add_partitions= adds the Partitions it names to the
        warehouse's list of the table's Partitions, as admin.add_partitions does, and edits no
        file. drop_table=True drops the table, purging its data and its definition in the
        warehouse, and keeps its file; give it alone. The other changes may go together.

        It shows each edit to the table's file and the Hive first. Then it sends one Statement
        at a time through your execute. After each one that works, it writes that change's
        columns into the table's file and a line into admin/log.csv. It leaves the file's
        Decision lines (KIND = and WRITE =), create(), preview() and write() as they were, so
        add a new column to write() yourself. Last, it records the Project's Lineage state and
        says what it did. To use the new columns, restart the notebook's kernel and import the
        table again.

        If a Statement fails, the file and the log hold the changes made before it, and
        change() prints the ones left. Call change() again with only those.

        It refuses a call that gives no change, drop_table=True with another change, a column
        the table hasn't got, a partition column, a new name another column has, a type Hive 3
        refuses, and a column to add that the table has already, before anything is sent or
        written."""
        adds, renames, retypes = add_columns or {}, rename or {}, retype or {}
        call = _change_call(self, adds, renames, retypes, add_partitions, drop_table)
        _check_a_change_given(call, [adds, renames, retypes], add_partitions, drop_table)
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        text = file.read_bytes().decode("utf-8")
        changed = _columns_changed(self, renames, retypes, call)
        if adds or changed:
            # Refuses a file it couldn't edit before anything is sent.
            file_with_columns_changed(text, self, adds, changed, shown)
        steps = _change_steps(self, shown, adds, changed, add_partitions, drop_table, call)
        edits = _column_edits(self, shown, adds, changed)
        print("\n".join([f"{call} will:", *edits,
                         f"- send {counted(len(steps), 'statement')} through your execute:"]))
        show_hive(*[step.alter for step in steps])
        _make_each_change(self, steps, execute, f"{shown} {call}")
        print("\n".join([*_change_report(self, shown, len(steps), edits, drop_table),
                         *record_the_tables_lineage_state(root, f"{shown} {call}")]))

    def remove(self) -> None:
        """Move the table's file, its exports, original Hive, compare report and drawing into
        admin/removed/<time>-<db>.<table>/, deleting nothing, then record the Project's
        Lineage state and say what it moved. The table in the warehouse stays as it is: drop
        it first with job_days.change(execute, drop_table=True). To bring the table back, move
        its files back. It refuses a table another table's file imports."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        _check_no_table_imports(root, file, self._name)
        moved_into = new_archive_path(root, self._name, unchecked.now())
        moved_into.mkdir(parents=True)
        lines_printed = []
        for end in TABLE_FILE_ENDS:
            path = file.with_suffix(end)
            if path.is_file():
                path.replace(moved_into / path.name)
                lines_printed.append(f"Moved {path.relative_to(root).as_posix()} to "
                                     f"{moved_into.relative_to(root).as_posix()}/.")
        lines_printed.append(f"{self._name} in the warehouse stays as it is.")
        _log_action(root, "remove", self._name,
                    f"moved its files to {moved_into.relative_to(root).as_posix()}/")
        print("\n".join([*lines_printed,
                         *record_the_tables_lineage_state(root, f"{shown} remove()")]))

    def _writes(self, call: str) -> list[Statement | UncheckedStatement | PythonStep]:
        """What the file's write() gives, as a list, each one checked as run_tables checks
        it."""
        return writes_of(self._name, self._logic, call)


def _check_dev_or_prod(name: str, project: project_9.Project) -> None:
    """Refuse to create a table of a Database that isn't the Project's own to write."""
    database = split_table_name(name)[0]
    own = [project.dev.get("database"), project.prod.get("database")]
    if database.lower() not in own:
        refuse(what=f"create(execute) can't make {name}: {database} is neither your Dev nor "
               "your Prod Database.",
               why="A Project makes tables only in the Databases that DEV and PROD name in "
               "admin/databases.py.",
               fix=f"If {database} is yours to write, name it in admin/databases.py. If "
               "it isn't, add a Saved table in your Dev Database with "
               'onboarding.add_table("<your Dev Database>.<table>").',
               error=ValueError)


def _check_makes_the_external_table(name: str, shown: str, made: Statement | UncheckedStatement
                                    ) -> None:
    """Refuse a create() that does anything but CREATE EXTERNAL TABLE for its own table."""
    makes = re.compile(rf"\s*CREATE\s+EXTERNAL\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?"
                       rf"{re.escape(name.upper())}(?![\w.])")
    if not makes.match(project_log.what_it_does(to_hive(made))):
        refuse(what=f"create() in {shown} doesn't give CREATE EXTERNAL TABLE for {name}.",
               why="Every table of the Project is external, with its files in its own "
               "location=. create(execute) makes only such a table, and only this file's.",
               fix=f"In {shown}, have create() return "
               f"create_table({split_table_name(name)[1]}, may_exist=True), and give the table "
               "its location=. Then restart the notebook's kernel and try again.",
               error=ValueError)


def exported_hive(table: SavedTable) -> tuple[str, dict[str, str], str]:
    """The .hql text, Hivevar values and steps to report, for both export and convert."""
    file = table._logic.file_path()
    if not needs_columns(table):
        steps = _steps_sent(table._name, table._logic)
    else:
        steps = [("preview()", "preview() only until you fill in COLUMNS",
                  table._logic.preview())]
    # Worked out first: a NAME given two values is refused before any file is written.
    hivevar_values = hivevar_values_of_each([sent for _, _, sent in steps], "export()")
    steps_in_words = _steps_held(steps)
    header = (f"The Hive of {table._name}, generated by export() from {file.name}, beside "
              "this file. Edit the logic there, not this file: each export() writes it "
              f"again. It holds {steps_in_words}.")
    pieces_of_the_file = [hive_file_header(header)]
    for position, (_, heading, sent) in enumerate(steps, start=1):
        pieces_of_the_file.append(f"-- {position} of {len(steps)}: {heading}\n"
                                  f"{hive_to_show(sent, None, with_hivevars=False)}")
    return "\n\n".join(pieces_of_the_file) + "\n", hivevar_values, steps_in_words


def write_table_hivevars(hql: Path, values: dict[str, str]) -> list[str]:
    """Write the value of each Hivevar the table's .hql file holds, for both export and
    convert, and give the line saying so. With no Hivevar, an older file is deleted."""
    use = (f"{_values_worked_out(hql)} {hql.name} is never run whole: pass "
           "each line below to Hive when your scheduler runs its write() steps.")
    return write_hivevars_file(hql, values, "export()", use=use,
                               said="for your scheduler to pass to Hive.")


def _log_action(root: Path, action: str, table: str, detail: str) -> None:
    """Log a Project action in the Project's admin/log.csv, as project_log.log_action does,
    when the Project has one: a Project not made by start() has none, and logs nothing."""
    if (root / project_log.LOG).is_file():
        project_log.log_action(root, action, table, detail)


def _write_names(count: int) -> list[str]:
    """Each write's name in a lineage, as export_hive() heads it: write(), or write()[0] and
    on, for several."""
    if count == 1:
        return ["write()"]
    return [f"write()[{index}]" for index in range(count)]


def record_the_tables_lineage_state(root: Path, recorded_by: str, *,
                                    fix: str = "Export the table again once it is fixed."
                                    ) -> list[str]:
    """Record the Lineage state of the Project at `root`, from its table files, as
    `recorded_by`: the lines the recording gives. A recording that fails never fails what
    called it: it gives one line saying so."""
    try:
        return record_lineage_state(root, recorded_by)
    # Whatever stops the recording, the Project action is done, and stays done.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. {fix}"]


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
    return re.sub(rf"\b{project_9.BLOCKS}\.(?!{PROD_BLOCKS_PACKAGE}\.)(\w+)",
                  rf"{project_9.BLOCKS}.{PROD_BLOCKS_PACKAGE}.\1", text)


def _blocks_read(root: Path, file: Path) -> list[Path]:
    """Each Building block file `file` imports, and each one that block imports, in the order
    found: the dev files below building_blocks/, not their prod copies."""
    found: list[Path] = []
    to_read = [file]
    while to_read:
        source_text = to_read.pop(0).read_text(encoding="utf-8")
        for module in project_9.modules_imported(source_text):
            parts = module.split(".")
            path = root.joinpath(*parts[:-1], f"{parts[-1]}.py")
            if (parts[0] == project_9.BLOCKS and parts[1:2] != [PROD_BLOCKS_PACKAGE]
                    and path.is_file() and path not in found):
                found.append(path)
                to_read.append(path)
    return found


def _write_prod_copies(root: Path, prod_name: str, copies: dict[Path, str]) -> list[str]:
    """Write each prod copy in `copies`, its path and its text, and log it, after moving each
    one there already that differs into admin/removed/, at its own path below a new folder.
    Gives a line for each file moved and written. If anything fails, every file goes back to
    how it was, but never admin/log.csv, which another run may have added to since."""
    archive = new_archive_path(root, prod_name, unchecked.now())
    archive_shown = archive.relative_to(root).as_posix()
    database = split_table_name(prod_name)[0]
    changed_folders = (f"{project_9.TABLES}/{database}",
                       f"{project_9.BLOCKS}/{PROD_BLOCKS_PACKAGE}", archive_shown)
    moved, written, logged = [], [], []
    with put_back_if_refused(root, changed_folders):
        for path, text in copies.items():
            shown = path.relative_to(root).as_posix()
            # Bytes, so the copy keeps the dev file's line endings.
            data = text.encode("utf-8")
            if path.is_file() and path.read_bytes() != data:
                (archive / shown).parent.mkdir(parents=True, exist_ok=True)
                path.replace(archive / shown)
                moved.append(f"Moved {shown}, which differed from the new copy, "
                             f"to {archive_shown}/{shown}.")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            written.append(f"Wrote {shown}.")
            logged.append(_with_git_hash(shown, data))
        detail = f"wrote {in_words(logged)}"
        if moved:
            detail += f"; moved the copies that differed to {archive_shown}/"
        _log_action(root, "promote", prod_name, detail)
    return moved + written


def _with_git_hash(shown: str, data: bytes) -> str:
    """A prod copy's path with the start of the git hash of `data`, its bytes, for the log."""
    return f"{shown} (git hash {_short_hash(data)})"


def _short_hash(data: bytes) -> str:
    return checks.git_hash(data)[:12]


def _prod_copy_hashes(root: Path) -> dict[str, str]:
    """The git hash of each prod copy, by its path, as promote() or change() last wrote it. One
    project.change_column() edited since has none: the log doesn't say what it held then."""
    hashes: dict[str, str] = {}
    for row in project_log.logged_rows(root):
        if row["kind"] != project_log.ACTION:
            continue
        if row["what"].startswith(("promote: ", "change: ")):
            hashes.update(_PROD_COPY_LOGGED.findall(row["what"]))
            continue
        edited = _COLUMN_CHANGE_LOGGED.match(row["what"])
        if edited:
            hashes.pop(edited[1], None)
    return hashes


def edited_prod_copy_lines(root: Path) -> list[str]:
    """A line naming each prod copy, a table's file or a Building block, edited by hand since
    a Project action last wrote it, by the git hash its line of admin/log.csv gives. A copy
    since moved away or deleted has none."""
    lines = []
    for shown, logged_hash in _prod_copy_hashes(root).items():
        path = root / shown
        if path.is_file() and _short_hash(path.read_bytes()) != logged_hash:
            lines.append(f"{shown} was edited by hand after promote() wrote it. To keep the "
                         "edit, make it in its dev file too. Then promote again: that moves "
                         "this copy to admin/removed/ and writes a new one.")
    return lines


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


def forget_written_modules(paths: Iterable[Path]) -> None:
    """Make the next import read each rewritten table or Building block from its file."""
    written = set()
    for path in paths:
        written.add(path.resolve())
        # Python can reuse old bytecode for a same-size edit in the same second.
        cache = Path(importlib.util.cache_from_source(str(path)))
        if not cache.is_file():
            continue
        if (cache.parent != path.parent / "__pycache__" or cache.resolve() != cache
                or path.is_symlink()):
            refuse(what=f"Python's cached copy of {path.name} is outside its own folder.",
                   why="Python could read the old copy instead of your new file.",
                   fix="Check __pycache__ for links or a different Python cache location.",
                   error=ValueError)
        cache.unlink()
    if written:
        for module in [name for name in sys.modules if _module_file(name) in written]:
            del sys.modules[module]
    # Python keeps what it found in each folder. Look again for new Databases too.
    importlib.invalidate_caches()


def _record_the_prod_copys_lineage_state(project: project_9.Project, prod_name: str,
                                         copies: dict[Path, str]) -> list[str]:
    """Import the prod copy `prod_name` as written now, then record the Lineage state of the
    Project from its table files: the lines the recording gives. Whatever stops it never stops
    promote(), which is done: it gives one line saying so."""
    try:
        forget_written_modules(copies)
        project.table(prod_name)
    # Whatever stops the prod copy's import, its files are written, and stay written.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. If it "
                "names a prod table not there yet, promote that table's dev file first, then "
                "this one again."]
    database, short = split_table_name(prod_name)
    return record_the_tables_lineage_state(project.root,
                                           f"tables/{database}/{short}.py promote()")


def _change_call(t: Table, added: dict[str, str], rename: dict[str, str],
                 retype: dict[str, str], add_partitions: Condition | list[Condition] | None,
                 drop_table: bool) -> str:
    """The change(...) call as the user wrote it, such as
    job_days.change(execute, add_columns={"fails": "bigint"}), for its messages."""
    given = ["execute"]
    for keyword, value in [("add_columns", added), ("rename", rename), ("retype", retype)]:
        if value:
            pairs = [f"{python_literal(k)}: {python_literal(v)}" for k, v in value.items()]
            given.append(f"{keyword}={{{', '.join(pairs)}}}")
    if add_partitions is not None:
        given.append(f"add_partitions={python_text(add_partitions)}")
    if drop_table:
        given.append("drop_table=True")
    return f"{t._alias}.change({', '.join(given)})"


def _check_a_change_given(call: str, column_changes: list[dict[str, str]],
                          add_partitions: Condition | list[Condition] | None,
                          drop_table: bool) -> None:
    """Refuse a change() given no change, or drop_table=True with another change."""
    others = [each for each in column_changes if each]
    if add_partitions is not None:
        others.append(add_partitions)
    if not others and not drop_table:
        refuse(what=f"{call} was given no change.",
               why="change() makes the changes you give it, and was given none.",
               fix='Give one, such as add_columns={"fails": "bigint"}, rename={"old": "new"}, '
               'retype={"minutes": "bigint"}, '
               'add_partitions=equals(<table>.dt, "2026-09-25") or drop_table=True.',
               error=ValueError)
    if others and drop_table:
        refuse(what=f"{call} was given drop_table=True with another change.",
               why="A dropped table has no columns or Partitions left to change.",
               fix="Give drop_table=True alone; make the other changes once the table is "
               "created again.",
               error=ValueError)


def _columns_changed(t: Table, rename: dict[str, str], retype: dict[str, str],
                     call: str) -> dict[str, tuple[str, str]]:
    """Each column rename= or retype= changes, with its new name and type, each checked as
    admin.change_column checks it."""
    changed = {}
    for column in dict.fromkeys([*rename, *retype]):
        admin.check_column_change(t, column, rename.get(column), retype.get(column), call)
        changed[column] = (rename.get(column, column), retype.get(column, t._columns[column]))
    return changed


class _ChangeStep(NamedTuple):
    """One Admin statement of a change(), with what to write once it works."""

    alter: Statement
    # The columns it adds, and each one it changes with its new name and type, for the file.
    added: dict[str, str]
    changed: dict[str, tuple[str, str]]
    # What it does, as the log says it and as change() says what is left to do.
    said: str


def _change_steps(t: Table, shown: str, added: dict[str, str],
                  changed: dict[str, tuple[str, str]],
                  add_partitions: Condition | list[Condition] | None,
                  drop_table: bool, call: str) -> list[_ChangeStep]:
    """Each Admin statement change() sends, in order, with its edit to the table's file,
    `shown`."""
    if drop_table:
        purge, drop = admin.purging_drop_statements(t, call)
        return [_ChangeStep(purge, {}, {}, f"set {PURGE} true on {t._name}"),
                _ChangeStep(drop, {}, {}, f"drop {t._name}")]
    steps = []
    if added:
        said = _edits_in_a_line(_column_edits(t, shown, added, {}))
        steps.append(_ChangeStep(_add_columns_step(t, added, call), added, {}, said))
    for column, name_and_type in changed.items():
        one = {column: name_and_type}
        said = _edits_in_a_line(_column_edits(t, shown, {}, one)) or f"keep {column} as it is"
        alter = admin.change_column_statement(t, column, *name_and_type, call)
        steps.append(_ChangeStep(alter, {}, one, said))
    if add_partitions is not None:
        steps.append(_ChangeStep(admin.add_partitions(t, where=add_partitions), {}, {},
                                 f"add_partitions={python_text(add_partitions)}"))
    return steps


def _edits_in_a_line(edits: list[str]) -> str:
    """The lines _column_edits gives as one, without their bullets, as the log says them."""
    return "; ".join(edit.removeprefix("- ") for edit in edits)


def _make_each_change(t: Table, steps: list[_ChangeStep], execute: Callable[[str], None],
                      recorded_by: str) -> None:
    """Send each step, and once it works write its columns into the table's file and `t`, then
    its line in the log, so what fails later never leaves the file behind the warehouse."""
    file = t._logic.file_path()
    root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
    shown = file.relative_to(root).as_posix()
    send = project_log.logged_sends(file, t._name, execute)
    for done, step in enumerate(steps):
        try:
            run_execute(step.alter, send)
        except BaseException:
            print("\n".join(_stopped_lines(t, steps, done)))
            if done:
                print("\n".join(record_the_tables_lineage_state(root, recorded_by)))
            raise
        said = step.said
        if step.added or step.changed:
            before = file.read_bytes()
            written = file_with_columns_changed(before.decode("utf-8"), t, step.added,
                                                step.changed, shown).encode("utf-8")
            # Bytes, so the file keeps its own line endings.
            file.write_bytes(written)
            # A prod copy gets its new hash, so check() doesn't call this an edit by hand. One
            # edited by hand before keeps its old hash, and check() still names it.
            if _prod_copy_hashes(root).get(shown) == _short_hash(before):
                said += f"; wrote {_with_git_hash(shown, written)}"
            # The notebook's own table too, so calling change() again there refuses a column
            # added already.
            t._columns = _columns_after(t, step.added, step.changed)
        _log_action(root, "change", t._name, said)


def _stopped_lines(t: Table, steps: list[_ChangeStep], done: int) -> list[str]:
    """What change() prints when the statement after the first `done` fails: what worked, what
    is left, and what to do."""
    if not done:
        return ["Stopped at the first statement: nothing was changed. Check the error below, "
                "then run this call again."]
    lines = [f"Stopped: {done} of {counted(len(steps), 'statement')} worked. Done:",
             *[f"- {step.said}" for step in steps[:done]],
             "Still to do:",
             *[f"- {step.said}" for step in steps[done:]]]
    if steps[0].said.startswith(f"set {PURGE}"):
        return [*lines, f"{t._name} is still there, but any drop of it now deletes its data "
                "too. Check the error below, then run this call again."]
    return [*lines, "Check the error below, then call change() again with only what is still "
            "to do; it edits the table's file itself."]


def _columns_after(t: Table, added: dict[str, str], changed: dict[str, tuple[str, str]]
                   ) -> dict[str, str | None]:
    """The columns of `t` once `changed` have their new names and types and `added` come after
    the others, before the partition columns."""
    data: dict[str, str | None] = {}
    partitions: dict[str, str | None] = {}
    for column, column_type in t._columns.items():
        name, new_type = changed.get(column, (column, column_type))
        if column in t._partitioned_by:
            partitions[name] = new_type
        else:
            data[name] = new_type
    return {**data, **added, **partitions}


def _add_columns_step(t: Table, added: dict[str, str], call: str) -> Statement:
    """ALTER TABLE ... ADD COLUMNS for `added`, refused for a column the table has already or
    one given no type."""
    for column, column_type in added.items():
        if column in t._columns:
            refuse(what=f"{call}: {t._name} has a column {column} already.",
                   why="add_columns= adds columns the table hasn't got.",
                   fix=f"Give the new column a name no other column has, or change {column} "
                   "with rename= or retype=. If a change() that stopped added it, leave it "
                   "out of this call.",
                   error=ValueError)
        if not isinstance(column_type, str) or not column_type:
            refuse(what=f"{call}: {column} has no type.",
                   why="Hive needs each new column's type to add it.",
                   fix=f'Give its Hive type, as {{{python_literal(column)}: "string"}}.',
                   error=ValueError)
    about = [f"{call} adds {in_words(list(added))} to {t._name}, after its other columns. "
             "The rows already there read NULL in them until they are written again."]
    if t._partitioned_by:
        about.append("CASCADE adds them to each Partition already in the table too, so a "
                     "Partition written again keeps their values.")
    return admin.add_columns_statement(_with_columns(t, added), list(added), call, about)


def column_alter(t: Table, column: str, column_type: str | None) -> Statement:
    """The ALTER for one change_column, before or after the table file has changed."""
    call = f"project.change_column({python_literal(column)}, ...)"
    if column_type is not None:
        before = copy.copy(t)
        before._columns = dict(t._columns)
        before._columns.pop(column, None)
        return _add_columns_step(before, {column: column_type}, call)
    remaining = [name for name in t._columns if name not in [column, *t._partitioned_by]]
    if not remaining or any(not t._columns[name] for name in remaining):
        refuse(what=f"{call} needs the other columns of {t._name}.",
               why="REPLACE COLUMNS lists every data column the table keeps, with its type.",
               fix="Keep at least one data column and give each its Hive type.",
               error=ValueError)
    return admin.replace_columns_statement(t, remaining, call,
                                           [f"Remove {column} from {t._name}."])


def _with_columns(t: Table, columns: dict[str, str]) -> Table:
    """A copy of `t` with `columns` among its columns, so column_definition can write a
    column's Hive before the table has it; `t` itself stays as it was."""
    with_new = copy.copy(t)
    with_new._columns = {**t._columns, **columns}
    return with_new


def _column_edits(t: Table, shown: str, added: dict[str, str],
                  changed: dict[str, tuple[str, str]]) -> list[str]:
    """A line for each edit change() makes to `t`'s file, `shown`, such as
    - make the column minutes bigint (was int) in tables/mart_dev/job_days.py"""
    lines = [f"- add {python_literal(column)}: {python_literal(column_type)} to the columns "
             f"in {shown}" for column, column_type in added.items()]
    for column, (name, column_type) in changed.items():
        was = t._columns[column]
        edit = [f"rename the column {column} to {name}"] if name != column else []
        if column_type != was:
            edit.append(f"make {'it' if edit else f'the column {column}'} {column_type} "
                        f"(was {was})")
        if edit:
            lines.append(f"- {' and '.join(edit)} in {shown}")
    return lines


def _change_report(t: Table, shown: str, sent: int, edits: list[str], drop_table: bool
                   ) -> list[str]:
    """What change() says it did: what it sent, and how it edited the table's file."""
    lines = [f"Sent {counted(sent, 'statement')} to {t._name} through your execute."]
    if drop_table:
        lines.append(f"Dropped {t._name}, with its data. Kept {shown} as it was: run "
                     "the table's create(execute) to make it again, then write it.")
    elif edits:
        lines += [f"Wrote {shown}:", *edits,
                  "To use its new columns, restart the notebook's kernel and import the table "
                  "again; change any column write() names by its old name yourself."]
    return lines


def file_with_columns_changed(text: str, t: Table, added: dict[str, str],
                              changed: dict[str, tuple[str, str]], shown: str) -> str:
    """The table file's text with `added` written into its columns= before the partition
    columns, and each column of `changed` written with its new name and type there and in the
    SavedTable(...) call's lists, such as key=; nothing else of it edited."""
    call, columns = table_columns_call(text, t, shown)
    data = text.encode("utf-8")
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    edits = []
    for column, (name, column_type) in changed.items():
        for keyword in call.keywords:
            for constant, written in column_constants(keyword, column, name, column_type):
                edits.append((starts[constant.lineno - 1] + constant.col_offset,
                              starts[constant.end_lineno - 1] + constant.end_col_offset,
                              written))
    if added:
        new_lines = [f"{python_literal(column)}: {python_literal(column_type)}"
                     for column, column_type in added.items()]
        partition_keys = [key for key in columns.keys
                          if isinstance(key, ast.Constant) and key.value in t._partitioned_by]
        if partition_keys:
            at = starts[partition_keys[0].lineno - 1] + partition_keys[0].col_offset
            edits.append((at, at, ", ".join(new_lines) + ", "))
        else:
            last = columns.values[-1]
            at = starts[last.end_lineno - 1] + last.end_col_offset
            edits.append((at, at, ", " + ", ".join(new_lines)))
    for start, end, written in sorted(edits, reverse=True):
        data = data[:start] + written.encode("utf-8") + data[end:]
    return data.decode("utf-8")


def table_columns_call(text: str, t: Table, shown: str) -> tuple[ast.Call, ast.Dict]:
    """The Table or SavedTable call in the table's file that makes `t`, and its columns= written
    out as a dict; refused when the file has none such."""
    constructor = "SavedTable" if isinstance(t, SavedTable) else "Table"
    for node in ast.walk(ast.parse(text)):
        matches = (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                   and node.func.id == constructor and bool(node.args)
                   and isinstance(node.args[0], ast.Constant)
                   and node.args[0].value == t._name)
        if not matches:
            continue
        for keyword in node.keywords:
            if keyword.arg == "columns" and isinstance(keyword.value, ast.Dict):
                return node, keyword.value
    refuse(what=f"{shown} has no {constructor}({python_literal(t._name)}, columns={{...}}) "
           "with its columns written out.",
           why="To edit a column, the Toolbox needs the columns and their types written "
           "in the table's own file.",
           fix=f'Write them in {shown} as columns={{"job_id": "bigint", ...}}, then try again.',
           error=ValueError)


def _check_no_table_imports(root: Path, file: Path, name: str) -> None:
    """Refuse removing the table in `file` while another table's file imports it."""
    database, short = split_table_name(name)
    module = f"{project_9.TABLES}.{table_name_from_file(file)}"
    for path in sorted((root / project_9.TABLES).rglob("*.py")):
        if path != file and module in project_9.modules_imported(
                path.read_text(encoding="utf-8")):
            refuse(what=f"{database}.{short} can't be removed: "
                   f"{path.relative_to(root).as_posix()} imports it.",
                   why="remove() moves the table's file away, and a table that imports it "
                   "would stop at its import.",
                   fix=f"Change {path.relative_to(root).as_posix()} to read another table, or "
                   "remove it first.",
                   error=ValueError)


def _module_file(name: str) -> Path | None:
    """The file the imported module `name` was read from, or None for one with no file."""
    file = getattr(sys.modules.get(name), "__file__", None)
    if file is None:
        return None
    return Path(file).resolve()


# While project.build_run() builds a Scheduled run, True: what a table's create() or write()
# gives then is to be sent, so a Script tag still to answer is refused.
_BUILDING_A_RUN = False


@contextlib.contextmanager
def building_a_run() -> Iterator[None]:
    """While the block runs, a table's logic gives no create() or write() with a Script tag
    still to answer. Outside it, hive(), export() and the lineage show the tag."""
    global _BUILDING_A_RUN  # one build at a time; what was before comes back after
    before = _BUILDING_A_RUN
    _BUILDING_A_RUN = True
    try:
        yield
    finally:
        _BUILDING_A_RUN = before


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
    def preview(self) -> Callable[[], Statement | UncheckedStatement]:
        """The file's `preview`, the Statement that reads what `write` would write."""
        return self._function("preview")

    @property
    def write(self) -> Callable[[], Statement | UncheckedStatement | PythonStep
                                   | list[Statement | UncheckedStatement | PythonStep]]:
        """The file's `write`, the Statement that writes the table, or a list of them, each a
        Statement, an Unchecked statement or a Python step."""
        return self._function("write")

    @property
    def session_settings(self) -> Callable[[], SessionSettings] | None:
        """The function giving the SET lines to send before the writes, if the file has one."""
        if "session_settings" not in self._file_names:
            return None
        return self._function("session_settings")

    def file_path(self) -> Path:
        """The table's own file, the one that called SavedTable(...)."""
        return Path(self._file_names["__file__"]).resolve()

    def check_tags_answered(self) -> None:
        """Refuse to send the table's Hive while the file still leaves a Script tag to answer,
        naming its Decision line, or gives one a value that would match no row. Hive would read
        the tag as text."""
        tags = self._file_names.get("TAGS")
        if not isinstance(tags, dict):
            return
        self.check_answers()
        answered = answered_tags(tags)
        waiting = [project_9.decision_tag(name) for name in tags if name not in answered]
        if not waiting:
            return
        names = project_9.unanswered_tag_decisions(self.file_path(), waiting)
        lines = [f"{name} = None" for name in names]
        # With no such line, the file was answered after Python read it.
        still = f"has the line {in_words(lines)}" if lines else "was read before its answers"
        fix = "Restart the notebook's kernel, so Python reads the file again."
        if lines:
            fix = (f"In {self._file_path()}, replace each None with the tag's value, as its "
                   "comment shows, and save it. Then restart the notebook's kernel, so Python "
                   "reads the file again.")
        refuse(what=f"The Hive of {self._table_name} can't be sent to the warehouse: "
               f"{self._file_path()} {still}, for the Script tag {in_words(waiting)}.",
               why="Hive would read the tag as text. A WHERE could then match no row, and a "
               "write that replaces rows would leave the table with none.",
               fix=fix, error=ValueError)

    def check_answers(self) -> None:
        """Refuse to send Hive holding an answer in TAGS that would match no row."""
        self._refuse_to_send(self.answer_problems())

    def answer_problems(self) -> list[str]:
        """What is wrong with each answer in TAGS that Hive would take and match no row with:
        quotes inside the quotes a tag stands in, or two defaults for one Hivevar, where Hive
        keeps one value for each NAME. An answer Hive has yet to see, a Run value's, isn't
        worked out here."""
        tags = self._file_names.get("TAGS")
        if not isinstance(tags, dict):
            return []
        is_quoted = project_9.tag_is_quoted_by_name(self.file_path())
        problems = []
        defaults: dict[str, dict[str, object]] = {}
        for name in answered_tags(tags):
            answer = tags[name]
            value = answer.default if isinstance(answer, Hivevar) else answer
            tag = project_9.decision_tag(name)
            if isinstance(value, str) and name in is_quoted:
                problem = text_answer_problem(value, is_quoted[name])
                if problem is not None:
                    problems.append(f"The Script tag {tag} {problem}")
                    continue
            if isinstance(answer, Hivevar):
                # A bare tag's quotes stay in the Hive, so they are no part of the value sent.
                if isinstance(value, str) and not is_quoted.get(name, True):
                    value = value.strip().strip("'\"")
                defaults.setdefault(answer.name, {})[tag] = value
        for name, by_tag in defaults.items():
            first, *others = by_tag.values()
            if any(other != first for other in others):
                problems.append(f"The Hivevar {name} has a different default for each of "
                                f"{in_words(list(by_tag))}, and Hive keeps one value for each "
                                f"Hivevar name: in hivevar({escaped_literal(name)}, "
                                "default=...), give them one default, or a name each")
        return problems

    def hivevar_problems(self, sent: Iterable[Statement | UncheckedStatement | PythonStep],
                         settings: SessionSettings | None) -> list[str]:
        """Each Hivevar the Statements `sent` hold that neither hivevar(...) nor a SET line of
        `settings` gives a value, which Hive would leave as the text it is."""
        given = {}
        if isinstance(settings, SessionSettings):  # anything else is refused when it is sent
            given = hivevars_set_by(settings._lines)
        unset = []
        for each in sent:
            if kinds.kind(each) in (None, kinds.PYTHON, kinds.SETTINGS):
                continue
            known = {*given, *hivevar_values(each)}
            unset += [name for name in HIVEVAR_IN_HIVE.findall(to_hive(each))
                      if name not in known]
        return [f"Nothing sets ${{hivevar:{name}}}, so Hive would read it as text: write "
                f"the value where ${{hivevar:{name}}} stands in {self._file_path()}, or give "
                f"it one with SET hivevar:{name}=... in session_settings()"
                for name in dict.fromkeys(unset)]

    def check_hivevars_set(self, sent: Iterable[Statement | UncheckedStatement | PythonStep],
                           settings: SessionSettings | None) -> None:
        """Refuse to send Hive holding a Hivevar that nothing gives a value."""
        self._refuse_to_send(self.hivevar_problems(sent, settings))

    def _refuse_to_send(self, problems: list[str]) -> None:
        """Refuse to send Hive that would run and match no row, for each of `problems`."""
        if not problems:
            return
        refuse(what=f"The Hive of {self._table_name} can't be sent to the warehouse as "
               f"{self._file_path()} gives it. {'. '.join(problems)}.",
               why="A WHERE could then match no row, and a write that replaces rows would "
               "leave the table with none.",
               fix=f"Change that value in {self._file_path()} and save it. Then restart the "
               "notebook's kernel, so Python reads the file again.", error=ValueError)

    def _checked_write(self, write: Callable[[], Any]) -> Callable[[], Any]:
        """The file's write for a Scheduled run, whose Hivevars are checked once it is built."""
        @functools.wraps(write)
        def built_and_checked() -> Any:  # noqa: ANN401 - whatever the file's write gives
            written = write()
            settings = self.session_settings
            self.check_hivevars_set(items_of(written),
                                    settings() if settings is not None else None)
            return written
        return built_and_checked

    def _function(self, name: str) -> Callable[[], Any]:
        """The file's function `name`, giving whatever the file's code gives; refused when the
        file has none, or when a Scheduled run asks for a Statement to send while a Script tag
        waits. hive(), export() and the lineage show the tag instead."""
        if _BUILDING_A_RUN and name in ("create", "write"):
            self.check_tags_answered()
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
        if _BUILDING_A_RUN and name == "write":
            return self._checked_write(found)
        return found

    def _file_path(self) -> str:
        """The table's file, `tables/<db>/<table>.py`, from its name; with no Database in
        the name, the words "its file"."""
        database, _, table = self._table_name.rpartition(".")
        return f"tables/{database}/{table}.py" if database else "its file"
