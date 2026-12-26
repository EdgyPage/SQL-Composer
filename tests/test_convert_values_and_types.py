"""The values and the types a script gives its tables, and its Conversion must keep or ask for
(toolbox-9-build ticket 90).

A staging table folded into the table that reads it keeps the value each variable had when it
was filled, and is cut to its own columns' types. A type nothing tells is asked for in each
table that reads it, and a number typed with a point, which Hive reads as a decimal, tells no
type beside a decimal. Most tests run the script and its Conversion side by side, by
`converted_scripts.py`; the others read the types its files hold and what they ask.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import test_convert as hive_conversion
from converted_scripts import (
    Case, code_of, convert, differences, new_name, one_file, sent_by_write,
)

from sqlglot_composer import Project

project = hive_conversion.project


def _check_the_rows(project: Path, case: Case, **answers: dict[str, str]) -> None:
    """The Conversion gives its script's rows, whatever it prints."""
    printed = convert(case, **answers)
    found = differences(project, case)
    assert not found, "\n".join([*found, printed])


# --- 1. A staging table keeps the value it was filled with -----------------------------------

F = "CREATE TABLE mart.f (order_id BIGINT, amount BIGINT);"
OF_VERSION = "SELECT order_id, amount FROM sales.orders WHERE ver="
FROM_S = "INSERT OVERWRITE TABLE mart.f SELECT order_id, amount FROM s;"
FROM_THE_STAGE = "INSERT OVERWRITE TABLE mart.f SELECT order_id, amount FROM stage.s;\n"
A_TEMPORARY_TABLE = ("SET hivevar:a=1;\nCREATE TEMPORARY TABLE s AS "
                     f"{OF_VERSION}${{hivevar:a}};\nSET hivevar:a=2;\n")
SET_AGAIN = {
    "a_temporary_table": one_file(F, f"{A_TEMPORARY_TABLE}{FROM_S}"),
    "a_hiveconf_and_a_table_dropped_last": one_file(F, (
        f"SET a=1;\nCREATE TABLE stage.s AS {OF_VERSION}${{hiveconf:a}};\nSET a=2;\n"
        f"{FROM_THE_STAGE}DROP TABLE stage.s;")),
    "a_view": one_file(F, (
        f"SET hivevar:a=1;\nCREATE VIEW stage.s AS {OF_VERSION}${{hivevar:a}};\n"
        f"SET hivevar:a=2;\n{FROM_THE_STAGE}DROP VIEW stage.s;")),
    # Each of three statements has a value of its own, and the last one's leaves no rows.
    "a_temporary_table_read_by_another": one_file(F, (
        f"SET hivevar:a=1;\nCREATE TEMPORARY TABLE one AS {OF_VERSION}${{hivevar:a}};\n"
        "SET hivevar:a=20;\nCREATE TEMPORARY TABLE s AS SELECT order_id, amount FROM one "
        "WHERE amount >= ${hivevar:a};\nSET hivevar:a=60;\n"
        f"{FROM_S.removesuffix(';')} WHERE amount < ${{hivevar:a}};")),
    "two_days_of_one_variable": one_file("CREATE TABLE mart.f (region STRING, more BIGINT);", (
        "SET hivevar:d=2026-09-23;\nCREATE TEMPORARY TABLE day_before AS SELECT region, "
        "SUM(amount) AS amount FROM sales.orders WHERE dt='${hivevar:d}' GROUP BY region;\n"
        "SET hivevar:d=2026-09-24;\nCREATE TEMPORARY TABLE day_now AS SELECT region, "
        "SUM(amount) AS amount FROM sales.orders WHERE dt='${hivevar:d}' GROUP BY region;\n"
        "INSERT OVERWRITE TABLE mart.f SELECT n.region, n.amount - b.amount AS more "
        "FROM day_now n JOIN day_before b ON n.region = b.region;")),
    # Its reader is kept whole as Hive, as a query inside its WHERE reads a table.
    "a_reader_kept_whole": one_file(F, (
        f"{A_TEMPORARY_TABLE}{FROM_S.removesuffix(';')} WHERE amount > "
        "(SELECT AVG(x.amount) FROM s x WHERE x.order_id <> s.order_id);")),
}


@pytest.mark.parametrize("name", SET_AGAIN)
def test_a_staging_table_keeps_the_value_it_was_filled_with(project: Path, name: str) -> None:
    _check_the_rows(project, SET_AGAIN[name])


def test_a_staging_table_of_another_file_keeps_that_files_value(project: Path) -> None:
    case = Case(F, {
        "fill.hql": f"SET hivevar:a=1;\nCREATE TABLE stage.s AS {OF_VERSION}${{hivevar:a}};",
        "read.hql": f"SET hivevar:a=2;\n{FROM_THE_STAGE}DROP TABLE stage.s;"})
    _check_the_rows(project, case, staging={"stage.s": "fold"})


def test_only_the_value_set_again_is_written_in(project: Path) -> None:
    """The other stays in its SET line, where the user changes it."""
    _check_the_rows(project, one_file(F, (
        f"SET hivevar:d=2026-09-23;\nSET hivevar:a=1;\nCREATE TEMPORARY TABLE s AS "
        f"{OF_VERSION}${{hivevar:a}} AND dt='${{hivevar:d}}';\nSET hivevar:a=2;\n{FROM_S}")))
    sent = sent_by_write(project, "mart.f")
    assert "${hivevar:d}" in sent
    assert "${hivevar:a}" not in sent


NEVER_SET = {
    "above_it": one_file(F, (f"CREATE TEMPORARY TABLE s AS {OF_VERSION}${{hivevar:a}};\n"
                             f"SET hivevar:a=2;\n{FROM_S}")),
    "in_its_file": Case(F, {
        "fill.hql": f"CREATE TABLE stage.s AS {OF_VERSION}${{hivevar:a}};",
        "read.hql": f"SET hivevar:a=2;\n{FROM_THE_STAGE}"}),
}


@pytest.mark.parametrize("name", NEVER_SET)
def test_a_staging_table_is_refused_a_value_only_its_reader_has(project: Path, name: str
                                                                ) -> None:
    """Folded, it would take a value the script never gave it."""
    staging = {"stage.s": "fold"} if name == "in_its_file" else None
    with pytest.raises(ValueError, match=r"line 1 reads \$\{hivevar:a\}"):
        convert(NEVER_SET[name], staging=staging)
    assert not (project / "tables/mart_dev").exists()


# --- 2. A type that waits on you is told to no later table -----------------------------------

PRICE_LEFT = "CREATE TABLE stage.s AS SELECT id, price % 20 AS q FROM sales.prices;\n"
THREE_TABLES = (f"{PRICE_LEFT}CREATE TABLE mart.t AS SELECT id, MAX(q) AS q FROM stage.s "
                "GROUP BY id;\nCREATE TABLE mart.u AS SELECT MAX(q) AS top FROM mart.t;")


def _types_in(project: Path, original: str) -> dict[str, str | None]:
    """The type of each column in a converted table's file; None for one it asks for."""
    columns = re.findall(r'(?m)^\s+"(\w+)": (?:"([^"]+)"|COLUMN_\d+_TYPE or "string"),$',
                         code_of(project, original))
    return {column: kind or None for column, kind in columns}


def test_each_table_that_reads_a_type_not_told_asks_for_its_own(project: Path) -> None:
    printed = convert(one_file("", THREE_TABLES))
    assert _types_in(project, "stage.s") == {"id": "bigint", "q": None}
    assert _types_in(project, "mart.t") == {"id": "bigint", "q": None}
    assert _types_in(project, "mart.u") == {"top": None}
    for name in ("t_mart", "u_mart"):
        assert f"tables/mart_dev/{name}.py: its Decision line COLUMN_" in printed


def test_the_types_you_answer_give_the_scripts_rows(project: Path) -> None:
    """MAX goes by number: as text, 9 is more than 10."""
    case = one_file("", THREE_TABLES)
    convert(case)
    for original in ("stage.s", "mart.t", "mart.u"):
        for line in re.findall(r"(?m)^COLUMN_\d+_TYPE(?= = None)", code_of(project, original)):
            Project(project).write_decision(new_name(original), line, "decimal(12,2)")
    assert differences(project, case) == []


READS_OF_Q = {
    "itself": "SELECT id, q AS made FROM stage.s",
    "a_sum": "SELECT id, SUM(q) AS made FROM stage.s GROUP BY id",
    "a_calculation": "SELECT id, q + 1 AS made FROM stage.s",
    "a_case": "SELECT id, CASE WHEN id > 1 THEN q END AS made FROM stage.s",
    "a_query_in_brackets": "SELECT d.id, MAX(d.q) AS made FROM (SELECT id, q FROM stage.s) d "
                           "GROUP BY d.id",
    "a_query_kept_whole": "SELECT s.id, s.q AS made FROM stage.s s WHERE s.q > "
                          "(SELECT AVG(o.q) FROM stage.s o WHERE o.id <> s.id)",
}


@pytest.mark.parametrize("name", READS_OF_Q)
def test_no_read_of_a_type_not_told_tells_one(project: Path, name: str) -> None:
    """What is left of a decimal, whose type convert asks for."""
    convert(one_file("", (
        "CREATE TABLE stage.s AS SELECT id, price % rate AS q FROM sales.prices;\n"
        f"CREATE TABLE mart.t AS {READS_OF_Q[name]};")))
    assert _types_in(project, "stage.s")["q"] is None
    assert _types_in(project, "mart.t") == {"id": "bigint", "made": None}


def test_describe_tells_the_type_of_a_table_that_reads_one_not_told(project: Path) -> None:
    """And then the table after it is told too."""
    convert(one_file("CREATE TABLE mart.t (id BIGINT, q DECIMAL(12,2));", THREE_TABLES.replace(
        "CREATE TABLE mart.t", "DROP TABLE IF EXISTS mart.t;\nCREATE TABLE mart.t")))
    assert _types_in(project, "stage.s")["q"] is None
    assert _types_in(project, "mart.t") == {"id": "bigint", "q": "decimal(12,2)"}
    assert _types_in(project, "mart.u") == {"top": "decimal(12,2)"}


def test_a_file_kept_with_a_type_not_told_tells_none(project: Path) -> None:
    convert(one_file("", PRICE_LEFT))
    kept = [f"tables/mart_dev/s_stage{end}" for end in (".py", ".hql", ".original.hql")]
    printed = convert(one_file("", THREE_TABLES), overwrite=dict.fromkeys(kept, "keep"))
    assert "Kept tables/mart_dev/s_stage.py." in printed
    assert _types_in(project, "mart.t") == {"id": "bigint", "q": None}
    assert _types_in(project, "mart.u") == {"top": None}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_a_later_script_is_told_no_type_an_earlier_convert_still_asks_for(
        project: Path, encoding: str) -> None:
    """Though an editor saved that file with a byte order mark, as utf-8-sig has."""
    convert(one_file("", PRICE_LEFT))
    file = project / "tables/mart_dev/s_stage.py"
    file.write_text(file.read_text(encoding="utf-8"), encoding=encoding)
    convert(one_file("", "CREATE TABLE mart.t AS SELECT MAX(q) AS q FROM mart_dev.s_stage;"))
    assert _types_in(project, "mart.t") == {"q": None}


# --- 3. Rows folded into a WITH are cut to the staging table's types -------------------------

OF_THE_24TH = "FROM sales.orders WHERE dt='2026-09-24';\n"
HALVES = "CREATE TABLE stage.s (order_id BIGINT, half BIGINT);\n"
TWO_READERS = ("CREATE TABLE mart.f (order_id BIGINT, half DOUBLE);\n"
               "CREATE TABLE mart.g (order_id BIGINT, half DOUBLE);\n")


def _filled_twice(first: str, second: str) -> str:
    """A staging table filled, read, filled again and read again."""
    return (f"INSERT OVERWRITE TABLE stage.s SELECT order_id, {first} {OF_THE_24TH}"
            "INSERT OVERWRITE TABLE mart.f SELECT order_id, half FROM stage.s;\n"
            f"INSERT OVERWRITE TABLE stage.s SELECT order_id, {second} {OF_THE_24TH}"
            "INSERT OVERWRITE TABLE mart.g SELECT order_id, half FROM stage.s;")


QUARTERS = _filled_twice("amount * 0.25", "amount * 0.75")
CUT_BY_ITS_TYPES = {
    "made_by_the_script": one_file(TWO_READERS, HALVES + QUARTERS),
    "described_by_the_warehouse": one_file(TWO_READERS + HALVES, QUARTERS),
    # The largest of 7 to 10, held as text, is 9.
    "numbers_held_as_text": one_file("CREATE TABLE mart.f (last_run STRING);", (
        "CREATE TABLE stage.s (run STRING);\n"
        "INSERT OVERWRITE TABLE stage.s SELECT run_id FROM raw.runs WHERE dt='2026-09-23';\n"
        "INSERT OVERWRITE TABLE mart.f SELECT MAX(run) FROM stage.s;\n"
        "INSERT OVERWRITE TABLE stage.s SELECT run_id FROM raw.runs WHERE dt='2026-09-24';")),
    # The new rows of a newest version, filled again for the next run.
    "read_by_a_newest_version": one_file(
        "CREATE TABLE mart.f (order_id BIGINT, half DOUBLE, ver BIGINT);", (
            "CREATE TEMPORARY TABLE s (order_id BIGINT, half BIGINT, ver BIGINT);\n"
            f"INSERT OVERWRITE TABLE s SELECT order_id, amount * 0.25, ver {OF_THE_24TH}"
            "INSERT OVERWRITE TABLE mart.f SELECT order_id, half, ver FROM (SELECT u.*, "
            "ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ver DESC) AS rn FROM ("
            "SELECT order_id, half, ver FROM s UNION ALL SELECT order_id, half, ver "
            "FROM mart.f) u) x WHERE rn = 1;\n"
            f"INSERT OVERWRITE TABLE s SELECT order_id, amount * 0.75, ver {OF_THE_24TH}")),
}


@pytest.mark.parametrize("name", CUT_BY_ITS_TYPES)
def test_rows_folded_into_a_with_are_of_the_staging_tables_types(project: Path, name: str
                                                                 ) -> None:
    _check_the_rows(project, CUT_BY_ITS_TYPES[name])


@pytest.mark.parametrize(("filled", "casts"), [("amount * 0.25", 1), ("amount", 0)],
                         ids=["one_cut", "none_cut"])
def test_only_a_value_of_another_type_is_cast(project: Path, filled: str, casts: int) -> None:
    _check_the_rows(project, one_file(TWO_READERS, HALVES + _filled_twice(filled, "ver")))
    sent = sent_by_write(project, "mart.f")
    assert len(re.findall(r"\bCAST\(", sent)) == casts, sent


# --- A UNION ALL gives values one type, where each INSERT cast its own ------------------------

KPIS = ("CREATE TABLE mart.k (metric STRING, value DECIMAL(18,4));\n"
        "INSERT INTO TABLE mart.k SELECT 'orders' AS metric, COUNT(*) AS value "
        "FROM sales.orders;\n"
        "INSERT INTO TABLE mart.k SELECT 'top' AS metric, {} AS value FROM sales.orders;")


@pytest.mark.parametrize(("value", "casts"), [
    ("MAX(0.0125)", 2), ("MAX(CAST(ver AS DECIMAL(4,2)))", 2), ("MAX(amount) - 0.5", 0),
    ("MAX(amount)", 0), ("NULL", 0)],
    ids=["a_rate", "a_short_decimal", "less_a_half", "a_bigint", "a_null"])
def test_inserts_one_write_stacks_cast_a_value_the_stacks_type_would_cut(
        project: Path, value: str, casts: int) -> None:
    """Beside a decimal(4,4), Hive makes a bigint one too, which is NULL for 207."""
    _check_the_rows(project, one_file("", KPIS.format(value)))
    sent = sent_by_write(project, "mart.k")
    assert len(re.findall(r"CAST\(.*? AS DECIMAL\(18, ?4\)\)", sent)) == casts, sent


@pytest.mark.parametrize(("other", "its_type"), [
    ("0.0125", "decimal(12,4)"), ("CAST(o.amount AS DECIMAL(10,2))", "decimal(10,2)"),
    ("9999999999", "decimal(10,2)"), ("1 - 0.075", "decimal(11,3)"), ("o.amount % 0.5", None)])
def test_a_stacks_column_has_the_type_hive_gives_its_branches(
        project: Path, other: str, its_type: str | None) -> None:
    convert(one_file("", (
        "CREATE TABLE mart.w AS SELECT p.id, p.price AS v FROM sales.prices p UNION ALL "
        f"SELECT o.order_id AS id, {other} AS v FROM sales.orders o;")))
    assert _types_in(project, "mart.w") == {"id": "bigint", "v": its_type}


# --- 4 and 5. Two types told wrongly, and a number typed with a point ------------------------

KEPT_WHOLE = " WHERE p.price > (SELECT AVG(o.price) FROM sales.prices o WHERE o.id <> p.id)"


def _types_of(project: Path, columns: str, where: str) -> dict[str, str | None]:
    """The types convert writes for a table made of these columns of sales.prices."""
    convert(one_file("", (f"CREATE TABLE mart.w AS SELECT {columns} FROM sales.prices p{where} "
                          "GROUP BY p.id, p.price, p.total, p.weight, p.code;")))
    assert ("REVIEWED = None" in code_of(project, "mart.w")) == (where == KEPT_WHOLE)
    return _types_in(project, "mart.w")


def test_a_number_cut_by_trunc_is_asked_for_in_a_query_kept_whole(project: Path) -> None:
    assert _types_of(project, (
        "TRUNC(p.weight, 1) AS a, TRUNC(p.price, 1) AS b, SUM(TRUNC(p.price, 0)) AS c, "
        "MAX(TRUNC(p.weight, 1)) AS d, TRUNC(p.code, 'MM') AS month"), KEPT_WHOLE) == {
        "a": None, "b": None, "c": None, "d": None, "month": "string"}


def test_a_decimal_with_no_sizes_gets_hives_in_a_query_kept_whole(project: Path) -> None:
    assert _types_of(project, (
        "CAST(p.code AS DECIMAL) AS a, CAST(p.code AS NUMERIC) AS b"), KEPT_WHOLE) == {
        "a": "decimal(10,0)", "b": "decimal(10,0)"}


@pytest.mark.parametrize("where", [KEPT_WHOLE, ""], ids=["kept_whole", "built"])
def test_a_number_typed_with_a_point_beside_a_decimal_gives_hives_decimal(
        project: Path, where: str) -> None:
    """Hive reads 0.0 as a decimal(1,0), and a double cuts a large total."""
    assert _types_of(project, (
        "COALESCE(p.total, 0.0) AS a, COALESCE(SUM(p.total), 0.0) AS b, "
        "CASE WHEN p.id > 1 THEN p.total ELSE 0.0 END AS c, IF(p.id > 1, p.total, 0.0) AS d, "
        "COALESCE(p.total, p.weight) AS a_double"), where) == {
        "a": "decimal(24,2)", "b": "decimal(34,2)", "c": "decimal(24,2)",
        "d": "decimal(24,2)", "a_double": "double"}
