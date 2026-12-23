"""mart_dev.team_failures - one row per team and day: its events and its fails.

Converted from ops_reports.team_failures.
"""

from sqlglot_composer import (
    AS,
    Clause,
    FROM,
    GROUP_BY,
    INSERT_OVERWRITE,
    JOIN,
    SELECT,
    SavedTable,
    Statement,
    WHERE,
    all_of,
    between,
    count_rows,
    create_table,
    derived,
    equals,
    if_else,
    is_in,
    mapped,
    statement,
    sum_of,
)
from tables.ops.job_events import job_events as e
from tables.ops.job_owners import job_owners as o

team_failures = SavedTable(
    "mart_dev.team_failures",
    columns={
        "team": "string",
        "team_name": "string",
        "events": "bigint",
        "fails": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["team", "dt"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/team_failures",
)

KIND = "history"  # Decision: Choose "rebuilt" or "history" because its INSERT OVERWRITE fills dt from its rows' own values, PARTITION (dt), so it may replace every Partition or only some.
WRITE = "replace_partition"  # its INSERT OVERWRITE replaces each Partition it writes, keeping the others

EVENT_TYPE_VALUES = ["start", "retry", "fail", "finish"]
TEAM_NAME_BY_TEAM = {
    "data": "Data platform",
    "web": "Web",
}

e = AS(e, "e")
ev = derived("ev", statement(
    SELECT(
        e.job_id,
        e.dt,
        e.event_type,
    ),
    FROM(e),
    WHERE(all_of(
        between(e.dt, "2026-09-20", "2026-09-24"),
        is_in(e.event_type, EVENT_TYPE_VALUES),
    )),
))
o = AS(o, "o")
per_team = derived("per_team", statement(
    SELECT(
        o.team,
        ev.dt,
        AS(count_rows(), "events"),
        AS(sum_of(if_else(equals(ev.event_type, "fail"), 1, 0)), "fails"),
    ),
    FROM(ev),
    JOIN(o, ON=all_of(
        equals(o.job_id, ev.job_id),
        equals(o.dt, ev.dt),
    ), reads_all_partitions=True),
    GROUP_BY(o.team, ev.dt),
))
p = AS(per_team, "p")


def rows() -> list[Clause]:
    """The clauses of the query, which converted() and a write share."""
    return [
        SELECT(
            p.team,
            AS(mapped(p.team, TEAM_NAME_BY_TEAM, otherwise="Other"), "team_name"),
            p.events,
            p.fails,
            p.dt,
        ),
        FROM(p),
    ]


def converted() -> Statement:
    """The query, as the Hive this Conversion was made from writes it."""
    return statement(*rows())


def create() -> Statement:
    """Create mart_dev.team_failures from its Table reference, if it isn't there yet."""
    return create_table(team_failures, may_exist=True)


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return converted()


def write() -> Statement:
    """Build the statement that saves the query's rows in mart_dev.team_failures."""
    return statement(INSERT_OVERWRITE(team_failures), *rows())
