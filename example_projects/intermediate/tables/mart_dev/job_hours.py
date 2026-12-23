"""mart_dev.job_hours - one row per job and team: the hours its runs took.

Converted from PivotTable1 of job_hours.xlsx.
"""

from sqlglot_composer import (
    AS,
    Clause,
    FROM,
    GROUP_BY,
    INSERT_OVERWRITE,
    LEFT_JOIN,
    SELECT,
    SavedTable,
    Statement,
    WHERE,
    all_of,
    create_table,
    derived,
    equals,
    statement,
    sum_of,
)
from tables.ops.job_events import job_events as job_events_2
from tables.ops.job_owners import job_owners as o

job_hours = SavedTable(
    "mart_dev.job_hours",
    columns={
        "job_id": "bigint",
        "team": "string",
        "sum_of_hours": "double",
    },
    key=["job_id", "team"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/job_hours",
)

KIND = "rebuilt"  # it is a query alone, which each write writes whole
WRITE = None
SOURCE_1 = "keep"  # Decision: Replace None with "keep" to accept this proposal. job_events of job_hours.xlsx stands for ops.job_events. To change it, run convert_workbook("job_hours.xlsx", database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team": "fold"}}, sources={"ops.job_events": "ops.my_table"})
SOURCE_2 = "keep"  # Decision: Replace None with "keep" to accept this proposal. job_owners of job_hours.xlsx stands for ops.job_owners. To change it, run convert_workbook("job_hours.xlsx", database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team": "fold"}}, sources={"ops.job_owners": "ops.my_table"})
PIVOT_FILTER_1 = "fold"  # "team". Converted with "fold". Editing this line leaves the rows unchanged. In filters=, choose "keep", "fold", "batch" or "tables" and overwrite both .py and .hql. For example, run convert_workbook("job_hours.xlsx", database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team": "keep"}})
# With the "tables" choice, team: at least 2 tables (data and finance)

job_events = derived("job_events", statement(
    SELECT(
        job_events_2.job_id,
        job_events_2.event_type,
        job_events_2.dt,
        AS(job_events_2.minutes / 60, "hours"),
    ),
    FROM(job_events_2, reads_all_partitions=True),
))
e = AS(job_events, "e")
o = AS(o, "o")
run_hours = derived("run_hours", statement(
    SELECT(
        e.job_id,
        o.team,
        e.hours,
    ),
    FROM(e),
    LEFT_JOIN(o, ON=all_of(
        equals(e.job_id, o.job_id),
        equals(e.dt, o.dt),
    ), reads_all_partitions=True),
    WHERE(equals(e.event_type, "finish")),
))


def rows() -> list[Clause]:
    """The clauses of the query, which converted() and a write share."""
    return [
        SELECT(
            run_hours.job_id,
            run_hours.team,
            AS(sum_of(run_hours.hours, adds_up=True), "sum_of_hours"),
        ),
        FROM(run_hours),
        GROUP_BY(run_hours.job_id, run_hours.team),
    ]


def converted() -> Statement:
    """The query, as the Hive this Conversion was made from writes it."""
    return statement(*rows())


def create() -> Statement:
    """Create mart_dev.job_hours from its Table reference, if it isn't there yet."""
    return create_table(job_hours, may_exist=True)


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return converted()


def write() -> Statement:
    """Build the statement that saves the query's rows in mart_dev.job_hours."""
    return statement(INSERT_OVERWRITE(job_hours), *rows())
