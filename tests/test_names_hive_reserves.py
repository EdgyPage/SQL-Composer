"""A name that is a word Hive reserves, such as user or date, is in backticks wherever the
Toolbox writes it (toolbox-9-build ticket 81), as tests/test_names_with_an_underscore.py says
of `_c0`: Hive refuses INSERT OVERWRITE TABLE mart_dev.user, and a table named so was created
in backticks and then written without them. A SET line's own name, a type and a name that needs
no backticks are written as they were.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import test_convert as hive_conversion

from formula_workbook import ExcelTable, FormulaWorkbook, saved
from pivot_tables import Pivot, Slicer, Value
from sqlglot_composer import (
    FROM, SELECT, Project, Table, onboarding, statement, to_hive, unchecked_derived,
)
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.sql_builder.core.writing import read_hive, sql_text
from sqlglot_composer.sql_builder.hive_reader import read_drawing
from sqlglot_composer.sql_builder.pasted import PastedTable

project = hive_conversion.project

DEV = "tables/mart_dev"
STATE = "admin/lineage/lineage_state.csv"
RUNS = Table("ops.runs", columns={"job_id": "bigint", "mins": "int", "user": "string",
                                  "tags": "array<string>", "date": "string"},
             partitioned_by=["date"])
# What has convert keep a query whole, as no Clause function writes it.
EACH_TAG = "LATERAL VIEW EXPLODE(tags) t AS tag"

BARE = re.compile(r"(?<![`\w])(?:user|date|order|end)(?![`\w])")
TEXT = re.compile(r"'(?:[^'\\]|\\.)*'")


def sent_from(exported: Path) -> str:
    """The Hive of an exported file on one line, its comments left out."""
    lines = exported.read_text(encoding="utf-8").splitlines()
    return " ".join(" ".join(line for line in lines if not line.startswith("--")).split())


def check_none_is_bare(hive: str) -> None:
    """Each name Hive reserves is in backticks, outside a text in quotes."""
    assert BARE.findall(TEXT.sub("''", hive)) == [], hive


# --- What convert writes ----------------------------------------------------------------------


@pytest.mark.parametrize("name", ["user", "date", "order"])
def test_a_query_kept_whole_is_written_into_the_table_its_create_makes(
        project: Path, name: str) -> None:
    onboarding.convert(name, f"SELECT job_id, tag FROM ops.runs {EACH_TAG}",
                       query=StandIn(RUNS))

    hive = sent_from(project / DEV / f"{name}.hql")
    assert f"CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.`{name}` (" in hive
    assert f"INSERT OVERWRITE TABLE mart_dev.`{name}` SELECT" in hive


@pytest.mark.parametrize("partition, columns", [
    ("(date)", "job_id, user, date"), ("(date = '2026-09-24')", "job_id, user")],
    ids=["from its rows", "fixed"])
def test_a_partition_column_called_date_is_quoted_in_an_insert_kept_whole(
        project: Path, partition: str, columns: str) -> None:
    onboarding.convert("days", (
        f"INSERT OVERWRITE TABLE mart.days PARTITION {partition} SELECT {columns} "
        f"FROM ops.runs {EACH_TAG} WHERE date = '2026-09-24'"), query=StandIn(RUNS))

    hive = sent_from(project / DEV / "days_mart.hql")
    assert "PARTITION(`date`" in hive
    check_none_is_bare(hive)


def test_a_batch_per_value_of_a_field_called_date_quotes_its_partition(project: Path) -> None:
    """The workbook's Hive has it in backticks in WHERE, and had it bare in PARTITION."""
    runs = ExcelTable("runs", ("job_id", "mins", "date"),
                      "SELECT job_id, duration_mins AS mins, dt AS `date` FROM ops.job_runs")
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook(
        (runs,), pivots=(Pivot("runs", ("job_id",), (Value("mins"),)),),
        slicers=(Slicer("date", ("PivotTable1",), ("2026-09-24",)),))))

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"date": "batch"}})

    original = sent_from(project / DEV / "pivot.original.hql")
    assert "PARTITION(`date` = '<PARM=\"DATE\"/>')" in original


def test_a_view_read_by_its_own_name_keeps_that_name_in_backticks(project: Path) -> None:
    onboarding.convert("late", (
        f"CREATE VIEW ops.`end` AS SELECT job_id, tags FROM ops.runs {EACH_TAG};\n"
        f"CREATE TABLE mart.late AS SELECT `end`.job_id FROM ops.`end` {EACH_TAG};"),
        query=StandIn(RUNS))

    hive = sent_from(project / DEV / "late_mart.hql")
    assert "FROM mart_dev.end_ops AS `end` LATERAL VIEW" in hive


# --- Every kind of statement ------------------------------------------------------------------

# Hive as the Toolbox writes it, each name Hive reserves in backticks.
STATEMENTS = {
    "a SELECT": "SELECT r.`user`, `date` AS `order` FROM ops.`user` AS r WHERE `date` = "
                "'user' GROUP BY r.`user`, `date` ORDER BY `order`",
    "a name in capitals": "SELECT `Date` FROM ops.`USER`",
    "a WITH": "WITH `user` AS (SELECT 1 AS `date`) SELECT `user`.`date` FROM `user`",
    "a window": "SELECT SUM(mins) OVER `window` FROM ops.runs WINDOW `window` AS (PARTITION BY "
                "`user` ORDER BY `date`)",
    "a LATERAL VIEW": "SELECT `user`.`date` FROM ops.runs LATERAL VIEW EXPLODE(tags) `user` "
                      "AS `date`",
    "a struct's field": "SELECT owners[0].`user` FROM ops.runs",
    "an INSERT": "INSERT OVERWRITE TABLE mart.`user` PARTITION(`date`) SELECT 1, `date` FROM "
                 "ops.runs",
    "an INSERT's columns": "INSERT INTO mart.days (`user`, `date`) SELECT 1, 2",
    "several INSERTs": "FROM ops.runs INSERT OVERWRITE TABLE mart.`user` SELECT 1 INSERT "
                       "OVERWRITE TABLE mart.`order` SELECT 2",
    "a CREATE TABLE": "CREATE TABLE mart.`user` (`order` STRING) PARTITIONED BY (`date` "
                      "STRING)",
    "a CREATE VIEW": "CREATE VIEW mart.`user` AS SELECT `date` FROM ops.runs",
    "an ALTER TABLE": "ALTER TABLE mart.`user` DROP IF EXISTS PARTITION(`date` = "
                      "'2026-09-24')",
    "a DROP TABLE": "DROP TABLE IF EXISTS mart.`user`",
    "a DELETE": "DELETE FROM mart.`user` WHERE `date` = '2026-09-24'",
    # Its SET is no SET line.
    "an UPDATE": "UPDATE mart.`user` SET `date` = '2026-09-24' WHERE `order` = 2",
}
PLAIN = {"user": "owner", "date": "dt", "order": "place", "window": "w"}


def written(hive: str) -> str:
    """Hive someone wrote, as the Toolbox writes it again."""
    [tree] = read_hive(hive)
    return sql_text(tree)


@pytest.mark.parametrize("hive", STATEMENTS.values(), ids=STATEMENTS)
def test_a_reserved_name_read_bare_is_written_in_backticks(hive: str) -> None:
    assert written(hive.replace("`", "")) == hive


@pytest.mark.parametrize("hive", STATEMENTS.values(), ids=STATEMENTS)
def test_a_name_that_needs_no_backticks_is_written_as_it_was(hive: str) -> None:
    plain = re.sub(r"`(\w+)`", lambda name: PLAIN[name[1].lower()], hive)

    assert written(plain) == plain


@pytest.mark.parametrize("line, as_written", [
    ("SET hive.exec.dynamic.partition=true", "SET hive.exec.dynamic.partition = TRUE"),
    ("SET user=table", "SET user = table"),
    ("SET hivevar:date=2026-09-24", "SET hivevar:date=2026-09-24")])
def test_a_set_line_is_written_as_it_was(line: str, as_written: str) -> None:
    assert written(line) == as_written


def test_a_function_or_a_value_hive_names_with_a_reserved_word_stays_bare() -> None:
    hive = ("SELECT DATE(dt), FLOOR(mins), CURRENT_DATE, CAST(dt AS DATE), dt + INTERVAL '1' "
            "DAY, '${hivevar:date}', ${hivevar:user} FROM ops.runs")

    assert written(hive) == hive


def test_a_type_is_written_as_it_was() -> None:
    """DESCRIBE and a Table reference name a struct's field without backticks."""
    hive = "CREATE TABLE mart.t (owners ARRAY<STRUCT<user: STRING, date: STRING>>)"

    assert written(hive) == hive


# --- What a user's own Hive is written into ---------------------------------------------------


def test_an_unchecked_derived_tables_own_names_are_quoted() -> None:
    latest = unchecked_derived(
        "latest", "SELECT user, MAX(date) AS date FROM ops.runs WHERE date > '2026-09-01' "
        "GROUP BY user", columns={"user": "string", "date": "string"})

    check_none_is_bare(to_hive(statement(SELECT(latest.user, latest.date),
                                         FROM(latest, reads_all_partitions=True))))


def test_read_sql_shows_a_name_given_bare_in_backticks() -> None:
    known = {"ops.runs": PastedTable(["job_id", "mins", "user", "date"], [])}

    read = read_drawing("SELECT user, PERCENTILE(mins, 0.5) AS end FROM ops.runs WHERE date = "
                        "'2026-09-24' GROUP BY user", known)

    assert read.is_proven
    assert "`user`" in read.sql and "`date`" in read.sql and "AS `end`" in read.sql
    check_none_is_bare(read.sql)


# --- A table file that reads a struct's field -------------------------------------------------

OWNERS = '''from sqlglot_composer import Table

runs = Table("ops.runs", columns={"job_id": "bigint",
                                  "owners": "array<struct<user:string,date:string>>"})
'''
FIRST_OWNERS = '''from sqlglot_composer import (
    AS, FROM, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, hive_function, statement,
    unchecked_column, unchecked_condition,
)
from tables.ops.runs import runs

firsts = SavedTable("mart_dev.firsts",
                    columns={"first_user": "string", "in_capitals": "string"},
                    location="/data/team/dev/mart_dev.db/firsts")
first_user = unchecked_column("{owners}[0].user", owners=runs.owners)


def write():
    return statement(
        INSERT_OVERWRITE(firsts),
        SELECT(AS(first_user, "first_user"),
               AS(hive_function("upper", first_user), "in_capitals")),
        FROM(runs),
        WHERE(unchecked_condition("{owners}[0].date > '2026-09-24'", owners=runs.owners)))
'''
# The Lineage state as it was recorded while that field was written bare.
_RECORDED = "2026-12-01 09:00:00,,tables/mart_dev/firsts.py export(),9.0,"
RECORDED_BEFORE = (
    "recorded_at,commit,recorded_by,toolbox_version,table,column,kind,change,type,own_logic,"
    "reads,rows_that_count,own_hash,effective_hash,because\n"
    f"{_RECORDED}mart_dev.firsts,first_user,saved_table,first,string,ops.runs.owners[0].user,"
    "ops.runs.owners,INSERT OVERWRITE; WHERE: ops.runs.owners[0].date > '2026-09-24',"
    "9c9a5f88563ceb68,4b29c26fd675df47,\n"
    f"{_RECORDED}mart_dev.firsts,in_capitals,saved_table,first,string,"
    "UPPER(ops.runs.owners[0].user),ops.runs.owners,INSERT OVERWRITE; WHERE: "
    "ops.runs.owners[0].date > '2026-09-24',35953dc619979268,b6c3ca4690a75905,\n"
    f"{_RECORDED}ops.runs,job_id,reference,first,bigint,,,,e251922c1a80e446,"
    "3bffbba228fd0af6,\n"
    f'{_RECORDED}ops.runs,owners,reference,first,"array<struct<user:string,date:string>>",,,,'
    "abe898c14c0e1ee5,7ef342e8991cd6df,\n")


@pytest.fixture
def exported_again(project: Path) -> Path:
    """A Project whose table, recorded before, is exported again with nothing of it changed."""
    for name, code in {"ops/runs": OWNERS, "mart_dev/firsts": FIRST_OWNERS}.items():
        file = project / f"tables/{name}.py"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(code, encoding="utf-8")
    (project / STATE).parent.mkdir(parents=True, exist_ok=True)
    (project / STATE).write_text(RECORDED_BEFORE, encoding="utf-8")
    Project(project).table("mart_dev.firsts").export()
    return project


def test_a_structs_field_in_an_unchecked_expression_is_quoted(exported_again: Path) -> None:
    hive = sent_from(exported_again / DEV / "firsts.hql")

    assert "runs.owners[0].`user` AS first_user" in hive
    assert "UPPER(runs.owners[0].`user`) AS in_capitals" in hive
    assert "runs.owners[0].`date` > '2026-09-24'" in hive


def test_the_lineage_state_shows_no_change_for_the_backticks(exported_again: Path) -> None:
    assert (exported_again / STATE).read_text(encoding="utf-8") == RECORDED_BEFORE
