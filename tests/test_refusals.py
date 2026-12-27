"""Every Guard, Load limit and Warning refuses (or warns), and its opt-out lets the Statement
through.

`refusals.py` holds each one as a function named `guard_...`, `load_limit_...` or
`warning_...`. The last test here goes through them all and fails if one has no test named
`test_<function>_refuses` (or `_warns`), or no `test_<function>_opt_out` unless its docstring
says "No opt-out".
"""

from __future__ import annotations

import datetime
import inspect
import subprocess
import sys
import warnings
from collections.abc import Callable

import pandas as pd
import pytest

from sqlglot_composer import (
    AS,
    CROSS_JOIN,
    FROM,
    FULL_JOIN,
    GROUP_BY,
    INSERT_INTO,
    INSERT_OVERWRITE,
    JOIN,
    LEFT_JOIN,
    LIMIT,
    ORDER_BY,
    SELECT,
    WHERE,
    Column,
    GuardRefused,
    LoadRefused,
    Statement,
    Table,
    all_of,
    at_least,
    average_of,
    between,
    count_distinct,
    count_rows,
    derived,
    descending,
    equals,
    is_in,
    is_null,
    not_equals,
    run_query,
    set_load_limits,
    statement,
    sum_of,
    to_hive,
    unchecked_condition,
    unchecked_derived,
    week_start,
)
from sqlglot_composer.core import refusals
from example_database import (
    job_events,
    job_owners,
    job_runs,
    jobs,
    region_costs,
    run_alerts,
)
from sqlglot_composer.core.refusals import (
    RepeatedRowsWarning,
    UncheckedWarning,
    WholeTableReadWarning,
)
from conftest import FOLDER, toolbox_folder, without_the_newer_note

DAYS = between(job_runs.dt, "2026-09-23", "2026-09-24")

daily_runs = Table(
    "mart.daily_runs",
    columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    location="/data/your_team/mart.db/daily_runs",
)


def rows_of(n: int) -> Callable[[str], pd.DataFrame]:
    """A stand-in for `query` that returns n rows, whatever it is sent."""
    return lambda hive: pd.DataFrame({"job_name": ["a"] * n})


# --- Guards -------------------------------------------------------------------------------


def test_guard_unnamed_calculation_refuses() -> None:
    with pytest.raises(GuardRefused, match=r"no name: COUNT\(\*\)"):
        SELECT(count_rows())


def test_guard_none_in_condition_refuses() -> None:
    with pytest.raises(GuardRefused, match="is_null"):
        equals(job_runs.status, None)


def test_guard_not_a_number_refuses() -> None:
    with pytest.raises(GuardRefused, match="NaN or infinity"):
        equals(job_runs.duration_mins, float("nan"))


def test_guard_control_character_refuses() -> None:
    with pytest.raises(GuardRefused, match="bell"):
        equals(job_runs.status, "FAILED\x07")


def test_guard_time_of_day_refuses() -> None:
    with pytest.raises(GuardRefused, match="time of day"):
        equals(job_runs.dt, datetime.datetime(2026, 9, 24, 13, 5))


def test_guard_unsafe_regrouping_refuses() -> None:
    with pytest.raises(GuardRefused, match="does_not_add_up"):
        sum_of(job_runs.avg_retry_secs)


def daily(calculation: Column) -> Table:
    """A Derived table with one row per day, holding `calculation` as `per_day`."""
    return derived("daily", statement(
        SELECT(job_runs.dt, AS(calculation, "per_day")),
        FROM(job_runs),
        WHERE(DAYS),
        GROUP_BY(job_runs.dt),
    ))


def usual_fix(refused: pytest.ExceptionInfo) -> str:
    """The "Usual fix" line of a refusal."""
    return str(refused.value).split("Usual fix:")[1].split("\n")[0].strip()


def test_guard_unsafe_regrouping_fix_for_a_distinct_count_counts_again() -> None:
    with pytest.raises(GuardRefused) as refused:
        sum_of(daily(count_distinct(job_runs.job_id)).per_day)
    fix = usual_fix(refused)
    assert "count_distinct(...)" in fix
    assert "sum" not in fix and "divide" not in fix


def test_guard_unsafe_regrouping_fix_for_a_distinct_count_says_when_it_applies() -> None:
    """Averaging daily counts may be what was meant, so the fix says which question it
    answers."""
    with pytest.raises(GuardRefused) as refused:
        average_of(daily(count_distinct(job_runs.job_id)).per_day)
    fix = usual_fix(refused)
    assert fix.startswith("For a count over the whole span")
    assert "adding up" not in fix


def test_guard_unsafe_regrouping_fix_for_an_average_keeps_the_sum_and_the_count() -> None:
    with pytest.raises(GuardRefused) as refused:
        sum_of(daily(average_of(job_runs.duration_mins)).per_day)
    fix = usual_fix(refused)
    assert "sum_of(...)" in fix and "divide" in fix
    # AVG leaves out NULL, so the count to divide by is of the values that aren't NULL.
    assert "count_rows(where=is_not_null(...))" in fix


def test_guard_unsafe_regrouping_fix_for_a_ratio_keeps_both_sides() -> None:
    with pytest.raises(GuardRefused) as refused:
        sum_of(daily(sum_of(job_runs.duration_mins) / count_rows()).per_day)
    fix = usual_fix(refused)
    assert "both sides of the division" in fix
    assert "count_distinct" not in fix


def test_guard_unsafe_regrouping_fix_for_a_listed_column_covers_each_kind() -> None:
    """A column in does_not_add_up could be any of the three, so the fix names each."""
    with pytest.raises(GuardRefused) as refused:
        sum_of(job_runs.avg_retry_secs)
    fix = usual_fix(refused)
    assert "an average or a ratio" in fix and "divide" in fix
    assert "a distinct count" in fix and "count_distinct(...)" in fix
    # Its parts aren't in the table, so the fix goes back to where it was made.
    assert "the table it was made from" in fix


def test_guard_unsafe_regrouping_opt_out() -> None:
    assert repr(sum_of(job_runs.avg_retry_secs, adds_up=True)) == "SUM(job_runs.avg_retry_secs)"


def test_guard_missing_group_by_refuses() -> None:
    with pytest.raises(GuardRefused, match="SELECT has job_runs.job_id, which GROUP_BY leaves"):
        statement(
            SELECT(job_runs.job_id, job_runs.status, AS(count_rows(), "runs")),
            FROM(job_runs),
            WHERE(DAYS),
            GROUP_BY(job_runs.status),
        )


def test_guard_missing_group_by_fix_keeps_whole_rows() -> None:
    """max_of on each column would take each value from a different row, so it isn't offered."""
    with pytest.raises(GuardRefused) as refused:
        statement(
            SELECT(job_runs.job_id, job_runs.status, AS(count_rows(), "runs")),
            FROM(job_runs),
            WHERE(DAYS),
            GROUP_BY(job_runs.job_id),
        )
    fix = usual_fix(refused)
    assert "Add job_runs.status to GROUP_BY" in fix
    assert "row_number(...)" in fix and "derived(...)" in fix
    assert "max_of" not in fix


def test_guard_missing_group_by_fix_groups_a_calculation_by_its_name() -> None:
    """Grouping by the column inside week_start would give one row per day, not per week."""
    with pytest.raises(GuardRefused) as refused:
        statement(
            SELECT(AS(week_start(job_events.dt), "week"), AS(count_rows(), "starts")),
            FROM(job_events),
            WHERE(between(job_events.dt, "2026-09-11", "2026-09-24")),
        )
    message = str(refused.value)
    assert 'SELECT has the calculation "week" (from job_events.dt)' in message
    fix = usual_fix(refused)
    assert 'GROUP_BY("week")' in fix
    assert "GROUP_BY(job_events.dt)" not in fix
    # A date isn't counted or added up, nor is a whole row kept, for a weekly count.
    assert "inside a count or a sum" not in fix and "row_number" not in fix


def test_guard_missing_group_by_fix_adds_a_calculation_by_its_name() -> None:
    with pytest.raises(GuardRefused) as refused:
        statement(
            SELECT(AS(week_start(job_events.dt), "week"), job_events.job_id,
                   AS(count_rows(), "starts")),
            FROM(job_events),
            WHERE(between(job_events.dt, "2026-09-11", "2026-09-24")),
            GROUP_BY(job_events.job_id),
        )
    assert usual_fix(refused).startswith('Add "week" to GROUP_BY.')


def test_guard_left_join_then_where_refuses() -> None:
    with pytest.raises(GuardRefused, match="LEFT_JOIN brought in"):
        statement(
            SELECT(jobs.job_name),
            FROM(jobs),
            LEFT_JOIN(job_runs, ON=equals(job_runs.job_id, jobs.job_id), many_matches=True),
            WHERE(DAYS),
        )


def _full_join_then_where(**opt_out: bool) -> Statement:
    """The runs each record holds, side by side, with a WHERE on one side's column."""
    per_job = derived("per_job", statement(
        SELECT(job_runs.job_id, AS(count_rows(), "runs")), FROM(job_runs), WHERE(DAYS),
        GROUP_BY(job_runs.job_id)))
    return statement(SELECT(jobs.job_name, per_job.runs), FROM(jobs),
                     FULL_JOIN(per_job, ON=equals(per_job.job_id, jobs.job_id), **opt_out),
                     WHERE(equals(jobs.team, "data")))


def test_guard_full_join_then_where_refuses() -> None:
    with pytest.raises(GuardRefused, match=r"a condition on jobs, and FULL_JOIN\(per_job\)"):
        _full_join_then_where()


def test_guard_full_join_then_where_opt_out() -> None:
    _full_join_then_where(keeps_only_matches=True)


def test_guard_left_join_then_where_opt_out() -> None:
    statement(
        SELECT(jobs.job_name),
        FROM(jobs),
        LEFT_JOIN(job_runs, ON=equals(job_runs.job_id, jobs.job_id), many_matches=True,
                  keeps_only_matches=True),
        WHERE(DAYS),
    )


def test_guard_cross_join_refuses() -> None:
    with pytest.raises(GuardRefused, match=r"JOIN\(jobs\) has no ON="):
        JOIN(jobs)


def test_guard_cross_join_opt_out() -> None:
    other = AS(jobs, "other")
    s = statement(SELECT(jobs.job_name), FROM(jobs), CROSS_JOIN(other))
    assert "CROSS JOIN ops.jobs AS other" in to_hive(s)


def test_guard_order_by_in_derived_table_refuses() -> None:
    inner = statement(SELECT(jobs.job_name), FROM(jobs), ORDER_BY(jobs.job_name,
                                                                   sorts_everything=True))
    with pytest.raises(GuardRefused, match="may not keep the order"):
        derived("sorted_jobs", inner)


@pytest.mark.parametrize("make", [
    lambda: equals(region_costs.dt, job_events.dt),
    lambda: JOIN(job_events, ON=all_of(equals(job_events.job_id, region_costs.job_id),
                                       equals(job_events.dt, region_costs.dt)),
                 many_matches=True),
    lambda: at_least(job_events.dt, region_costs.dt),
    lambda: between(job_events.dt, region_costs.dt, region_costs.dt),
    lambda: is_in(job_events.dt, [region_costs.dt]),
], ids=["equals", "join_on", "at_least", "between", "is_in"])
def test_dates_written_another_way_are_compared_as_written(make: Callable[[], object]) -> None:
    """Since 7.0 no column is a day to the Toolbox: region_costs.dt, written like 20260911,
    is compared with another table's dt as it is, and the user matches how they are written."""
    make()


def test_guard_write_lines_up_refuses() -> None:
    with pytest.raises(GuardRefused, match="it leaves out runs, and it also selects dt"):
        statement(
            INSERT_OVERWRITE(daily_runs, partition={"dt": "2026-09-24"}),
            SELECT(job_runs.job_id, job_runs.dt),
            FROM(job_runs),
            WHERE(equals(job_runs.dt, "2026-09-24")),
        )


def test_guard_write_lines_up_wants_the_partition_columns_of_a_write_from_its_rows() -> None:
    with pytest.raises(GuardRefused, match=r"INSERT_OVERWRITE\(daily_runs\): it leaves out "
                       r"runs\.\n"):
        statement(
            INSERT_OVERWRITE(daily_runs),
            SELECT(job_runs.job_id, job_runs.dt),
            FROM(job_runs),
            WHERE(equals(job_runs.dt, "2026-09-24")),
        )


daily_runs_by_job = Table("mart.daily_runs", partitioned_by=["dt"], key=["job_id", "dt"],
                          columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
                          location="/data/your_team/mart.db/daily_runs")


def runs_written(**opt_out: bool) -> Statement:
    """A write of each run's job and duration, where the Saved table wants one row per job."""
    return statement(
        INSERT_OVERWRITE(daily_runs_by_job, partition={"dt": "2026-09-24"}, **opt_out),
        SELECT(job_runs.job_id, AS(job_runs.duration_mins, "runs")),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, "2026-09-24")),
    )


def test_guard_unproven_key_refuses() -> None:
    with pytest.raises(GuardRefused, match=r"can't show that each row it writes has a Key "
                       r"\(job_id, dt\) of its own"):
        runs_written()


def test_guard_unproven_key_opt_out() -> None:
    assert to_hive(runs_written(unproven_key=True)).startswith("INSERT OVERWRITE TABLE")


def test_a_write_fills_every_partition_its_rows_hold() -> None:
    """The one-day Guard is gone: a write of two days fills both of their Partitions."""
    backfill = statement(
        INSERT_OVERWRITE(daily_runs),
        SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
        FROM(job_runs),
        WHERE(DAYS),
        GROUP_BY(job_runs.dt, job_runs.job_id),
    )
    assert to_hive(backfill).startswith(
        "INSERT OVERWRITE TABLE mart.daily_runs PARTITION(dt)\n")


def test_a_whole_table_write_may_keep_one_day_of_what_it_reads() -> None:
    """The kept-day Guards are gone: a write reads what it reads, and the user picks the
    rows."""
    job_counts = Table("mart.job_counts", columns={"job_id": "bigint", "runs": "bigint"},
                       location="/data/your_team/mart.db/job_counts")
    two_days = derived("two_days", statement(
        SELECT(job_runs.job_id, job_runs.dt), FROM(job_runs), WHERE(DAYS)))
    write = statement(
        INSERT_OVERWRITE(job_counts),
        SELECT(two_days.job_id, AS(count_rows(), "runs")),
        FROM(two_days),
        WHERE(equals(two_days.dt, "2026-09-24")),
        GROUP_BY(two_days.job_id),
    )
    assert "\nINSERT OVERWRITE TABLE mart.job_counts\n" in to_hive(write)


# --- The Warning --------------------------------------------------------------------------


def test_warning_repeated_rows_warns() -> None:
    with pytest.warns(RepeatedRowsWarning, match="many_matches=True") as caught:
        JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id))
    assert caught[0].filename == __file__, "the warning points at the user's own JOIN line"


def test_warning_repeated_rows_opt_out() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id), many_matches=True)


# A Saved table with no Partition, which each New-rows write reads whole (Toolbox 8.10).
_STATUS_LIST = Table("mart.status_list", columns={"job_id": "bigint", "status": "string"},
                     location="/data/your_team/mart.db/status_list")


def test_warning_whole_table_read_warns() -> None:
    with pytest.warns(WholeTableReadWarning, match="reads_whole_table=True") as caught:
        INSERT_INTO(_STATUS_LIST, only_new_rows=True)
    assert caught[0].filename == __file__, "the warning points at the user's own line"


def test_warning_whole_table_read_opt_out() -> None:
    _quietly(lambda: INSERT_INTO(_STATUS_LIST, only_new_rows=True, reads_whole_table=True))


def test_warning_text_version_warns() -> None:
    texts = Table("mart.owner_history", columns={"job_id": "bigint", "version_n": "string",
                                                 "dt": "string"},
                  partitioned_by=["dt"], key=["job_id", "dt"],
                  location="/data/your_team/mart.db/owner_history")
    with pytest.warns(refusals.TextVersionWarning, match="'10' comes before '9'") as caught:
        INSERT_OVERWRITE(texts, newest_version=texts.version_n)
    assert caught[0].filename == __file__, "the warning points at the user's own line"


# --- Where a Guard or Load limit can't look inside Unchecked Hive (Toolbox 7.2, ticket 03) ----


def _quietly(make: Callable[[], object]) -> object:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return make()


def _unchecked_steps() -> Table:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return unchecked_derived(
            "steps", "SELECT run_id FROM ops.job_runs WHERE dt = '2026-09-24'",
            columns={"run_id": "bigint"})


def test_warning_unchecked_where_on_kept_rows_warns() -> None:
    named = unchecked_condition("{name} RLIKE 'sync$'", name=jobs.job_name)
    with pytest.warns(UncheckedWarning, match="keeps_only_matches=True") as caught:
        statement(SELECT(job_runs.run_id), FROM(job_runs),
                  LEFT_JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
                  WHERE(equals(job_runs.dt, "2026-09-24"), named))
    assert caught[0].filename == __file__, "the warning points at the user's own line"


def test_warning_unchecked_where_on_kept_rows_opt_out() -> None:
    named = unchecked_condition("{name} RLIKE 'sync$'", name=jobs.job_name)
    _quietly(lambda: statement(
        SELECT(job_runs.run_id), FROM(job_runs),
        LEFT_JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id), keeps_only_matches=True),
        WHERE(equals(job_runs.dt, "2026-09-24"), named)))


def test_warning_unchecked_partition_filter_warns() -> None:
    day = unchecked_condition("{dt} = date_format(current_date, 'yyyy-MM-dd')", dt=job_runs.dt)
    with pytest.warns(UncheckedWarning, match="reads_all_partitions=True"):
        statement(SELECT(job_runs.run_id), FROM(job_runs), WHERE(day))


def test_warning_unchecked_partition_filter_opt_out() -> None:
    day = unchecked_condition("{dt} = date_format(current_date, 'yyyy-MM-dd')", dt=job_runs.dt)
    _quietly(lambda: statement(SELECT(job_runs.run_id),
                               FROM(job_runs, reads_all_partitions=True), WHERE(day)))


def test_warning_unchecked_derived_read_warns() -> None:
    steps = _unchecked_steps()
    with pytest.warns(UncheckedWarning, match="FROM\\(steps, reads_all_partitions=True\\)"):
        statement(SELECT(steps.run_id), FROM(steps))


def test_warning_unchecked_derived_read_opt_out() -> None:
    steps = _unchecked_steps()
    _quietly(lambda: statement(SELECT(steps.run_id), FROM(steps, reads_all_partitions=True)))


def test_a_repeated_rows_warning_shows_on_every_join_that_earns_it() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        for _ in range(3):
            JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id))
    assert len(caught) == 3


def test_a_repeated_rows_warning_shows_from_a_scope_with_no_name() -> None:
    # A notebook tool or exec() can run code in a scope without __name__.
    scope = {"JOIN": JOIN, "equals": equals, "run_alerts": run_alerts, "job_runs": job_runs}
    with pytest.warns(RepeatedRowsWarning, match="many_matches=True"):
        exec("JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id))", scope)


def test_a_repeated_rows_warning_shows_under_python_dash_c() -> None:
    joined = subprocess.run(
        [sys.executable, "-c",
         f"from {FOLDER} import JOIN, equals\n"
         "from example_database import job_runs, run_alerts\n"
         "JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id))\n"
         "print('joined')"],
        cwd=toolbox_folder().parent, capture_output=True, text=True)
    assert joined.returncode == 0, joined.stderr
    assert without_the_newer_note(joined.stdout) == "joined\n"
    assert "RepeatedRowsWarning" in joined.stderr and "many_matches=True" in joined.stderr


def _runs_per_job(day: str, name: str = "runs_per_job") -> Table:
    """A Building block: each job's runs on one day."""
    return derived(name, statement(
        SELECT(job_runs.job_id, AS(count_rows(), "runs")),
        FROM(job_runs),
        WHERE(between(job_runs.dt, day, day)),
        GROUP_BY(job_runs.job_id),
    ))


def test_reading_one_block_twice_stops_at_the_join_with_no_repeated_rows_warning() -> None:
    today, yesterday = _runs_per_job("2026-09-24"), _runs_per_job("2026-09-23")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=r"compares runs_per_job.job_id with "
                           r"runs_per_job.job_id") as stop:
            JOIN(yesterday, ON=equals(yesterday.job_id, today.job_id))
    message = str(stop.value)
    assert "Derived tables called runs_per_job, the name given to derived(...)" in message
    assert 'another name in derived(...), such as "runs_per_job_earlier"' in message
    assert "Opt-out:        none" in message


def test_one_block_read_twice_under_two_names_joins_with_no_warning() -> None:
    today = _runs_per_job("2026-09-24")
    day_before = _runs_per_job("2026-09-23", name="runs_the_day_before")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        s = statement(
            SELECT(today.job_id, today.runs, AS(day_before.runs, "runs_the_day_before")),
            FROM(today),
            JOIN(day_before, ON=equals(day_before.job_id, today.job_id)),
        )
    assert "JOIN runs_the_day_before" in to_hive(s)


def test_a_table_with_no_key_warns_and_says_many_matches_may_be_right() -> None:
    no_key = Table("ops.jobs", columns={"job_id": "bigint", "team": "string"})
    with pytest.warns(RepeatedRowsWarning) as caught:
        JOIN(no_key, ON=equals(no_key.job_id, job_runs.job_id))
    message = str(caught[0].message)
    assert "declares no Key" in message
    assert ("If you know each row matches one jobs row at most, many_matches=True is right."
            in message)
    # Not every table has a Key, so the Warning doesn't tell it to declare one.
    assert "key=[" not in message


def test_a_join_on_part_of_a_key_names_the_whole_key_and_says_to_group_first() -> None:
    """job_owners holds one row per job per day, its Key: a join on job_id alone repeats."""
    with pytest.warns(RepeatedRowsWarning) as caught:
        JOIN(job_owners, ON=equals(job_owners.job_id, job_events.job_id))
    message = str(caught[0].message)
    assert "told apart only by its Key (job_id, dt)" in message
    fix = message.split("Usual fix:")[1].split("\n")[0]
    assert "Group job_owners first so it has one row per value you join on" in fix


def test_a_join_on_the_whole_key_does_not_warn() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id))


def test_joining_a_grouped_derived_table_on_its_groups_does_not_warn() -> None:
    per_run = derived("alerts_per_run", statement(
        SELECT(run_alerts.run_id, AS(count_rows(), "alerts")),
        FROM(run_alerts),
        WHERE(between(run_alerts.dt, "2026-09-23", "2026-09-24")),
        GROUP_BY(run_alerts.run_id),
    ))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        JOIN(per_run, ON=equals(per_run.run_id, job_runs.run_id))


# --- Load limits --------------------------------------------------------------------------


def test_load_limit_partition_bound_refuses() -> None:
    with pytest.raises(LoadRefused, match=r"FROM\(job_runs\) reads ops.job_runs, but filters "
                       r"none of its partition columns: dt\."):
        statement(SELECT(job_runs.run_id), FROM(job_runs))


def test_load_limit_partition_bound_opt_out() -> None:
    s = statement(SELECT(job_runs.run_id), FROM(job_runs, reads_all_partitions=True))
    assert "WHERE" not in to_hive(s)


def test_an_unpartitioned_table_is_never_limited() -> None:
    assert "WHERE" not in to_hive(statement(SELECT(jobs.job_name), FROM(jobs)))


# A table partitioned by a region and a load, neither of them a day.
loads = Table("ops.loads", columns={"n": "bigint", "region": "string", "load_id": "bigint"},
              partitioned_by=["region", "load_id"])


@pytest.mark.parametrize("condition", [
    lambda: equals(loads.region, "EU"), lambda: at_least(loads.load_id, 7),
    lambda: between(loads.load_id, 1, 7), lambda: is_in(loads.region, ["EU", "US"]),
], ids=["equals", "at_least", "between", "is_in"])
def test_a_filter_on_any_partition_column_bounds_a_read(
        condition: Callable[[], object]) -> None:
    statement(SELECT(loads.n), FROM(loads), WHERE(condition()))


@pytest.mark.parametrize("condition", [
    lambda: not_equals(loads.region, "EU"), lambda: is_null(loads.region),
    lambda: equals(loads.n, 3),
], ids=["not_equals", "is_null", "another_column"])
def test_a_filter_that_leaves_most_partitions_doesnt_bound_a_read(
        condition: Callable[[], object]) -> None:
    with pytest.raises(LoadRefused, match="filters none of its partition columns: region, "
                       "load_id"):
        statement(SELECT(loads.n), FROM(loads), WHERE(condition()))


def test_a_date_bound_inside_left_joins_on_counts() -> None:
    from sqlglot_composer import all_of

    statement(
        SELECT(jobs.job_name),
        FROM(jobs),
        LEFT_JOIN(job_runs, ON=all_of(equals(job_runs.job_id, jobs.job_id), DAYS),
                  many_matches=True),
    )


def test_a_date_bound_inside_an_or_does_not_count() -> None:
    from sqlglot_composer import any_of

    with pytest.raises(LoadRefused):
        statement(
            SELECT(job_runs.run_id),
            FROM(job_runs),
            WHERE(any_of(DAYS, is_null(job_runs.status))),
        )


def test_load_limit_order_by_refuses() -> None:
    with pytest.raises(LoadRefused, match="ORDER_BY has no LIMIT"):
        statement(SELECT(jobs.job_name), FROM(jobs), ORDER_BY(jobs.job_name))


def test_load_limit_order_by_says_its_opt_out_isnt_for_a_derived_table() -> None:
    with pytest.raises(LoadRefused) as refused:
        statement(SELECT(jobs.job_name), FROM(jobs), ORDER_BY(jobs.job_name))
    assert ("Opt-out:        ORDER_BY(..., sorts_everything=True), but not in a Statement you "
            "pass to derived(...)" in str(refused.value))


def test_load_limit_order_by_opt_out() -> None:
    statement(SELECT(jobs.job_name), FROM(jobs), ORDER_BY(descending(jobs.job_name),
                                                          sorts_everything=True))


def test_load_limit_rows_refuses() -> None:
    set_load_limits(rows=3)
    s = statement(SELECT(jobs.job_name), FROM(jobs))
    assert to_hive(s).endswith("LIMIT 3")
    with pytest.raises(LoadRefused, match="got back 3 rows"):
        run_query(s, rows_of(3))


def test_load_limit_rows_opt_out() -> None:
    set_load_limits(rows=3)
    s = statement(SELECT(jobs.job_name), FROM(jobs), returns_all_rows=True)
    assert "LIMIT" not in to_hive(s)
    assert len(run_query(s, rows_of(3))) == 3


def test_a_limit_the_user_writes_is_never_refused() -> None:
    set_load_limits(rows=3)
    s = statement(SELECT(jobs.job_name), FROM(jobs), LIMIT(2))
    assert to_hive(s).endswith("LIMIT 2")
    assert len(run_query(s, rows_of(2))) == 2


def test_set_load_limits_refuses_the_dates_cap_7_took_out() -> None:
    with pytest.raises(TypeError, match="set_load_limits was given dates=, which Toolbox 7.0 "
                       "took out"):
        set_load_limits(dates=1)
    # Reading two days is no longer capped.
    to_hive(statement(SELECT(job_runs.run_id), FROM(job_runs), WHERE(DAYS)))


# --- Every one of them is covered ---------------------------------------------------------


REFUSALS = [
    (name, function)
    for name, function in inspect.getmembers(refusals, inspect.isfunction)
    if name.startswith(("guard_", "load_limit_", "warning_"))
]


def test_refusals_are_found() -> None:
    assert len(REFUSALS) >= 17


@pytest.mark.parametrize(("name", "function"), REFUSALS, ids=[n for n, _ in REFUSALS])
def test_every_refusal_has_its_tests(name: str, function: Callable[..., None]) -> None:
    tests = set(dir(sys.modules[__name__]))
    shown = "warns" if name.startswith("warning_") else "refuses"
    assert f"test_{name}_{shown}" in tests
    if "No opt-out" not in (function.__doc__ or ""):
        assert f"test_{name}_opt_out" in tests
