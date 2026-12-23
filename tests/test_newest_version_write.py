"""The Newest-version write (Toolbox 8.11, ticket 03): INSERT_OVERWRITE(...,
newest_version=...).

A History table's write that keeps, for each Key and Partition, only the row with the highest
Version column: the new rows and the rows the table holds in the Partitions they land in,
numbered within each Key and Partition, highest version first, a tie to the new row, and kept
at 1, written with INSERT OVERWRITE of those Partitions. Its read of its own table is a
Self-read, of the rows held before this write. A Partition named with partition={...} filters
the rows held by its value; filled from the rows, the new rows are read twice, once for the
Partitions they land in, which the rows held are joined to. A Key whose newer version lands in
another Partition keeps its older row there.
"""

from __future__ import annotations

import warnings

import pytest

from example_database.executor import run_query
from sqlglot_composer import (
    FROM,
    INSERT_OVERWRITE,
    SELECT,
    WHERE,
    Statement,
    Table,
    between,
    equals,
    statement,
    sum_of,
    to_hive,
)

owner_changes = Table(
    "ops.owner_changes",
    columns={"job_id": "bigint", "owner": "string", "version_n": "bigint", "dt": "string"},
    partitioned_by=["dt"])
"""Someone else's table of each job's owner as it changes, each change a higher version_n."""

owner_history = Table(
    "ops.owner_history",
    columns={"job_id": "bigint", "owner": "string", "version_n": "bigint", "dt": "string"},
    partitioned_by=["dt"], key=["job_id", "dt"],
    location="/data/your_team/ops.db/owner_history")
"""A Saved table keeping each job's newest owner, by day: in ops, so the Example database's
executor reads it beside owner_changes."""


DAY = "2026-09-24"


def _newest_of_day(day: str = DAY) -> Statement:
    """The day's owner changes, as a Newest-version write into that day's Partition."""
    return statement(
        INSERT_OVERWRITE(owner_history, partition={"dt": day},
                         newest_version=owner_history.version_n),
        SELECT(owner_changes.job_id, owner_changes.owner, owner_changes.version_n),
        FROM(owner_changes),
        WHERE(equals(owner_changes.dt, day)),
    )


def _newest_filled_from_rows() -> Statement:
    """Every owner change, each into the Partition its own dt names."""
    return statement(
        INSERT_OVERWRITE(owner_history, newest_version=owner_history.version_n),
        SELECT(owner_changes.job_id, owner_changes.owner, owner_changes.version_n,
               owner_changes.dt),
        FROM(owner_changes),
        WHERE(between(owner_changes.dt, "2026-09-23", DAY)),
    )


def test_a_named_partition_reads_the_rows_held_there_once_beside_the_new_rows() -> None:
    assert to_hive(_newest_of_day()) == """\
INSERT OVERWRITE TABLE ops.owner_history PARTITION(dt = '2026-09-24')
SELECT
  job_id,
  owner,
  version_n
FROM (
  SELECT
    job_id,
    owner,
    version_n,
    ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY version_n DESC, is_new DESC) AS version_rank
  FROM (
    SELECT
      new_rows.*,
      1 AS is_new
    FROM (
      SELECT
        owner_changes.job_id,
        owner_changes.owner,
        owner_changes.version_n
      FROM ops.owner_changes AS owner_changes
      WHERE
        owner_changes.dt = '2026-09-24'
    ) AS new_rows
    UNION ALL
    SELECT
      owner_history.job_id,
      owner_history.owner,
      owner_history.version_n,
      0 AS is_new
    FROM ops.owner_history AS owner_history
    WHERE
      owner_history.dt = '2026-09-24'
  ) AS every_version
) AS ranked
WHERE
  ranked.version_rank = 1"""


def test_filled_from_the_rows_the_rows_held_are_joined_to_the_partitions_they_land_in() -> None:
    hive = to_hive(_newest_filled_from_rows())
    assert hive.startswith("WITH new_rows AS (\n  SELECT\n    owner_changes.job_id,")
    assert "INSERT OVERWRITE TABLE ops.owner_history PARTITION(dt)\n" in hive
    assert ("PARTITION BY job_id, dt ORDER BY version_n DESC, is_new DESC) AS version_rank"
            in hive)
    assert """\
    FROM ops.owner_history AS owner_history
    JOIN (
      SELECT DISTINCT
        dt
      FROM new_rows
    ) AS landed
      ON owner_history.dt = landed.dt""" in hive
    # new_rows is read as rows and for its Partitions: twice, and no more.
    assert hive.count("FROM new_rows") == 2


def test_a_column_named_like_its_markers_is_never_read_as_two_things() -> None:
    columns = {"job_id": "bigint", "is_new": "boolean", "version_n": "bigint",
               "version_rank": "int", "dt": "string"}
    source = Table("ops.marked_changes", columns=columns, partitioned_by=["dt"])
    marked = Table("ops.marked_history", columns=columns, partitioned_by=["dt"],
                   key=["job_id", "dt"], location="/data/your_team/ops.db/marked_history")
    s = statement(INSERT_OVERWRITE(marked, partition={"dt": DAY},
                                   newest_version=marked.version_n),
                  SELECT(source.job_id, source.is_new, source.version_n, source.version_rank),
                  FROM(source), WHERE(equals(source.dt, DAY)))
    hive = to_hive(s)
    assert "ORDER BY version_n DESC, is_new_row DESC) AS version_rank_row" in hive
    assert "1 AS is_new_row" in hive
    assert "ranked.version_rank_row = 1" in hive


# --- The rows it keeps, on the Example database's executor ------------------------------------


def _written(s: Statement, held: list[tuple[object, ...]],
             changes: list[tuple[object, ...]]) -> list[tuple[object, ...]]:
    """The rows a Newest-version write gives, its query run on the Example database's executor
    over owner_history holding `held` and owner_changes holding `changes`: the Hive without its
    INSERT line, its WITH kept."""
    query = "\n".join(line for line in to_hive(s).split("\n")
                      if not line.startswith("INSERT OVERWRITE"))
    _, rows = run_query(query, {"owner_changes": (owner_changes, changes),
                                "owner_history": (owner_history, held)})
    return sorted(rows, key=str)


def test_a_newer_version_replaces_the_row_held_and_an_older_one_is_left_out() -> None:
    held = [(1, "ann", 2, DAY), (2, "bo", 5, DAY)]
    changes = [(1, "cy", 3, DAY),   # job 1: newer than the 2 held, so it replaces it
               (2, "di", 4, DAY)]   # job 2: older than the 5 held, so it is left out
    assert _written(_newest_of_day(), held, changes) == [(1, "cy", 3), (2, "bo", 5)]


def test_a_tie_goes_to_the_new_row() -> None:
    assert _written(_newest_of_day(), [(1, "ann", 2, DAY)], [(1, "cy", 2, DAY)]) == [
        (1, "cy", 2)]


def test_a_key_the_new_rows_dont_name_is_kept_and_of_several_new_versions_the_highest() -> None:
    held = [(1, "ann", 1, DAY), (3, "ed", 1, DAY)]
    changes = [(1, "bo", 2, DAY), (1, "cy", 4, DAY), (1, "di", 3, DAY)]
    assert _written(_newest_of_day(), held, changes) == [(1, "cy", 4), (3, "ed", 1)]


def test_a_write_sent_twice_keeps_the_same_rows() -> None:
    held = [(1, "ann", 2, DAY), (2, "bo", 5, DAY)]
    changes = [(1, "cy", 3, DAY), (2, "di", 4, DAY)]
    once = _written(_newest_of_day(), held, changes)
    again = _written(_newest_of_day(), [(*row, DAY) for row in once], changes)
    assert again == once


def test_a_key_whose_newer_version_lands_in_another_partition_keeps_its_older_one() -> None:
    held = [(1, "ann", 1, "2026-09-23"), (2, "bo", 1, "2026-09-24")]
    changes = [(1, "cy", 2, "2026-09-24")]
    # Only the 24th's Partition is written, and the 23rd's is never read: job 1's row there
    # stays as it was, beside its newer version on the 24th.
    assert _written(_newest_filled_from_rows(), held, changes) == [
        (1, "cy", 2, "2026-09-24"), (2, "bo", 1, "2026-09-24")]


# --- Its Key ---------------------------------------------------------------------------------


def test_its_key_needs_no_proof_from_its_rows() -> None:
    # owner_changes declares no Key, and nothing in the SELECT makes one row per job: the
    # write itself keeps one row per job_id and day.
    assert to_hive(_newest_of_day()).startswith("INSERT OVERWRITE TABLE ops.owner_history")


# --- What it refuses, and its Warning --------------------------------------------------------


@pytest.mark.parametrize("given", ["version_n", owner_changes.version_n,
                                   sum_of(owner_history.version_n)],
                         ids=["a_name", "another_tables_column", "a_calculation"])
def test_anything_but_one_of_its_own_columns_is_refused(given: object) -> None:
    with pytest.raises((TypeError, ValueError),
                       match=r"INSERT_OVERWRITE\(owner_history, newest_version=\.\.\.\) was "
                       r"given .*, not a column of ops\.owner_history"):
        INSERT_OVERWRITE(owner_history, newest_version=given)


def test_a_partition_column_is_refused_and_a_column_outside_the_key_suggested() -> None:
    with pytest.raises(TypeError, match=r"not a column of ops\.owner_history outside its "
                       r"partitioned_by(?s:.*)newest_version=owner_history\.version_n"):
        INSERT_OVERWRITE(owner_history, newest_version=owner_history.dt)


def test_a_table_with_no_key_is_refused() -> None:
    unkeyed = Table("ops.owner_history", columns=dict(owner_history._columns),
                    partitioned_by=["dt"], location="/data/your_team/ops.db/owner_history")
    with pytest.raises(ValueError, match=r"(?s)ops\.owner_history has no Key.*key="):
        INSERT_OVERWRITE(unkeyed, newest_version=unkeyed.version_n)


@pytest.mark.parametrize("kind", ["array<int>", "map<string,int>", "struct<n:int>"])
def test_a_version_column_hive_cant_order_is_refused_naming_its_type(kind: str) -> None:
    nested = Table("ops.owner_history", columns={**owner_history._columns, "version_n": kind},
                   partitioned_by=["dt"], key=["job_id", "dt"],
                   location="/data/your_team/ops.db/owner_history")
    with pytest.raises(ValueError, match=rf"version_n's type is {kind.split('<')[0]}"):
        INSERT_OVERWRITE(nested, newest_version=nested.version_n)


@pytest.mark.parametrize("kind", ["int", "decimal(10,2)", "date", "timestamp"])
def test_a_version_column_of_a_type_hive_orders_is_taken_quietly(kind: str) -> None:
    typed = Table("ops.owner_history", columns={**owner_history._columns, "version_n": kind},
                  partitioned_by=["dt"], key=["job_id", "dt"],
                  location="/data/your_team/ops.db/owner_history")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        INSERT_OVERWRITE(typed, newest_version=typed.version_n)


def test_a_version_column_of_text_warns_that_10_sorts_before_9() -> None:
    texts = Table("ops.owner_history", columns={**owner_history._columns,
                                                "version_n": "string"},
                  partitioned_by=["dt"], key=["job_id", "dt"],
                  location="/data/your_team/ops.db/owner_history")
    with pytest.warns(UserWarning, match=r"version_n is a string.*'10' comes before '9'"):
        INSERT_OVERWRITE(texts, newest_version=texts.version_n)


# --- Goes with the old shell: ticket 28 deletes from here down --------------------------------

from sqlglot_composer import converting, decisions  # noqa: E402  the old shell


def test_its_hive_is_proposed_a_newest_version_write_by_its_version_column() -> None:
    # As new_table proposes a hand-started table's WRITE from its write()'s Hive.
    proposed = converting.proposed_write_of_hive(to_hive(_newest_of_day()), "ops.owner_history")
    assert proposed == (decisions.TableWrite.NEWEST_VERSION, "its INSERT OVERWRITE keeps, for "
                        "each Key, only the row with the highest version_n")
    assert converting.newest_version_of_hive(to_hive(_newest_filled_from_rows())) == "version_n"
