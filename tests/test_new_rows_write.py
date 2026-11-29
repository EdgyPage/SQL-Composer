"""The New-rows write (Toolbox 8.10, ticket 12): INSERT_INTO(..., only_new_rows=True).

A History table's write that adds only the rows the table doesn't hold yet, row for row: a row
identical to one it holds, NULLs matching NULLs, is left out, and so is a second copy within one
write. It is one INSERT INTO, each piece read once: the new rows, each once, LEFT JOINed on
every column to the rows the table holds, = on a partition column its rows fill, and <=> on
the rest, keeping those with no match: a Partition named with partition={...} filters the
rows held by it, and whether Hive reads only the Partitions the rows land in otherwise is for
its Plan to say (ticket 16). A table with
no Partition is read whole by each write, which warns, with reads_whole_table=True its opt-out.
"""

from __future__ import annotations

import warnings

import pytest

import example_database
from example_database.executor import run_query
from sqlglot_composer import (
    FROM,
    GuardRefused,
    INSERT_INTO,
    SELECT,
    WHERE,
    Statement,
    Table,
    between,
    equals,
    statement,
    to_hive,
)
from example_database import job_runs

job_statuses = Table("ops.job_statuses",
                     columns={"job_id": "bigint", "status": "string", "dt": "string"},
                     partitioned_by=["dt"], location="/data/your_team/ops.db/job_statuses")
"""A Saved table, partitioned by day, that stores each job's statuses: in ops, so the Example
database's executor reads it beside job_runs."""

job_status_list = Table("ops.job_status_list",
                        columns={"job_id": "bigint", "status": "string"},
                        location="/data/your_team/ops.db/job_status_list")
"""The same with no Partition."""


def _new_statuses() -> Statement:
    """Each job's statuses over two days, as a New-rows write into job_statuses."""
    return statement(
        INSERT_INTO(job_statuses, only_new_rows=True),
        SELECT(job_runs.job_id, job_runs.status, job_runs.dt),
        FROM(job_runs),
        WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
    )


def test_a_new_rows_write_reads_each_piece_once_matching_partitions_with_equals() -> None:
    assert to_hive(_new_statuses()) == """\
INSERT INTO ops.job_statuses PARTITION(dt)
SELECT
  new_rows.*
FROM (
  SELECT DISTINCT
    job_runs.job_id,
    job_runs.status,
    job_runs.dt
  FROM ops.job_runs AS job_runs
  WHERE
    job_runs.dt BETWEEN '2026-09-23' AND '2026-09-24'
) AS new_rows
LEFT JOIN (
  SELECT DISTINCT
    job_id,
    status,
    dt,
    TRUE AS held
  FROM ops.job_statuses
) AS job_statuses
  ON new_rows.dt = job_statuses.dt
  AND new_rows.job_id <=> job_statuses.job_id
  AND new_rows.status <=> job_statuses.status
WHERE
  job_statuses.held IS NULL"""


def test_a_named_partition_filters_the_rows_held_by_its_value() -> None:
    s = statement(
        INSERT_INTO(job_statuses, partition={"dt": "2026-09-24"}, only_new_rows=True),
        SELECT(job_runs.job_id, job_runs.status),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, "2026-09-24")),
    )
    assert to_hive(s) == """\
INSERT INTO ops.job_statuses PARTITION(dt = '2026-09-24')
SELECT
  new_rows.*
FROM (
  SELECT DISTINCT
    job_runs.job_id,
    job_runs.status
  FROM ops.job_runs AS job_runs
  WHERE
    job_runs.dt = '2026-09-24'
) AS new_rows
LEFT JOIN (
  SELECT DISTINCT
    job_id,
    status,
    TRUE AS held
  FROM ops.job_statuses
  WHERE
    dt = '2026-09-24'
) AS job_statuses
  ON new_rows.job_id <=> job_statuses.job_id
  AND new_rows.status <=> job_statuses.status
WHERE
  job_statuses.held IS NULL"""


def _status_list(**opt_out: bool) -> Statement:
    """Each job's statuses, as a New-rows write into job_status_list, which has no Partition."""
    return statement(
        INSERT_INTO(job_status_list, only_new_rows=True, **opt_out),
        SELECT(job_runs.job_id, job_runs.status),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, "2026-09-24")),
    )


def test_a_table_with_no_partition_is_read_whole_which_warns_unless_opted_out() -> None:
    with pytest.warns(UserWarning, match=r"(?s)INSERT_INTO\(job_status_list, only_new_rows="
                      r"True\) reads every row ops.job_status_list holds.*"
                      r"reads_whole_table=True"):
        s = _status_list()
    assert "FROM ops.job_status_list\n) AS job_status_list" in to_hive(s)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _status_list(reads_whole_table=True)


@pytest.mark.parametrize("given", [{"only_new_rows": "yes"}, {"reads_whole_table": 1},
                                   {"reads_whole_table": True}])
def test_only_new_rows_and_its_opt_out_are_true_or_false_and_the_opt_out_needs_it(
        given: dict[str, object]) -> None:
    with pytest.raises((TypeError, ValueError), match=r"INSERT_INTO\(job_status_list"):
        INSERT_INTO(job_status_list, **given)


# --- The rows it adds, on the Example database's executor ------------------------------------


def _added(s: Statement, held: list[tuple[object, ...]],
           runs: list[tuple[object, ...]] | None = None) -> list[tuple[object, ...]]:
    """The rows a New-rows write adds to job_statuses holding `held`, its SELECT run on the
    Example database's executor over job_runs' rows, or `runs`."""
    select = to_hive(s).split("\n", 1)[1]
    job_runs_rows = example_database._TABLES["job_runs"][1] if runs is None else runs
    _, rows = run_query(select, {"job_runs": (job_runs, job_runs_rows),
                                 "job_statuses": (job_statuses, held)})
    return sorted(rows, key=str)


def test_a_second_write_of_the_same_rows_adds_none() -> None:
    first = _added(_new_statuses(), held=[])
    assert len(first) == 8  # 9 runs: job 1's two successes on the 24th are stored once
    assert _added(_new_statuses(), held=first) == []


def test_a_row_differing_in_one_column_is_added() -> None:
    held = _added(_new_statuses(), held=[])
    runs = [*example_database._TABLES["job_runs"][1],
            (105, 3, "TEST", 1, 0.0, "2026-09-24")]  # job 3, a status it hadn't on the 24th
    assert _added(_new_statuses(), held=held, runs=runs) == [(3, "TEST", "2026-09-24")]


def test_a_row_with_a_null_is_not_added_twice() -> None:
    held = _added(_new_statuses(), held=[])
    assert (2, None, "2026-09-23") in held  # run 98, still running: status NULL
    assert _added(_new_statuses(), held=held) == []


def test_a_row_held_on_another_day_is_new_on_this_one() -> None:
    held = [(1, "SUCCESS", "2026-09-23")]
    added = _added(_new_statuses(), held=held)
    assert (1, "SUCCESS", "2026-09-24") in added
    assert (1, "SUCCESS", "2026-09-23") not in added


# --- Its Key ---------------------------------------------------------------------------------


def test_a_key_of_every_column_is_kept_since_each_row_is_added_once() -> None:
    keyed = Table("ops.job_statuses", columns=dict(job_statuses._columns),
                  partitioned_by=["dt"], key=["job_id", "status", "dt"],
                  location="/data/your_team/ops.db/job_statuses")
    s = statement(INSERT_INTO(keyed, only_new_rows=True),
                  SELECT(job_runs.job_id, job_runs.status, job_runs.dt), FROM(job_runs),
                  WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")))
    assert to_hive(s).startswith("INSERT INTO ops.job_statuses PARTITION(dt)")


def test_a_narrower_key_is_checked_on_the_rows_each_write_adds() -> None:
    keyed = Table("ops.job_statuses", columns=dict(job_statuses._columns),
                  partitioned_by=["dt"], key=["job_id", "dt"],
                  location="/data/your_team/ops.db/job_statuses")
    with pytest.raises(GuardRefused, match="job_id, dt"):
        statement(INSERT_INTO(keyed, only_new_rows=True),
                  SELECT(job_runs.job_id, job_runs.status, job_runs.dt), FROM(job_runs),
                  WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")))
