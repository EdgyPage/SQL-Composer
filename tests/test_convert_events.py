"""What a script does to each of its tables, step by step, and the converted table's write().

A table is made, dropped, emptied whole or one Partition at a time, written, and read by another
write. Each test here is a case of
`.scratch/toolbox-9-build/reports/63-second-attack-cases.json`, as its script and either the
rows it must give, run beside the oracle by `converted_scripts.py`, or what convert must say.
Where convert may refuse, the test does what the refusal advises, and the advised script must
give the rows the first one gives.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import test_convert as hive_conversion
from converted_scripts import (
    Case, calls_printed, code_of, convert, differences, lines_that_empty, new_name, one_file,
    rows_after, sent_by_write, silent_differences,
)
from sqlglot_checks.by_place_hive import ByPlaceHive

from sqlglot_composer import Project

project = hive_conversion.project

TABLE, STAGE = "team_x.minutes", "team_x.stg"
COLUMNS = "(job_id BIGINT, mins BIGINT)"
MINUTES = f"CREATE TABLE {TABLE} {COLUMNS} PARTITIONED BY (dt STRING);"
WHOLE = f"CREATE TABLE {TABLE} {COLUMNS};"
TEAMS = f"CREATE TABLE {TABLE} {COLUMNS} PARTITIONED BY (team STRING, dt STRING);"
STAGED = f"CREATE TABLE {STAGE} {COLUMNS};"
MONTHS = f"CREATE TABLE {TABLE} {COLUMNS} PARTITIONED BY (mth INT);"
OVER, INTO = f"INSERT OVERWRITE TABLE {TABLE}", f"INSERT INTO TABLE {TABLE}"
D20, D23, D24, D25 = (f"PARTITION (dt='2026-09-{day}')" for day in (20, 23, 24, 25))
OF_23 = "SELECT job_id, mins FROM raw.runs WHERE dt='2026-09-23'"
OF_24 = "SELECT job_id, mins FROM raw.runs WHERE dt='2026-09-24'"
NO_ROWS = "SELECT job_id, mins FROM raw.runs WHERE dt='2026-12-01'"
EACH_DAY = "SELECT job_id, mins, dt FROM raw.runs"
FROM_STAGE = f"SELECT job_id, mins FROM {STAGE}"
DROPPED = f"DROP TABLE IF EXISTS {TABLE};"


def _numbered(script: str, start: str) -> int:
    """The number of the script's one line that starts so."""
    [number] = [number for number, line in enumerate(script.splitlines(), start=1)
                if line.startswith(start)]
    return number


def _check_the_rows(project: Path, case: Case) -> str:
    """The Conversion gives its script's rows, whatever it prints; what it printed."""
    printed = convert(case)
    found = differences(project, case)
    assert not found, "\n".join([*found, printed])
    return printed


def _check_nothing_is_silent(project: Path, case: Case, printed: str) -> bool:
    """Whether a printed line, carried out, was needed for the script's rows; with none, a
    difference fails."""
    found, is_named = silent_differences(project, case, printed)
    assert not found, "\n".join([*found, printed])
    return is_named


def _check_the_rows_or_the_advice(project: Path, case: Case, named: list[str],
                                  advised: Case) -> None:
    """The Conversion gives its script's rows. Or it is refused with each text of `named`, and
    `advised`, the script changed as the refusal says, converts and gives the first's rows."""
    try:
        printed = convert(case)
    except ValueError as refusal:
        assert [text for text in named if text not in str(refusal)] == [], str(refusal)
    else:
        _check_nothing_is_silent(project, case, printed)
        return
    asked = rows_after(case)
    assert rows_after(advised)[TABLE] == asked[TABLE]
    _check_nothing_is_silent(project, advised, convert(advised))


# --- A table dropped, or temporary, is an emptied table --------------------------------------

READS_THE_STAGE = (f"{OVER} SELECT s.job_id, SUM(s.mins) AS mins FROM {STAGE} s "
                   "GROUP BY s.job_id;")
MADE_NEW = {
    "one_append": one_file(WHOLE, f"{DROPPED}\n{WHOLE}\n{INTO} {OF_24};"),
    "a_plain_drop": one_file(WHOLE, f"DROP TABLE {TABLE};\n{WHOLE}\n{INTO} {OF_24};"),
    "two_appends": one_file(WHOLE, f"{DROPPED}\n{WHOLE}\n{INTO} {OF_23};\n{INTO} {OF_24};"),
    "an_append_of_a_union": one_file(
        WHOLE, f"{DROPPED}\n{WHOLE}\n{INTO} {OF_23} UNION ALL {OF_24};"),
    "a_staging_table_dropped_first_and_last": one_file(WHOLE, (
        f"DROP TABLE IF EXISTS {STAGE};\n{STAGED}\nINSERT INTO TABLE {STAGE} {OF_24};\n"
        f"{READS_THE_STAGE}\nDROP TABLE {STAGE};")),
    "a_staging_table_dropped_first": one_file(WHOLE, (
        f"DROP TABLE IF EXISTS {STAGE};\n{STAGED}\nINSERT INTO TABLE {STAGE} {OF_24};\n"
        f"{READS_THE_STAGE}")),
    "a_temporary_table": one_file(WHOLE, (
        f"CREATE TEMPORARY TABLE {STAGE} {COLUMNS};\nINSERT INTO TABLE {STAGE} {OF_24};\n"
        f"{READS_THE_STAGE}")),
    "a_temporary_table_filled_twice": one_file(WHOLE, (
        f"CREATE TEMPORARY TABLE {STAGE} {COLUMNS};\nINSERT INTO TABLE {STAGE} {OF_23};\n"
        f"INSERT INTO TABLE {STAGE} {OF_24};\n{READS_THE_STAGE}")),
}


@pytest.mark.parametrize("name", MADE_NEW)
def test_a_table_made_new_each_run_holds_only_that_runs_rows(project: Path, name: str) -> None:
    _check_the_rows(project, MADE_NEW[name])


DROPPED_WITH_PARTITIONS = {
    "one_day_overwritten": f"{OVER} {D24} {OF_24};",
    "one_day_added": f"{INTO} {D24} {OF_24};",
    "two_days_added": f"{INTO} {D23} {OF_23};\n{INTO} {D24} {OF_24};",
    "two_days_overwritten": f"{OVER} {D23} {OF_23};\n{OVER} {D24} {OF_24};",
    "one_day_overwritten_and_another_added": f"{OVER} {D23} {OF_23};\n{INTO} {D24} {OF_24};",
    "days_from_its_rows": f"{INTO} PARTITION (dt) {EACH_DAY};",
    "days_from_its_rows_overwritten": f"{OVER} PARTITION (dt) {EACH_DAY};",
}


@pytest.mark.parametrize("name", DROPPED_WITH_PARTITIONS)
def test_after_a_drop_convert_says_write_keeps_the_partitions_it_doesnt_fill(
        project: Path, name: str) -> None:
    """The line a TRUNCATE gets, naming the DROP's line; carried out, it gives the rows."""
    case = one_file(MINUTES, (
        f"-- daily\n{DROPPED}\n{MINUTES}\n{DROPPED_WITH_PARTITIONS[name]}"))

    printed = convert(case)

    assert _check_nothing_is_silent(project, case, printed), printed
    [line] = lines_that_empty(printed, TABLE)
    assert "given.hql line 2" in line and "admin.drop_partitions" in line


@pytest.mark.parametrize(("before", "partition", "where"), [
    (MINUTES, D24, 'at_least(table.dt, "")'),
    (MONTHS, "PARTITION (mth=9)", "at_most(table.mth, 2147483647)"),
    (MINUTES.replace("dt STRING", "dt DATE"), D24, 'at_least(table.dt, "0001-01-01")'),
    (TEAMS, "PARTITION (team='a', dt='2026-09-24')", 'at_least(table.team, "")'),
], ids=["text", "a_number", "a_date", "two_columns"])
def test_after_a_drop_convert_shows_the_call_that_drops_every_partition(
        project: Path, before: str, partition: str, where: str) -> None:
    """The call, run as printed just before write(), leaves only what write() fills."""
    case = one_file(before, f"{DROPPED}\n{before}\n{INTO} {partition} {OF_24};")

    printed = convert(case)

    [calls] = calls_printed(printed, new_name(TABLE), "before")
    assert f"run_execute(admin.drop_partitions(table, where={where}), execute)" in calls
    assert f'table = project.table("{new_name(TABLE)}")' in calls
    assert "in the cell that runs table.write(execute), just above that call" in printed
    assert _check_nothing_is_silent(project, case, printed), printed


def test_the_call_that_drops_old_partitions_leaves_a_calculations_value_to_write(
        project: Path) -> None:
    printed = convert(one_file(MINUTES, (
        f"ALTER TABLE {TABLE} DROP IF EXISTS PARTITION (dt < date_sub(current_date, 30));\n"
        f"{INTO} {D24} {OF_24};")))

    [calls] = calls_printed(printed, new_name(TABLE), "before")
    assert 'where=less_than(table.dt, "..."))' in calls
    assert 'In place of "...", write the value DATE_ADD(CURRENT_DATE, 30 * -1) gives' in printed


@pytest.mark.parametrize("insert", [f"{OVER} {D24} {OF_24};", f"{INTO} {D24} {OF_24};"],
                         ids=["overwrite", "append"])
def test_after_a_drop_the_file_doesnt_say_it_writes_the_table_whole(
        project: Path, insert: str) -> None:
    convert(one_file(MINUTES, f"{DROPPED}\n{MINUTES}\n{insert}"))

    [kind] = [line for line in code_of(project, TABLE).splitlines()
              if line.startswith("KIND = ")]
    assert "Partition" in kind and "whole" not in kind


def test_after_a_drop_a_day_from_a_script_tag_gets_the_line_too(project: Path) -> None:
    printed = convert(one_file(MINUTES, (
        f"{DROPPED}\n{MINUTES}\n{OVER} PARTITION (dt='<PARM=\"DAY\"/>') SELECT job_id, mins "
        "FROM raw.runs WHERE dt='<PARM=\"DAY\"/>';")))

    [line] = lines_that_empty(printed, TABLE)
    assert "given.hql line 1" in line and "admin.drop_partitions" in line


# --- A Partition emptied ---------------------------------------------------------------------

EMPTIED_THEN_FILLED = {
    "dropped_then_added_to": one_file(MINUTES, (
        f"ALTER TABLE {TABLE} DROP IF EXISTS {D24};\n{INTO} {D24} {OF_24};")),
    "dropped_with_no_if_exists": one_file(MINUTES, (
        f"ALTER TABLE {TABLE} DROP {D24};\n{INTO} {D24} {OF_24};")),
    "dropped_then_overwritten": one_file(MINUTES, (
        f"ALTER TABLE {TABLE} DROP IF EXISTS {D24};\n{OVER} {D24} {OF_24};")),
    "dropped_then_added_to_twice": one_file(MINUTES, (
        f"ALTER TABLE {TABLE} DROP IF EXISTS {D24};\n{INTO} {D24} {OF_24};\n"
        f"{INTO} {D24} {OF_23};")),
    "written_emptied_and_written_again": one_file(MINUTES, (
        f"{OVER} {D23} {OF_23};\nTRUNCATE TABLE {TABLE} {D23};\n{INTO} {D23} {OF_24};")),
    "added_to_emptied_and_added_to_again": one_file(MINUTES, (
        f"{INTO} {D23} {OF_23};\nTRUNCATE TABLE {TABLE} {D23};\n{INTO} {D23} {OF_24};")),
    "added_to_dropped_and_added_to_again": one_file(MINUTES, (
        f"{INTO} {D23} {OF_23};\nALTER TABLE {TABLE} DROP {D23};\n{INTO} {D23} {OF_24};")),
}


@pytest.mark.parametrize("name", EMPTIED_THEN_FILLED)
def test_a_partition_emptied_then_filled_holds_only_what_filled_it_last(
        project: Path, name: str) -> None:
    _check_the_rows(project, EMPTIED_THEN_FILLED[name])


def test_a_partition_dropped_then_added_to_is_an_insert_overwrite_of_it(project: Path) -> None:
    convert(EMPTIED_THEN_FILLED["dropped_then_added_to"])

    [write] = [line for line in code_of(project, TABLE).splitlines()
               if line.startswith("WRITE = ")]
    assert write.startswith('WRITE = "replace_partition"')
    assert re.search(r"INSERT OVERWRITE TABLE \S+ PARTITION ?\(dt ?= ?'2026-09-24'\)",
                     sent_by_write(project, TABLE))


@pytest.mark.parametrize("query", [
    f"{EACH_DAY} WHERE dt='2026-09-24'", f"{EACH_DAY} WHERE dt='2026-09-24' AND mins > 9999"],
    ids=["rows", "no_rows"])
def test_a_day_dropped_then_filled_from_its_rows_keeps_old_rows_only_where_there_are_none(
        project: Path, query: str) -> None:
    case = one_file(MINUTES, (f"ALTER TABLE {TABLE} DROP IF EXISTS {D24};\n"
                              f"{INTO} PARTITION (dt) {query};"))

    printed = convert(case)

    [line] = lines_that_empty(printed, TABLE)
    assert "if its SELECT gives no rows, your script empties the Partition it fills" in line
    assert _check_nothing_is_silent(project, case, printed) == ("9999" in query)


A_TEAM = "PARTITION (team='a')"
EMPTIED_AND_NOT_REFILLED = {
    "an_old_day_truncated_after": (MINUTES, (
        f"{OVER} {D24} {OF_24};\nTRUNCATE TABLE {TABLE} {D20};"), "TRUNCATE"),
    "an_old_day_truncated_before": (MINUTES, (
        f"-- daily\nTRUNCATE TABLE {TABLE} {D20};\n{OVER} {D24} {OF_24};"), "TRUNCATE"),
    "an_old_day_dropped_after": (MINUTES, (
        f"{OVER} {D24} {OF_24};\nALTER TABLE {TABLE} DROP IF EXISTS {D20};"), "ALTER"),
    "an_old_day_dropped_before_an_append": (MINUTES, (
        f"-- daily\nALTER TABLE {TABLE} DROP IF EXISTS {D20};\n{INTO} {D24} {OF_24};"),
        "ALTER"),
    "one_team_then_one_of_its_days": (TEAMS, (
        f"-- daily\nTRUNCATE TABLE {TABLE} {A_TEAM};\n"
        f"{INTO} PARTITION (team='a', dt='2026-09-24') {OF_24};"), "TRUNCATE"),
    "one_team_then_the_days_of_its_rows": (TEAMS, (
        f"-- daily\nTRUNCATE TABLE {TABLE} {A_TEAM};\n"
        f"{INTO} PARTITION (team='a', dt) {EACH_DAY};"),
        "TRUNCATE"),
}


@pytest.mark.parametrize("name", EMPTIED_AND_NOT_REFILLED)
def test_convert_says_which_emptied_partitions_write_keeps(project: Path, name: str) -> None:
    before, script, empties = EMPTIED_AND_NOT_REFILLED[name]
    case = one_file(before, script)

    printed = convert(case)

    assert _check_nothing_is_silent(project, case, printed), printed
    [line] = lines_that_empty(printed, TABLE)
    assert f"given.hql line {_numbered(script, empties)}" in line
    assert "admin.drop_partitions" in line


def test_a_read_of_a_day_just_emptied_reads_no_rows(project: Path) -> None:
    case = one_file(MINUTES, (
        f"TRUNCATE TABLE {TABLE} {D23};\n{OVER} {D24} SELECT m.job_id, m.mins FROM {TABLE} m "
        "WHERE m.dt='2026-09-23';"))
    try:
        printed = convert(case)
    except ValueError as refusal:
        assert "given.hql line 1" in str(refusal) and "given.hql line 2" in str(refusal)
        return

    _check_nothing_is_silent(project, case, printed)


# --- A table emptied at the end --------------------------------------------------------------

THROUGH_THE_STAGE = (f"TRUNCATE TABLE {STAGE};\nINSERT INTO TABLE {STAGE} {OF_24};\n"
                     f"{OVER} {FROM_STAGE};\nTRUNCATE TABLE {STAGE};")
EMPTIED_LAST = {
    "a_staging_table_the_script_doesnt_make": (
        one_file(f"{WHOLE}\n{STAGED}", THROUGH_THE_STAGE), STAGE, 4),
    "a_staging_table_the_script_makes": (one_file(f"{WHOLE}\n{STAGED}", (
        f"CREATE TABLE IF NOT EXISTS {STAGE} {COLUMNS};\n{THROUGH_THE_STAGE}")), STAGE, 5),
    "the_only_table": (one_file(MINUTES, (
        f"{INTO} {D23} {OF_23};\nTRUNCATE TABLE {TABLE};")), TABLE, 2),
}


@pytest.mark.parametrize("name", EMPTIED_LAST)
def test_a_table_emptied_at_the_end_keeps_its_write_and_convert_says_so(
        project: Path, name: str) -> None:
    case, emptied, line_number = EMPTIED_LAST[name]

    printed = convert(case)

    _check_nothing_is_silent(project, case, printed)
    [line] = lines_that_empty(printed, emptied)
    assert f"given.hql line {line_number}" in line and "write() doesn't" in line
    assert "left out the write" not in printed


def test_an_append_emptied_at_the_end_is_told_how_to_start_each_run_with_no_rows(
        project: Path) -> None:
    """Changed as the line says, write() run twice holds one run's rows."""
    printed = convert(one_file(WHOLE, f"{INTO} {OF_24};\nTRUNCATE TABLE {TABLE};"))
    [line] = lines_that_empty(printed, TABLE)
    assert "change INSERT_INTO to INSERT_OVERWRITE in write() and in the import" in line
    assert 'set KIND = "rebuilt" and WRITE = None' in line

    path = project / "tables/mart_dev/minutes_team_x.py"
    code = path.read_text(encoding="utf-8").replace("INSERT_INTO", "INSERT_OVERWRITE")
    code = re.sub(r"(?m)^KIND = .*$", 'KIND = "rebuilt"', code)
    path.write_text(re.sub(r"(?m)^WRITE = .*$", "WRITE = None", code), encoding="utf-8")
    hive, table = ByPlaceHive(), Project(project).table(new_name(TABLE))
    table.create(hive.execute)
    table.write(hive.execute)
    of_one_run = list(hive.tables[new_name(TABLE)].rows)
    table.write(hive.execute)

    assert of_one_run and hive.tables[new_name(TABLE)].rows == of_one_run
    assert "minutes_team_x" not in str(Project(project).check())


UNREAD = {
    "a_temporary_table": (
        f"CREATE TEMPORARY TABLE {STAGE} {COLUMNS};\nINSERT INTO TABLE {STAGE} {OF_24};",
        "makes it a temporary table at given.hql line 1", "CREATE TEMPORARY", "CREATE"),
    "a_temporary_table_made_as_a_query": (
        f"CREATE TEMPORARY TABLE {STAGE} AS {OF_24};",
        "makes it a temporary table at given.hql line 1", "CREATE TEMPORARY", "CREATE"),
    "a_table_dropped_at_the_end": (
        f"CREATE TABLE {STAGE} AS {OF_24};\nDROP TABLE {STAGE};",
        "drops it at given.hql line 2", f"DROP TABLE {STAGE};", ""),
}


@pytest.mark.parametrize("beside", ["", f"\n{OVER} {OF_23};"], ids=["alone", "beside_another"])
@pytest.mark.parametrize("name", UNREAD)
def test_convert_says_that_a_table_nothing_reads_has_no_table_written(
        project: Path, name: str, beside: str) -> None:
    """And the script changed as the line says keeps its rows."""
    script, why, take_out, left = UNREAD[name]

    printed = convert(one_file(WHOLE, script + beside))

    [line] = [line for line in printed.splitlines() if STAGE in line]
    assert line.startswith(f"No table was written for {STAGE}: your script {why}")
    assert not (project / "tables/mart_dev/stg_team_x.py").exists()

    shutil.rmtree(project / "tables/mart_dev", ignore_errors=True)
    advised = one_file(WHOLE, script.replace(take_out, left) + beside)
    assert "No table was written" not in convert(advised)
    assert differences(project, advised) == []


# --- A table filled twice, and read in between -----------------------------------------------

READ_23, READ_24 = f"{OVER} {D23} {FROM_STAGE};", f"{OVER} {D24} {FROM_STAGE};"
IN_BRACKETS = (f"{OVER} {D23} SELECT job_id, mins FROM ({OF_23}) s;\n"
               f"{OVER} {D24} SELECT job_id, mins FROM ({OF_24}) s;")
BOTH_THERE = f"{MINUTES}\n{STAGED}"
INTO_STAGE, OVER_STAGE = f"INSERT INTO TABLE {STAGE}", f"INSERT OVERWRITE TABLE {STAGE}"
FILLED_TWICE = {
    "truncated_before_each": (one_file(BOTH_THERE, (
        f"TRUNCATE TABLE {STAGE};\n{INTO_STAGE} {OF_23};\n{READ_23}\n"
        f"TRUNCATE TABLE {STAGE};\n{INTO_STAGE} {OF_24};\n{READ_24}")), (2, 3, 5)),
    "overwritten_twice": (one_file(BOTH_THERE, (
        f"{OVER_STAGE} {OF_23};\n{READ_23}\n{OVER_STAGE} {OF_24};\n{READ_24}")), (1, 2, 3)),
    "made_as_a_query_twice": (one_file(MINUTES, (
        f"DROP TABLE IF EXISTS {STAGE};\nCREATE TABLE {STAGE} AS {OF_23};\n{READ_23}\n"
        f"DROP TABLE {STAGE};\nCREATE TABLE {STAGE} AS {OF_24};\n{READ_24}\n"
        f"DROP TABLE {STAGE};")), (2, 3, 5)),
}


@pytest.mark.parametrize("name", FILLED_TWICE)
def test_each_fill_of_a_staging_table_goes_to_the_reader_after_it(
        project: Path, name: str) -> None:
    case, lines = FILLED_TWICE[name]
    named = [STAGE, *(f"given.hql line {line}" for line in lines)]

    _check_the_rows_or_the_advice(project, case, named, one_file(BOTH_THERE, IN_BRACKETS))


@pytest.mark.parametrize("empties", [
    f"DROP TABLE IF EXISTS {STAGE};\n{STAGED}", f"-- daily\nTRUNCATE TABLE {STAGE};"],
    ids=["dropped", "truncated"])
def test_a_read_of_a_table_just_emptied_is_told_how_to_keep_finding_no_rows(
        project: Path, empties: str) -> None:
    case = one_file(f"{WHOLE}\n{STAGED}",
                    f"{empties}\n{OVER} {FROM_STAGE};\n{INTO_STAGE} {OF_24};")
    with pytest.raises(ValueError) as refusal:
        convert(case)
    said = str(refusal.value)
    assert f"if given.hql line 3 should find no rows in {STAGE}, as your script does" in said
    assert "with the SELECT at given.hql line 4, in brackets" in said
    assert "FROM (SELECT * FROM (SELECT ... FROM ...) n WHERE 1 = 0) stg" in said

    advised = one_file(case.before, case.files["given.hql"].replace(
        f"FROM {STAGE};", f"FROM (SELECT * FROM ({OF_24}) n WHERE 1 = 0) stg;"))

    assert rows_after(advised) == rows_after(case)
    _check_nothing_is_silent(project, advised, convert(advised))


def test_each_files_fill_of_a_staging_table_goes_to_its_own_reader(project: Path) -> None:
    case = Case(BOTH_THERE, {"a.hql": f"{OVER_STAGE} {OF_23};\n{READ_23}",
                             "b.hql": f"{OVER_STAGE} {OF_24};\n{READ_24}"})

    _check_the_rows_or_the_advice(
        project, case, [STAGE, "a.hql line 1", "a.hql line 2", "b.hql line 1"],
        one_file(BOTH_THERE, IN_BRACKETS))


# --- Each statement after the one before it in its own script --------------------------------

@pytest.mark.parametrize(("before", "first", "second"), [
    (WHOLE, f"{OVER} {FROM_STAGE};", f"{INTO} {OF_24};"),
    (WHOLE, f"{OVER} {FROM_STAGE};", f"{OVER} {OF_24};"),
    (MINUTES, f"{OVER} {D23} {FROM_STAGE};", f"{INTO} {D23} {OF_24};"),
], ids=["append_after", "overwrite_after", "one_day"])
def test_a_scripts_writes_keep_their_order_when_the_first_waits_for_another_file(
        project: Path, before: str, first: str, second: str) -> None:
    _check_the_rows(project, Case(f"{before}\n{STAGED}", {
        "a.hql": f"{first}\n{second}", "b.hql": f"{OVER_STAGE} {OF_23};"}, ran_first="b.hql"))


def test_one_froms_inserts_all_read_the_table_as_it_was(project: Path) -> None:
    """The two days are swapped: Hive reads the FROM once, before either INSERT lands."""
    _check_the_rows(project, one_file(MINUTES, (
        f"FROM {TABLE} m\n{OVER} {D23} SELECT m.job_id, m.mins WHERE m.dt='2026-09-24'\n"
        f"{OVER} {D24} SELECT m.job_id, m.mins WHERE m.dt='2026-09-23';")))


def test_one_froms_appends_each_leave_out_the_rows_there_before(project: Path) -> None:
    _check_the_rows(project, one_file(MINUTES, (
        f"FROM (SELECT r.* FROM raw.runs r LEFT JOIN {TABLE} m ON r.job_id = m.job_id "
        f"WHERE m.job_id IS NULL) x\n{INTO} {D23} SELECT x.job_id, x.mins "
        f"WHERE x.dt='2026-09-23'\n{INTO} {D24} SELECT x.job_id, x.mins "
        "WHERE x.dt='2026-09-24';")))


@pytest.mark.parametrize("days", [
    "dt < '2026-09-24'", "'2026-09-24' > dt", "dt <= '2026-09-23'", "dt > '2026-09-24'",
    "dt IN ('2026-09-20', '2026-09-23')", "dt BETWEEN '2026-09-20' AND '2026-09-23'"])
def test_a_read_of_other_days_only_isnt_a_read_of_the_day_just_written(
        project: Path, days: str) -> None:
    _check_the_rows(project, one_file(MINUTES, (
        f"{OVER} {D24} {OF_24};\n{OVER} {D25} SELECT job_id, SUM(mins) AS mins FROM {TABLE} "
        f"WHERE {days} GROUP BY job_id;")))


# --- A Partition's values --------------------------------------------------------------------

@pytest.mark.parametrize(("first", "second"), [("9", "'09'"), ("'09'", "'9'")])
def test_two_texts_of_one_number_are_one_partition(
        project: Path, first: str, second: str) -> None:
    _check_the_rows(project, one_file(MONTHS, (
        f"{OVER} PARTITION (mth={first}) {OF_23};\n{OVER} PARTITION (mth={second}) {OF_24};")))


def test_a_read_of_a_number_written_another_way_is_a_read_of_that_partition(
        project: Path) -> None:
    script = (f"{OVER} PARTITION (mth=9) {OF_23};\n{OVER} PARTITION (mth=8) "
              f"SELECT m.job_id, m.mins FROM {TABLE} m WHERE m.mth='09';")
    advised = script.replace(f"FROM {TABLE} m WHERE m.mth='09'", f"FROM ({OF_23}) m")

    _check_the_rows_or_the_advice(project, one_file(MONTHS, script),
                                  ["given.hql line 1", "given.hql line 2"],
                                  one_file(MONTHS, advised))


@pytest.mark.parametrize(("setting", "variable"), [
    ("SET hiveconf:day", "${hiveconf:day}"), ("SET day", "${hiveconf:day}")])
def test_a_hivevar_and_a_hiveconf_of_one_name_are_two_values(
        project: Path, setting: str, variable: str) -> None:
    _check_the_rows(project, one_file(MINUTES, (
        f"SET hivevar:day=2026-09-23;\n{setting}=2026-09-24;\n"
        f"{OVER} PARTITION (dt='${{hivevar:day}}') {OF_23};\n"
        f"{OVER} PARTITION (dt='{variable}') {OF_24};")))


def test_a_value_one_file_sets_isnt_given_to_a_file_that_doesnt_set_it(project: Path) -> None:
    day = "PARTITION (dt='${hivevar:day}')"
    case = Case(MINUTES, {"a.hql": f"SET hivevar:day=2026-09-23;\n{INTO} {day} {OF_23};",
                          "b.hql": f"{INTO} {day} {OF_24};"})
    try:
        said = convert(case)
    except ValueError as refusal:
        said = str(refusal)
    else:
        with pytest.raises(ValueError, match=r"hivevar:day"):
            sent_by_write(project, TABLE)

    assert "b.hql line 1" in said and "${hivevar:day}" in said


ONE_DAY_FILLED_TWICE = {
    "an_overwrite_then_an_append": f"{OVER} {D24} {NO_ROWS};\n{INTO} {D24} {NO_ROWS};",
    "a_truncate_then_two_appends": (f"TRUNCATE TABLE {TABLE} {D24};\n{INTO} {D24} {NO_ROWS};\n"
                                    f"{INTO} {D24} {NO_ROWS};"),
    "one_from": (f"FROM raw.runs r\n{OVER} {D24} SELECT r.job_id, r.mins WHERE r.job_id=1\n"
                 f"{INTO} {D24} SELECT r.job_id, r.mins WHERE r.job_id=2;"),
}


@pytest.mark.parametrize("name", ONE_DAY_FILLED_TWICE)
def test_one_day_filled_twice_with_no_rows_is_emptied(project: Path, name: str) -> None:
    printed = _check_the_rows(project, one_file(MINUTES, ONE_DAY_FILLED_TWICE[name]))

    assert lines_that_empty(printed, TABLE) == []


SAME_PARTITION = {
    "its_columns_in_another_order": (TEAMS, (
        f"{OVER} PARTITION (dt='2026-09-23', team='a') {OF_23};\n"
        f"{INTO} PARTITION (team='a', dt='2026-09-23') {OF_24};")),
    "one_hivevar_in_both": (MINUTES, (
        "SET hivevar:first=2026-09-23;\n"
        f"{OVER} PARTITION (dt='${{hivevar:first}}') {OF_23};\n"
        f"{INTO} PARTITION (dt='${{hivevar:first}}') {OF_24};")),
}


@pytest.mark.parametrize("name", SAME_PARTITION)
def test_no_line_warns_of_two_partitions_where_the_script_fills_one(
        project: Path, name: str) -> None:
    printed = _check_the_rows(project, one_file(*SAME_PARTITION[name]))

    assert lines_that_empty(printed, TABLE) == []


def test_two_hivevars_of_one_value_are_refused_with_one_variable_to_write_in_both(
        project: Path) -> None:
    """They fill one Partition on this run alone: the next may give the two other days."""
    script = ("SET hivevar:first=2026-09-23;\nSET hivevar:second=2026-09-23;\n"
              f"{OVER} PARTITION (dt='${{hivevar:first}}') {OF_23};\n"
              f"{INTO} PARTITION (dt='${{hivevar:second}}') {OF_24};")

    with pytest.raises(ValueError) as refused:
        convert(one_file(MINUTES, script))

    for named in ("given.hql line 3", "given.hql line 4",
                  "write the same value in both, as in PARTITION (dt='${hivevar:first}')"):
        assert named in str(refused.value)
    _check_the_rows(project, one_file(MINUTES, script.replace(
        "'${hivevar:second}'", "'${hivevar:first}'")))


# --- Values kept as written ------------------------------------------------------------------

@pytest.mark.parametrize("line", [
    "SET run_day=2026-09-24", "SET tez.queue.name=team-a", "SET folder=data/daily",
    "SET first_team='a'", "SET mapreduce.job.name=daily load", "SET is_daily=TRUE"])
def test_a_set_lines_value_is_sent_as_the_script_writes_it(project: Path, line: str) -> None:
    convert(one_file(MINUTES, f"{line};\n{OVER} {D24} {OF_24};"))

    assert line in sent_by_write(project, TABLE)


def test_a_day_a_bare_set_gives_is_the_day_written(project: Path) -> None:
    _check_the_rows(project, one_file(MINUTES, (
        f"SET run_day=2026-09-24;\n{OVER} PARTITION (dt='${{hiveconf:run_day}}') "
        "SELECT job_id, mins FROM raw.runs WHERE dt='${hiveconf:run_day}';")))


@pytest.mark.parametrize("variable", [
    "${run_day}", "${hiveconf:run_day}", "${hivevar:run_day}"])
def test_a_variable_nothing_sets_is_named_by_convert_and_refused_by_write(
        project: Path, variable: str) -> None:
    printed = convert(one_file(MINUTES, (
        f"{OVER} PARTITION (dt='{variable}') SELECT job_id, mins FROM raw.runs "
        f"WHERE dt='{variable}';")))

    assert len([line for line in printed.splitlines() if variable in line]) == 1, printed
    with pytest.raises(ValueError, match=re.escape(variable)):
        sent_by_write(project, TABLE)


@pytest.mark.parametrize(("setting", "variable"), [
    ("SET hivevar:run_day=2026-09-24", "${run_day}"),
    ("SET run_day=2026-09-24", "${hiveconf:run_day}"),
    ("SET hiveconf:run_day=2026-09-24", "${hiveconf:run_day}"),
    ("SET hive.exec.parallel=true", "${hiveconf:hive.exec.scratchdir}"),
])
def test_write_sends_a_variable_a_set_line_or_hive_itself_gives(
        project: Path, setting: str, variable: str) -> None:
    printed = convert(one_file(MINUTES, (
        f"{setting};\n{OVER} {D24} SELECT job_id, mins FROM raw.runs WHERE dt='{variable}';")))

    assert "no SET line" not in printed
    assert variable in sent_by_write(project, TABLE)


def test_create_leaves_the_variable_of_a_location_to_the_set_line_sent_before_it(
        project: Path) -> None:
    convert(one_file(MINUTES, f"{OVER} {D24} {OF_24};"))
    path = project / "tables/mart_dev/minutes_team_x.py"
    code = path.read_text(encoding="utf-8")
    path.write_text(code.replace('location="/data/team/dev', 'location="${root}'),
                    encoding="utf-8")
    sent: list[str] = []

    Project(project).table(new_name(TABLE)).create(sent.append)

    assert "LOCATION '${root}/mart_dev.db/minutes_team_x'" in sent[0]


@pytest.mark.parametrize(("settings", "low", "high"), [
    ("SET hivevar:start_day=2026-09-23;\nSET hivevar:end_day=2026-09-24;\n",
     "${hivevar:start_day}", "${hivevar:end_day}"),
    ("SET start_day=2026-09-23;\nSET end_day=2026-09-24;\n",
     "${hiveconf:start_day}", "${hiveconf:end_day}"),
    ("", '<PARM="START"/>', '<PARM="END"/>'),
], ids=["hivevars", "hiveconfs", "script_tags"])
def test_between_two_variables_isnt_judged_by_their_names(
        project: Path, settings: str, low: str, high: str) -> None:
    convert(one_file(MINUTES, (
        f"{settings}{OVER} {D24} SELECT job_id, SUM(mins) AS mins FROM raw.runs "
        f"WHERE dt BETWEEN '{low}' AND '{high}' GROUP BY job_id;")))

    assert "REVIEWED = None" not in code_of(project, TABLE)


def test_a_set_value_with_its_own_quotes_fills_a_bare_partition_value(project: Path) -> None:
    script = (f"SET hivevar:run_day='2026-09-24';\n{OVER} PARTITION (dt=${{hivevar:run_day}}) "
              "SELECT job_id, mins FROM raw.runs WHERE dt = ${hivevar:run_day};")
    advised = script.replace("'2026-09-24'", "2026-09-24").replace(
        "${hivevar:run_day}", "'${hivevar:run_day}'")

    _check_the_rows_or_the_advice(
        project, one_file(MINUTES, script),
        ["SET hivevar:run_day=2026-09-24", "'${hivevar:run_day}'"], one_file(MINUTES, advised))


# --- Names -----------------------------------------------------------------------------------

READ_BY_ITS_SHORT_NAME = {
    "a_staging_table_made_as_a_query": one_file(WHOLE, (
        f"DROP TABLE IF EXISTS {STAGE};\nCREATE TABLE {STAGE} AS {OF_24};\n"
        f"{OVER} SELECT stg.job_id, stg.mins FROM {STAGE} WHERE stg.mins > 31;")),
    "its_full_name_before_a_column": one_file(WHOLE, (
        f"DROP TABLE IF EXISTS {STAGE};\nCREATE TABLE {STAGE} AS {OF_24};\n"
        f"{OVER} SELECT {STAGE}.job_id, stg.mins FROM {STAGE} WHERE stg.mins > 31;")),
    "a_staging_table_filled_by_an_insert": one_file(f"{WHOLE}\n{STAGED}", (
        f"{OVER_STAGE} {OF_24};\n{OVER} SELECT stg.job_id, stg.mins FROM {STAGE} "
        "JOIN raw.names n ON stg.job_id = n.job_id;")),
    "its_own_earlier_day": one_file(MINUTES, (
        f"{OVER} {D24} SELECT minutes.job_id, minutes.mins FROM {TABLE} "
        "WHERE minutes.dt='2026-09-23';")),
}


@pytest.mark.parametrize("name", READ_BY_ITS_SHORT_NAME)
def test_a_renamed_table_is_still_read_by_its_old_short_name(project: Path, name: str) -> None:
    case = READ_BY_ITS_SHORT_NAME[name]

    _check_the_rows(project, case)

    assert "REVIEWED = None" not in code_of(project, TABLE)


BY_MONTH = "SELECT job_id, SUM(mins), SUBSTR(dt, 1, 7) FROM raw.runs GROUP BY job_id, dt"
MONTHLY = f"CREATE TABLE {TABLE} {COLUMNS} PARTITIONED BY (month STRING);"
NAMED_BY_THE_TABLE = {
    "described": (MONTHLY, f"{OVER} PARTITION (month) {BY_MONTH};", True),
    "created": (MONTHLY, f"{MONTHLY.replace('TABLE', 'TABLE IF NOT EXISTS', 1)}\n"
                         f"{OVER} PARTITION (month) {BY_MONTH};", False),
    "listed": (MONTHLY, f"{OVER} PARTITION (month) (job_id, mins, month) {BY_MONTH};", False),
}


@pytest.mark.parametrize("name", NAMED_BY_THE_TABLE)
def test_no_name_is_asked_for_a_column_the_table_already_names(
        project: Path, name: str) -> None:
    before, script, described = NAMED_BY_THE_TABLE[name]
    case = one_file(before, script)

    convert(case, described=described)

    assert re.findall(r"(?m)^COLUMN_\d+_NAME = .*", code_of(project, TABLE)) == []
    assert differences(project, case) == []


# --- Statements that write no rows -----------------------------------------------------------

@pytest.mark.parametrize("line", [
    f"ALTER TABLE {TABLE} ADD IF NOT EXISTS {D24};",
    f"ANALYZE TABLE {TABLE} {D24} COMPUTE STATISTICS;",
    f"ANALYZE TABLE {TABLE} COMPUTE STATISTICS FOR COLUMNS;",
    f"SHOW PARTITIONS {TABLE};", "SHOW TABLES;"])
@pytest.mark.parametrize("is_last", [False, True], ids=["first", "last"])
def test_a_line_that_writes_no_rows_is_read_past(
        project: Path, line: str, is_last: bool) -> None:
    write = f"{OVER} {D24} {OF_24};"

    _check_the_rows(project, one_file(
        MINUTES, f"{write}\n{line}" if is_last else f"{line}\n{write}"))


@pytest.mark.parametrize("line", ["MSCK REPAIR TABLE raw.runs;", "SHOW PARTITIONS raw.runs;",
                                  "ANALYZE TABLE raw.runs COMPUTE STATISTICS;"])
def test_a_select_with_such_a_line_after_it_is_still_the_scripts_last_query(
        project: Path, line: str) -> None:
    convert(one_file("", f"{OF_24};\n{line}"))

    assert (project / "tables/mart_dev/minutes.py").exists()


def test_the_names_after_a_use_are_in_its_database(project: Path) -> None:
    case = one_file(WHOLE, (
        "USE raw;\nUSE team_x;\nINSERT OVERWRITE TABLE minutes SELECT job_id, mins "
        "FROM raw.runs WHERE dt='2026-09-24';"))

    _check_the_rows(project, case)


def test_a_source_after_a_use_is_read_from_its_database(project: Path) -> None:
    _check_the_rows(project, one_file(WHOLE, (
        f"USE raw;\n{OVER} SELECT job_id, mins FROM runs WHERE dt='2026-09-24';")))


COPY = "team_x.copy"
LIKE = f"CREATE TABLE IF NOT EXISTS {COPY} LIKE {TABLE};"
FILL_THE_COPY = f"INSERT OVERWRITE TABLE {COPY} {D24} {OF_24};"


@pytest.mark.parametrize(("script", "described"), [
    (f"{LIKE}\n{FILL_THE_COPY}", True),
    (f"{MINUTES.replace('TABLE', 'TABLE IF NOT EXISTS', 1)}\n{LIKE}\n{FILL_THE_COPY}", False),
], ids=["described", "made_in_the_script"])
def test_a_table_made_like_another_takes_its_columns(
        project: Path, script: str, described: bool) -> None:
    case = one_file(MINUTES, script)

    convert(case, described=described)

    created: list[str] = []
    Project(project).table("mart_dev.copy_team_x").create(created.append)
    assert re.search(r"job_id`? BIGINT,\s*`?mins`? BIGINT\s*\)\s*PARTITIONED BY \(\s*`?dt`? "
                     "STRING", " ".join(created))
    assert differences(project, case) == []


def test_a_table_made_like_one_convert_doesnt_know_says_what_to_write(project: Path) -> None:
    with pytest.raises(ValueError) as refusal:
        convert(one_file("", f"CREATE TABLE {COPY} LIKE other.unknown;"), described=False)

    message = str(refusal.value)
    assert "given.hql line 1" in message and "other.unknown" in message
    assert f"CREATE TABLE {COPY} (" in message.split("Usual fix:")[1]


# --- Rows written into the Hive itself -------------------------------------------------------

WITH_VALUES = {
    "alone": (WHOLE, f"{INTO} VALUES (1, 2), (3, 4);",
              f"{INTO} SELECT 1 AS job_id, 2 AS mins UNION ALL SELECT 3, 4;"),
    "twice": (WHOLE, f"{INTO} VALUES (1, 2);\n{INTO} VALUES (3, 4);",
              f"{INTO} SELECT 1 AS job_id, 2 AS mins;\n{INTO} SELECT 3 AS job_id, 4 AS mins;"),
    "before_a_select": (WHOLE, f"{INTO} VALUES (1, 2);\n{INTO} {OF_24};",
                        f"{INTO} SELECT 1 AS job_id, 2 AS mins;\n{INTO} {OF_24};"),
    "after_a_truncate": (WHOLE, (
        f"TRUNCATE TABLE {TABLE};\n{INTO} VALUES (1, 2);\n{INTO} VALUES (3, 4);"), (
        f"TRUNCATE TABLE {TABLE};\n{INTO} SELECT 1 AS job_id, 2 AS mins;\n"
        f"{INTO} SELECT 3 AS job_id, 4 AS mins;")),
    "into_two_days": (MINUTES, f"{INTO} {D23} VALUES (1, 2);\n{INTO} {D24} VALUES (3, 4);",
                      f"{INTO} {D23} SELECT 1 AS job_id, 2 AS mins;\n"
                      f"{INTO} {D24} SELECT 3 AS job_id, 4 AS mins;"),
}


@pytest.mark.parametrize("name", WITH_VALUES)
def test_rows_given_as_values_convert_or_the_refusal_says_how_to_write_them(
        project: Path, name: str) -> None:
    before, script, advised = WITH_VALUES[name]
    first = 1 + script[:script.index("VALUES")].count("\n")

    _check_the_rows_or_the_advice(project, one_file(before, script),
                                  [f"given.hql line {first}", "VALUES", "SELECT", "UNION ALL"],
                                  one_file(before, advised))


# --- A table made as a query, with Partitions ------------------------------------------------

def test_a_table_made_as_a_query_keeps_its_partition_columns(project: Path) -> None:
    case = one_file("", (
        f"{DROPPED}\nCREATE TABLE {TABLE} PARTITIONED BY (dt) AS SELECT job_id, "
        "SUM(mins) AS mins, dt FROM raw.runs WHERE dt >= '2026-09-23' GROUP BY job_id, dt;"))

    printed = convert(case)

    created: list[str] = []
    Project(project).table("mart_dev.minutes_team_x").create(created.append)
    assert re.search(r"PARTITIONED BY \(\s*`?dt`? STRING", " ".join(created))
    _check_nothing_is_silent(project, case, printed)
