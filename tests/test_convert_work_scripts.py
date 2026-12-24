"""Scripts as an analyst's day has them: the day in a SET line or a Script tag, moved each run,
temporary tables with no database, a newest version by its date, a table swapped for its new
build.

Each test is a case of the third attack on convert (ticket 66 of the build of Toolbox 9). Most
run the script and its Conversion side by side, by `converted_scripts.py`, on one day and then
the next, the day changed where a user changes it. The others read what convert says, and where
that is advice, carry it out.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
import test_convert as hive_conversion
from converted_scripts import (
    TAG, Case, answer_shown, code_of, convert, differences, differences_with_the_calls_run,
    lines_with_calls, new_name, one_file, rows_after, sent_by_write, silent_differences,
)

from sqlglot_composer import Project

project = hive_conversion.project

DAYS = ("2026-09-23", "2026-09-24")
SET_DAY = "SET hivevar:d=@DAY@;\n"
D = "'${hivevar:d}'"
ORDERS, FLAT, STAGE = "mart.ordd", "mart.ordn", "stage.sd"
COLUMNS = "(order_id BIGINT, amount BIGINT)"
BY_DAY = f"CREATE TABLE {ORDERS} {COLUMNS} PARTITIONED BY (dt STRING);"
STAGED = f"CREATE TABLE {STAGE} {COLUMNS} PARTITIONED BY (dt STRING);"
WITH_COUNTRIES = f"CREATE TABLE {ORDERS} {COLUMNS} PARTITIONED BY (dt STRING, country STRING);"
WHOLE = f"CREATE TABLE {FLAT} (order_id BIGINT, amount BIGINT, ver BIGINT);"
OF_DAY = f"SELECT order_id, amount FROM sales.orders WHERE dt={D}"
REFUNDS = f"SELECT order_id, amount FROM sales.refunds WHERE dt={D}"
VERSIONS = f"SELECT order_id, amount, ver FROM sales.orders WHERE dt={D}"
OVER_DAY = f"INSERT OVERWRITE TABLE {ORDERS} PARTITION (dt={D})"
INTO_DAY = f"INSERT INTO {ORDERS} PARTITION (dt={D})"
FILL = f"{OVER_DAY} {OF_DAY};"


def each_day(before: str, script: str, **more: object) -> Case:
    """The script run on one day, then the next, its day in a SET line."""
    return one_file(before, SET_DAY + script, days=DAYS, **more)


def _tagged(case: Case) -> Case:
    """The case with a Script tag in the day's place."""
    files = {name: text.replace(SET_DAY, "").replace("${hivevar:d}", "@DAY@")
             for name, text in case.files.items()}
    return replace(case, files=files, tagged=True)


def _check_the_rows(project: Path, case: Case) -> str:
    """The Conversion gives its script's rows, whatever it prints; what it printed."""
    printed = convert(case)
    found = differences(project, case)
    assert not found, "\n".join([*found, printed])
    return printed


def _check_nothing_is_silent(project: Path, case: Case) -> str:
    printed = convert(case)
    found, _ = silent_differences(project, case, printed)
    assert not found, "\n".join([*found, printed])
    return printed


def _said(case: Case) -> tuple[str, bool]:
    """What convert prints, or its refusal, and whether it refused."""
    try:
        return convert(case), False
    except ValueError as refusal:
        return str(refusal), True


def _convert_the_copy(project: Path, case: Case) -> None:
    """Convert a script changed as convert advised, in place of the first, and check its
    rows."""
    shutil.rmtree(project / "tables/mart_dev", ignore_errors=True)
    _check_nothing_is_silent(project, case)


# --- 1. A newest version keeps the history it reads -------------------------------------------

def _newest(kind: str, order: str, history: str = "", source: str = "updated_at") -> Case:
    before = f"CREATE TABLE mart.ord (order_id BIGINT, amount BIGINT, version {kind});"
    history = history or "SELECT order_id, amount, version FROM mart.ord"
    return each_day(before, (
        "INSERT OVERWRITE TABLE mart.ord\nSELECT order_id, amount, version FROM (\n"
        f"  SELECT u.*, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY {order}) AS rn\n"
        f"  FROM ({history}\n    UNION ALL\n    SELECT order_id, amount, {source} AS version "
        f"FROM sales.orders WHERE dt={D}) u) x\nWHERE rn = 1;"))


NEWEST = {
    "by_a_string": _newest("STRING", "version DESC"),
    "by_a_string_of_a_star": _newest("STRING", "version DESC", "SELECT * FROM mart.ord"),
    "by_a_string_then_a_number": _newest("STRING", "version DESC, amount DESC"),
    "by_a_timestamp": _newest("TIMESTAMP", "version DESC"),
    "by_a_number": _newest("BIGINT", "version DESC", source="ver"),
}


@pytest.mark.parametrize("name", NEWEST)
def test_a_newest_version_keeps_the_rows_the_new_day_doesnt_replace(
        project: Path, name: str) -> None:
    _check_the_rows(project, NEWEST[name])


def test_a_newest_version_by_a_string_still_reads_the_table_itself(project: Path) -> None:
    convert(_newest("STRING", "version DESC"))

    sent = sent_by_write(project, "mart.ord")

    assert re.search(r"(?i)\bFROM\s+mart_dev\.ord_mart\b", sent), sent


def _open_write_line(project: Path, original: str) -> str:
    [line] = [line for line in code_of(project, original).splitlines()
              if line.startswith("WRITE = None  # Decision: ")]
    return line


@pytest.mark.parametrize("name", ["by_a_string", "by_a_string_of_a_star"])
def test_a_newest_versions_write_line_says_to_leave_write_alone_and_the_answer(
        project: Path, name: str) -> None:
    case = NEWEST[name]
    convert(case)
    line = _open_write_line(project, "mart.ord")
    assert "leave write() as it is" in line and "Edit write()" not in line, line
    [answer] = re.findall(r'Replace None with ("\w+")', line)
    assert answer == '"newest_version"'

    path = project / "tables/mart_dev/ord_mart.py"
    path.write_text(path.read_text(encoding="utf-8").replace(line, f"WRITE = {answer}"),
                    encoding="utf-8")
    assert not [line for line in str(Project(project).check()).splitlines() if "WRITE" in line]
    assert not differences(project, case)


def test_another_write_of_the_whole_table_from_itself_is_left_alone_too(project: Path) -> None:
    case = each_day(WHOLE, (
        f"INSERT OVERWRITE TABLE {FLAT} SELECT order_id, amount, ver FROM {FLAT} "
        f"WHERE ver < 9000 UNION ALL {VERSIONS};"))
    _check_the_rows(project, case)

    line = _open_write_line(project, FLAT)
    assert "leave write() as it is" in line and "Edit write()" not in line, line
    assert "newest row" not in line and '"append"' in line, line


# --- 2. The code convert prints holds on each day ---------------------------------------------

KEPT_BY_WRITE = {
    "a_day_truncated_then_filled_from_its_rows": each_day(BY_DAY, (
        f"TRUNCATE TABLE {ORDERS} PARTITION (dt={D});\nINSERT INTO {ORDERS} PARTITION (dt) "
        f"SELECT order_id, amount, dt FROM sales.orders WHERE dt={D};")),
    "a_day_dropped_with_its_countries": each_day(WITH_COUNTRIES, (
        f"ALTER TABLE {ORDERS} DROP IF EXISTS PARTITION (dt={D});\n"
        f"INSERT INTO {ORDERS} PARTITION (dt={D}, country) SELECT order_id, amount, region "
        f"FROM sales.orders WHERE dt={D};")),
    "every_day_from_this_one_dropped": each_day(BY_DAY, (
        f"ALTER TABLE {ORDERS} DROP IF EXISTS PARTITION (dt >= {D});\n{INTO_DAY} {OF_DAY};")),
    "two_countries_of_a_day": each_day(WITH_COUNTRIES, (
        f"INSERT OVERWRITE TABLE {ORDERS} PARTITION (dt={D}, country='US') {OF_DAY} AND "
        f"region='N';\nINSERT OVERWRITE TABLE {ORDERS} PARTITION (dt={D}, country='CA') "
        f"{OF_DAY} AND region='S';")),
}


@pytest.mark.parametrize("day_in", ["a_set_line", "a_tag"])
@pytest.mark.parametrize("name", KEPT_BY_WRITE)
def test_the_code_convert_prints_never_drops_a_day_the_script_keeps(
        project: Path, name: str, day_in: str) -> None:
    """Pasted as printed, the day it asks for written in, it runs with each day's write()."""
    case = KEPT_BY_WRITE[name]
    asked = "${hivevar:d}"
    if day_in == "a_tag":
        case, asked = _tagged(case), TAG

    printed = convert(case)

    found = differences_with_the_calls_run(project, case, printed)
    assert not found, "\n".join([*found, printed])
    for line, calls in lines_with_calls(printed, new_name(ORDERS), "before"):
        assert '"..."' in calls and DAYS[0] not in calls, calls
        assert asked in line.partition('In place of "..."')[2], line


def test_the_code_asks_for_the_value_of_the_set_line_it_came_from(project: Path) -> None:
    """The old day is its own SET line's, which may move too."""
    case = each_day(BY_DAY, (
        "SET hivevar:old=2026-09-20;\nALTER TABLE mart.ordd DROP IF EXISTS PARTITION "
        f"(dt='${{hivevar:old}}');\n{FILL}"))

    printed = convert(case)

    [(line, calls)] = lines_with_calls(printed, new_name(ORDERS), "before")
    assert 'where=equals(table.dt, "..."))' in calls
    assert "${hivevar:old}" in line.partition('In place of "..."')[2]
    assert differences_with_the_calls_run(project, case, printed) == []


# --- 3. A bare or temporary table filled twice ------------------------------------------------

FROM_T = "SELECT order_id, amount FROM t"
OVER_STAGE = f"INSERT OVERWRITE TABLE {STAGE} PARTITION (dt={D})"
FILLED_TWICE = {
    "a_temporary_table_made_again": each_day(BY_DAY + STAGED, (
        f"CREATE TEMPORARY TABLE t AS {OF_DAY};\n{OVER_DAY} {FROM_T};\nDROP TABLE t;\n"
        f"CREATE TEMPORARY TABLE t AS {REFUNDS};\n{OVER_STAGE} {FROM_T};")),
    "a_temporary_table_truncated": each_day(BY_DAY + STAGED, (
        f"CREATE TEMPORARY TABLE t {COLUMNS};\nINSERT INTO t {OF_DAY};\n{OVER_DAY} {FROM_T};\n"
        f"TRUNCATE TABLE t;\nINSERT INTO t {REFUNDS};\n{OVER_STAGE} {FROM_T};")),
    "a_temporary_table_read_by_an_alias": each_day(BY_DAY + STAGED, (
        f"CREATE TEMPORARY TABLE t AS {OF_DAY};\n{OVER_DAY} SELECT a.order_id, a.amount FROM t "
        f"a;\nDROP TABLE t;\nCREATE TEMPORARY TABLE t AS {REFUNDS};\n{OVER_STAGE} SELECT "
        "a.order_id, a.amount FROM t a;")),
    "a_temporary_table_in_each_of_two_files": Case(BY_DAY + STAGED, {
        "a.hql": f"{SET_DAY}CREATE TEMPORARY TABLE t AS {OF_DAY};\n{OVER_DAY} {FROM_T};",
        "b.hql": f"{SET_DAY}CREATE TEMPORARY TABLE t AS {REFUNDS};\n{OVER_STAGE} {FROM_T};"},
        days=DAYS),
    "other_columns_in_each_of_two_files": Case(
        BY_DAY + "CREATE TABLE mart.regions (region STRING, amount BIGINT) "
        "PARTITIONED BY (dt STRING);", {
            "a.hql": f"{SET_DAY}CREATE TEMPORARY TABLE t AS {OF_DAY};\n{OVER_DAY} {FROM_T};",
            "b.hql": f"{SET_DAY}CREATE TEMPORARY TABLE t AS SELECT region, amount FROM "
                     f"sales.orders WHERE dt={D};\nINSERT OVERWRITE TABLE mart.regions "
                     f"PARTITION (dt={D}) SELECT region, SUM(amount) FROM t GROUP BY region;"},
        days=DAYS),
}


@pytest.mark.parametrize("name", FILLED_TWICE)
def test_each_reader_of_a_bare_table_filled_twice_gets_the_fill_before_it(
        project: Path, name: str) -> None:
    _check_the_rows(project, FILLED_TWICE[name])


IN_PLACE = each_day(BY_DAY, (
    f"CREATE TEMPORARY TABLE t1 AS {OF_DAY};\nCREATE TEMPORARY TABLE t2 AS SELECT order_id, "
    "amount FROM t1 WHERE amount > 10;\nINSERT OVERWRITE TABLE t1 SELECT order_id, amount FROM "
    f"t2;\n{OVER_DAY} SELECT order_id, amount FROM t1;"))


def test_a_table_updated_in_place_converts_or_its_refusal_names_two_lines(
        project: Path) -> None:
    said, is_refused = _said(IN_PLACE)
    if not is_refused:
        assert differences(project, IN_PLACE) == []
        return

    assert re.findall(r"(\S+ line \d+) and \1\b", said) == []
    advised = replace(IN_PLACE, files={"given.hql": IN_PLACE.files["given.hql"].replace(
        "amount FROM t1;", "amount FROM (SELECT order_id, amount FROM t2) t1;")})
    assert rows_after(advised)[ORDERS] == rows_after(IN_PLACE)[ORDERS]
    _convert_the_copy(project, advised)


# --- 4. A table read before its write, by a table that is kept --------------------------------

BACKUP = f"CREATE TABLE mart.bak (order_id BIGINT, amount BIGINT, ver BIGINT);\n{WHOLE}"
ALL_THERE = f"SELECT order_id, amount, ver FROM {FLAT}"
READ_BEFORE_ITS_WRITE = {
    "a_backup": (each_day(BACKUP, (
        f"INSERT OVERWRITE TABLE mart.bak {ALL_THERE};\n"
        f"INSERT OVERWRITE TABLE {FLAT} {VERSIONS};")), "mart.bak"),
    "a_backup_made_new": (each_day(WHOLE, (
        f"DROP TABLE IF EXISTS mart.bak;\nCREATE TABLE mart.bak AS {ALL_THERE};\n"
        f"TRUNCATE TABLE {FLAT};\nINSERT INTO {FLAT} {VERSIONS};")), "mart.bak"),
    "a_newest_version_built_beside_it": (each_day(WHOLE, (
        "DROP TABLE IF EXISTS stage.new;\nCREATE TABLE stage.new AS SELECT order_id, amount, "
        "ver FROM (SELECT u.*, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ver DESC) AS "
        f"rn FROM ({ALL_THERE} UNION ALL {VERSIONS}) u) x WHERE rn = 1;\n"
        f"INSERT OVERWRITE TABLE {FLAT} SELECT order_id, amount, ver FROM stage.new;")),
        "stage.new"),
}


X_THERE = f"CREATE TABLE mart.x (order_id BIGINT, amount BIGINT, ver BIGINT);\n{WHOLE}"
READ_BEFORE_AND_AFTER = {  # with the tables that read it after its write
    "itself": (each_day(X_THERE, (
        f"INSERT OVERWRITE TABLE mart.x {ALL_THERE};\n"
        f"INSERT OVERWRITE TABLE {FLAT} {VERSIONS};\n"
        f"INSERT INTO mart.x {ALL_THERE};")), ("mart_dev.x_mart",)),
    "through_another": (each_day(X_THERE, (
        f"INSERT OVERWRITE TABLE mart.x {ALL_THERE};\n"
        f"INSERT OVERWRITE TABLE {FLAT} {VERSIONS};\n"
        f"DROP TABLE IF EXISTS mart.y;\nCREATE TABLE mart.y AS {ALL_THERE};\n"
        "INSERT INTO mart.x SELECT order_id, amount, ver FROM mart.y;")),
        ("mart_dev.y_mart", "mart_dev.x_mart")),
}


def _change_the_read(project: Path, printed: str, reader: str, read: str) -> None:
    """Do what the line that says `reader` reads the original for good asks: put the code under
    it in place of the original's import."""
    lines = printed.splitlines()
    named = [number for number, line in enumerate(lines)
             if line.startswith(f"{new_name(reader)}: ") and "for good" in line]
    if not named:
        return
    [number] = named
    assert re.search(rf"{re.escape(read)}\b", lines[number]), lines[number]
    assert new_name(read) in lines[number], lines[number]
    shown = []
    for line in lines[number + 1:]:
        if not line.startswith("    "):
            break
        shown.append(line.removeprefix("    "))
    path = project / f"tables/{new_name(reader).replace('.', '/')}.py"
    code, changed = re.subn(rf"(?m)^from tables\.{re.escape(read)} import .*$",
                            lambda _: "\n".join(shown), path.read_text(encoding="utf-8"))
    assert shown and changed == 1, printed
    path.write_text(code, encoding="utf-8")


def _check_its_read_changed(project: Path, case: Case, reader: str, *,
                            then_written: tuple[str, ...] = ()) -> None:
    """The Conversion gives its script's rows, the read of `reader` changed as convert says and
    the two tables written in the order it says, the tables that read them after; and other
    rows, or none, in the other order."""
    printed = convert(case)
    [(first, last)] = re.findall(r"on each run write (\S+) first and (\S+) after it", printed)
    assert {first, last} == {new_name(reader), new_name(FLAT)}
    _change_the_read(project, printed, reader, FLAT)
    found = differences(project, replace(case, written_in_turn=(first, last, *then_written)))
    assert not found, "\n".join([*found, printed])
    in_the_other_order = replace(case, written_in_turn=(last, first, *then_written))
    if new_name(reader) in sent_by_write(project, FLAT):
        with pytest.raises(KeyError):  # the first reads a table not made yet
            differences(project, in_the_other_order)
    else:
        assert differences(project, in_the_other_order)


@pytest.mark.parametrize("name", READ_BEFORE_ITS_WRITE)
def test_a_table_read_before_its_write_is_read_in_dev_or_convert_says_what_to_change(
        project: Path, name: str) -> None:
    _check_its_read_changed(project, *READ_BEFORE_ITS_WRITE[name])


@pytest.mark.parametrize("name", READ_BEFORE_AND_AFTER)
def test_a_table_read_before_and_after_its_write_is_told_to_keep_the_rows_of_before(
        project: Path, name: str) -> None:
    """No order of the two writes gives both reads their rows, so convert names no order: it
    has the script keep the earlier rows in a table of their own."""
    case, readers = READ_BEFORE_AND_AFTER[name]
    printed = convert(case)
    [line] = [line for line in printed.splitlines() if "for good" in line]
    assert line.startswith("mart_dev.x_mart: given.hql line 2 "), line
    assert "on each run write" not in line and "in place of the line" not in line, line
    [added] = re.findall(r"add (DROP TABLE .*?; CREATE TABLE .*?;)", line)

    script = case.files["given.hql"].splitlines()
    script[1] = f"{added}\n{script[1].replace(FLAT, 'mart.ordn_before')}"
    shutil.rmtree(project / "tables/mart_dev")
    _check_its_read_changed(project, each_day(X_THERE, "\n".join(script[1:])),
                            "mart.ordn_before", then_written=readers)


VIEW_FIRST = {
    "before_its_staging_table_is_filled": each_day(
        f"{BY_DAY}\nCREATE TABLE stage.s {COLUMNS};", (
            "CREATE VIEW IF NOT EXISTS stage.v AS SELECT order_id, amount FROM stage.s;\n"
            f"TRUNCATE TABLE stage.s;\nINSERT INTO stage.s {OF_DAY};\n"
            f"{OVER_DAY} SELECT order_id, amount FROM stage.v;")),
    "before_the_scripts_last_table_is_written": each_day(BY_DAY, (
        "CREATE VIEW IF NOT EXISTS mart.v AS SELECT order_id, SUM(amount) AS amount "
        f"FROM {ORDERS} GROUP BY order_id;\n{FILL}")),
}


@pytest.mark.parametrize("name", VIEW_FIRST)
def test_a_view_made_before_its_table_is_written_reads_the_table_in_dev(
        project: Path, name: str) -> None:
    _check_the_rows(project, VIEW_FIRST[name])


# --- 5. Two days that are one only while a SET value says so ----------------------------------

FIRST_DAY = f"PARTITION (dt='{DAYS[0]}')"
ALL_REFUNDS = "SELECT order_id, amount FROM sales.refunds"
ONE_DAY_FOR_NOW = {
    "overwritten_after": f"{FILL}\nINSERT OVERWRITE TABLE {ORDERS} {FIRST_DAY} {ALL_REFUNDS};",
    "truncated_before": f"TRUNCATE TABLE {ORDERS} {FIRST_DAY};\n{INTO_DAY} {OF_DAY};",
    "dropped_before": (f"ALTER TABLE {ORDERS} DROP IF EXISTS {FIRST_DAY};\n"
                       f"{INTO_DAY} {OF_DAY};"),
    "overwritten_after_by_another_set": (
        f"SET hivevar:first=2026-09-23;\n{FILL}\nINSERT OVERWRITE TABLE {ORDERS} PARTITION "
        f"(dt='${{hivevar:first}}') {ALL_REFUNDS};"),
}


@pytest.mark.parametrize("name", ONE_DAY_FOR_NOW)
def test_two_days_one_only_by_a_set_value_are_never_silently_one(
        project: Path, name: str) -> None:
    """The next run's day is another, so what one of the two did is still to do then."""
    case = each_day(BY_DAY, ONE_DAY_FOR_NOW[name])
    last = len(case.files["given.hql"].splitlines())
    said, is_refused = _said(case)
    if not is_refused:
        found, _ = silent_differences(project, case, said)
        if not found:
            return

    assert [text for text in ("${hivevar:d}", f"given.hql line {last - 1}",
                              f"given.hql line {last}") if text not in said] == [], said
    # Where they are always one day, one variable in both says so.
    advised = replace(case, files={"given.hql": case.files["given.hql"].replace(
        FIRST_DAY, f"PARTITION (dt={D})").replace("${hivevar:first}", "${hivevar:d}")})
    _convert_the_copy(project, advised)


# --- 6. A DELETE ------------------------------------------------------------------------------

@pytest.mark.parametrize("deleted", [
    f"DELETE FROM {ORDERS} WHERE dt={D};", f"delete from MART.ORDD where {D} = dt;"])
def test_a_day_deleted_then_added_to_is_an_insert_overwrite_of_it(
        project: Path, deleted: str) -> None:
    printed = _check_the_rows(project, each_day(BY_DAY, f"{deleted}\n{INTO_DAY} {OF_DAY};"))

    assert "INSERT OVERWRITE TABLE" in sent_by_write(project, ORDERS)
    assert "empties" not in printed


NOT_A_PARTITION = {
    "some_rows_of_a_table": (f"DELETE FROM {FLAT} WHERE order_id = 1;", WHOLE,
                             f"INSERT INTO {FLAT} {VERSIONS};", FLAT, "", "NOT (order_id = 1)"),
    "some_rows_of_a_day": (
        f"DELETE FROM {ORDERS} WHERE dt={D} AND order_id = 9001;", BY_DAY,
        f"{INTO_DAY} {OF_DAY};", ORDERS,
        f" PARTITION (dt={D})", f"dt={D} AND NOT (order_id = 9001)"),
}


@pytest.mark.parametrize("name", NOT_A_PARTITION)
def test_a_delete_of_some_rows_is_refused_with_the_overwrite_that_does_it(
        project: Path, name: str) -> None:
    deleted, before, insert, table, partition, kept = NOT_A_PARTITION[name]
    case = each_day(before, f"{deleted}\n{insert}")
    with pytest.raises(ValueError) as refusal:
        convert(case)
    [fix] = re.findall(r"Usual fix:(.*)", str(refusal.value))
    assert "given.hql line 2" in str(refusal.value)
    assert f"INSERT OVERWRITE TABLE {table}" in fix and "SELECT" in fix, fix

    columns = "order_id, amount, ver" if table == FLAT else "order_id, amount"
    advised = each_day(before, (
        f"INSERT OVERWRITE TABLE {table}{partition} SELECT {columns} FROM {table} "
        f"WHERE {kept};\n{insert}"))

    assert rows_after(advised) == rows_after(case)
    _convert_the_copy(project, advised)


# --- 7. A SET line whose value is a Script tag ------------------------------------------------

def test_the_answer_a_set_lines_tag_shows_fills_the_day_in_quotes(project: Path) -> None:
    case = each_day(BY_DAY, FILL, tagged=True)

    printed = _check_the_rows(project, case)

    # The quotes stand in the Hive already, so the answer has none of its own.
    assert answer_shown(code_of(project, ORDERS)) == "{day}", printed


# --- 8. A Database named by a variable --------------------------------------------------------

FROM_SRC = f"SELECT order_id, amount FROM ${{hivevar:src}}.orders WHERE dt={D}"
NAMED_BY_A_VARIABLE = {
    "a_table_read": each_day(BY_DAY, f"SET hivevar:src=sales;\n{OVER_DAY} {FROM_SRC};"),
    "a_table_read_by_a_hiveconf": each_day(BY_DAY, (
        f"SET src=sales;\n{OVER_DAY} {FROM_SRC.replace('hivevar:src', 'hiveconf:src')};")),
    "a_table_written": each_day(BY_DAY, (
        f"SET hivevar:db=mart;\n{FILL.replace('mart.', '${hivevar:db}.')}")),
}


@pytest.mark.parametrize("name", NAMED_BY_A_VARIABLE)
def test_a_database_a_set_line_names_is_filled_in(project: Path, name: str) -> None:
    _check_the_rows(project, NAMED_BY_A_VARIABLE[name])


def test_a_database_no_set_line_names_is_asked_for_by_its_name(project: Path) -> None:
    said, _ = _said(each_day(BY_DAY, f"{OVER_DAY} {FROM_SRC};"))
    assert "${hivevar:src}" in said and "SET hivevar:src=" in said, said

    _convert_the_copy(project, NAMED_BY_A_VARIABLE["a_table_read"])


def test_a_table_the_warehouse_doesnt_have_is_named_in_the_toolboxs_words(
        project: Path) -> None:
    misspelt = OF_DAY.replace("sales.orders", "sales.ordrs")
    with pytest.raises(ValueError, match="What happened:") as refusal:
        convert(each_day(BY_DAY, f"{OVER_DAY} {misspelt};"))

    assert "sales.ordrs" in str(refusal.value) and "Usual fix:" in str(refusal.value)


# --- 9. Comments, and words -------------------------------------------------------------------

@pytest.mark.parametrize("script", [
    f"/* owner: ops; do not edit */\n{FILL}",
    f"-- owner: ops; do not edit\n{FILL}",
    f"/* owner: ops;\n   it's daily; */\n{FILL}",
    f"TRUNCATE TABLE {ORDERS} PARTITION (dt={D}); -- empties the day; then fills it\n"
    f"{INTO_DAY}\n-- the day's rows; all of them\n{OF_DAY};",
], ids=["a_block", "a_line", "a_block_of_two_lines", "beside_a_statement"])
def test_a_semicolon_in_a_comment_ends_no_statement(project: Path, script: str) -> None:
    _check_the_rows(project, each_day(BY_DAY, script))


def test_convert_says_the_drop_takes_the_rows_out(project: Path) -> None:
    printed = convert(each_day(BY_DAY + STAGED, (
        f"DROP TABLE IF EXISTS stage.t;\nCREATE TABLE stage.t AS {OF_DAY};\n"
        f"{OVER_DAY} SELECT order_id, amount FROM stage.t;\nDROP TABLE stage.t;\n"
        f"CREATE TABLE stage.t AS {REFUNDS};\n{OVER_STAGE} SELECT order_id, amount FROM "
        "stage.t;\nDROP TABLE stage.t;")))

    assert "takes out them" not in printed
    assert "takes them out" in printed


def test_a_read_after_a_tables_last_change_is_refused_naming_that_line_once(
        project: Path) -> None:
    fill = f"INSERT OVERWRITE TABLE {STAGE} PARTITION (dt={D}) {OF_DAY};\n"
    read = f"{OVER_DAY} SELECT order_id, amount FROM "
    case = each_day(BY_DAY + STAGED, f"{fill}TRUNCATE TABLE {STAGE};\n{read}{STAGE};")
    with pytest.raises(ValueError) as refusal:
        convert(case)

    said = str(refusal.value)
    assert f"given.hql line 4 reads {STAGE} after given.hql line 3 changes it" in said, said
    assert re.findall(r"(\S+ line \d+) and \1\b", said) == []
    # It is below that line already.
    assert "move that statement" not in said, said

    advised = each_day(BY_DAY, (
        f"{read}(SELECT * FROM (SELECT order_id, amount, {D} AS dt FROM sales.orders "
        f"WHERE dt={D}) n WHERE 1 = 0) sd;"))
    assert rows_after(advised)[ORDERS] == rows_after(case)[ORDERS]
    _convert_the_copy(project, advised)


def test_a_read_after_a_truncate_may_have_the_truncate_in_the_wrong_place(
        project: Path) -> None:
    fill = f"INSERT OVERWRITE TABLE {STAGE} PARTITION (dt={D}) {OF_DAY};\n"
    empty = f"TRUNCATE TABLE {STAGE};\n"
    read = f"{OVER_DAY} SELECT order_id, amount FROM {STAGE} WHERE dt={D};"
    with pytest.raises(ValueError) as refusal:
        convert(each_day(BY_DAY + STAGED, fill + empty + read))

    said = str(refusal.value)
    asked = ("if the TRUNCATE at given.hql line 3 is in the wrong place, move it above "
             "given.hql line 2, so that given.hql line 4 reads the rows written there")
    assert asked in said, said
    advised = each_day(BY_DAY + STAGED, empty + fill + read)
    _convert_the_copy(project, advised)
    assert rows_after(advised)[ORDERS] == rows_after(each_day(BY_DAY, FILL))[ORDERS]


# --- 10. Statements read past -----------------------------------------------------------------

@pytest.mark.parametrize("line", [
    "ADD JAR hdfs:///udf.jar;", "CREATE DATABASE IF NOT EXISTS mart;", f"DESCRIBE {ORDERS};",
    f"DESCRIBE FORMATTED {ORDERS};"])
@pytest.mark.parametrize("is_last", [False, True], ids=["first", "last"])
def test_a_statement_that_changes_no_rows_is_read_past(
        project: Path, line: str, is_last: bool) -> None:
    _check_the_rows(project, each_day(
        BY_DAY, f"{FILL}\n{line}" if is_last else f"{line}\n{FILL}"))


def test_a_property_the_script_sets_is_the_tables_own(project: Path) -> None:
    _check_the_rows(project, each_day(BY_DAY, (
        f"ALTER TABLE {ORDERS} SET TBLPROPERTIES ('made_by'='daily_load');\n{FILL}")))

    created: list[str] = []
    Project(project).table(new_name(ORDERS)).create(created.append)
    assert re.search(r"'made_by'\s*=\s*'daily_load'", " ".join(created))


def test_a_property_a_saved_table_doesnt_take_is_named_in_a_line(project: Path) -> None:
    printed = _check_the_rows(project, each_day(BY_DAY, (
        f"ALTER TABLE {ORDERS} SET TBLPROPERTIES ('EXTERNAL'='FALSE');\n{FILL}")))

    assert [line for line in printed.splitlines()
            if new_name(ORDERS) in line and "EXTERNAL" in line and "given.hql line 2" in line]


@pytest.mark.parametrize(("name", "value", "argument", "set_by_create"), [
    ("external.table.purge", "true", "purge=True", "true"),
    ("external.table.purge", "FALSE", "purge=False", "false"),
    ("orc.compress", "ZLIB", 'compression="ZLIB"', "ZLIB"),
    ("orc.compress", "snappy", 'compression="SNAPPY"', "SNAPPY"),
])
def test_a_property_with_an_argument_of_its_own_is_set_as_its_line_says(
        project: Path, name: str, value: str, argument: str, set_by_create: str) -> None:
    case = each_day(BY_DAY, (
        f"ALTER TABLE {ORDERS} SET TBLPROPERTIES ('{name}'='{value}');\n{FILL}"))
    printed = _check_the_rows(project, case)
    [line] = [line for line in printed.splitlines() if f"'{name}'" in line]
    [added] = re.findall(r"To set it, add (\S+) to its SavedTable\(\.\.\.\)", line)
    assert added == argument, line
    assert name not in _create_sent(project)

    _add_to_the_saved_table(project, added)

    assert f"'{name}'='{set_by_create}'" in _create_sent(project)
    assert not differences(project, case)


def test_a_compression_the_toolbox_doesnt_write_is_named_with_those_it_does(
        project: Path) -> None:
    printed = _check_the_rows(project, each_day(BY_DAY, (
        f"ALTER TABLE {ORDERS} SET TBLPROPERTIES ('orc.compress'='BZIP');\n{FILL}")))
    [line] = [line for line in printed.splitlines() if "'orc.compress'" in line]
    assert 'compression="BZIP"' not in line, line
    assert 'add compression= and one of "NONE", "ZLIB", ' in line, line
    _add_to_the_saved_table(project, 'compression="ZLIB"')
    assert "'orc.compress'='ZLIB'" in _create_sent(project)


def _add_to_the_saved_table(project: Path, argument: str) -> None:
    path = project / "tables/mart_dev/ordd_mart.py"
    code = path.read_text(encoding="utf-8")
    [stored_as] = re.findall(r"(?m)^    stored_as=.*$", code)
    path.write_text(code.replace(stored_as, f"{stored_as}\n    {argument},"), encoding="utf-8")


def _create_sent(project: Path) -> str:
    created: list[str] = []
    Project(project).table(new_name(ORDERS)).create(created.append)
    return " ".join(created)


IF_NOT_THERE = f"{OVER_DAY} IF NOT EXISTS {OF_DAY};"
DROP_DAY = f"ALTER TABLE {ORDERS} DROP IF EXISTS PARTITION (dt={D});"
NEVER_THERE = {
    "its_table_is_made_again": each_day(
        BY_DAY, f"DROP TABLE IF EXISTS {ORDERS};\n{BY_DAY}\n{IF_NOT_THERE}"),
    "its_day_is_dropped": each_day(BY_DAY, f"{DROP_DAY}\n{IF_NOT_THERE}"),
    "its_day_is_dropped_with_its_countries": each_day(WITH_COUNTRIES, (
        f"{DROP_DAY}\nINSERT OVERWRITE TABLE {ORDERS} PARTITION (dt={D}, country='US') "
        f"IF NOT EXISTS {OF_DAY};")),
}


@pytest.mark.parametrize("name", NEVER_THERE)
def test_a_day_the_script_drops_then_fills_if_it_isnt_there_is_filled_each_run(
        project: Path, name: str) -> None:
    case = NEVER_THERE[name]
    if name == "its_day_is_dropped":
        _check_the_rows(project, case)
        return

    # write() keeps the other Partitions the script drops, so convert shows the code for them.
    printed = convert(case)
    found = differences_with_the_calls_run(project, case, printed)
    assert not found, "\n".join([*found, printed])


MAYBE_THERE = {
    "nothing_drops_it": "",
    "another_day_is_dropped": DROP_DAY.replace(D, "'2026-09-20'") + "\n",
    "the_day_changes_after_the_drop": f"{DROP_DAY}\nSET hivevar:d=2026-09-25;\n",
    "it_is_filled_after_the_drop": f"{DROP_DAY}\n{FILL}\n",
    "it_is_added_after_the_drop": f"{DROP_DAY}\nALTER TABLE {ORDERS} ADD PARTITION (dt={D});\n",
}


@pytest.mark.parametrize("name", MAYBE_THERE)
def test_a_day_filled_only_if_it_isnt_there_is_refused_with_why(
        project: Path, name: str) -> None:
    before = MAYBE_THERE[name]
    with pytest.raises(ValueError) as refusal:
        convert(each_day(BY_DAY, before + IF_NOT_THERE))

    said = str(refusal.value)
    line = 2 + before.count("\n")
    assert f"given.hql line {line} fills its Partition IF NOT EXISTS" in said, said
    assert "take out IF NOT EXISTS" in said
    if not before:
        _convert_the_copy(project, each_day(BY_DAY, FILL))


def test_a_table_built_under_a_temporary_name_has_its_last_name(project: Path) -> None:
    _check_the_rows(project, each_day(WHOLE, (
        f"DROP TABLE IF EXISTS mart.ordn_new;\nCREATE TABLE mart.ordn_new AS {VERSIONS};\n"
        f"DROP TABLE {FLAT};\nALTER TABLE mart.ordn_new RENAME TO {FLAT};")))

    made = [path.stem for path in (project / "tables/mart_dev").glob("*.py")]
    assert made == ["ordn_mart"]


def test_a_read_of_the_table_a_rename_replaces_is_refused_until_it_is_moved(
        project: Path) -> None:
    build = f"CREATE TABLE mart.ordn_new AS {VERSIONS};\n"
    back_up = f"INSERT OVERWRITE TABLE mart.bak {ALL_THERE};\n"
    swap = f"DROP TABLE {FLAT};\nALTER TABLE mart.ordn_new RENAME TO {FLAT};"
    case = each_day(BACKUP, build + back_up + swap)
    with pytest.raises(ValueError) as refusal:
        convert(case)

    said = str(refusal.value)
    assert (f"given.hql line 3 reads {FLAT} as it was, after given.hql line 2 begins the table "
            "given.hql line 5 puts in its place") in said, said
    assert "move the statement at given.hql line 3 above given.hql line 2" in said, said

    advised = each_day(BACKUP, back_up + build + swap)
    assert rows_after(advised) == rows_after(case)
    _check_its_read_changed(project, advised, "mart.bak")


@pytest.mark.parametrize("keeps_the_rows", [True, False], ids=["kept", "left_out"])
def test_a_rename_of_a_table_the_script_doesnt_build_is_refused_with_two_ways_out(
        project: Path, keeps_the_rows: bool) -> None:
    drop = "DROP TABLE IF EXISTS mart.ordn_old;\n"
    rename = f"ALTER TABLE {FLAT} RENAME TO mart.ordn_old;\n"
    fill = (f"{WHOLE.replace('TABLE', 'TABLE IF NOT EXISTS')}\n"
            f"INSERT OVERWRITE TABLE {FLAT} {VERSIONS};")
    case = each_day(WHOLE, drop + rename + fill)
    with pytest.raises(ValueError) as refusal:
        convert(case)

    said = str(refusal.value)
    copy = f"CREATE TABLE mart.ordn_old AS SELECT * FROM {FLAT}"
    assert (f"given.hql line 3 renames {FLAT}, which the script doesn't build, to "
            "mart.ordn_old") in said, said
    assert f"write {copy} in place of that line" in said, said
    assert "leave the line out" in said, said

    advised = each_day(WHOLE, drop + (f"{copy};\n" if keeps_the_rows else "") + fill)
    rows, wanted = rows_after(advised), rows_after(case)
    assert rows[FLAT] == wanted[FLAT]
    if keeps_the_rows:
        assert rows == wanted
        _check_its_read_changed(project, advised, "mart.ordn_old")
    else:
        _convert_the_copy(project, advised)


# --- 11. Fewer lines --------------------------------------------------------------------------

JOINED = (
    "DROP TABLE IF EXISTS stage.t;\nCREATE TABLE stage.t AS SELECT customer_id, amount FROM "
    "sales.orders WHERE amount > 1;\nCREATE TABLE IF NOT EXISTS mart.names (customer_name "
    "STRING, amount BIGINT);\nINSERT OVERWRITE TABLE mart.names SELECT c.customer_name, "
    "t.amount FROM stage.t t JOIN sales.customers c ON c.customer_id = t.customer_id;")


def test_the_warnings_turned_off_are_one_count_with_where_to_look(project: Path) -> None:
    """Each is said in the table's file, just above the clause it is in."""
    printed = convert(one_file("", JOINED))

    in_files = [line for path in sorted((project / "tables/mart_dev").glob("*.py"))
                for line in path.read_text(encoding="utf-8").splitlines()]
    marks = [place for place, line in enumerate(in_files) if "# CONVERSION:" in line]
    assert len(marks) == 2 and all("=True" in in_files[place + 1] for place in marks)
    # Each says what to check, not that there is something to.
    marked = " ".join(in_files[place] for place in marks)
    assert "every Partition" in marked and "matches several" in marked
    assert "=True" not in printed and "turns a warning off" not in printed
    [line] = [line for line in printed.splitlines() if "# CONVERSION:" in line]
    assert re.search(r"\b2\b", line), line
    assert "names_mart.py" in line and "t_stage.py" in line, line


def _of_two_days(select: str) -> Case:
    return one_file("CREATE TABLE mart.totals (orders BIGINT) PARTITIONED BY (dt STRING);",
                    "\n".join(f"INSERT OVERWRITE TABLE mart.totals PARTITION (dt='{day}') "
                              f"{select.format(day=day)};" for day in DAYS))


def test_two_fixed_days_in_one_write_are_told_in_two_short_sentences(project: Path) -> None:
    printed = convert(_of_two_days("SELECT order_id FROM sales.orders WHERE dt='{day}'"))

    [(line, calls)] = lines_with_calls(printed, "mart_dev.totals_mart", "before")
    sentences = [each for each in re.split(r"[.:](?:\s+|$)", line.partition(": ")[2])
                 if each]
    assert len(sentences) <= 2 and all(len(each.split()) <= 30 for each in sentences), line
    assert "leaves its old rows there" in line
    assert all(day in calls for day in DAYS)


def test_two_fixed_days_that_always_have_a_row_get_no_line(project: Path) -> None:
    """A count with no GROUP BY gives one row, whatever its table holds."""
    printed = _check_the_rows(
        project, _of_two_days("SELECT COUNT(*) AS orders FROM sales.orders WHERE dt='{day}'"))

    assert "admin.drop_partitions" not in printed
    assert "old rows" not in printed


# Of the attack's ordinary scripts, about one in five, of each kind in its own share.
TOTALS = "CREATE TABLE mart.daily (region STRING, orders BIGINT) PARTITIONED BY (dt STRING);"
OVER_TOTALS = f"INSERT OVERWRITE TABLE mart.daily PARTITION (dt={D})"
COUNTED = f"SELECT region, COUNT(*) AS orders FROM sales.orders WHERE dt={D} GROUP BY region"
FLAT_NAMES = "CREATE TABLE mart.flat (customer_id BIGINT, customer_name STRING, amount BIGINT);"
WITH_NAMES = ("SELECT c.customer_id, c.customer_name, SUM(s.amount) AS amount FROM stage.s s "
              "JOIN sales.customers c ON s.customer_id = c.customer_id "
              "GROUP BY c.customer_id, c.customer_name")
SMALL_STAGE = "CREATE TABLE stage.s (customer_id BIGINT, amount BIGINT);"
FILL_SMALL = f"INSERT INTO stage.s SELECT customer_id, amount FROM sales.orders WHERE dt={D};"
RUNS = "CREATE TABLE mart.runs (note STRING, n BIGINT);"
ORDINARY = {
    "a_day_overwritten": (TOTALS, f"{OVER_TOTALS} {COUNTED};"),
    "a_day_dropped_and_reloaded": (TOTALS, (
        f"ALTER TABLE mart.daily DROP IF EXISTS PARTITION (dt={D});\n"
        f"INSERT INTO mart.daily PARTITION (dt={D}) {COUNTED};")),
    "a_day_truncated_and_reloaded": (TOTALS, (
        f"TRUNCATE TABLE mart.daily PARTITION (dt={D});\n"
        f"INSERT INTO mart.daily PARTITION (dt={D}) {COUNTED};")),
    "a_day_through_a_staging_table": (TOTALS, (
        "DROP TABLE IF EXISTS stage.t;\nCREATE TABLE stage.t AS SELECT region, amount FROM "
        f"sales.orders WHERE dt={D};\n{OVER_TOTALS} SELECT region, COUNT(*) AS orders FROM "
        "stage.t GROUP BY region;\nDROP TABLE stage.t;")),
    "a_day_through_a_kept_staging_table": (BY_DAY + STAGED, (
        f"{OVER_STAGE} {OF_DAY};\n{OVER_DAY} SELECT order_id, SUM(amount) AS amount FROM "
        f"{STAGE} WHERE dt={D} GROUP BY order_id;")),
    "a_day_in_two_steps": (BY_DAY, f"{FILL}\n{INTO_DAY} {REFUNDS};"),
    "a_day_added": (BY_DAY, f"{INTO_DAY} {OF_DAY};"),
    "a_union": (BY_DAY, f"{OVER_DAY} {OF_DAY} UNION ALL {REFUNDS};"),
    "a_view_read": (BY_DAY, (f"CREATE OR REPLACE VIEW stage.v AS {OF_DAY};\n"
                             f"{OVER_DAY} SELECT order_id, amount FROM stage.v;")),
    "a_with": (BY_DAY, f"WITH x AS ({OF_DAY})\n{OVER_DAY} SELECT order_id, amount FROM x;"),
    "a_month_to_date": (BY_DAY, (
        f"{OVER_DAY} SELECT order_id, SUM(amount) AS amount FROM sales.orders WHERE "
        f"dt >= '2026-09-01' AND dt <= {D} GROUP BY order_id;")),
    "a_least_amount": (BY_DAY, (
        f"SET hivevar:least=10;\n{OVER_DAY} {OF_DAY} AND amount >= ${{hivevar:least}};")),
    "a_table_truncated_and_filled": (WHOLE, (
        f"TRUNCATE TABLE {FLAT};\nINSERT INTO {FLAT} {VERSIONS};")),
    "a_table_dropped_and_made": (WHOLE, (
        f"DROP TABLE IF EXISTS {FLAT};\n{WHOLE}\nINSERT OVERWRITE TABLE {FLAT} {VERSIONS};")),
    "a_newest_version": (WHOLE, (
        f"INSERT OVERWRITE TABLE {FLAT} SELECT order_id, amount, ver FROM (SELECT u.*, "
        "ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ver DESC) AS rn FROM "
        f"({ALL_THERE} UNION ALL {VERSIONS}) u) x WHERE rn = 1;")),
    "a_count_of_what_was_loaded": (f"{BY_DAY}\n{RUNS}", (
        f"{FILL}\nINSERT INTO mart.runs SELECT 'done', COUNT(*) FROM {ORDERS} WHERE dt={D};")),
    "a_day_with_names": ("CREATE TABLE mart.named (order_id BIGINT, customer_name STRING) "
                         "PARTITIONED BY (dt STRING);", (
        f"INSERT OVERWRITE TABLE mart.named PARTITION (dt={D}) SELECT o.order_id, "
        "c.customer_name FROM sales.orders o LEFT JOIN sales.customers c ON "
        f"o.customer_id = c.customer_id WHERE o.dt={D};")),
    "orders_not_there_yet": (WHOLE, (
        f"INSERT INTO {FLAT} SELECT o.order_id, o.amount, o.ver FROM sales.orders o LEFT JOIN "
        f"{FLAT} t ON o.order_id = t.order_id WHERE o.dt={D} AND t.order_id IS NULL;")),
    "a_staging_table_joined": (FLAT_NAMES + SMALL_STAGE, (
        f"TRUNCATE TABLE stage.s;\n{FILL_SMALL}\n"
        f"INSERT OVERWRITE TABLE mart.flat {WITH_NAMES};")),
    "a_temporary_table_joined": (FLAT_NAMES, (
        "CREATE TEMPORARY TABLE a AS SELECT customer_id, amount FROM sales.orders WHERE "
        f"dt={D};\nINSERT OVERWRITE TABLE mart.flat SELECT c.customer_id, c.customer_name, "
        "a.amount FROM sales.customers c JOIN a ON a.customer_id = c.customer_id;")),
    "every_order_read": ("", (
        "DROP TABLE IF EXISTS mart.x;\nCREATE TABLE mart.x AS SELECT region, SUM(amount) AS "
        "amount FROM sales.orders GROUP BY region;")),
    "an_old_day_dropped": (BY_DAY, (
        f"{FILL}\nALTER TABLE {ORDERS} DROP IF EXISTS PARTITION (dt < '2026-09-22');")),
    "two_countries": (WITH_COUNTRIES, KEPT_BY_WRITE["two_countries_of_a_day"]
                      .files["given.hql"].removeprefix(SET_DAY)),
    "a_table_with_days_dropped": (TOTALS, (
        f"DROP TABLE IF EXISTS mart.daily;\n{TOTALS}\n{OVER_TOTALS} {COUNTED};")),
    "days_from_the_rows": (BY_DAY, (
        f"INSERT OVERWRITE TABLE {ORDERS} PARTITION (dt) SELECT order_id, amount, dt FROM "
        f"sales.orders WHERE dt={D};")),
}


def test_more_than_two_ordinary_scripts_in_three_print_nothing_about_their_tables(
        project: Path) -> None:
    """Counted as the attack counted it: a line about a table, but for its Key's and the one
    count of the warnings turned off."""
    talks = {}
    for name, (before, script) in ORDINARY.items():
        shutil.rmtree(project / "tables/mart_dev", ignore_errors=True)
        lines = [line for line in convert(each_day(before, script)).splitlines()
                 if re.match(r"(mart_dev\.|tables/|No table was written)", line)
                 and "like its Key" not in line]
        counts = [line for line in lines
                  if "# CONVERSION:" in line and "turns a warning off" not in line]
        assert len(counts) <= 1, counts
        lines = [line for line in lines if line not in counts]
        if lines:
            talks[name] = lines

    assert len(talks) * 3 < len(ORDINARY), "\n".join(
        f"{name}: {line[:160]}" for name, lines in talks.items() for line in lines)
