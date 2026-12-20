"""SavedTable: a Saved table whose own file, `tables/<db>/<table>.py`, holds what writes it.

A source table's file holds its `Table(...)`. A Saved table's file holds a `SavedTable(...)`,
its Decision lines (`KIND = ...`, `WRITE = ...`, the lines a Project action rewrites), then
its logic, the functions `create`, `preview` and `write`. Each file is imported plainly, as
`from tables.mart_dev.job_days import job_days`, so nothing reads a file's text and runs it.

Import it as `from sqlglot_composer.tables_9 import SavedTable`. That name is a working one,
beside the old shell, and toolbox-9-build ticket 28 renames it (ADR 0018).
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

from .core.clauses import Statement
from .core.refusals import refuse
from .core.tables import Table


class SavedTable(Table):
    """A Saved table: a Table reference whose own file holds the logic that writes it.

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

    `to_hive(job_days.logic.write())` then gives:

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

    SavedTable(...) finds that file as the one that calls it, so you write nothing more than
    a Table(...) would take. Write it in the table's own file, as above, not inside a helper
    function or a class of your own: the file that calls SavedTable(...) is the one whose
    `create`, `preview` and `write` it takes.
    """

    def __init__(self, name: str, columns: dict[str, str | None], **arguments: Any) -> None:
        """Takes Table(...)'s arguments: `name`, `columns`, and its keywords, such as
        `partitioned_by`, `key` and `location`; see help(Table)."""
        super().__init__(name, columns, **arguments)
        # The file that wrote SavedTable(...) is the one calling this: its names are where its
        # logic is found. B1 lays the file out with no more than Table's arguments, so the
        # file isn't passed in.
        self.logic = Logic(name, sys._getframe(1).f_globals)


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
    def write(self) -> Callable[[], Statement]:
        """The file's `write`, the Statement that writes the table."""
        return self._function("write")

    def _function(self, name: str) -> Callable[[], Statement]:
        """The file's function `name`; refused when the file has none."""
        found: Callable[[], Statement] | None = self._file_names.get(name)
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
