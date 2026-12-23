"""Hive that mixes types, which Hive 3.1.3 converts for itself, converted, written and compared
in a started Project (Toolbox 8.10, tickets 09 and 10).

The user met it in a Conversion: the Toolbox refused job_id = '3', a comparison Hive makes by
reading '3' as 3, so the table couldn't be written. Each query here converts as Toolbox code,
its columns typed as Hive types them, and its rows are the original's.
tests/test_hive_3_conversions.py holds each rule of the types alone.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import test_convert_9 as hive_conversion

import example_database
from sqlglot_composer import UncheckedStatement, onboarding, project_9, to_hive
from sqlglot_composer.tables_9 import SavedTable
from workflow_warehouse import Warehouse

project = hive_conversion.project


def convert_write_and_compare(root: Path, hive: str, name: str = "report") -> SavedTable:
    """Convert a script, create and write its table, and compare it with its original."""
    warehouse = Warehouse()
    onboarding.convert("report", hive, query=warehouse.query, database="ops")
    table = project_9.Project(root).table(f"mart_dev.{name}")
    assert isinstance(table, SavedTable)
    assert not isinstance(table.logic.preview(), UncheckedStatement)
    table.create(warehouse.execute)
    table.write(warehouse.execute)
    if name == "report":
        onboarding.compare(table, query=warehouse.query)
        report = (root / "tables/mart_dev/report.compare.md").read_text(encoding="utf-8")
        assert "Passed:" in report, report
    return table


@pytest.mark.parametrize("where, runs", [("r.job_id = '3'", [103]), ("r.status = 1", [])],
                         ids=["text beside a number", "a number beside text"])
def test_a_number_compared_with_text_keeps_the_value_as_given(
        project: Path, where: str, runs: list[int]) -> None:
    table = convert_write_and_compare(project, "SELECT r.run_id, r.job_id FROM ops.job_runs r\n"
                                          f"WHERE r.dt = '2026-09-24' AND {where};")

    preview = to_hive(table.logic.preview())
    assert where in preview
    assert list(example_database.query(preview)["run_id"]) == runs


SELECTS = {
    "a CASE of a number and text": (
        "SELECT r.run_id,\n"
        "  CASE WHEN r.job_id = 1 THEN 1 WHEN r.job_id = 2 THEN 'two' ELSE 0 END AS label,\n"
        "  CASE r.job_id WHEN '3' THEN 'three' WHEN 4 THEN 'four' END AS keyed\n"
        "FROM ops.job_runs r WHERE r.dt = '2026-09-24'",
        {"label": "string", "keyed": "string"}),
    # A bigint column made of COALESCE(job_id, 'x') would turn 'x' into NULL, and one of
    # NVL(job_id, 2.5) would turn 2.5 into 2.
    "a COALESCE of a number and text, and text added up": (
        "SELECT c.dt, COALESCE(MAX(c.job_id), 'x') AS filled, NVL(MAX(c.job_id), 2.5) AS "
        "halved,\n  MAX(c.dt) + 1 AS next_day, SUM(c.dt) AS added, AVG(c.dt) AS averaged\n"
        "FROM ops.region_costs c WHERE c.dt = '20260911' GROUP BY c.dt",
        {"filled": "string", "halved": "double", "next_day": "double", "added": "double",
         "averaged": "double"}),
    "an int stacked on a bigint": (
        "SELECT r.duration_mins AS n FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
        "UNION ALL\nSELECT r.job_id AS n FROM ops.job_runs r WHERE r.dt = '2026-09-23'",
        {"n": "bigint"}),
    # Hive reads text in arithmetic as a double: '3' + 1 is 4.0, where Python stops, and
    # '1' + '2' is 3.0, where Python joins them into '12'.
    "text in arithmetic": (
        "SELECT r.run_id, r.job_id + '1' AS plus, '2' * r.duration_mins AS twice,\n"
        "  '3' + 1 AS four\n"
        "FROM ops.job_runs r WHERE r.dt = '2026-09-24' AND r.job_id = '1' + '2'",
        {"plus": "double", "twice": "double"}),
}


@pytest.mark.parametrize("shape", list(SELECTS))
def test_a_query_mixing_types_is_typed_as_hive_types_it_and_passes_its_compare(
        project: Path, shape: str) -> None:
    hive, types = SELECTS[shape]
    table = convert_write_and_compare(project, hive + ";")

    assert {column: table._columns[column] for column in types} == types


def test_text_in_arithmetic_gives_the_numbers_hive_gives(project: Path) -> None:
    table = convert_write_and_compare(project, SELECTS["text in arithmetic"][0] + ";")

    preview = to_hive(table.logic.preview())
    assert "r.job_id + '1'" in preview
    rows = example_database.query(preview)
    assert (list(rows["plus"]), list(rows["four"])) == ([4.0], [4.0])


def test_a_number_naming_a_string_partition_writes_that_partition(project: Path) -> None:
    # Hive writes PARTITION (dt=20260911) of a string dt as the text 20260911.
    table = convert_write_and_compare(
        project, "CREATE TABLE ops_reports.daily (job_id BIGINT) PARTITIONED BY (dt STRING);\n"
                 "INSERT OVERWRITE TABLE ops_reports.daily PARTITION (dt=20260911)\n"
                 "SELECT c.job_id FROM ops.region_costs c WHERE c.dt = '20260911';",
        name="daily_ops_reports")

    assert "PARTITION(dt = 20260911)" in to_hive(table.logic.write())
