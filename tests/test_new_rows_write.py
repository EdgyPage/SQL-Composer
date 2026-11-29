"""The New-rows write (Toolbox 8.10, ticket 12): INSERT_INTO(..., only_new_rows=True).

A History table's write that adds only the rows the table doesn't hold yet, row for row: a row
identical to one it holds, NULLs matching NULLs, is left out, and so is a second copy within one
write. It is one INSERT INTO, each piece read once: the new rows, each once, LEFT JOINed on
every column to the rows the table holds, = on a partition column its rows fill, and on the
rest two plain =, (a IS NULL) = (b IS NULL) and COALESCE(a, v) = COALESCE(b, v), v a value of
the column's type, matching as <=> would with no <=> in it, which Hive 3.1 prunes for (ticket
18), keeping those with no match. A Partition named with partition={...} filters the rows held
by it. A table with no Partition is read whole by each write, which warns, with
reads_whole_table=True its opt-out.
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
  AND (
    new_rows.job_id IS NULL
  ) = (
    job_statuses.job_id IS NULL
  )
  AND COALESCE(new_rows.job_id, 0) = COALESCE(job_statuses.job_id, 0)
  AND (
    new_rows.status IS NULL
  ) = (
    job_statuses.status IS NULL
  )
  AND COALESCE(new_rows.status, '') = COALESCE(job_statuses.status, '')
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
  ON (
    new_rows.job_id IS NULL
  ) = (
    job_statuses.job_id IS NULL
  )
  AND COALESCE(new_rows.job_id, 0) = COALESCE(job_statuses.job_id, 0)
  AND (
    new_rows.status IS NULL
  ) = (
    job_statuses.status IS NULL
  )
  AND COALESCE(new_rows.status, '') = COALESCE(job_statuses.status, '')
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


# --- Each type's stand-in for NULL ------------------------------------------------------------

# A column of each type a Table reference may name, and the value each is matched by in place
# of NULL, coalesce(new_rows.a, v) = coalesce(held.a, v): of the column's own type (ticket 18).
STAND_INS = {
    "text": ("string", "''"),
    "short_text": ("varchar(20)", "''"),
    "code": ("char(3)", "''"),
    "count": ("bigint", "0"),
    "small": ("tinyint", "0"),
    "ratio": ("double", "0"),
    "amount": ("decimal(10,2)", "0"),
    "flag": ("boolean", "FALSE"),
    "day": ("date", "CAST('1970-01-01' AS DATE)"),
    "at": ("timestamp", "CAST('1970-01-01 00:00:00' AS TIMESTAMP)"),
    "bytes": ("binary", "CAST('' AS BINARY)"),
}


def _of_types(columns: dict[str, str | None]) -> tuple[Table, Table]:
    """A table someone else owns with `columns` and a day's Partition, and a Saved table of
    the same columns to write its rows into, with a New-rows write."""
    every = {**columns, "dt": "string"}
    source = Table("ops.kinds_source", columns=every, partitioned_by=["dt"])
    saved = Table("ops.kinds_saved", columns=every, partitioned_by=["dt"],
                  location="/data/your_team/ops.db/kinds_saved")
    return source, saved


def _new_rows_of(source: Table, saved: Table) -> Statement:
    """Each row of `source` on 2026-09-24, as a New-rows write into `saved`."""
    columns = [getattr(source, name) for name in source._columns]
    return statement(INSERT_INTO(saved, only_new_rows=True), SELECT(*columns), FROM(source),
                     WHERE(equals(source.dt, "2026-09-24")))


def test_each_type_is_matched_by_a_value_of_its_own_type_in_place_of_null() -> None:
    source, saved = _of_types({name: kind for name, (kind, _) in STAND_INS.items()})
    hive = to_hive(_new_rows_of(source, saved))
    assert "<=>" not in hive
    assert "  ON new_rows.dt = kinds_saved.dt\n" in hive
    for name, (_, stand_in) in STAND_INS.items():
        assert (f"  AND (\n    new_rows.{name} IS NULL\n  ) = (\n    kinds_saved.{name} IS NULL"
                f"\n  )\n  AND COALESCE(new_rows.{name}, {stand_in}) = "
                f"COALESCE(kinds_saved.{name}, {stand_in})\n") in hive


@pytest.mark.parametrize("kind", [None, "array<string>", "map<string,int>",
                                  "struct<name:string,runs:int>"])
def test_a_column_with_no_type_or_of_values_held_together_is_refused(
        kind: str | None) -> None:
    _, saved = _of_types({"job_id": "bigint", "tags": kind})
    with pytest.raises(ValueError, match=r"(?s)INSERT_INTO\(kinds_saved, only_new_rows=True\)"
                       r".*tags"):
        INSERT_INTO(saved, only_new_rows=True)


def test_a_partition_column_of_any_type_is_matched_with_equals_alone() -> None:
    saved = Table("ops.kinds_saved", columns={"job_id": "bigint", "load": None},
                  partitioned_by=["load"], location="/data/your_team/ops.db/kinds_saved")
    INSERT_INTO(saved, only_new_rows=True)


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
