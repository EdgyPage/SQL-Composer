"""An INSERT that lists its columns, such as INSERT INTO t (mins, job_id) SELECT ...,
converted: it is proposed as the same INSERT with no list is, and each value lands in the
column the list names. Each converted write runs in the stand-in warehouse, and the rows the
table then holds are compared with the rows the script means.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import test_convert as hive_conversion
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import Project, onboarding

project = hive_conversion.project

CREATE = ("CREATE TABLE team_x.minutes (job_id BIGINT, mins BIGINT) "
          "PARTITIONED BY (dt STRING);\n")
SHORT = "minutes_team_x"
DEV = f"mart_dev.{SHORT}"
ONE_DAY = "FROM ops.job_runs WHERE dt = '2026-09-24' GROUP BY job_id"
EACH_DAY = "FROM ops.job_runs WHERE dt = '2026-09-24' GROUP BY job_id, dt"
MEANT = f"SELECT job_id, SUM(duration_mins) AS mins, dt {EACH_DAY}"
FIXED = "PARTITION (dt = '2026-09-24')"
# Each INSERT with a list, and the same INSERT with none, in the table's order.
LISTED = {
    "fixed": (f"{FIXED} (mins, job_id) SELECT SUM(duration_mins), job_id {ONE_DAY}",
              f"{FIXED} SELECT job_id, SUM(duration_mins) AS mins {ONE_DAY}"),
    "dynamic": (f"PARTITION (dt) (mins, job_id, dt) SELECT SUM(duration_mins), job_id, dt "
                f"{EACH_DAY}",
                f"PARTITION (dt) SELECT job_id, SUM(duration_mins) AS mins, dt {EACH_DAY}"),
    "partition_first": (
        f"PARTITION (dt) (dt, mins, job_id) SELECT dt, SUM(duration_mins), job_id {EACH_DAY}",
        f"PARTITION (dt) SELECT job_id, SUM(duration_mins) AS mins, dt {EACH_DAY}"),
    # The SELECT's own names say the opposite of the list, which Hive goes by.
    "misleading_names": (
        f"{FIXED} (mins, job_id) SELECT SUM(duration_mins) AS job_id, job_id AS mins {ONE_DAY}",
        f"{FIXED} SELECT job_id, SUM(duration_mins) AS mins {ONE_DAY}"),
    "by_number": (
        f"{FIXED} (mins, job_id) SELECT SUM(duration_mins), job_id FROM ops.job_runs "
        "WHERE dt = '2026-09-24' GROUP BY 2",
        f"{FIXED} SELECT job_id, SUM(duration_mins) AS mins {ONE_DAY}"),
}


def _converted(project: Path, script: str) -> str:
    """The table's file, converted from `script`."""
    onboarding.convert("minutes", script, query=example_database.query)
    return (project / f"tables/mart_dev/{SHORT}.py").read_text(encoding="utf-8")


def _decisions(code: str) -> list[str]:
    return [line for line in code.splitlines() if line.startswith(("KIND = ", "WRITE = "))]


def _rows_after_its_write(project: Path) -> pd.DataFrame:
    """The rows the table holds once its create() and write() ran."""
    table = Project(project).table(DEV)
    warehouse = Warehouse()
    table.create(warehouse.execute)
    table.write(warehouse.execute)
    rows = warehouse.rows_of(DEV)[["job_id", "mins", "dt"]]
    return rows.sort_values(["job_id", "mins"]).reset_index(drop=True)


def _rows_meant() -> pd.DataFrame:
    rows = example_database.query(MEANT)
    assert len(rows) > 1 and not (rows["job_id"] == rows["mins"]).any()
    return rows.sort_values(["job_id", "mins"]).reset_index(drop=True)


@pytest.mark.parametrize("create", [CREATE, ""], ids=["create", "no_create"])
@pytest.mark.parametrize("insert", ["INSERT OVERWRITE TABLE", "INSERT INTO TABLE"])
@pytest.mark.parametrize("case", LISTED)
def test_an_insert_with_a_column_list_is_proposed_as_without_and_fills_each_column_it_names(
        project: Path, create: str, insert: str, case: str) -> None:
    listed, plain = LISTED[case]
    with_none = _converted(project, f"{create}{insert} team_x.minutes {plain};")
    for file in (project / "tables/mart_dev").glob(f"{SHORT}*"):
        file.unlink()

    code = _converted(project, f"{create}{insert} team_x.minutes {listed};")

    assert _decisions(code) == _decisions(with_none)
    assert "names no Partition" not in code and 'partitioned_by=["dt"]' in code
    pd.testing.assert_frame_equal(_rows_after_its_write(project), _rows_meant(),
                                  check_dtype=False)


def test_two_inserts_that_list_their_columns_in_other_orders_each_fill_their_own(
        project: Path) -> None:
    code = _converted(project, (
        f"{CREATE}INSERT OVERWRITE TABLE team_x.minutes {FIXED} (mins, job_id) "
        f"SELECT SUM(duration_mins), job_id {ONE_DAY};\n"
        f"INSERT INTO TABLE team_x.minutes {FIXED} (job_id, mins) "
        f"SELECT job_id, SUM(duration_mins) {ONE_DAY};"))
    assert 'KIND = "rebuilt"' not in code

    rows = _rows_after_its_write(project)

    meant = pd.concat([_rows_meant(), _rows_meant()]).sort_values(["job_id", "mins"])
    pd.testing.assert_frame_equal(rows, meant.reset_index(drop=True), check_dtype=False)


def test_inserts_whose_columns_cant_be_lined_up_are_refused(project: Path) -> None:
    script = (f"INSERT OVERWRITE TABLE team_x.minutes {FIXED} (mins, job_id) "
              f"SELECT SUM(duration_mins), job_id {ONE_DAY};\n"
              f"INSERT INTO TABLE team_x.minutes {FIXED} "
              f"SELECT job_id, SUM(duration_mins) AS mins {ONE_DAY};")
    with pytest.raises(ValueError, match="CREATE TABLE"):
        _converted(project, script)


@pytest.mark.parametrize("last", ["ORDER BY total LIMIT 2", "ORDER BY 1 LIMIT 2"])
def test_a_list_that_renames_a_column_the_query_sorts_by_keeps_the_rows(
        project: Path, last: str) -> None:
    _converted(project, (
        f"{CREATE}INSERT OVERWRITE TABLE team_x.minutes {FIXED} (mins, job_id) "
        f"SELECT SUM(duration_mins) AS total, job_id AS mins {ONE_DAY} {last};"))

    rows = _rows_after_its_write(project)

    meant = _rows_meant().sort_values("mins").head(2).sort_values(["job_id", "mins"])
    pd.testing.assert_frame_equal(rows, meant.reset_index(drop=True), check_dtype=False)


def test_a_list_name_that_would_change_what_the_query_sorts_by_is_refused(
        project: Path) -> None:
    script = (f"{CREATE}INSERT OVERWRITE TABLE team_x.minutes {FIXED} (mins, job_id) "
              f"SELECT SUM(duration_mins) AS total, MAX(run_id) AS run {ONE_DAY} "
              "ORDER BY job_id LIMIT 2;")
    with pytest.raises(ValueError, match="job_id"):
        _converted(project, script)


@pytest.mark.parametrize("insert", ["INSERT OVERWRITE TABLE", "INSERT INTO TABLE"])
def test_a_fixed_partition_with_an_unnamed_column_names_the_created_column(
        project: Path, insert: str) -> None:
    code = _converted(project, f"{CREATE}{insert} team_x.minutes {FIXED} "
                               f"SELECT job_id, SUM(duration_mins) {ONE_DAY};")

    assert '"mins": "bigint"' in code and "COLUMN_1_NAME" not in code
    assert "unchecked_hive" not in code and "REVIEWED" not in code
    pd.testing.assert_frame_equal(_rows_after_its_write(project), _rows_meant(),
                                  check_dtype=False)


def test_a_query_kept_whole_leaves_no_name_decision_nothing_reads(project: Path) -> None:
    """No Clause function writes OFFSET, so it stays Hive, filled by place."""
    code = _converted(project, (
        f"{CREATE}INSERT OVERWRITE TABLE team_x.minutes {FIXED} SELECT job_id AS other, "
        "SUM(duration_mins) FROM ops.job_runs "
        "WHERE dt = '2026-09-24' GROUP BY job_id LIMIT 100 OFFSET 0;"))

    assert "unchecked_hive" in code
    assert code.count("COLUMN_1_NAME") != 1
    pd.testing.assert_frame_equal(_rows_after_its_write(project), _rows_meant(),
                                  check_dtype=False)


# --- The compare, where the script doesn't say the original's names --------------------------


def _warehouse_with_the_original(project: Path, columns: str) -> Warehouse:
    """A warehouse holding the original and the dev table, each as its own write fills it."""
    warehouse = Warehouse()
    table = Project(project).table(DEV)
    table.create(warehouse.execute)
    table.write(warehouse.execute)
    warehouse.execute(f"CREATE TABLE team_x.minutes ({columns}) PARTITIONED BY (dt STRING)")
    return warehouse


def test_a_compare_asks_the_original_for_its_names_where_the_script_has_none(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    insert = (f"INSERT OVERWRITE TABLE team_x.minutes {FIXED} "
              f"SELECT job_id, SUM(duration_mins) {ONE_DAY}")
    code = _converted(project, insert + ";")
    assert 'COLUMN_1_NAME or "sum_duration_mins"' in code
    warehouse = _warehouse_with_the_original(project, "job_id BIGINT, mins BIGINT")
    warehouse.execute(insert)

    onboarding.compare(Project(project).table(DEV), query=warehouse.query)

    assert "passed, on dt = '2026-09-24'" in capsys.readouterr().out
    report = (project / f"tables/mart_dev/{SHORT}.compare.md").read_text(encoding="utf-8")
    assert "its mins is sum_duration_mins" in report


def test_a_compare_with_a_write_to_dev_itself_pairs_the_columns_it_lists(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    insert = f"INSERT OVERWRITE TABLE team_x.minutes {LISTED['fixed'][0]};"
    _converted(project, CREATE + insert)
    original = project / f"tables/mart_dev/{SHORT}.original.hql"
    original.write_text(insert.replace("team_x.minutes", DEV), encoding="utf-8")
    table = Project(project).table(DEV)
    warehouse = Warehouse()
    table.create(warehouse.execute)
    table.write(warehouse.execute)

    onboarding.compare(table, query=warehouse.query)

    assert f"{DEV} passed, on dt = '2026-09-24'" in capsys.readouterr().out


def test_a_compare_says_which_columns_dont_pair(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    insert = (f"INSERT OVERWRITE TABLE team_x.minutes {FIXED} "
              f"SELECT job_id, SUM(duration_mins) {ONE_DAY}")
    _converted(project, insert + ";")
    warehouse = _warehouse_with_the_original(
        project, "job_id BIGINT, mins BIGINT, note STRING")

    onboarding.compare(Project(project).table(DEV), query=warehouse.query)

    said = capsys.readouterr().out
    assert "not compared: " in said
    assert "only team_x.minutes has mins and note" in said
    assert f"only {DEV} has sum_duration_mins" in said
