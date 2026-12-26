"""Ordinary Hive that convert misread, with nothing said (toolbox-9-build ticket 94).

Each script here and its Conversion run side by side, by `converted_scripts.py`, and must leave
the same rows. Where convert can't write a piece, that piece alone stays Hive; where the whole
query does, its REVIEWED line says what to look at. A script convert can't write stops no other
one. `test_older_conversions_misread.py` holds what is said of a table an older Toolbox made
of such a script.
"""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

import pytest
import test_convert as hive_conversion
from converted_scripts import Case, code_of, convert, differences, one_file, sent_by_write
from sqlglot_checks.by_place_hive import ByPlaceHive

from sqlglot_composer import (
    AS, FROM, SELECT, Project, Table, onboarding, statement, to_hive, unchecked_column,
)

project = hive_conversion.project

F = "CREATE TABLE mart.f (label STRING, total DOUBLE);"
OF_ORDERS = "FROM sales.orders o"
KEPT = "unchecked_hive("  # what a query kept whole as Hive is written with


def _filled(select: str) -> Case:
    """A script that fills mart.f, there before it, with the rows of `select`."""
    return one_file(F, f"INSERT OVERWRITE TABLE mart.f {select};")


def _check_the_rows(project: Path, case: Case) -> str:
    """The Conversion gives its script's rows, whatever it prints. The table's file."""
    printed = convert(case)
    found = differences(project, case)
    assert not found, "\n".join([*found, printed])
    return code_of(project, "mart.f")


# --- A cast to a VARCHAR(n) or a CHAR(n) cuts the value ---------------------------------------

DAY = "CAST(o.updated_at AS VARCHAR(10))"
CUT = {
    "a_group": f"SELECT {DAY} AS label, COUNT(*) AS total {OF_ORDERS} GROUP BY {DAY}",
    "a_char": "SELECT CAST(r.status AS CHAR(3)) AS label, r.run_id FROM ops.job_runs r",
    "a_where": f"SELECT o.region AS label, o.amount {OF_ORDERS} WHERE {DAY} = '2026-09-24'",
    "a_query_kept_whole": f"SELECT {DAY} AS label, o.amount {OF_ORDERS} WHERE o.amount > "
                          "(SELECT AVG(x.amount) FROM sales.orders x "
                          "WHERE x.order_id <> o.order_id)",
}


@pytest.mark.parametrize("name", CUT)
def test_a_cast_to_a_length_cuts_the_value(project: Path, name: str) -> None:
    _check_the_rows(project, _filled(CUT[name]))


def test_a_cast_you_write_in_an_unchecked_column_keeps_its_length() -> None:
    orders = Table("sales.orders", columns={"region": "string"})
    area = unchecked_column("CAST({region} AS VARCHAR(3))", region=orders.region)
    hive = to_hive(statement(SELECT(AS(area, "area")), FROM(orders)))
    assert "CAST(orders.region AS VARCHAR(3))" in hive


def test_a_compare_with_your_query_cuts_what_your_query_cuts(project: Path) -> None:
    """The table as an older convert made it, its cast to a STRING: a compare sent the query
    with that same cast, and both sides were wrong alike."""
    convert(one_file("", f"SELECT {DAY} AS day, COUNT(*) AS n {OF_ORDERS} GROUP BY {DAY};"))
    [file] = (project / "tables/mart_dev").glob("*.py")
    code = file.read_text(encoding="utf-8")
    file.write_text(re.sub(r"VARCHAR\(10\)", "STRING", code), encoding="utf-8")
    table = Project(project).table(f"mart_dev.{file.stem}")
    hive = ByPlaceHive()
    with contextlib.redirect_stdout(io.StringIO()):
        table.create(hive.execute)
        table.write(hive.execute)
        onboarding.compare(table, query=hive.query)
    assert len(hive.tables[f"mart_dev.{file.stem}"].rows) == 6  # the query gives 2
    report = file.with_suffix(".compare.md").read_text(encoding="utf-8")
    assert "Passed" not in report


# --- A calculation in brackets stays in them --------------------------------------------------

BY_REGION = f"SELECT o.region AS label, {{}} AS total {OF_ORDERS}"
IN_BRACKETS = {
    "a_whole_division": BY_REGION.format("20 * (o.amount DIV 20)"),
    "a_divisor": BY_REGION.format("o.amount / (o.customer_id DIV 2)"),
    "a_remainder": BY_REGION.format("o.amount * (o.customer_id % 3)"),
    "a_total": BY_REGION.format("2 * (SUM(o.amount) DIV 20)") + " GROUP BY o.region",
    "a_where": BY_REGION.format("o.amount")
    + " WHERE (o.ver + 1) * (o.amount DIV 30) = (o.amount DIV 20) * 2",
    "two_comparisons": BY_REGION.format("o.amount") + " WHERE (o.amount = 10) = (o.ver = 1)",
}


@pytest.mark.parametrize("name", IN_BRACKETS)
def test_a_piece_kept_as_hive_keeps_its_brackets(project: Path, name: str) -> None:
    code = _check_the_rows(project, _filled(IN_BRACKETS[name]))
    assert KEPT not in code


# --- NULLS FIRST and NULLS LAST ---------------------------------------------------------------


def _first_run_of_each_day(order: str) -> str:
    return ("SELECT t.dt AS label, t.run_id AS total FROM (SELECT r.dt, r.run_id, "
            f"ROW_NUMBER() OVER (PARTITION BY r.dt ORDER BY {order}, r.run_id) AS rn "
            "FROM ops.job_runs r) t WHERE t.rn = 1")


@pytest.mark.parametrize("order", ["r.status DESC NULLS FIRST", "r.status NULLS LAST"])
def test_a_window_sorts_nulls_where_the_script_says(project: Path, order: str) -> None:
    """One run has no status, and it comes first of its day, or last. That column alone stays
    Hive."""
    code = _check_the_rows(project, _filled(_first_run_of_each_day(order)))
    assert KEPT not in code


SIX_RUNS = "SELECT {} FROM ops.job_runs r ORDER BY r.status NULLS LAST, r.run_id LIMIT 6"
LIMITED = {
    "its_own": SIX_RUNS.format("r.status AS label, r.run_id AS total"),
    "a_query_it_reads": "SELECT t.status AS label, t.run_id AS total FROM "
                        f"({SIX_RUNS.format('r.status, r.run_id')}) t",
}


@pytest.mark.parametrize("name", LIMITED)
def test_a_limit_keeps_the_rows_the_scripts_order_puts_first(project: Path, name: str) -> None:
    code = _check_the_rows(project, _filled(LIMITED[name]))
    assert re.search(r"(?m)^REVIEWED = None  # Decision: .*NULLS", code)


@pytest.mark.parametrize("select", [
    # Where no row is left out, an order changes none.
    "SELECT r.status AS label, r.run_id AS total FROM ops.job_runs r "
    "ORDER BY r.status NULLS LAST",
    # Hive's own order for each direction, written out.
    _first_run_of_each_day("r.status ASC NULLS FIRST"),
    _first_run_of_each_day("r.status DESC NULLS LAST"),
], ids=["no_limit", "up_as_hive_does", "down_as_hive_does"])
def test_an_order_of_nulls_that_changes_no_row_is_still_built(project: Path, select: str
                                                              ) -> None:
    code = _check_the_rows(project, _filled(select))
    assert "REVIEWED" not in code
    assert "unchecked_" not in code


# --- LAST_VALUE with no frame -----------------------------------------------------------------

SO_FAR = "OVER (PARTITION BY o.region ORDER BY o.updated_at"


def test_a_last_value_with_no_frame_stops_at_its_own_row(project: Path) -> None:
    """Hive's frame, where none is written, ends at the row itself."""
    code = _check_the_rows(project, _filled(
        f"SELECT o.region AS label, LAST_VALUE(o.amount) {SO_FAR}) AS total {OF_ORDERS}"))
    assert KEPT not in code


@pytest.mark.parametrize("select", [
    f"SELECT o.region AS label, LAST_VALUE(o.amount) {SO_FAR} "
    f"ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS total {OF_ORDERS}",
    f"SELECT o.region AS label, FIRST_VALUE(o.amount) {SO_FAR}) AS total {OF_ORDERS}",
], ids=["last_of_the_whole_group", "first"])
def test_a_value_of_the_whole_group_is_still_built(project: Path, select: str) -> None:
    code = _check_the_rows(project, _filled(select))
    assert "unchecked_" not in code


# --- A number worked out in the script --------------------------------------------------------

WORKED_OUT = {
    # Of 10, 15 and 20: Python's 1 - 0.9 is just under 0.1.
    "rounded": f"SELECT o.region AS label, ROUND(o.amount * (1 - 0.9)) AS total {OF_ORDERS}",
    "compared": f"SELECT o.region AS label, o.amount {OF_ORDERS} "
                "WHERE o.amount * (1 - 0.9) >= 1",
    "with_no_brackets": f"SELECT o.region AS label, o.amount {OF_ORDERS} "
                        "WHERE 0.1 * 3 * o.amount <= 3",
}


@pytest.mark.parametrize("name", WORKED_OUT)
def test_decimals_are_worked_out_as_hive_does(project: Path, name: str) -> None:
    code = _check_the_rows(project, _filled(WORKED_OUT[name]))
    assert KEPT not in code


def test_a_number_with_more_digits_than_a_float_holds_is_sent_as_typed(project: Path) -> None:
    convert(_filled(f"SELECT o.region AS label, o.amount + 90000000000000000.25 {OF_ORDERS}"))
    assert "o.amount + 90000000000000000.25" in sent_by_write(project, "mart.f")


# --- A CASE that names one value twice --------------------------------------------------------

NAMED_TWICE = {
    "a_text": "CASE o.region WHEN 'N' THEN 'North' WHEN 'S' THEN 'South' "
              "WHEN 'N' THEN 'North (old)' ELSE 'Other' END",
    "a_number": "CASE o.ver WHEN 1 THEN 'first' WHEN 1.0 THEN 'again' ELSE 'later' END",
    "a_condition_each": "CASE WHEN o.region = 'N' THEN 'North' "
                        "WHEN o.region = 'S' THEN 'South' "
                        "WHEN o.region = 'N' THEN 'North (old)' END",
}


@pytest.mark.parametrize("name", NAMED_TWICE)
def test_a_case_that_names_a_value_twice_takes_its_first_when(project: Path, name: str) -> None:
    _check_the_rows(project, _filled(
        f"SELECT {NAMED_TWICE[name]} AS label, o.amount {OF_ORDERS}"))


# --- EXCEPT ALL and INTERSECT ALL -------------------------------------------------------------


@pytest.mark.parametrize("both", ["EXCEPT ALL", "INTERSECT ALL"])
def test_a_row_there_twice_is_counted_twice(project: Path, both: str) -> None:
    """N has two orders on the 23rd and one on the 24th."""
    of_a_day = "SELECT o.region AS label, 1 AS total FROM sales.orders o WHERE o.dt "
    code = _check_the_rows(project, _filled(
        f"{of_a_day}<= '2026-09-24' {both} {of_a_day}= '2026-09-23'"))
    assert re.search(rf"(?m)^REVIEWED = None  # Decision: .*{both}", code)


# --- A script convert can't write stops no other ----------------------------------------------

CANT_BE_WRITTEN = {
    "a_named_struct": "SELECT r.dt AS label, MAX(NAMED_STRUCT('mins', r.duration_mins, 'run', "
                      "r.run_id)).run AS total FROM ops.job_runs r GROUP BY r.dt",
    "a_struct": "SELECT r.dt AS label, MAX(STRUCT(r.duration_mins, r.run_id)).col2 AS total "
                "FROM ops.job_runs r GROUP BY r.dt",
    "a_grouping_id": f"SELECT o.region AS label, grouping__id AS total {OF_ORDERS} "
                     "GROUP BY o.region, o.ver WITH ROLLUP",
}
STOPPED_THE_CALL = {
    "a_having_on_a_name": "SELECT region AS label, SUM(amount) AS total FROM sales.orders "
                          "GROUP BY region HAVING total > 67",
    "a_number_with_a_zero_first": f"SELECT o.region AS label, o.amount {OF_ORDERS} "
                                  "WHERE o.ver = 01",
}
GOOD = "CREATE TABLE mart.good (region STRING, n BIGINT);"
FILLS_GOOD = ("INSERT OVERWRITE TABLE mart.good\nSELECT o.region, COUNT(*) AS n "
              "FROM sales.orders o GROUP BY o.region;")


def _beside_a_good_one(select: str) -> Case:
    return Case(f"{F}\n{GOOD}", {
        "odd.hql": f"-- by many hands\nINSERT OVERWRITE TABLE mart.f\n{select};",
        "good.hql": FILLS_GOOD})


def _in_a_line(hive: str) -> str:
    """Hive with no blanks and no capitals, which change nothing in these scripts."""
    return re.sub(r"\s", "", hive).casefold()


def _check_good_alone(project: Path) -> None:
    good = one_file(GOOD, FILLS_GOOD, written_in_turn=("mart_dev.good_mart",))
    assert differences(project, good) == []


@pytest.mark.parametrize("name", CANT_BE_WRITTEN)
def test_a_statement_convert_cant_write_is_kept_in_the_scripts_own_words(
        project: Path, name: str) -> None:
    """Beside it, another script's table converts."""
    select = CANT_BE_WRITTEN[name]
    printed = convert(_beside_a_good_one(select))
    assert _in_a_line(sent_by_write(project, "mart.f")).endswith(_in_a_line(select))
    assert re.search(r"(?m)^REVIEWED = None  # Decision: .*odd\.hql line 2", code_of(
        project, "mart.f"))
    assert "tables/mart_dev/f_mart.py: its Decision line REVIEWED" in printed
    _check_good_alone(project)


@pytest.mark.parametrize("name", STOPPED_THE_CALL)
def test_a_statement_that_stopped_the_call_gives_its_rows_beside_the_others(
        project: Path, name: str) -> None:
    case = _beside_a_good_one(STOPPED_THE_CALL[name])
    printed = convert(case)
    found = differences(project, case)
    assert not found, "\n".join([*found, printed])


IN_A_STRUCT = "SELECT r.dt AS label, MAX(NAMED_STRUCT('mins', r.duration_mins)).mins AS total"
OF_RUNS = "FROM ops.job_runs r GROUP BY r.dt"


@pytest.mark.parametrize(("script", "sent"), [
    (f"CREATE TABLE mart.g AS WITH r AS (SELECT * FROM ops.job_runs) {IN_A_STRUCT} "
     "FROM r GROUP BY r.dt;",
     "WITH r AS (SELECT * FROM ops.job_runs) INSERT OVERWRITE TABLE mart_dev.g_mart "
     f"{IN_A_STRUCT} FROM r GROUP BY r.dt"),
    (f"USE mart;\nINSERT INTO g {IN_A_STRUCT} {OF_RUNS};",
     f"INSERT INTO TABLE mart_dev.g_mart {IN_A_STRUCT} {OF_RUNS}"),
    ("CREATE TABLE mart.runs AS SELECT * FROM ops.job_runs;\n"
     f"INSERT OVERWRITE TABLE mart.g PARTITION (dt='2026-09-24') {IN_A_STRUCT} "
     f"{OF_RUNS.replace('ops.job_runs', '`mart`.runs')};",
     f"INSERT OVERWRITE TABLE mart_dev.g_mart PARTITION (dt='2026-09-24') {IN_A_STRUCT} "
     f"{OF_RUNS.replace('ops.job_runs', 'mart_dev.runs_mart')}"),
], ids=["after_its_with", "after_a_use", "reading_a_table_made_before_it"])
def test_the_scripts_own_words_name_the_tables_in_dev(project: Path, script: str, sent: str
                                                      ) -> None:
    before = "CREATE TABLE mart.g (label STRING, total BIGINT)"
    if "PARTITION" in script:
        before += " PARTITIONED BY (dt STRING)"
    convert(one_file("" if "mart.g AS" in script else f"{before};", script))
    assert _in_a_line(sent_by_write(project, "mart.g")) == _in_a_line(sent)


def test_a_table_whose_hive_cant_be_kept_is_left_out_with_its_line(project: Path) -> None:
    """Of two INSERTs, one write() stacks both, which the script's own words don't."""
    two = f"{IN_A_STRUCT} {OF_RUNS};\nINSERT INTO TABLE mart.f SELECT 'x', 1.0"
    printed = convert(_beside_a_good_one(two))
    [line] = [line for line in printed.splitlines() if line.startswith("Left out mart.f")]
    assert "odd.hql line 2" in line and "STRUCT" in line
    assert not (project / "tables/mart_dev/f_mart.py").exists()
    _check_good_alone(project)


def test_a_partition_named_with_a_zero_first_keeps_it(project: Path) -> None:
    """month=01 names the Partition 01 of a text column, where 1 would be another."""
    convert(one_file("CREATE TABLE mart.f (label STRING) PARTITIONED BY (month STRING);",
                     "INSERT OVERWRITE TABLE mart.f PARTITION (month=01) "
                     f"SELECT o.region {OF_ORDERS};"))
    assert "PARTITION(month = '01')" in sent_by_write(project, "mart.f")


def test_the_statement_beside_one_convert_cant_write_converts(project: Path) -> None:
    """In one script."""
    select = CANT_BE_WRITTEN["a_named_struct"]
    convert(one_file(f"{F}\n{GOOD}", f"INSERT OVERWRITE TABLE mart.f {select};\n{FILLS_GOOD}"))
    assert "NAMED_STRUCT" in sent_by_write(project, "mart.f").upper()
    assert KEPT not in code_of(project, "mart.good")
    _check_good_alone(project)


# --- A script that adds rows, then takes out the repeats --------------------------------------

BY_DAY = f"{F.removesuffix(';')} PARTITIONED BY (dt STRING);"
ON_THE_DAY = "PARTITION (dt='2026-09-24')"
DEDUPES = "SELECT DISTINCT label, total"
# The table, its first INSERT, the SELECT and FROM of it, and the INSERT that takes out repeats.
ADDS_THEN_DEDUPES = {
    "the_whole_table": (F, "INSERT INTO TABLE mart.f", "SELECT o.region, o.amount", OF_ORDERS,
                        f"INSERT OVERWRITE TABLE mart.f {DEDUPES}", ""),
    "one_partition": (BY_DAY, f"INSERT INTO TABLE mart.f {ON_THE_DAY}",
                      "SELECT o.region, o.amount", f"{OF_ORDERS} WHERE o.dt='2026-09-24'",
                      f"INSERT OVERWRITE TABLE mart.f {ON_THE_DAY} {DEDUPES}",
                      " WHERE dt='2026-09-24'"),
}


@pytest.mark.parametrize("name", ADDS_THEN_DEDUPES)
def test_the_step_for_a_script_that_adds_then_dedupes_converts_and_gives_its_rows(
        project: Path, name: str) -> None:
    """The printed FROM holds the table's own rows and the new ones. Where it leaves out the
    rest of the SELECT, as FROM ..., it is written in."""
    before, adds, first, from_, dedupes, where = ADDS_THEN_DEDUPES[name]
    script = f"{adds} {first} {from_};\n{dedupes} FROM mart.f{where};"
    with pytest.raises(ValueError, match="What happened") as refused:
        convert(one_file(before, script))
    said = " ".join(str(refused.value).split())
    assert "fits only if" not in said
    [printed] = re.findall(
        r"FROM \((SELECT [^()]+ FROM mart\.f UNION ALL SELECT [^()]+)\) m", said)
    written = printed.replace("FROM ...", from_)
    assert "..." not in written
    changed = f"{dedupes} FROM ({written}) m{where};"
    case = one_file(before, script)
    convert(one_file(before, changed))
    assert differences(project, case) == []
