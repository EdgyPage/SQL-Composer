"""The day helpers a catch-up loop's Days cell is written with. Toolbox 8.13, ticket 01.

earliest_partition beside latest_partition; as_day, which reads a day in any form a Partition
or a scheduler gives it; today_in, today on a named zone's clock; days_between, each day from
the first to the last; and as_of, while which today(), today_in() and each Run value built on
them give that day. The zone tests are research 03's (Toolbox 9), carried over: each builds
the instant from a wall clock in the zone and checks the date.
"""

from __future__ import annotations

import datetime
import zoneinfo
from collections.abc import Callable

import pandas as pd
import pytest
from conftest import toolbox_module

import example_database
from sqlglot_composer import (
    FROM,
    SELECT,
    WHERE,
    Table,
    as_day,
    as_of,
    days_between,
    earliest_partition,
    equals,
    latest_partition,
    run_value,
    statement,
    to_hive,
    today,
    today_in,
)

runs = example_database.job_runs
CHICAGO = zoneinfo.ZoneInfo("America/Chicago")


def _listing(listed: list[str], name: str = "ops.parts") -> Callable[[str], pd.DataFrame]:
    """A query that answers SHOW PARTITIONS for `name` with `listed`."""
    def query(hive: str) -> pd.DataFrame:
        assert hive == f"SHOW PARTITIONS {name}"
        return pd.DataFrame({"partition": listed})
    return query


def _clock_at(monkeypatch: pytest.MonkeyPatch, instant: datetime.datetime) -> None:
    """The Toolbox's clock stood at `instant`."""
    utc = instant.astimezone(datetime.timezone.utc)
    monkeypatch.setattr(toolbox_module("conditions"), "utc_now", lambda: utc)


# --- earliest_partition -------------------------------------------------------------------


def test_earliest_partition_gives_the_oldest_date_past_the_default_partition() -> None:
    table = Table("ops.parts", columns={"dt": "string"}, partitioned_by=["dt"])
    listed = ["dt=__HIVE_DEFAULT_PARTITION__", "dt=2026-09-23", "dt=2026-09-21",
              "dt=2026-09-24"]
    assert earliest_partition(table.dt, _listing(listed)) == datetime.date(2026, 9, 21)


@pytest.mark.parametrize(("listed", "column", "earliest"), [
    (["dt=2026-09-23/team=web", "dt=2026-09-24/team=data"], "team", "data"),
    (["batch_no=9", "batch_no=10"], "batch_no", 9),
    (["region=north%2Fwest", "region=east"], "region", "east"),
])
def test_earliest_partition_reads_any_partition_column(listed: list[str], column: str,
                                                       earliest: object) -> None:
    table = Table("ops.parts", columns={column: "string", "dt": "string", "team": "string"},
                  partitioned_by=[column])
    assert earliest_partition(getattr(table, column), _listing(listed)) == earliest


def test_earliest_partition_is_never_after_the_latest_in_the_example_database() -> None:
    earliest = earliest_partition(runs.dt, example_database.query)
    assert isinstance(earliest, datetime.date)
    assert earliest <= latest_partition(runs.dt, example_database.query)


def test_earliest_partition_refuses_what_latest_partition_refuses() -> None:
    with pytest.raises(ValueError, match="isn't a partition column of ops.job_runs"):
        earliest_partition(runs.job_id, example_database.query)
    with pytest.raises(ValueError, match="holds no Partition yet"):
        earliest_partition(runs.dt, lambda hive: pd.DataFrame({"partition": []}))
    with pytest.raises(ValueError, match="holds no Partition yet"):
        earliest_partition(runs.dt, lambda hive: pd.DataFrame(
            {"partition": ["dt=__HIVE_DEFAULT_PARTITION__"]}))


# --- as_day -------------------------------------------------------------------------------


@pytest.mark.parametrize("given", [
    datetime.date(2026, 9, 24),
    datetime.datetime(2026, 9, 24, 6, 30),
    20260924,
    "20260924",
    "2026-09-24",
    " 2026-09-24 ",
    "2026-09-24 00:00:00",
])
def test_as_day_reads_each_form_as_a_date(given: object) -> None:
    day = as_day(given)
    assert day == datetime.date(2026, 9, 24)
    assert type(day) is datetime.date


def test_as_day_reads_what_latest_partition_gives() -> None:
    table = Table("ops.parts", columns={"batch_no": "int"}, partitioned_by=["batch_no"])
    digits = latest_partition(table.batch_no,
                              _listing(["batch_no=20260923", "batch_no=20260924"]))
    assert as_day(digits) == datetime.date(2026, 9, 24)
    latest = latest_partition(runs.dt, example_database.query)
    assert as_day(latest) == datetime.date(2026, 9, 24)


@pytest.mark.parametrize("given", [
    "2026-13-01", "2026121", "12/19/2026", True, None, 2026.5, "__HIVE_DEFAULT_PARTITION__",
])
def test_as_day_refuses_anything_else_naming_the_value_and_the_forms(given: object) -> None:
    with pytest.raises(ValueError) as refused:
        as_day(given)
    said = str(refused.value)
    assert str(given) in said
    assert "2026-09-24" in said and "20260924" in said


# --- today_in -----------------------------------------------------------------------------


@pytest.mark.parametrize("wall", [
    # Chicago's two changes of clocks in 2026: CST to CDT at 02:00 on 03-08, CDT to CST at
    # 02:00 on 11-01. Early and late on each change day, the day before and the day after.
    datetime.datetime(2026, 3, 7, 23, 30),
    datetime.datetime(2026, 3, 8, 0, 30),
    datetime.datetime(2026, 3, 8, 23, 30),
    datetime.datetime(2026, 3, 9, 0, 30),
    datetime.datetime(2026, 10, 31, 23, 30),
    datetime.datetime(2026, 11, 1, 0, 30),
    datetime.datetime(2026, 11, 1, 23, 30),
    datetime.datetime(2026, 11, 2, 0, 30),
])
def test_today_in_gives_the_wall_clocks_date_across_a_change_of_clocks(
        monkeypatch: pytest.MonkeyPatch, wall: datetime.datetime) -> None:
    _clock_at(monkeypatch, wall.replace(tzinfo=CHICAGO))
    assert today_in("America/Chicago") == wall.date()


@pytest.mark.parametrize("fold", [0, 1])
def test_today_in_gives_the_day_in_the_repeated_hour(monkeypatch: pytest.MonkeyPatch,
                                                     fold: int) -> None:
    _clock_at(monkeypatch, datetime.datetime(2026, 11, 1, 1, 30, fold=fold, tzinfo=CHICAGO))
    assert today_in("America/Chicago") == datetime.date(2026, 11, 1)


@pytest.mark.parametrize(("utc", "zone", "day"), [
    # Santiago goes back at 24:00 on 2026-04-04, so 23:00 to 23:59 of 04-04 happens twice.
    (datetime.datetime(2026, 4, 5, 2, 30), "America/Santiago", datetime.date(2026, 4, 4)),
    (datetime.datetime(2026, 4, 5, 4, 30), "America/Santiago", datetime.date(2026, 4, 5)),
    # A half-hour offset and the farthest east.
    (datetime.datetime(2026, 12, 19, 18, 45), "Asia/Kolkata", datetime.date(2026, 12, 20)),
    (datetime.datetime(2026, 12, 19, 10, 0), "Pacific/Kiritimati", datetime.date(2026, 12, 20)),
])
def test_today_in_reads_any_zones_clock(monkeypatch: pytest.MonkeyPatch,
                                        utc: datetime.datetime, zone: str,
                                        day: datetime.date) -> None:
    _clock_at(monkeypatch, utc.replace(tzinfo=datetime.timezone.utc))
    assert today_in(zone) == day


def test_today_in_follows_the_zone_where_a_fixed_offset_doesnt(
        monkeypatch: pytest.MonkeyPatch) -> None:
    # 05:30 UTC on 2026-07-02 is 00:30 CDT on 07-02; a fixed -6 says 07-01.
    _clock_at(monkeypatch, datetime.datetime(2026, 7, 2, 5, 30, tzinfo=datetime.timezone.utc))
    assert today_in("America/Chicago") == datetime.date(2026, 7, 2)
    assert today(utc_offset_hours=-6) == datetime.date(2026, 7, 1)


@pytest.mark.parametrize("zone", ["America/Chicag", "../etc/passwd", ""])
def test_today_in_refuses_an_unknown_zone_naming_it(zone: str) -> None:
    with pytest.raises(ValueError) as refused:
        today_in(zone)
    assert repr(zone) in str(refused.value) or f'"{zone}"' in str(refused.value)
    assert "America/Chicago" in str(refused.value)


def test_the_zones_are_read_offline_from_tzdata() -> None:
    assert "America/Chicago" in zoneinfo.available_timezones()


# --- days_between -------------------------------------------------------------------------


def test_days_between_gives_each_day_both_included() -> None:
    assert days_between(datetime.date(2026, 12, 16), datetime.date(2026, 12, 19)) == [
        datetime.date(2026, 12, 16), datetime.date(2026, 12, 17),
        datetime.date(2026, 12, 18), datetime.date(2026, 12, 19)]


def test_days_between_reads_each_day_with_as_day() -> None:
    assert days_between("20260923", 20260925) == [
        datetime.date(2026, 9, 23), datetime.date(2026, 9, 24), datetime.date(2026, 9, 25)]
    assert days_between("2026-09-24", datetime.datetime(2026, 9, 24, 23)) == [
        datetime.date(2026, 9, 24)]
    with pytest.raises(ValueError, match="12/19/2026"):
        days_between("12/19/2026", "2026-12-20")


def test_days_between_is_empty_when_the_first_is_after_the_last() -> None:
    assert days_between("2026-09-25", "2026-09-24") == []


def test_days_between_counts_a_leap_year_and_a_change_of_clocks_as_days() -> None:
    assert len(days_between("2023-12-31", "2024-12-31")) == 367
    assert days_between("2026-03-07", "2026-03-09") == [
        datetime.date(2026, 3, 7), datetime.date(2026, 3, 8), datetime.date(2026, 3, 9)]


# --- as_of --------------------------------------------------------------------------------


def test_inside_as_of_today_and_today_in_give_its_day() -> None:
    with as_of(datetime.date(2026, 9, 1)):
        assert today() == datetime.date(2026, 9, 1)
        assert today(utc_offset_hours=14) == datetime.date(2026, 9, 1)
        assert today_in("America/Chicago") == datetime.date(2026, 9, 1)
        assert today_in("Pacific/Kiritimati") == datetime.date(2026, 9, 1)
    # The tests' clock stands at noon, UTC, on 2026-09-25.
    assert today() == datetime.date(2026, 9, 25)
    assert today_in("America/Chicago") == datetime.date(2026, 9, 25)


def test_as_of_reads_its_day_with_as_day() -> None:
    # A date given by the scheduler, as text or digits.
    with as_of("20260910"):
        assert today_in("America/Chicago") == datetime.date(2026, 9, 10)
    with as_of(20260911):
        assert today() == datetime.date(2026, 9, 11)
    with as_of("2026-09-12"):
        assert today() == datetime.date(2026, 9, 12)
    with pytest.raises(ValueError, match="12/19/2026"), as_of("12/19/2026"):
        pass


def test_as_of_inside_as_of_gives_the_inner_day_then_the_outer() -> None:
    with as_of("2026-09-01"):
        with as_of("2026-09-02"):
            assert today() == datetime.date(2026, 9, 2)
        assert today() == datetime.date(2026, 9, 1)


def _yesterday_in_chicago() -> datetime.date:
    """A Run value's function built on today_in."""
    return today_in("America/Chicago") - datetime.timedelta(days=1)


def _built() -> str:
    """A statement whose Run value is built on today_in, as Hive."""
    return to_hive(statement(SELECT(runs.run_id), FROM(runs),
                             WHERE(equals(runs.dt, run_value(_yesterday_in_chicago)))))


def test_a_run_value_built_on_today_in_gives_the_day_before_as_ofs() -> None:
    with as_of("2026-09-20"):
        assert "job_runs.dt = '2026-09-19'" in _built()
    assert "job_runs.dt = '2026-09-24'" in _built()
