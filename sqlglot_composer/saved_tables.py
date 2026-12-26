"""Table and SavedTable: a table's own file, `tables/<db>/<table>.py`, and what it does.

A source table's file holds its `Table(...)`. A Saved table's file holds a `SavedTable(...)`,
its Decision lines (`KIND = ...`, `WRITE = ...`, the lines a Project action rewrites), then
its logic, the functions `create`, `preview` and `write`. Each file is imported plainly, as
`from tables.mart_dev.job_days import job_days`, so nothing reads a file's text and runs it.

Each table has methods for what it does. Any table reads what is there:
`latest_partition(query)` and `rows(query)`. A Saved table adds the methods on its logic:
`hive()`, `preview(query)`, `write(execute)`, `lineage()`, `export()` and `promote()`; and
the methods that change or remove the table itself: `change(execute, ...)` and `remove()`.

Import them as `from sqlglot_composer import SavedTable, Table`. This file's name is a working
one, which a later step of Toolbox 9 changes, so a file of yours never imports from it.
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
from collections.abc import Callable, Collection, Iterable, Iterator
from pathlib import Path
from typing import Any, NamedTuple, NoReturn

import pandas as pd

from . import admin, project_log, unchecked
from .sql_builder import checks
from .core import kinds
from .core.clauses import FROM, SELECT, WHERE, Statement, statement
from .core.conditions import Condition, equals
from .core.refusals import refuse
from .core.run_values import Hivevar, is_only_shown, latest_partition, names_hivevars_gives
from .sql_builder.core.shared import (
    OF_A_BARE_SET, counted, escaped_literal, hive_variables_in, in_words, items_of,
    name_with_namespace, python_literal, set_value_read_from, singular_or_plural,
    split_table_name, unset_variables_in, with_variables_filled_in,
)
from .core.script_tags import TAG, tag_name
from .core.tables import FILE_FORMATS, PURGE, Column, python_text
from .core.tables import Table as TableReference
from .sql_builder.core.writing import tag_value_problem
from .lineage import record_lineage_state
from .lineage.graph import in_order, lineage_footer, scripts_commit, write_lineage
from . import project
from .project_files import (
    PROD_BLOCKS_PACKAGE, SCHEDULED_RUN, TABLE_FILE_ENDS, blocks_read, bytes_to_write,
    code_texts, files_importing, modules_in_code, new_archive_path, put_back_if_refused,
    files_loading, quoted_name_pattern, replace_file, runs_loading, text_to_edit,
    without_encoding_comment,
)
from .python_steps import PythonStep, step_where
from .running import (
    REFUSED_AS_SENT, _HIVE_FILE_END, _steps_held, _values_worked_out, hive_file_header,
    hive_to_show,
    hivevar_values, hivevar_values_of_each, run_execute, run_query, settings_needed, show_hive,
    to_hive, write_hivevars_file,
)
from .schedule import logs
from .unchecked import SessionSettings, UncheckedStatement, hive_settings
from .decision_types import location_under
from .project_shared import (
    NOT_RECORDED, PLACEHOLDER, one_line_message, table_name_from_file,
)
from .table_files import column_constants, function_called
from .table_logic import writes_of


# A CREATE's table and its file format, and a DROP's table, in the text what_it_does gives.
_CREATED_AS = re.compile(
    r"\bCREATE\s+(?:\w+\s+)*?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<table>[\w.]+)"
    r".*?\bSTORED\s+AS\s+(?P<format>\w+)", re.DOTALL)
_DROPPED = re.compile(r"\bDROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?P<table>[\w.]+)")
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
    """Stop a converted table's create() and write() until you fill in its columns.

    onboarding.convert(...) puts this call in a table's file when it can't tell which columns
    the Hive gives. While the file still says COLUMNS = None, create() and write() stop here
    and say so. Once you fill in COLUMNS, the check passes and gives nothing back, as it does
    for this table, whose columns are filled in:

    >>> slow = SavedTable("mart_dev.slow", columns={"job_id": "bigint"},
    ...     location="/data/your_team/dev/slow")
    >>> check_columns(slow)
    """
    if needs_columns(table):
        refuse(what=f"{table._name} still needs its columns before you create or write it.",
               why="The Unchecked statement gave no column list for this table.",
               fix=f"In {table._logic.file_path().name}, fill in COLUMNS and save the file. "
               "Check its Hive, then try again.", error=ValueError)


def script_tag_function(function: Callable[[], object]) -> Callable[[], object]:
    """Keep a function as a Script tag's answer, to be called on each Run day.

    A Script tag is a place in someone else's Hive, such as <PARM="END_DATE"/>, that a value
    fills. A converted table's file imports this function under the name run_value, for its
    Decision lines, where you answer each tag. Below those lines the file imports the Toolbox's
    own run_value (help(run_value)), so from there on the name means that one. Give this
    function your function's name, with no () after it:

    >>> def period_end() -> str:
    ...     return "2026-09-24"
    >>> END_DATE = script_tag_function(period_end)
    >>> END_DATE()
    '2026-09-24'

    The Toolbox calls period_end() each time it builds a Statement, so a function that uses
    today() gives that Run day's value.
    """
    return function


def script_tag_answers(answers: dict[str, str | Callable[[], object] | Hivevar | None]
                       ) -> dict[str, str | Callable[[], object] | Hivevar]:
    """Give each Script tag its answer, or the tag itself while it has none.

    A Script tag is a place in someone else's Hive, such as <PARM="REGION"/>, that a value
    fills. A converted table's file answers each on a Decision line, then collects the answers
    in TAGS with this function. A tag still at None stays in the Hive as it was written, so you
    can see what waits for an answer:

    >>> script_tag_answers({"REGION": "EU", "END_DATE": None})
    {'REGION': 'EU', 'END_DATE': '<PARM="END_DATE"/>'}
    """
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
    """A Table reference: a table's columns, its partition columns and its key.

    >>> run_alerts = Table("ops.run_alerts", partitioned_by=["dt"], key=["alert_id"],
    ...     columns={"alert_id": "bigint", "severity": "string", "dt": "string"})
    >>> run_alerts
    Table('ops.run_alerts', columns: alert_id, severity, dt)

    Its columns become attributes, so `job_runs.status` is checked when your script runs:
    a typo stops with the list of real columns. Write one per table, in the
    table's own file, tables/ops/run_alerts.py. The onboarding notebook,
    admin/onboarding.ipynb, has a cell that writes it for you from DESCRIBE; then it is yours
    to edit.

    - `columns` maps each column to its Hive type as DESCRIBE, the command that lists a
      table's columns, prints it ("bigint",
      "decimal(10,2)"), or None when you don't know it. A typed column gets its values checked.
    - `partitioned_by` lists the columns the table is partitioned by, in the order Hive
      partitions it, such as ["dt"] or ["region", "load_id"], each a column in `columns`
      too; leave it out for a table that isn't partitioned. Each value of them is a folder
      of the table's files, a Partition, and a Statement reading the table must filter at
      least one of them (help(FROM)). A write fills the Partitions its rows hold, or the ones
      it names (help(INSERT_OVERWRITE)).
    - `key` lists the columns that pick out one row, the table's Key, for a table that has
      one; leave it out for one that hasn't. JOIN warns when a join doesn't use all of them;
      a write into a Saved table with a Key is refused unless the Toolbox can see each row it
      writes has a Key of its own (help(INSERT_OVERWRITE) says how); and create_table writes
      it into the table (help(create_table)). Hive never checks it.
    - `does_not_add_up` lists columns that are averages, ratios or distinct counts, which
      sum_of(...) and average_of(...) refuse to add up.
    - `descriptions` says in words what a column holds, such as {"status": "SUCCESS or
      FAILED"}, for the columns you want to describe. That cell fills it from the comments
      DESCRIBE prints; it never changes the Hive.

    A Saved table, one your Statements write into, also says how it is stored, which
    create_table writes and check_table_reference compares with the table. Of these, a Saved
    table needs only `location`; a table someone else owns has none of them:

    - `location` is the table's own folder, exactly as create_table writes it, such as
      "/data/your_team/mart.db/daily_runs": the Toolbox adds nothing to it. Every Saved table
      is an external table: its files are yours, in that folder, and the warehouse only keeps
      a record of where. Two tables in one folder would read each other's files, so a Saved
      table whose folder is another's, or inside another's, is refused. A location such as
      "${hivevar:root}/mart.db/daily_runs" holds a Hive variable: send its SET first, with
      run_execute(hive_settings("root", sets={"root": {"hivevar:root": "/data/your_team"}}),
      execute), and check_table_reference then notes the table's folder rather than
      comparing it.
    - `purge=True` makes dropping the table delete its files too. purge=False keeps them in
      its folder, where a table created again reads them back: at once, or, for a
      partitioned table, its Partitions once repair_partitions(t) lists them; left out, the
      warehouse's own choice, which keeps them, is neither written nor checked.
    - `properties` holds any other table properties, the notes on a table the warehouse
      keeps by name, such as {"made_by": "daily_pipeline"}.
    - `stored_as` is the file format, "ORC" (the usual one) or "PARQUET", and `compression`
      how its files are packed: "SNAPPY", or ORC's "ZLIB" or Parquet's "GZIP", among others.
    - `bucketed_by` with `buckets` spreads each Partition's rows into that many files by the
      values of those columns, and `sorted_by` sorts the rows in each, so a join on them can
      pair file with file. Leave them out unless the table is big and joined on those
      columns: changing them means writing the table again.

    Any table also reads what is in the warehouse, through your query:

    - `run_alerts.latest_partition(query)` gives the newest value of its first partition column,
      such as datetime.date(2026, 9, 24);
    - `run_alerts.rows(query)` gives every column of the rows whose first partition column holds
      that newest value (for partitioned_by=["dt", "region"], the newest dt, every region), or
      all its rows when it has no partition column.

    >>> run_alerts.latest_partition(query)
    datetime.date(2026, 9, 24)

    A column named as one of these methods, such as `rows`, is still reached as `t.rows`, a
    Column. The method is then reached through the class, with the table first:
    `Table.rows(t, query)`, or `SavedTable.rows(t, query)` for a Saved table.

    A column whose name is a Python word, such as `from`, is reached with getattr(t, "from").
    You never type backticks: the Hive puts a name in them where it needs them, such
    as `from`, `any` or `two words`, and leaves a plain name, such as dt, as it is.

    A table's text, in an f-string or from str(...), is the table as FROM writes it, ops.jobs
    AS jobs, for after FROM or JOIN in Hive you write by hand; DESCRIBE and SHOW PARTITIONS
    take the name alone, ops.jobs, which you write yourself. A column's text is the column as
    SELECT writes it, jobs.job_id, not ops.jobs.job_id, even where you reach it as
    ops.jobs.job_id: Hive names a column by its table's name after AS, and refuses a
    three-part name in a SELECT. help(unchecked_hive) shows them in use. A format spec works
    on them as on a str:

    >>> f"SELECT {jobs.job_id} FROM {jobs}"
    'SELECT jobs.job_id FROM ops.jobs AS jobs'
    >>> f"[{jobs.team:>12}]"
    '[   jobs.team]'

    A table alone on a cell's last line shows its repr, its name and its columns, and a column
    its text:

    >>> job_runs
    Table('ops.job_runs', columns: run_id, job_id, status, duration_mins, avg_retry_secs, dt)
    >>> job_runs.status
    job_runs.status
    >>> job_runs.stauts
    Traceback (most recent call last):
    ...
    AttributeError: job_runs has no column 'stauts'. Did you mean 'status'? Its columns are: run_id, job_id, status, duration_mins, avg_retry_secs, dt.
    """  # noqa: E501 - its example's refusal is one line, as Python prints it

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

    >>> jobs_seen = SavedTable("mart_dev.jobs_seen", columns={"job_id": "bigint"},
    ...     location="/data/your_team/dev/jobs_seen")
    >>> def write() -> Statement:
    ...     return statement(INSERT_OVERWRITE(jobs_seen), SELECT_DISTINCT(job_runs.job_id),
    ...                      FROM(job_runs), WHERE(equals(job_runs.dt, "2026-09-24")))
    >>> text = jobs_seen.hive()
    INSERT OVERWRITE TABLE mart_dev.jobs_seen
    SELECT DISTINCT
      job_runs.job_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24';

    jobs_seen finds write() by its name, in the file that calls SavedTable(...). hive() prints
    the Hive and returns the same text, kept here in `text`. To only see it, end a
    notebook cell with `jobs_seen.hive();`: the ; stops the notebook from showing it twice.

    Write the table in its own file, `tables/<db>/<table>.py`, with the same arguments as
    Table(...), then its Decision lines, `KIND` and `WRITE`, then `create`, `preview` and
    `write` below it. The whole of `tables/mart_dev/job_days.py`, reading the source table
    `tables/ops/job_events.py`:

        '''mart_dev.job_days - one row per job and day: its events and minutes.'''
        from sqlglot_composer import (
            AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement,
            count_rows, create_table, equals, statement, sum_of,
        )
        from tables.ops.job_events import job_events

        job_days = SavedTable(
            "mart_dev.job_days",
            columns={"job_id": "bigint", "events": "bigint", "minutes": "bigint",
                     "dt": "string"},
            partitioned_by=["dt"],
            key=["job_id", "dt"],
            stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
            location="/data/your_team/mart_dev.db/job_days",
        )

        KIND = "history"  # the days a write doesn't hold stay as they were
        WRITE = "replace_partition"  # the days it holds are replaced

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

    `stored_as=` is the table's file format, "ORC" or "PARQUET". Left out, it is ORC. Choose
    it before you create the table: changing it later changes no table in the warehouse. To
    have each new table's file say PARQUET, add "stored_as": "PARQUET" to DEV in
    admin/databases.py; a promoted table keeps its format. Hive reads ORC fastest, and more
    tools outside Hive read Parquet. Hive can take a column out of a Parquet table, not out of
    an ORC one.

    `write` may give one Statement or a list of them, sent in that order. `create` may be
    left out: hive() and export() then start at the first write. Then, from a notebook in
    the Project's folder:

    - `job_days.hive()` prints the Hive of create() and each write, as
      show_hive([create(), write()]) does here, and returns it;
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

    Each of these calls reads the table's file, and the Building blocks it imports, as you
    last saved them, so an edit needs no restart. A file that no longer imports is refused,
    with its error.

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
        with table_read_afresh(self, "hive()") as table:
            # No variable here holds a Statement, so show_hive heads each by its number alone.
            return show_hive([step[2] for step in _steps(table, "hive()")])

    def preview(self, query: Callable[[str], pd.DataFrame]) -> pd.DataFrame:
        """The rows the file's preview() reads, through your query, as run_query gives them. A
        Script tag's answer that would match no row, or a variable nothing sets, stops it before
        anything is sent. A Script tag you have yet to answer doesn't stop it: the tag, such as
        <PARM="DAY"/>, is sent as the text it is."""
        with table_read_afresh(self, "preview(query)") as table:
            logic = table._logic
            logic.check_answers()
            read = logic.preview()
            session_settings = logic.session_settings
            settings = session_settings() if session_settings is not None else None
            logic.check_hivevars_set([read], settings)
            given = {}
            if isinstance(settings, SessionSettings):
                given = variables_set_by(settings._lines)
            send = _logged_sends(table, query)
            return run_query(read, project_log.sends_filled_in(given, send))

    def create(self, execute: Callable[[str], None]) -> None:
        """Make the table in the warehouse, before its first write, then say what to run next.

            job_days.create(execute)

        This method sends to the warehouse; the file's own create() only gives the Statement
        it sends, such as create_table(job_days, may_exist=True).

        create_table(..., may_exist=True) gives CREATE EXTERNAL TABLE IF NOT EXISTS, so a table
        already there keeps its rows, columns and file format as they are. create(execute) adds
        the send and the action to admin/log.csv and records the Project's Lineage state. When
        the log says the table was created in another format than its file's stored_as=, it
        says so, and what to do. It reads nothing from the warehouse, so for a table created
        any other way, run project.check(query), which compares the two.

        It refuses a table of any Database but the Dev and Prod ones in admin/databases.py,
        one whose create() doesn't give CREATE EXTERNAL TABLE, one whose location= still holds
        a name to fill in, such as <LOCATION>, and one with a Script tag still to answer,
        sending nothing."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        with table_read_afresh(self, "create(execute)") as table:
            _check_dev_or_prod(table._name, project.Project(root))
            check_columns(table)
            _check_location_filled_in(table, shown)
            table._logic.check_tags_answered()
            made = table._logic.create()
            # You send the SET line of a variable in location= first, as help(Table) says.
            table._logic.check_hivevars_set(
                [made], None, set_first=hive_variables_in(table._location or ""))
            _check_makes_the_external_table(table._name, shown, made)
            run_execute(made, _logged_sends(table, execute))
            created_as = _format_created(root, table._name)
            compare_them = ": project.check(query) compares that with the file's."
            format_lines = []
            if created_as not in (None, table._stored_as):
                compare_them = "."
                format_lines = ["Before you act on the next line, run project.check(query), "
                                "which reads the format from the warehouse itself. In a "
                                'notebook in admin/, project is Project("..").',
                                other_format_line(table, shown, created_as,
                                                  "According to the CREATE in "
                                                  "admin/log.csv, ")]
        _log_action(root, "create", self._name, f"sent create() of {shown}")
        print("\n".join([
            f"Sent create() of {shown}. If {self._name} was there already, it is as it was, "
            f"its file format too{compare_them}",
            *(format_lines or ["Next, check the table's rows with its preview(query), then "
                               "save them with its write(execute)."]),
            *record_the_tables_lineage_state(root, f"{shown} create(execute)")]))

    def write(self, execute: Callable[[str], None]) -> None:
        """Send the file's session_settings() when it has them, then each write through
        your execute in order. Send "dynamic_partitions" once before a write that fills
        Partitions from its rows. It skips a Python step, and prints and logs that: run
        it yourself to save its rows. A Script tag still to answer stops it before anything is
        sent. In a Scheduled run's Loop, a CURRENT_DATE or CURRENT_TIMESTAMP in the Hive is
        sent as the Run day."""
        with table_read_afresh(self, "write(execute)") as table:
            writes = table._writes("write(execute)")
            settings = table._logic.session_settings
            table._send_writes(writes, settings() if settings is not None else None, execute)

    def _send_writes(self, writes: list[Statement | UncheckedStatement | PythonStep],
                     settings: SessionSettings | None, execute: Callable[[str], None]) -> None:
        """Send exactly the writes built and checked for this table and Run day."""
        self._logic.check_tags_answered()
        self._logic.check_hivevars_set(writes, settings)
        execute = _logged_sends(self, execute)
        if settings is not None:
            run_execute(settings, execute)
        if any(kinds.kind(each) == kinds.WRITE and settings_needed(each) for each in writes):
            run_execute(hive_settings("dynamic_partitions"), execute)
        for each in writes:
            if kinds.kind(each) != kinds.PYTHON:
                run_execute(each, execute)
                continue
            passed_over = f"passed over the Python step {step_where(each)}"
            print(f"{self._name}: write(execute) {passed_over}, and saved no rows for it. Run "
                  "that function yourself, then save the rows it gives back. A Scheduled run "
                  "saves them for you when python_step is given rows=.")
            _log_action(self._logic.file_path().parents[2], "write", self._name, passed_over)

    def lineage(self) -> tuple[Path, Path]:
        """Draw where each column the file's write() saves comes from, as an HTML page and a
        Markdown twin, into the lineage/ folder beside the table's file, named by the time
        and the table, such as tables/mart_dev/lineage/20260925-143000-job_days.html: the
        two paths, HTML first. Each Statement shows the Session settings write(execute) sends
        before it."""
        file = self._logic.file_path()
        when = unchecked.now()
        html_path = (file.parent / "lineage"
                     / f"{when.strftime(unchecked.TIME_IN_A_NAME)}-{file.stem}.html")
        made_by = f"{file.stem}.lineage()"
        footer = lineage_footer(when, scripts_commit(file.parent), [], made_by=made_by)
        with table_read_afresh(self, "lineage()") as table:
            writes = table._writes("lineage()")
            ordered = in_order(list(zip(writes, _write_names(len(writes)))))
            session_settings = table._logic.session_settings
            given = [session_settings()] if session_settings is not None else []
            settings = [[] if kinds.kind(write) == kinds.PYTHON else given
                        for write, _ in ordered]
            return write_lineage(ordered, table._name, html_path, footer, settings,
                                 made_by=made_by)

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
        with table_read_afresh(self, "export()") as table:
            text, hivevar_values, steps_in_words = exported_hive(table)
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
        first and says where. It keeps the prod copy's location=, though, since a table in the
        warehouse stays in its folder whatever the file says. promote() adds a line to
        admin/log.csv.

        A Scheduled run that imports the dev file, or loads it by name, as one made before 9
        does, still writes the dev table: promote() names each one and the line to change in
        it, and edits none. It says of one that takes the table by table_reference(...) that it
        still reads it, and names none for its leave_out=. When the prod copy's .hql is there
        and isn't its Hive any more, promote() gives the export() that writes it again.

        Before any file is written, it refuses a PROD whose "location_root" is missing or
        still to fill in, and one whose "location_root" gives the prod copy the dev table's
        own folder. It prints a line for each Decision line still open, and for a converted
        table whose compare with its original failed or wasn't run, and carries on."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        this_project = project.Project(root)
        dev, prod = this_project.dev, this_project.prod
        _check_promoted_from_dev(self._name, dev, prod)
        short = split_table_name(self._name)[1]
        prod_name = f"{prod['database']}.{short}"
        with table_read_afresh(self, "promote()") as table:
            location = table._location
        prod_location = _location_in_prod(self._name, location, dev, prod, prod_name)
        prod_file = root / project.table_file_path(prod_name)
        kept_location = _location_the_prod_copy_keeps(prod_file, prod_location, location, dev)
        location_lines = []
        if kept_location is not None:
            location_lines = [f"Kept {prod_name}'s location, {kept_location}, as its file has "
                              f"it. promote() would give a new table {prod_location}."]
            prod_location = kept_location
        prod_text = _prod_copy_text(root, file, dev, prod, location, prod_location)
        if prod_location is not None:
            prod_text = _with_its_location(prod_text, prod_name, prod_location,
                                           file.relative_to(root).as_posix())
        copies = {prod_file: prod_text}
        blocks = root / project.BLOCKS
        for block in blocks_read(root, file):
            copies[blocks / PROD_BLOCKS_PACKAGE / block.relative_to(blocks)] = (
                _prod_copy_text(root, block, dev, prod, None, None))
        lines_printed = _write_prod_copies(root, prod_name, copies) + location_lines
        still_open = project.open_decision_lines(file, file.relative_to(root).as_posix())
        lines_printed += still_open
        if still_open:
            lines_printed.append("The prod copy has the same open Decision lines. Answer them "
                                 "in the dev file, then run promote() again. Until you do, "
                                 "the prod copy's create() and write() still send what it "
                                 "holds: only an unanswered Script tag or COLUMNS line stops "
                                 "them.")
        lines_printed += _lines_on_its_compare(root, file, self._name)
        lines_printed += _scheduled_runs_to_change(root, self._name, prod_name)
        lines_printed += _loads_of_no_prod_table(root, copies)
        # First, as it has the prod copy imported as it is written now.
        recorded = _record_the_prod_copys_lineage_state(this_project, prod_name, copies)
        lines_printed += _line_of_its_older_hql(this_project, prod_name)
        print("\n".join([*lines_printed, *recorded]))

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
        says what it did. The notebook's own table has the new columns too, such as
        job_days.fails, with no restart.

        If a Statement fails, the file and the log hold the changes made before it, and
        change() prints the ones left. Call change() again with only those.

        It refuses a call that gives no change, drop_table=True with another change, a column
        the table hasn't got, a partition column, a new name another column has, a type Hive 3
        refuses, and a column to add that the table has already, before anything is sent or
        written."""
        adds, renames, retypes = add_columns or {}, rename or {}, retype or {}
        call = _change_call(self, adds, renames, retypes, add_partitions, drop_table)
        _check_a_change_given(call, [adds, renames, retypes], add_partitions, drop_table)
        with table_read_afresh(self, call) as table:
            try:
                table._change(execute, call, adds, renames, retypes, add_partitions,
                              drop_table)
            finally:
                self._columns = dict(table._columns)  # what the notebook holds, as its file

    def _change(self, execute: Callable[[str], None], call: str, adds: dict[str, str],
                renames: dict[str, str], retypes: dict[str, str],
                add_partitions: Condition | list[Condition] | None, drop_table: bool) -> None:
        """Make the changes `call` gives, to the table as its file is on disk now."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        text = text_to_edit(file)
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
        """Move the table's file, its exports, original Hive and compare report into
        admin/removed/<time>-<db>.<table>/, deleting nothing, then record the Project's
        Lineage state and say what it moved. The table in the warehouse stays as it is: drop
        it first with job_days.change(execute, drop_table=True). To bring the table back, move
        its files back. It refuses a table that another table's file, a Building block or a
        Scheduled run imports, or that a Scheduled run loads by name, naming each."""
        file = self._logic.file_path()
        root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
        shown = file.relative_to(root).as_posix()
        _check_nothing_imports(root, file, self._name)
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
                         *record_the_tables_lineage_state(root, f"{shown} remove()",
                                                          fix=_RECORD_IT_AGAIN)]))

    def _writes(self, call: str) -> list[Statement | UncheckedStatement | PythonStep]:
        """What the file's write() gives, as a list, each one checked as one a table can
        send."""
        return writes_of(self._name, self._logic, call)


@contextlib.contextmanager
def table_read_afresh(table: SavedTable, call: str) -> Iterator[SavedTable]:
    """While the block runs, the table as its file is on disk now, with the Building blocks and
    tables it imports. What the notebook has imported stays as it was. Work inside the block: a
    function of the file that imports as it runs reads the files again too. Refused, with its
    error, when the file no longer imports."""
    if "__file__" not in table._logic._file_names:
        yield table  # A SavedTable made in a notebook cell, which has no file to read.
        return
    file = table._logic.file_path()
    name = table_name_from_file(file)
    if table._logic._file_names.get("__name__") != f"{project.TABLES}.{name}":
        yield table  # Made in a file that isn't a table's own.
        return
    root = file.parents[2]  # tables/<db>/<table>.py is in the Project's folder
    with project.files_read_afresh(root):
        yield _table_in_its_file(root, name, call)


def _table_in_its_file(root: Path, name: str, call: str) -> SavedTable:
    """The Saved table `name`, its file imported now, or the refusal giving its error."""
    try:
        return project.Project(root).table(name)
    # Whatever stops the user's file, the refusal names the file and gives its error.
    except Exception as error:  # noqa: BLE001
        shown = project.table_file_path(name)
        error_message = one_line_message(error)
        if isinstance(error, ImportError) and error.path:
            # The path of the module it imports from, whose name it gives already.
            error_message = error_message.removesuffix(f" ({error.path})")
        refuse(what=f"{name}: {call} can't read {shown}, as it no longer imports: "
               f"{type(error).__name__}: {error_message.rstrip('.')}.",
               why=f"{call} reads the table's file, and the Building blocks it imports, as "
               "they are on disk now.",
               fix=f"Fix the error in {shown}, or in the file it names, save it, then try "
               "again.",
               error=ValueError)


def run_day_open() -> datetime.date | None:
    """The Run day of the `with log.day(day):` block that is running, or None outside one."""
    return logs.RUN_DAYS_OPEN[-1] if logs.RUN_DAYS_OPEN else None


def _logged_sends(table: SavedTable, send: Callable[[str], object]) -> Callable[[str], object]:
    """Your query or execute, `send`, logging each send for the table, and sending the Run day
    in place of Hive's own today inside a Scheduled run's Loop."""
    logged = project_log.logged_sends(table._logic.file_path(), table._name, send)
    return project_log.sends_as_of(run_day_open(), logged)


def _check_location_filled_in(table: SavedTable, shown: str) -> None:
    """Refuse a location= that still holds a name to fill in, such as <LOCATION>."""
    placeholder_left = PLACEHOLDER.search(table._location or "")
    if placeholder_left:
        refuse(what=f"{table._name}'s location in {shown} is {table._location}, with "
               f"{placeholder_left.group()} still to fill in.",
               why="Hive would make the table in a folder of that name.",
               fix=f"In {shown}, write the table's own folder as location=, such as "
               f'"{location_under("/data/your_team", table._name)}", then try again.',
               error=ValueError)


def _check_dev_or_prod(name: str, project: project.Project) -> None:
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
               "its location=. Then try again.",
               error=ValueError)


def _steps(table: SavedTable, call: str
           ) -> list[tuple[str, str, Statement | SessionSettings | UncheckedStatement
                           | PythonStep]]:
    """Each step of the table's logic, in the order it is sent: its name, its heading in the
    .hql, and what is sent. create() comes first, then session_settings(), each when the file
    has it, then each write. `call` is what a refusal of the file's write() names."""
    logic = table._logic
    steps = []
    if hasattr(logic, "create"):
        steps.append(("create()", "create()", logic.create()))
    settings = logic.session_settings
    if settings is not None:
        steps.append(("session_settings()", "session_settings()", settings()))
    writes = table._writes(call)
    steps += [(name, name, write) for name, write in zip(_write_names(len(writes)), writes)]
    return steps


def _format_created(root: Path, name: str) -> str | None:
    """The file format the table has in the warehouse, by the Project's log: the one its first
    CREATE since the last DROP gave, as CREATE ... IF NOT EXISTS leaves a table already there as
    it is. None when the log holds no such CREATE. A send that failed counts for nothing."""
    sent: list[str] = []
    for row in project_log.logged_rows(root):
        if row["table"] != name:
            continue
        if row["kind"] == project_log.SENT:
            sent.append(row["what"])
        elif row["what"].startswith(project_log.FAILED) and sent:
            sent.pop()
    created_as = None
    for hive in sent:
        done = project_log.what_it_does(hive)
        created, dropped = _CREATED_AS.search(done), _DROPPED.search(done)
        if dropped and dropped["table"].lower() == name.lower():
            created_as = None
        elif created and created["table"].lower() == name.lower() and created_as is None:
            created_as = created["format"]
    return created_as


def other_format_line(table: Table, shown: str, in_the_warehouse: str,
                      known_from: str = "") -> str:
    """What to do about a Saved table the warehouse holds in another file format,
    `in_the_warehouse`, than its file, `shown`, gives. `known_from` says what told the format
    when the warehouse itself didn't, such as "According to the CREATE in admin/log.csv, "."""
    ours = table._stored_as
    how_to_keep_it = ""
    if in_the_warehouse in FILE_FORMATS:
        how_to_keep_it = (
            "To leave the warehouse's table as it is, write "
            f"stored_as={python_literal(in_the_warehouse)} in that file. ")
    return (f"{known_from}{table._name} is stored as {in_the_warehouse} in the warehouse, "
            f"but {shown} says {ours}. {how_to_keep_it}"
            f"To have it in {ours}, make it again. Making it again deletes the table and all "
            "its rows, so first make sure its write can give every row again. Then set "
            f"table = project.table({python_literal(table._name)}), and run "
            "table.change(execute, drop_table=True), table.create(execute) and "
            "table.write(execute). A write that fills only some days gives back those days "
            "alone: run it for each day, as a Scheduled run's Loop does.")


def exported_hive(table: SavedTable) -> tuple[str, dict[str, str], str]:
    """The .hql text, Hivevar values and steps to report, for both export and convert."""
    file = table._logic.file_path()
    if not needs_columns(table):
        steps = _steps(table, "export()")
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
    """Each write's name in a lineage, as export() heads it: write(), or write()[0] and
    on, for several."""
    if count == 1:
        return ["write()"]
    return [f"write()[{index}]" for index in range(count)]


# What to do once whatever stopped a recording is fixed, after promote() and remove(), which
# leave the user no table of their own to export: this records the state of every table.
_RECORD_IT_AGAIN = ("Once the error is fixed, run project.refresh_reference_sheet() in "
                    "admin/workbench.ipynb: it records the Lineage state too.")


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


def _location_in_prod(name: str, location: str | None, dev: dict[str, str],
                      prod: dict[str, str], prod_name: str) -> str | None:
    """The folder of the prod copy of the dev table `name`, at `location`: the same place under
    PROD's location_root as it has under DEV's, or <PROD's>/<db>.db/<table> for one outside
    DEV's. Refused when PROD gives no location_root, or the dev table's own folder."""
    prod_root = prod.get("location_root", "").strip()
    fix = ('Write a folder for your Prod Database alone as PROD\'s "location_root" in '
           'admin/databases.py, such as "/data/your_team/prod", then promote() again.')
    if not prod_root or PLACEHOLDER.search(prod_root):
        ending = f": it is {prod_root}." if prod_root else "."
        refuse(what=f'admin/databases.py\'s PROD gives no "location_root" yet{ending}',
               why="promote() puts the prod copy's files under it. Without it, the prod table "
               "could be made in the dev table's folder, or in no real one.",
               fix=fix, error=ValueError)
    if location is None:
        return None
    if _is_under(location, dev):
        prod_folder = _with_prod_names(location, dev, prod)
    else:
        prod_folder = location_under(prod_root, prod_name)
    if prod_folder.rstrip("/") == location.rstrip("/"):
        refuse(what=f"admin/databases.py's PROD \"location_root\" gives {prod_name} the folder "
               f"{location}, which is {name}'s own.",
               why="Two tables with one folder write over each other's rows.",
               fix=fix, error=ValueError)
    return prod_folder


def _is_under(location: str, settings: dict[str, str]) -> bool:
    """Whether `location` is in the folder a Database's settings give as its "location_root"."""
    location_root = settings.get("location_root", "").rstrip("/")
    return bool(location_root) and location.startswith(f"{location_root}/")


def _prod_copy_text(root: Path, file: Path, dev: dict[str, str], prod: dict[str, str],
                    location: str | None, prod_location: str | None) -> str:
    """The text of `file`'s prod copy: its `location`, when `prod_location` is given, written as
    that; each name of the Dev Database as the Prod one's, DEV's location_root as PROD's; and
    each Building block it imports as its prod copy, building_blocks.prod.<name>. The copy is
    written in UTF-8, so a comment naming another encoding is left out."""
    text = without_encoding_comment(text_to_edit(file))
    if location is not None and prod_location is not None:
        # The file may quote the location in either kind of quote, and end it in a /.
        written = python_literal(prod_location).replace("\\", r"\\")  # re.sub reads each \
        text = re.sub(rf"([\"']){re.escape(location)}/*\1", written, text)
    text = _with_prod_names(text, dev, prod)
    text = re.sub(rf"\b{project.BLOCKS}\.(?!{PROD_BLOCKS_PACKAGE}\b)(\w+)",
                  rf"{project.BLOCKS}.{PROD_BLOCKS_PACKAGE}.\1", text)
    return _with_prod_blocks_imported(root, text)


def _location_the_prod_copy_keeps(prod_file: Path, prod_location: str | None,
                                  dev_location: str | None, dev: dict[str, str]) -> str | None:
    """The location= the prod copy at `prod_file` has already, when it differs from
    `prod_location`, the one promote() would write, so promoting again keeps it. None when
    there is no prod copy, when its location is the same, isn't plain text, is still to fill
    in, or is a folder of the dev tables."""
    if prod_location is None or not prod_file.is_file():
        return None
    try:
        tree = ast.parse(prod_file.read_bytes())
    except SyntaxError:
        return None
    given = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            given += [keyword.value for keyword in node.keywords if keyword.arg == "location"]
    if len(given) != 1 or not isinstance(given[0], ast.Constant):
        return None
    location = given[0].value
    if not isinstance(location, str) or PLACEHOLDER.search(location):
        return None
    folder = location.rstrip("/")
    if folder in (prod_location.rstrip("/"), (dev_location or "").rstrip("/")):
        return None
    return None if _is_under(location, dev) else location


def _with_its_location(text: str, prod_name: str, prod_location: str, shown: str) -> str:
    """The text of the table's prod copy with its call's location= written as `prod_location`,
    however the dev file, `shown`, builds it, such as ROOT + "/job_days" with ROOT a dev
    folder. Refused when the call has no location= of its own to write."""
    values = []
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.Call):
            continue
        first = node.args[0] if node.args else None
        if isinstance(first, ast.Constant) and first.value != prod_name:
            continue  # A call that makes another table.
        values += [keyword.value for keyword in node.keywords if keyword.arg == "location"]
    if len(values) != 1:
        refuse(what=f"promote() can't find exactly one location= for the table in {shown}.",
               why="It writes the prod table's own folder there. Without it, the prod copy "
               "could keep the dev table's folder.",
               fix=f"In {shown}, write location= once, in the SavedTable(...) call itself, "
               "then promote() again.",
               error=ValueError)
    [value] = values
    if isinstance(value, ast.Constant) and value.value == prod_location:
        return text
    return _with_nodes_rewritten(text, [(value, python_literal(prod_location))])


def _with_prod_names(text: str, dev: dict[str, str], prod: dict[str, str]) -> str:
    """The text with DEV's location_root written as PROD's, then each name of the Dev Database
    as the Prod one's."""
    dev_root = dev.get("location_root", "").rstrip("/")
    prod_root = prod.get("location_root", "").rstrip("/")
    if dev_root and prod_root:
        text = re.sub(rf"{re.escape(dev_root)}(?=[/\"'])", prod_root, text)
    return re.sub(rf"\b{re.escape(dev['database'])}\b", prod["database"], text)


def _with_prod_blocks_imported(root: Path, text: str) -> str:
    """The text with each `from building_blocks import the_day` that names a Building block
    importing it from building_blocks.prod. A name that is no Building block's file, such as
    one building_blocks/__init__.py defines, is still imported as it was."""
    edits = []
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level or node.module != project.BLOCKS:
            continue
        blocks = [alias for alias in node.names
                  if (root / project.BLOCKS / f"{alias.name}.py").is_file()]
        others = [alias for alias in node.names if alias not in blocks]
        prod_package = f"{project.BLOCKS}.{PROD_BLOCKS_PACKAGE}"
        if blocks and others:
            # On one line, so it stands wherever the one import did.
            kept = ast.unparse(ast.ImportFrom(project.BLOCKS, others, 0))
            from_prod = ast.unparse(ast.ImportFrom(prod_package, blocks, 0))
            edits.append((node, f"{kept}; {from_prod}"))
        elif blocks:
            # Only the package's name changes, so its lines and comments stay as written.
            written = ast.get_source_segment(text, node) or ""
            edits.append((node, written.replace(project.BLOCKS, prod_package, 1)))
    return _with_nodes_rewritten(text, edits)


def _with_nodes_rewritten(text: str, edits: list[tuple[ast.stmt | ast.expr, str]]) -> str:
    """The text with each node written as the text beside it, and nothing else changed."""
    data = text.encode("utf-8")
    starts = _line_starts(data)
    return _with_spans_rewritten(data, [(*_node_span(starts, node), written)
                                        for node, written in edits])


def _with_spans_rewritten(data: bytes, edits: list[tuple[int, int, str]]) -> str:
    """The text of a file's bytes with each (start, end, written) of `edits` made, the last
    first, so each start still holds."""
    for start, end, written in sorted(edits, reverse=True):
        data = data[:start] + written.encode("utf-8") + data[end:]
    return data.decode("utf-8")


def _node_span(starts: list[int], node: ast.stmt | ast.expr) -> tuple[int, int]:
    """Where a node starts and ends in its file's bytes, whose lines start at `starts`."""
    return (starts[node.lineno - 1] + node.col_offset,
            starts[node.end_lineno - 1] + node.end_col_offset)


def _line_starts(data: bytes) -> list[int]:
    """Where each line of a file's bytes starts, as ast counts a line's columns in bytes."""
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    return starts


# How a result in a converted table's .compare.md starts: its rows matched, they differed, or it
# was never sent, as a value only the user's program fills was missing.
PASSED = "Passed: "
FAILED = "Failed: "
NOT_COMPARED = "Not compared: "


def _lines_on_its_compare(root: Path, file: Path, name: str) -> list[str]:
    """A line saying a converted table's compare failed, that there is none yet, or that it
    couldn't check every Partition asked for; no line for a table with no .original.hql to
    compare, or one that passed."""
    if not file.with_suffix(".original.hql").is_file():
        return []
    report = file.with_suffix(".compare.md")
    shown = report.relative_to(root).as_posix()
    results = report.read_text(encoding="utf-8").splitlines() if report.is_file() else []
    if any(line.startswith(FAILED) for line in results):
        return [f"The compare of {name} failed: read {shown} before you write the prod "
                "table."]
    passed = any(line.startswith(PASSED) for line in results)
    not_compared = any(line.startswith(NOT_COMPARED) for line in results)
    if passed and not_compared:
        return [f"The compare of {name} passed on some rows and couldn't check others: read "
                f"the result marked Not compared in {shown}."]
    if not results or not_compared:
        return [f"No compare has checked {name} against its original yet: in "
                "admin/onboarding.ipynb, run "
                f"onboarding.compare(project.table({python_literal(name)}), query=query)."]
    return []


def _write_prod_copies(root: Path, prod_name: str, copies: dict[Path, str]) -> list[str]:
    """Write each prod copy in `copies`, its path and its text, and log it, after moving each
    one there already that differs into admin/removed/, at its own path below a new folder.
    Gives a line for each file moved and written. If anything fails, every file goes back to
    how it was, but never admin/log.csv, which another run may have added to since."""
    archive = new_archive_path(root, prod_name, unchecked.now())
    archive_shown = archive.relative_to(root).as_posix()
    database = split_table_name(prod_name)[0]
    changed_folders = (f"{project.TABLES}/{database}",
                       f"{project.BLOCKS}/{PROD_BLOCKS_PACKAGE}", archive_shown)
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


def _line_of_its_older_hql(this_project: project.Project, prod_name: str) -> list[str]:
    """A line when the prod copy's `.hql` isn't the Hive of the copy just written: what runs
    that file, such as a scheduler, would go on with the logic from before."""
    hql = (this_project.root / project.table_file_path(prod_name)).with_suffix(_HIVE_FILE_END)
    if not hql.is_file():
        return []
    try:
        table = this_project.table(prod_name)
    # Whatever stops its import, the recording of the Lineage state has said so.
    except Exception:  # noqa: BLE001
        return []
    if project.is_its_hive(hql, table):
        return []
    return [f"{hql.relative_to(this_project.root).as_posix()} still holds the Hive from "
            f"before: run {export_call(prod_name)}."]


def export_call(name: str) -> str:
    """The call that writes a table's `.hql` again, wherever the notebook imports it from."""
    return f"project.table({python_literal(name)}).export()"


def _scheduled_runs_to_change(root: Path, dev_name: str, prod_name: str) -> list[str]:
    """For each Scheduled run's notebook, or .py file beside it, that imports the table
    `dev_name`'s file, or loads it by name, its path and each line to change, with the line for
    `prod_name` in its place: one that only reads the table says so, and its name in leave_out=
    stays. Where one would still import that file with those lines changed, as one holding from
    tables.mart_dev import job_days would, its path and the import to write."""
    dev_module = f"tables.{dev_name}"
    dev_table = re.compile(rf"\b{re.escape(dev_name)}\b", re.IGNORECASE)
    import_line = re.compile(rf"^\s*(from|import)\s+{re.escape(dev_module)}\b")
    quoted_name = quoted_name_pattern(dev_name)
    runs = [path for path in files_importing(root, dev_module)
            if path.is_relative_to(root / SCHEDULED_RUN.folder)]
    dev_file, prod_file = project.table_file_path(dev_name), project.table_file_path(prod_name)
    found = []
    for path in sorted({*runs, *runs_loading(root, dev_name)}):
        run = path.relative_to(root).as_posix()
        still_writes = f"{run} still writes {dev_name}"
        still_imports = False
        for code in code_texts(path):
            lines = code.splitlines()
            left_out, only_read = _lines_left_out_and_read(code, dev_name)
            for place, line in enumerate(lines):
                if place in left_out or not (import_line.search(line)
                                             or quoted_name.search(line)):
                    continue
                lines[place] = dev_table.sub(prod_name, line)
                what_to_do = f"{still_writes}: change its line"
                if place in only_read:
                    what_to_do = (f"{run} still reads {dev_name}. If it should read "
                                  f"{prod_name}, change its line")
                found.append(f"{what_to_do}\n    {line.strip()}\nto\n"
                             f"    {lines[place].strip()}")
            if dev_module in modules_in_code("\n".join(lines)):
                still_imports = True
        if still_imports:
            found.append(f"{still_writes}: where it imports {dev_file}, import {prod_file} in "
                         f"its place, as in\n    from tables.{prod_name} import "
                         f"{split_table_name(prod_name)[1]}")
    return found or [f"No Scheduled run imports {dev_file}."]


def _lines_left_out_and_read(code: str, name: str) -> tuple[set[int], set[int]]:
    """The lines of a run's code, each by its place from 0, that hold the table `name` in quotes
    for leave_out= alone, as the run builds no write of it, and those that hold it for
    table_reference(...) alone. None of code Python can't read, such as a cell with a %magic."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set(), set()
    left_out, read = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "leave_out":
            left_out |= _places_of(name, node.value)
        elif isinstance(node, ast.Call) and function_called(node) == "table_reference":
            read |= _places_of(name, node)
    in_use = _places_of(name, tree) - left_out
    lines_in_use = {line for line, _ in in_use}
    lines_with_another_use = {line for line, _ in in_use - read}
    return ({line for line, _ in left_out} - lines_in_use,
            lines_in_use - lines_with_another_use)


def _places_of(name: str, code: ast.AST) -> set[tuple[int, int]]:
    """The line, from 0, and the column of each text in `code` that is the table's name."""
    return {(node.lineno - 1, node.col_offset) for node in ast.walk(code)
            if isinstance(node, ast.Constant) and str(node.value).lower() == name.lower()}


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


def _loads_of_no_prod_table(root: Path, copies: dict[Path, str]) -> list[str]:
    """A line for each table a prod copy loads by name that has no file, as its dev table isn't
    promoted yet: the copy imports, and its write() would stop at that load."""
    from .upgrade_tables import tables_loaded  # it imports the Project, which imports this file

    lines = []
    for path, text in copies.items():
        for name in dict.fromkeys(name for name, _ in tables_loaded(ast.parse(text))):
            if not (root / project.table_file_path(name)).is_file():
                lines.append(
                    f"{path.relative_to(root).as_posix()} loads {name}, which has no file yet, "
                    "so its write() would stop there: promote that table's dev file, then "
                    "promote this one again.")
    return lines


def _record_the_prod_copys_lineage_state(project: project.Project, prod_name: str,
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
                                           f"tables/{database}/{short}.py promote()",
                                           fix=_RECORD_IT_AGAIN)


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
            written = bytes_to_write(file_with_columns_changed(
                text_to_edit(file), t, step.added, step.changed, shown))
            replace_file(file, written)
            # A prod copy gets its new hash, so check() doesn't call this an edit by hand. One
            # edited by hand before keeps its old hash, and check() still names it.
            if _prod_copy_hashes(root).get(shown) == _short_hash(before):
                said += f"; wrote {_with_git_hash(shown, written)}"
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
            refuse(what=f"{call}: {t._name} has a column {column} already, in its file.",
                   why="add_columns= adds a column to the file and to the warehouse's table.",
                   fix="If only the warehouse's table hasn't got it, as after a promote(), run "
                   f"run_execute({add_columns_call(t._name)}, execute). Otherwise give the new "
                   f"column a name no other column has, or change {column} with rename= or "
                   "retype=. If a change() that stopped added it, leave it out of this call.",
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


def add_columns_call(name: str) -> str:
    """The Admin statement that adds each column a table's file has and the warehouse's table
    hasn't, as Python."""
    return f"admin.add_columns(project.table({python_literal(name)}), query=query)"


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
                  f"This notebook's {t._alias} has this change too. Edit preview() and "
                  "write() yourself: give a column you added a value in their SELECT, and a "
                  "renamed one its new name."]
    return lines


def file_with_columns_changed(text: str, t: Table, added: dict[str, str],
                              changed: dict[str, tuple[str, str]], shown: str) -> str:
    """The table file's text with `added` written into its columns= before the partition
    columns, and each column of `changed` written with its new name and type there and in the
    SavedTable(...) call's lists, such as key=; nothing else of it edited."""
    call, columns = table_columns_call(text, t, shown)
    data = text.encode("utf-8")
    starts = _line_starts(data)
    edits = []
    for column, (name, column_type) in changed.items():
        for keyword in call.keywords:
            for constant, written in column_constants(keyword, column, name, column_type):
                edits.append((*_node_span(starts, constant), written))
    if added:
        new_lines = [f"{python_literal(column)}: {python_literal(column_type)}"
                     for column, column_type in added.items()]
        partition_keys = [key for key in columns.keys
                          if isinstance(key, ast.Constant) and key.value in t._partitioned_by]
        if partition_keys:
            at, _ = _node_span(starts, partition_keys[0])
            edits.append((at, at, ", ".join(new_lines) + ", "))
        else:
            _, at = _node_span(starts, columns.values[-1])
            edits.append((at, at, ", " + ", ".join(new_lines)))
    return _with_spans_rewritten(data, edits)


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


def _check_nothing_imports(root: Path, file: Path, name: str) -> None:
    """Refuse removing the table in `file` while another table's file, a Building block or a
    Scheduled run imports it or loads it by name, naming each."""
    module = f"{project.TABLES}.{table_name_from_file(file)}"
    importing = [path.relative_to(root).as_posix() for path in files_importing(root, module)]
    loading = [path.relative_to(root).as_posix() for path in files_loading(root, name)
               if path != file]
    loading = [run for run in loading if run not in importing]
    reasons = []
    if importing:
        verb = singular_or_plural(len(importing), "imports", "import")
        reasons.append(f"{in_words(importing)} {verb} it")
    if loading:
        verb = singular_or_plural(len(loading), "loads", "load")
        reasons.append(f"{in_words(loading)} {verb} it by name")
    readers = importing + loading
    if readers:
        them = readers[0] if len(readers) == 1 else "each of those files"
        refuse(what=f"{name} can't be removed: {', and '.join(reasons)}.",
               why="remove() moves the table's file away, and whatever imports or loads it "
               "would stop at that line.",
               fix=f"In {them}, read another table in its place, or remove what no longer "
               "needs it, then try again.",
               error=ValueError)


def _module_file(name: str) -> Path | None:
    """The file the imported module `name` was read from, or None for one with no file."""
    file = getattr(sys.modules.get(name), "__file__", None)
    if file is None:
        return None
    return Path(file).resolve()


# The line of a table's file that keeps Scheduled runs from writing it for what reads it.
WRITTEN_BY_RUNS = "WRITTEN_BY_RUNS"
# While project.build_run() builds a Scheduled run, True: what a table's create() or write()
# gives then is to be sent, so a Script tag still to answer is refused.
_BUILDING_A_RUN = False
# True while the run being built was made before Toolbox 9, and is built as it was then.
_MADE_EARLIER = False


@contextlib.contextmanager
def building_a_run(*, made_before_9: bool = False) -> Iterator[None]:
    """While the block runs, a table's logic gives no create() or write() with a Script tag
    still to answer. Outside it, hive(), export() and the lineage show the tag.

    A write whose Hive reads a variable nothing sets is refused too. In a run `made_before_9`
    it is only warned of, as the run's own cell may send the SET line."""
    # one build at a time; what was before comes back after
    global _BUILDING_A_RUN, _MADE_EARLIER
    before = _BUILDING_A_RUN, _MADE_EARLIER
    _BUILDING_A_RUN, _MADE_EARLIER = True, made_before_9
    try:
        yield
    finally:
        _BUILDING_A_RUN, _MADE_EARLIER = before


def is_run_made_before_9() -> bool:
    """Whether the run being built was made before Toolbox 9."""
    return _MADE_EARLIER


def answered_tags(tags: dict[str, object]) -> list[str]:
    """The NAME of each Script tag a table's TAGS answers: each but those still holding the
    tag itself."""
    return [name for name, answer in tags.items()
            if not (isinstance(answer, str) and tag_name(answer) is not None)]


def _tags_held(statement: object, waiting: list[str]) -> list[str]:
    """Which of these Script tags a Statement's Hive holds; none where it can't be built, as
    sending it stops at that."""
    if kinds.kind(statement) in (None, kinds.PYTHON, kinds.SETTINGS):
        return []
    try:
        hive = to_hive(statement)
    # Whatever stops it stops it again where it is sent.
    except Exception:  # noqa: BLE001
        return []
    return [name for name in dict.fromkeys(TAG.findall(hive)) if name in waiting]


def variables_set_by(lines: list[str]) -> dict[str, str]:
    """The value each SET line of a table's session settings gives, without sending it, by its
    variable's namespace and name, such as hiveconf:run_day for SET run_day=2026-09-24. One
    that reads a variable set before it has that one's value in place."""
    found: dict[str, str] = {}
    for line in lines:
        name, _, value = line.removeprefix("SET ").partition("=")
        found[name_with_namespace(name.strip(), OF_A_BARE_SET)] = with_variables_filled_in(
            set_value_read_from(value), found)
    return found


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

    @property
    def is_written_by_runs(self) -> bool:
        """Whether a Scheduled run that reads the table writes it first. A file that says
        WRITTEN_BY_RUNS = False keeps its table read only, but for a run that names its write
        itself: another job writes it."""
        return self._file_names.get(WRITTEN_BY_RUNS, True) is not False

    def file_path(self) -> Path:
        """The table's own file, the one that called SavedTable(...); refused for a table made
        in a notebook cell, which has none."""
        if "__file__" not in self._file_names:
            refuse(what=f"{self._table_name} was made in a notebook cell, so it has no file.",
                   why="What you called logs in the table's Project or writes beside the "
                   "table's file.",
                   fix="Move SavedTable(...) and its functions into the table's own file, "
                   "tables/<db>/<table>.py, and import the table from there.",
                   error=ValueError)
        return Path(self._file_names["__file__"]).resolve()

    def check_tags_answered(self) -> None:
        """Refuse to send the table's Hive while the file still leaves a Script tag to answer,
        naming its Decision line, or gives one a value that would match no row. Hive would read
        the tag as text."""
        if not isinstance(self._file_names.get("TAGS"), dict):
            return
        self.check_answers()
        waiting = self.tags_to_answer()
        if waiting:
            self.refuse_to_send_tags(waiting)

    def tags_to_answer(self) -> list[str]:
        """Each Script tag the file leaves to answer, by the name the script gives it."""
        tags = self._file_names.get("TAGS")
        if not isinstance(tags, dict):
            return []
        answered = answered_tags(tags)
        return [name for name in tags if name not in answered]

    def mark_tags_to_answer(self, given: object) -> None:
        """Mark each Statement of `given`, what a function of a run made before 9 gave, whose
        Hive holds a Script tag the file leaves to answer: run_execute refuses to send it. A run
        that shows the Hive, or fills the tag in itself, goes on, and is told."""
        waiting = self.tags_to_answer()
        for each in items_of(given) if waiting else []:
            held = _tags_held(each, waiting)
            if not held:
                continue
            setattr(each, REFUSED_AS_SENT, functools.partial(self.refuse_to_send_tags, held))
            if not is_only_shown():
                print(f"Warning: the Hive of {self._table_name} holds the Script tag "
                      f"{in_words(held)} as text, as its file waits for your answer. Hive "
                      "would match no row with it. run_execute refuses to send it.")

    def refuse_to_send_tags(self, names_to_answer: list[str]) -> NoReturn:
        """Refuse to send the table's Hive with the Script tags of these names in it as text."""
        waiting = [project.decision_tag(name) for name in names_to_answer]
        names = project.unanswered_tag_decisions(self.file_path(), waiting)
        lines = [f"{name} = None" for name in names]
        # With no such line, an answer in the file works out to None.
        still = f"has the line {in_words(lines)}" if lines else "gives None"
        fix = (f"In {self._file_path()}, give each a value that isn't None, and save it. Then "
               "try again.")
        if lines:
            fix = (f"In {self._file_path()}, replace each None with the tag's value, as its "
                   "comment shows, and save it. Then try again.")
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
        is_quoted = project.tag_is_quoted_by_name(self.file_path())
        problems = []
        defaults: dict[str, dict[str, object]] = {}
        for name in answered_tags(tags):
            answer = tags[name]
            value = answer.default if isinstance(answer, Hivevar) else answer
            tag = project.decision_tag(name)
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
                         settings: SessionSettings | None,
                         set_first: Collection[str] = ()) -> list[str]:
        """Each variable the Statements `sent` hold, a Hivevar or a hiveconf, such as
        ${hivevar:run_day}, ${run_day} or ${hiveconf:run_day}, that neither hivevar(...) nor a
        SET line of `settings` gives a value, which Hive would leave as the text it is.
        `set_first` names those whose SET lines you send yourself, each as hivevar:run_day."""
        given = {*set_first}
        if isinstance(settings, SessionSettings):  # anything else is refused when it is sent
            given.update(variables_set_by(settings._lines))
        unset: dict[str, str] = {}
        for each in sent:
            if kinds.kind(each) in (None, kinds.PYTHON, kinds.SETTINGS):
                continue
            known = {*given, *[f"hivevar:{name}" for name in hivevar_values(each)]}
            for name, written in unset_variables_in(to_hive(each), known).items():
                unset.setdefault(name, written)
        problems = []
        for name, written in unset.items():
            problem = (f"Nothing sets {written}, so Hive would read it as text: write the "
                       f"value where {written} stands in {self._file_path()}, or give it one "
                       f"with SET {name}=... in session_settings()")
            if written == f"${{{name}}}" and name.startswith("hivevar:"):
                short = python_literal(name.removeprefix("hivevar:"))
                problem += (", or, for a value of each Scheduled run's own, with "
                            f"hivevars={{{short}: RUN_DATE}} in its project.build_run(...)")
            problems.append(problem)
        return problems

    def check_hivevars_set(self, sent: Iterable[Statement | UncheckedStatement | PythonStep],
                           settings: SessionSettings | None,
                           set_first: Collection[str] = ()) -> None:
        """Refuse to send Hive holding a variable that nothing gives a value, but for those of
        `set_first`, as hivevar_problems says."""
        self._refuse_to_send(self.hivevar_problems(sent, settings, set_first))

    def _refuse_to_send(self, problems: list[str]) -> None:
        """Refuse to send Hive that would run and match no row, for each of `problems`."""
        if not problems:
            return
        refuse(what=f"The Hive of {self._table_name} can't be sent to the warehouse as "
               f"{self._file_path()} gives it. {'. '.join(problems)}.",
               why="A WHERE could then match no row, and a write that replaces rows would "
               "leave the table with none.",
               fix=f"Change that value in {self._file_path()} and save it. Then try "
               "again.", error=ValueError)

    def _checked_write(self, write: Callable[[], Any]) -> Callable[[], Any]:
        """The file's write for a Scheduled run, whose Hivevars are checked once it is built."""
        @functools.wraps(write)
        def built_and_checked() -> Any:  # noqa: ANN401 - whatever the file's write gives
            written = write()
            settings = self.session_settings
            given = [f"hivevar:{name}" for name in names_hivevars_gives()]
            problems = self.hivevar_problems(
                items_of(written), settings() if settings is not None else None, given)
            if _MADE_EARLIER:
                self.mark_tags_to_answer(written)
                for problem in problems:
                    print(f"Warning for {self._table_name}. {problem}. If this run sends the "
                          "SET line itself first, change nothing.")
            else:
                self._refuse_to_send(problems)
            return written
        return built_and_checked

    def _function(self, name: str) -> Callable[[], Any]:
        """The file's function `name`, giving whatever the file's code gives; refused when the
        file has none, or when a Scheduled run asks for a Statement to send while a Script tag
        waits. hive(), export() and the lineage show the tag instead, and a run made before 9 is
        refused as it sends one (mark_tags_to_answer)."""
        if _BUILDING_A_RUN and not _MADE_EARLIER and name in ("create", "write"):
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
