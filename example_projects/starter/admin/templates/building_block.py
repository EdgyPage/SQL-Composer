"""<BLOCK> - TODO: say in one line what one row is.

project.new_block("<BLOCK>") made this file from admin/templates/building_block.py.
This Building block counts rows and adds up a number for each group. Replace every <...>
in the code below, including the brackets.

    <SOURCE_DB> and <SOURCE_TABLE> name a table, such as ops and job_runs.
    <GROUP_COLUMN> names the column to group by, such as job_id.
    <NUMBER_COLUMN> names the column to add up, such as duration_mins.
    <TOTAL_NAME> names the total, in quotes, such as "minutes".

With the example names above, ops.job_runs in tables/ops/job_runs.py holds the runs to
count. Leave that file as it is. Suppose the Saved table mart.job_totals needs the
counts. In tables/mart/job_totals.py, use these imports and this preview() function.

    from sqlglot_composer import FROM, SELECT, Statement, equals, statement
    from tables.ops.job_runs import job_runs
    from building_blocks.<BLOCK> import <BLOCK>

    def preview() -> Statement:
        per_job = <BLOCK>(equals(job_runs.dt, "2026-09-24"))
        return statement(
            SELECT(per_job.job_id, per_job.row_count, per_job.minutes),
            FROM(per_job),
        )

per_job is a Derived table. It exists only inside the Statement that preview() returns.
This example picks one day, so grouping by job_id gives one row per job for that day.
If you pick several days and want a row per job per day, add job_runs.dt to both
SELECT and GROUP_BY in the Building block below.
"""

from sqlglot_composer import (
    AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, count_rows, derived, statement,
    sum_of,
)
from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>


def <BLOCK>(reads: Condition) -> Table:  # named as its file is
    """One row per group of the rows `reads` picks: its rows, and its total.

    `reads` is a condition on the table it reads, such as equals(job_runs.dt, "2026-09-24").
    On a partitioned table, it must filter one of its partition columns.
    """
    return derived(
        "<BLOCK>",  # the name the Hive gives it, the same as its file's
        statement(
            SELECT(
                <SOURCE_TABLE>.<GROUP_COLUMN>,  # what each row is for
                # to keep each Partition's rows apart, add its partition column here and in
                # GROUP_BY, such as job_runs.dt
                AS(count_rows(), "row_count"),
                # add a line like the next for each number to add up
                AS(sum_of(<SOURCE_TABLE>.<NUMBER_COLUMN>), <TOTAL_NAME>),
            ),
            FROM(<SOURCE_TABLE>),
            WHERE(reads),
            GROUP_BY(<SOURCE_TABLE>.<GROUP_COLUMN>),
        ),
    )
