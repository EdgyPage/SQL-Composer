"""Each value a converted table's write() gives lands where the script's own INSERTs put it.

Hive fills a table by place: the first SELECT column goes to the first column the INSERT lists,
or to the table's first with no list, and the last ones to its dynamic Partition columns. The
oracle, `ByPlaceHive` in `sqlglot_checks/by_place_hive.py`, holds tables as plain rows and keeps
those rules itself: sqlite3 answers each SELECT, and the oracle places its values and replaces
the Partitions. It runs a script's INSERTs, then the converted create() and write(), over tables
that already hold the same rows, twice each, and every row is compared. It reads none of the
Toolbox's own engine.
The cases are those of `.scratch/toolbox-9-build/reports/53-by-place-cases.json`.
"""

from __future__ import annotations

import itertools
import random
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
import test_convert as hive_conversion
from sqlglot_checks.by_place_hive import ByPlaceHive, Held, Row, as_type

from sqlglot_composer import Project, onboarding

project = hive_conversion.project

ORIGINAL = "team_x.minutes"
SHORT = "minutes_team_x"
DEV = f"mart_dev.{SHORT}"


# --- A script and its Conversion, run side by side -------------------------------------------

# How convert learns the original's columns: its CREATE TABLE, a DESCRIBE, or neither.
KNOWN = ("create", "describe")
WAYS = (*KNOWN, "unknown")
IN_PARTITIONS = {"dt": ["2026-09-20", "2026-09-23", "2026-09-24", "2026-09-25"],
                 "team": ["a", "b"], "st": ["SUCCESS", "FAILED", "2026-09-23"],
                 "day": [20260923, 20260924]}


def _rows_already_in(held: Held) -> list[Row]:
    """One row in each Partition the table already holds, each value its own."""
    parts = itertools.product(*(IN_PARTITIONS[column] for column in held.partitions))
    rows = []
    for number, partition in enumerate(parts):
        data = [as_type(9000 + 100 * place + number, kind)
                for place, kind in enumerate(held.data.values())]
        rows.append((*data, *partition))
    return rows


@dataclass
class Case:
    """The original's CREATE TABLE and the script that fills it."""

    create: str
    script: str


def _script(case: Case, way: str) -> str:
    return f"{case.create};\n{case.script}" if way == "create" else case.script


def _converted(project: Path, case: Case, way: str) -> str:
    """The table's file, converted from the case, its columns learned the `way` named."""
    hive = ByPlaceHive()
    hive.execute(case.create)
    hidden = ORIGINAL if way != "describe" else ""
    onboarding.convert("minutes", _script(case, way),
                       query=lambda asked: hive.query(asked, hidden))
    return (project / f"tables/mart_dev/{SHORT}.py").read_text(encoding="utf-8")


def _in_words(rows: list[Row]) -> list[tuple[str, ...]]:
    return sorted(tuple(str(value) for value in row) for row in rows)


def _check_the_rows(project: Path, case: Case, way: str) -> None:
    """The script, and the converted create() and write(), each run twice over a table that
    already holds rows, leave the same rows each time."""
    script_ran, ours = ByPlaceHive(), ByPlaceHive()
    script_ran.execute(case.create)
    original = script_ran.tables[ORIGINAL]
    table = Project(project).table(DEV)
    table.create(ours.execute)
    dev = ours.tables[DEV]
    names, dev_names = list(original.data), list(dev.data)
    if way == "unknown":
        # The list names each column; with none, a column is known by its place alone.
        listed = re.search(r"minutes\s*(PARTITION\s*\([^)]*\)\s*)?\((?!\s*SELECT)", case.script)
        shown = dev_names if listed else names[:len(dev_names)]
        assert len(dev.partitions) == len(original.partitions)
    else:
        assert dev_names == names and list(dev.partitions) == list(original.partitions)
        shown = names
    places = [*(names.index(name) for name in shown),
              *range(len(names), len(original.columns))]

    def as_dev(rows: list[Row]) -> list[Row]:
        return [tuple(row[place] for place in places) for row in rows]

    original.rows = _rows_already_in(original)
    dev.rows = as_dev(original.rows)
    # The script reads its own table by that name; the converted write reads what it names.
    ours.tables[ORIGINAL] = Held(original.data, original.partitions, list(original.rows))
    for _ in range(2):
        script_ran.execute(case.script)
        table.write(ours.execute)
        assert _in_words(dev.rows) == _in_words(as_dev(original.rows))


def _lines_of_the_inserts(script: str) -> list[str]:
    return [str(number) for number, line in enumerate(script.splitlines(), start=1)
            if line.startswith("INSERT")]


def _check_the_refusal(refusal: pytest.ExceptionInfo[ValueError] | ValueError, case: Case,
                       way: str) -> None:
    """The refusal names both INSERTs' lines and a way out that would work, and asks for nothing
    the script already has."""
    message = str(refusal.value if isinstance(refusal, pytest.ExceptionInfo) else refusal)
    for line in _lines_of_the_inserts(_script(case, way)):
        assert re.search(rf"\b{line}\b", message), message
    ways_out = message.split("Usual fix:")[1]
    replaces = {" OVERWRITE " in line for line in case.script.splitlines()
                if line.startswith("INSERT")}
    if ORIGINAL in case.script.split(";\n")[-1].split("SELECT", 1)[1]:
        assert f"reads {ORIGINAL}, as in FROM (SELECT" in ways_out, message
    elif len(replaces) == 2:
        assert "INSERT OVERWRITE" in ways_out and "make both INSERT INTO" in ways_out, message
    else:
        assert "UNION ALL" in ways_out and "take out" in ways_out, message
    if way == "create":
        assert "CREATE TABLE" not in message, message


# --- The three agents' cases -----------------------------------------------------------------

MINUTES = f"CREATE TABLE {ORIGINAL} (job_id BIGINT, mins BIGINT) PARTITIONED BY (dt STRING)"
NOTED = (f"CREATE TABLE {ORIGINAL} (job_id BIGINT, mins BIGINT, note STRING) "
         "PARTITIONED BY (dt STRING)")
TEAMS = (f"CREATE TABLE {ORIGINAL} (job_id BIGINT, mins BIGINT) "
         "PARTITIONED BY (team STRING, dt STRING)")
STATES = f"CREATE TABLE {ORIGINAL} (job_id BIGINT) PARTITIONED BY (dt STRING, st STRING)"
OVER, INTO = f"INSERT OVERWRITE TABLE {ORIGINAL}", f"INSERT INTO TABLE {ORIGINAL}"
D23, D24 = "PARTITION (dt = '2026-09-23')", "PARTITION (dt = '2026-09-24')"
OF_23 = "FROM ops.job_runs WHERE dt = '2026-09-23'"
OF_24 = "FROM ops.job_runs WHERE dt = '2026-09-24'"
RAW_23 = "FROM raw.runs WHERE dt = '2026-09-23'"
RAW_24 = "FROM raw.runs WHERE dt = '2026-09-24'"
BY_JOB = "GROUP BY job_id"
SUMMED = f"(mins, job_id) SELECT SUM(duration_mins), job_id {OF_24} {BY_JOB}"
SUMMED_23 = f"(job_id, mins) SELECT job_id, SUM(duration_mins) {OF_23} {BY_JOB}"
NONSTRICT = "SET hive.exec.dynamic.partition.mode=nonstrict;\n"

# One INSERT each: never refused, as one INSERT is always one write.
ONE_INSERT = {
    # lists: 1 to 6
    "sorts_by_a_column_an_unnamed_cast_reads": Case(NOTED, (
        f"{OVER} {D24} (note, job_id, mins) SELECT CAST(run_id AS STRING), job_id, cost "
        f"{RAW_23} ORDER BY run_id DESC LIMIT 3;")),
    "sorts_by_a_column_a_text_value_spells": Case(NOTED, (
        f"{OVER} {D24} (note, job_id, mins) SELECT 'cost', job_id, mins {RAW_24} "
        "ORDER BY cost LIMIT 3;")),
    "a_subquery_in_having_keeps_its_own_column": Case(MINUTES, (
        f"{OVER} {D24} (mins, job_id) SELECT SUM(r.mins) AS total, r.job_id FROM raw.runs r "
        "WHERE r.dt = '2026-09-24' GROUP BY r.job_id HAVING job_id IN "
        "(SELECT job_id FROM raw.names WHERE job_name IN ('n1', 'n2'));")),
    "a_list_and_no_partition_clause": Case(MINUTES, (
        f"{NONSTRICT}{OVER} (dt, mins, job_id) SELECT dt, mins, job_id {RAW_24};")),
    "no_list_and_no_partition_clause": Case(MINUTES, (
        f"{NONSTRICT}{OVER} SELECT job_id, mins, dt {RAW_24};")),
    "a_list_that_leaves_out_the_last_column": Case(NOTED, (
        f"{OVER} {D24} (mins, job_id) SELECT mins, job_id {RAW_24};")),
    "a_list_that_leaves_out_the_first_column": Case(MINUTES, (
        f"{OVER} {D24} (mins) SELECT duration_mins {OF_24};")),
    "an_appending_list_that_leaves_out_a_column": Case(NOTED, (
        f"{INTO} {D24} (mins, job_id) SELECT mins, job_id {RAW_24};")),
    "distributes_by_a_number": Case(MINUTES, (
        f"{OVER} {D24} (mins, job_id) SELECT cost, job_id {RAW_24} DISTRIBUTE BY 10;")),
    "sorts_by_a_number_in_each_reducer": Case(MINUTES, (
        f"{OVER} {D24} (mins, job_id) SELECT cost, job_id {RAW_24} "
        "DISTRIBUTE BY job_id SORT BY 10;")),
    "rolls_up_by_numbers": Case(NOTED, (
        f"{OVER} {D24} (mins, job_id, note) SELECT SUM(mins), job_id, team {RAW_24} "
        "GROUP BY ROLLUP(2, 3);")),
    "cubes_by_numbers": Case(NOTED, (
        f"{OVER} {D24} (mins, job_id, note) SELECT SUM(mins), job_id, team {RAW_24} "
        "GROUP BY CUBE(2, 3);")),
    "groups_by_sets_of_numbers": Case(NOTED, (
        f"{OVER} {D24} (mins, job_id, note) SELECT SUM(mins), job_id, team {RAW_24} "
        "GROUP BY 2, 3 GROUPING SETS ((2), (2, 3));")),
    # compare: 18 to 20 and 24
    "two_partition_columns_named_the_other_way_round": Case(STATES, (
        f"{NONSTRICT}{OVER} PARTITION (dt, st) SELECT job_id, status AS st, dt "
        "FROM ops.job_runs WHERE status IS NOT NULL;")),
    "two_columns_named_the_other_way_round": Case(MINUTES, (
        f"{OVER} {D24} SELECT job_id AS mins, SUM(duration_mins) AS job_id {OF_24} {BY_JOB};")),
    "the_first_and_last_run_swapped": Case((
        f"CREATE TABLE {ORIGINAL} (first_run BIGINT, last_run BIGINT, job_id BIGINT) "
        "PARTITIONED BY (dt STRING)"), (
        f"{OVER} {D24} SELECT MAX(run_id) AS last_run, MIN(run_id) AS first_run, job_id "
        f"{OF_24} {BY_JOB};")),
    "every_name_at_another_place": Case(MINUTES, (
        f"{NONSTRICT}{OVER} PARTITION (dt) SELECT run_id AS mins, job_id AS dt, dt AS job_id "
        "FROM ops.job_runs;")),
    "a_union_whose_second_branch_swaps_its_names": Case(MINUTES, (
        f"{OVER} {D24} SELECT job_id, SUM(duration_mins) AS mins {OF_24} {BY_JOB} UNION ALL "
        f"SELECT SUM(duration_mins) AS mins, job_id {OF_24} {BY_JOB};")),
    "a_union_that_swaps_its_partition_columns": Case(STATES, (
        f"{NONSTRICT}{OVER} PARTITION (dt, st) SELECT job_id, dt, status AS st "
        "FROM ops.job_runs WHERE status = 'FAILED' UNION ALL SELECT job_id, status AS st, dt "
        "FROM ops.job_runs WHERE status = 'TEST';")),
    "a_partition_column_the_select_names_otherwise": Case(MINUTES, (
        f"{NONSTRICT}{OVER} PARTITION (dt) SELECT job_id, SUM(duration_mins) AS mins, "
        "dt AS day FROM ops.job_runs GROUP BY job_id, dt;")),
    "a_list_in_the_tables_order_that_leaves_out_a_column": Case(NOTED, (
        f"{OVER} {D24} (job_id, mins) SELECT job_id, SUM(duration_mins) {OF_24} {BY_JOB};")),
    "a_partition_column_named_as_a_word_of_hives": Case((
        f"CREATE TABLE {ORIGINAL} (`order` BIGINT, mins BIGINT) PARTITIONED BY (dt STRING)"), (
        f"{NONSTRICT}{OVER} PARTITION (dt) SELECT job_id, SUM(duration_mins), dt AS `date` "
        "FROM ops.job_runs GROUP BY job_id, dt;")),
}
# With no PARTITION clause and the table unknown, nothing says it has Partitions.
NEEDS_THE_TABLE = {"a_list_and_no_partition_clause", "no_list_and_no_partition_clause"}


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("name", ONE_INSERT)
def test_one_insert_fills_each_column_by_place(project: Path, name: str, way: str) -> None:
    if way == "unknown" and name in NEEDS_THE_TABLE:
        pytest.skip("nothing in the script says the table has Partitions")
    case = ONE_INSERT[name]

    _converted(project, case, way)

    _check_the_rows(project, case, way)


def test_a_table_made_as_a_union_names_each_branch_by_place(project: Path) -> None:
    script = (f"CREATE TABLE {ORIGINAL} AS SELECT run_id AS first_id, job_id AS second_id "
              f"{OF_24} UNION ALL SELECT job_id AS second_id, run_id AS first_id {OF_24};")
    script_ran, ours = ByPlaceHive(), ByPlaceHive()
    script_ran.execute(script)
    onboarding.convert("minutes", script, query=ours.query)

    table = Project(project).table(DEV)
    table.create(ours.execute)
    table.write(ours.execute)

    assert list(ours.tables[DEV].data) == ["first_id", "second_id"]
    assert _in_words(ours.tables[DEV].rows) == _in_words(script_ran.tables[ORIGINAL].rows)


# Several INSERTs one write gives the rows of (7, 10's Hivevar and 17).
ONE_WRITE = {
    "partition_values_given_in_another_order": Case(TEAMS, (
        f"{OVER} PARTITION (team='a', dt='2026-09-24') {SUMMED};\n"
        f"{OVER} PARTITION (dt='2026-09-23', team='b') {SUMMED_23};")),
    "partition_values_in_another_order_from_one_from": Case(TEAMS, (
        "FROM ops.job_runs\n"
        f"{OVER} PARTITION (team='a', dt='2026-09-24') SELECT job_id, duration_mins "
        "WHERE dt = '2026-09-24'\n"
        f"{OVER} PARTITION (dt='2026-09-23', team='b') SELECT job_id, duration_mins "
        "WHERE dt = '2026-09-23';")),
    "an_append_the_same_day_replaces": Case(MINUTES, (
        f"{INTO} {D24} {SUMMED};\n"
        f"{OVER} {D24} (mins, job_id) SELECT MAX(duration_mins), job_id {OF_24} {BY_JOB};")),
    "an_append_to_the_day_just_replaced": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{INTO} {D24} {SUMMED_23};")),
    # Beside the agents' cases: a number after a fixed value, a `*`, and a read of another day.
    "part_fixed_partitions_grouped_by_numbers": Case(TEAMS, (
        f"{NONSTRICT}{INTO} PARTITION (team='a', dt) "
        "SELECT job_id, SUM(duration_mins) AS mins, dt FROM ops.job_runs GROUP BY 1, 3;\n"
        f"{INTO} PARTITION (team='b', dt) SELECT job_id, MAX(duration_mins) AS mins, "
        "dt FROM ops.job_runs GROUP BY 1, 3;")),
    "part_fixed_partitions_of_stars": Case(TEAMS, (
        f"{NONSTRICT}{INTO} PARTITION (team='a', dt) SELECT * FROM (SELECT job_id, "
        f"duration_mins AS mins, dt {OF_23}) x;\n{INTO} PARTITION (team='b', dt) SELECT * FROM "
        f"(SELECT job_id, duration_mins AS mins, dt {OF_24}) y;")),
    "a_read_of_a_day_the_first_didnt_write": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{OVER} {D23} (mins, job_id) SELECT m.mins, m.job_id "
        f"FROM {ORIGINAL} m WHERE m.dt = '2026-09-20' AND m.mins > 0;")),
}


@pytest.mark.parametrize("way", KNOWN)
@pytest.mark.parametrize("name", ONE_WRITE)
def test_several_inserts_one_write_can_hold_give_the_scripts_rows(
        project: Path, name: str, way: str) -> None:
    case = ONE_WRITE[name]

    _converted(project, case, way)

    _check_the_rows(project, case, way)


# Several INSERTs no one write is sure to give the rows of (8 to 13 and 16).
PART_FIXED = "PARTITION (team='a', dt='2026-09-24')"
EVERY_DAY = "SELECT job_id, SUM(duration_mins), dt FROM ops.job_runs GROUP BY job_id, dt"
REFUSED = {
    "a_fixed_partition_then_one_part_fixed": Case(TEAMS, (
        f"{OVER} {PART_FIXED} {SUMMED};\n{INTO} PARTITION (team='a', dt) (job_id, dt, mins) "
        f"SELECT job_id, dt, SUM(duration_mins) {OF_23} GROUP BY job_id, dt;")),
    "a_fixed_partition_then_an_overwrite_part_fixed": Case(TEAMS, (
        f"{OVER} {PART_FIXED} {SUMMED};\n{OVER} PARTITION (team='b', dt) "
        f"SELECT job_id, SUM(duration_mins), dt {OF_23} GROUP BY job_id, dt;")),
    "two_dynamic_overwrites": Case(MINUTES, (
        f"{OVER} PARTITION (dt) (mins, dt, job_id) SELECT duration_mins, dt, job_id {OF_23};\n"
        f"{OVER} PARTITION (dt) (dt, job_id, mins) SELECT dt, job_id, duration_mins {OF_24};")),
    "two_dynamic_overwrites_with_no_lists": Case(MINUTES, (
        f"{OVER} PARTITION (dt) SELECT job_id, duration_mins AS mins, dt {OF_23};\n"
        f"{OVER} PARTITION (dt) SELECT job_id, duration_mins AS mins, dt {OF_24};")),
    "every_day_then_one_of_them": Case(MINUTES, (
        f"{OVER} PARTITION (dt) {EVERY_DAY};\n{OVER} {D24} {SUMMED};")),
    "an_append_then_every_day": Case(MINUTES, (
        f"{INTO} {D24} {SUMMED};\n{OVER} PARTITION (dt) {EVERY_DAY};")),
    "an_append_to_a_day_nothing_overwrote": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{INTO} {D23} {SUMMED_23};")),
    "a_dynamic_overwrite_then_a_dynamic_append": Case(MINUTES, (
        f"{OVER} PARTITION (dt) SELECT job_id, duration_mins, dt {OF_24};\n"
        f"{INTO} PARTITION (dt) SELECT job_id, duration_mins, dt {OF_23};")),
    "an_append_then_an_overwrite_of_another_day": Case(MINUTES, (
        f"{INTO} {D23} {SUMMED_23};\n{OVER} {D24} {SUMMED};")),
    "an_insert_that_reads_the_day_just_written": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{OVER} {D23} (mins, job_id) "
        f"SELECT mins, job_id FROM {ORIGINAL} WHERE dt = '2026-09-24';")),
    "an_insert_that_may_read_the_day_just_written": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{OVER} {D23} (mins, job_id) "
        f"SELECT MAX(mins), job_id FROM {ORIGINAL} WHERE dt >= '2026-09-20' GROUP BY job_id;")),
    # One Partition on this run alone, as the SET line's day is another on the next.
    "a_day_set_by_a_hivevar_then_the_same_day": Case(MINUTES, (
        "SET hivevar:day=2026-09-24;\n"
        f"{OVER} PARTITION (dt='${{hivevar:day}}') {SUMMED};\n"
        f"{OVER} {D24} (mins, job_id) SELECT MAX(duration_mins), job_id {OF_24} {BY_JOB};")),
    "an_append_of_a_union_to_another_day": Case(MINUTES, (
        f"{OVER} {D24} {SUMMED};\n{INTO} {D23} (mins, job_id) SELECT duration_mins, job_id "
        f"{OF_23} UNION ALL SELECT job_id, duration_mins {OF_24};")),
}


@pytest.mark.parametrize("way", KNOWN)
@pytest.mark.parametrize("name", REFUSED)
def test_inserts_no_one_write_is_sure_to_match_are_refused_with_both_ways_out(
        project: Path, name: str, way: str) -> None:
    case = REFUSED[name]

    with pytest.raises(ValueError) as refusal:
        _converted(project, case, way)

    _check_the_refusal(refusal, case, way)
    assert not (project / f"tables/mart_dev/{SHORT}.py").exists()


@pytest.mark.parametrize("clause", ["DISTRIBUTE BY", "CLUSTER BY"])
def test_a_number_that_spreads_rows_follows_its_column_in_hive_kept_whole(
        project: Path, clause: str) -> None:
    """Hive since HIVE-28572 reads it as a place, which the table's order moves."""
    code = _converted(project, Case(MINUTES, (
        f"{OVER} {D24} (mins, job_id) SELECT cost, job_id {RAW_24} "
        f"AND job_id IN (SELECT job_id FROM raw.names) {clause} 1;")), "create")

    assert "REVIEWED = None" in code
    assert f"{clause} 2" in code


@pytest.mark.parametrize("last", ["ORDER BY 3", "GROUP BY 3", "GROUP BY ROLLUP(2, 3)"])
def test_a_number_past_the_last_column_is_refused_with_its_line(
        project: Path, last: str) -> None:
    case = Case(MINUTES, f"{OVER} {D24} (mins, job_id)\nSELECT SUM(mins), job_id\n{RAW_24}\n"
                         f"{last};")

    with pytest.raises(ValueError, match=r"\b3\b") as refusal:
        _converted(project, case, "create")

    # Its own line in the script, and no other: the CREATE TABLE is line 1, the INSERT 2 to 5.
    assert re.findall(r"\bline (\d+)", str(refusal.value)) == ["5"], refusal.value


# --- What the file and convert say -----------------------------------------------------------


def _remove_the_files(project: Path) -> None:
    for file in (project / "tables/mart_dev").glob(f"{SHORT}*"):
        file.unlink()


def _decision(code: str, name: str) -> str:
    [line] = [line for line in code.splitlines() if line.startswith(f"{name} = ")]
    return line


def test_write_and_kinds_reason_come_from_the_insert_that_is_kept(project: Path) -> None:
    code = _converted(project, ONE_WRITE["an_append_the_same_day_replaces"], "create")

    assert _decision(code, "WRITE").startswith('WRITE = "replace_partition"')
    assert "INSERT INTO" not in _decision(code, "KIND")


def test_an_overwrite_with_no_partition_clause_isnt_said_to_replace_the_whole_table(
        project: Path) -> None:
    """KIND and WRITE are those of the same INSERT with PARTITION (dt)."""
    decisions = []
    for clause in ("PARTITION (dt)", ""):
        code = _converted(project, Case(MINUTES, (
            f"{NONSTRICT}{OVER} {clause} SELECT job_id, mins, dt {RAW_24};")), "create")
        decisions.append((_decision(code, "KIND"), _decision(code, "WRITE")))
        _remove_the_files(project)

    assert decisions[0] == decisions[1]


@pytest.mark.parametrize("more", ["", f"\n{INTO} {D24} {SUMMED_23};"], ids=["one", "two"])
def test_after_a_truncate_the_reason_says_what_write_replaces(project: Path, more: str) -> None:
    """write() overwrites one Partition, so the file doesn't say it writes the table whole."""
    code = _converted(project, Case(MINUTES, (
        f"TRUNCATE TABLE {ORIGINAL};\n{INTO} {D24} {SUMMED};{more}")), "create")
    sent: list[str] = []
    Project(project).table(DEV).write(sent.append)

    if re.search(r"OVERWRITE TABLE \S+ PARTITION", " ".join(sent)):
        reasons = _decision(code, "KIND") + _decision(code, "WRITE")
        assert "whole" not in _decision(code, "WRITE") and "Partition" in reasons


@pytest.mark.parametrize(("insert", "kind", "write"), [
    (f"{INTO} {D24} {SUMMED}", "history", "replace_partition"),
    (f"{NONSTRICT}{INTO} PARTITION (dt) SELECT job_id, mins, dt {RAW_24}", "rebuilt", None),
], ids=["fixed", "from_its_rows"])
def test_convert_says_write_keeps_the_partitions_a_truncate_empties(
        project: Path, capsys: pytest.CaptureFixture[str], insert: str, kind: str,
        write: str | None) -> None:
    """A Rebuilt table is one each write replaces whole, which a fixed Partition's isn't; and
    a WRITE of None says it doesn't wait on the user."""
    code = _converted(project, Case(MINUTES, f"TRUNCATE TABLE {ORIGINAL};\n{insert};"),
                      "create")

    assert _decision(code, "KIND").startswith(f'KIND = "{kind}"')
    assert "Partition" in _decision(code, "KIND")
    if write is None:
        assert _decision(code, "WRITE").startswith("WRITE = None  # nothing to answer")
    else:
        assert _decision(code, "WRITE").startswith(f'WRITE = "{write}"')
    [line] = [line for line in capsys.readouterr().out.splitlines() if "empties" in line]
    assert "given.hql line 2" in line and "admin.drop_partitions" in line


def test_a_truncated_tables_partitions_dropped_first_as_convert_says_give_the_scripts_rows(
        project: Path) -> None:
    case = Case(MINUTES, f"TRUNCATE TABLE {ORIGINAL};\n{INTO} {D24} {SUMMED};")
    _converted(project, case, "create")
    script_ran, ours = ByPlaceHive(), ByPlaceHive()
    for hive in (script_ran, ours):
        hive.execute(case.create)
        held = hive.tables[ORIGINAL]
        held.rows = _rows_already_in(held)
    table = Project(project).table(DEV)
    table.create(ours.execute)
    ours.tables[DEV].rows = []  # each Partition dropped, as the printed line asks

    script_ran.execute(case.script)
    table.write(ours.execute)

    assert _in_words(ours.tables[DEV].rows) == _in_words(script_ran.tables[ORIGINAL].rows)


def test_convert_says_an_empty_select_leaves_its_partitions_old_rows(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _converted(project, Case(MINUTES, f"{OVER} {D24} {SUMMED};\n{OVER} {D23} {SUMMED_23};"),
               "create")

    [line] = [line for line in capsys.readouterr().out.splitlines() if "empties" in line]
    assert "leaves its old rows there" in line and "admin.drop_partitions" in line


@pytest.mark.parametrize(("name", "value", "column"), [
    ("two_columns_named_the_other_way_round", "mins", "job_id"),
    ("the_first_and_last_run_swapped", "last_run", "first_run"),
    ("two_partition_columns_named_the_other_way_round", "st", "dt"),
])
def test_convert_prints_which_value_went_where_when_a_name_disagrees_with_its_place(
        project: Path, capsys: pytest.CaptureFixture[str], name: str, value: str,
        column: str) -> None:
    _converted(project, ONE_INSERT[name], "create")

    printed = [line for line in capsys.readouterr().out.splitlines()
               if "by position, not by name" in line]
    assert len(printed) == 1 and "didn't mean" in printed[0]
    assert re.search(rf"\b{value}\b", printed[0]) and re.search(rf"\b{column}\b", printed[0])


UNION_SWAPPED = (f"SELECT run_id AS first_id, job_id AS second_id {OF_24} UNION ALL "
                 f"SELECT job_id AS second_id, run_id AS first_id {OF_24}")


@pytest.mark.parametrize("script", [
    f"CREATE TABLE {ORIGINAL} AS {UNION_SWAPPED};",
    f"CREATE TABLE {ORIGINAL} AS WITH ids AS ({UNION_SWAPPED}) SELECT first_id FROM ids;",
    f"CREATE TEMPORARY TABLE tmp.ids AS {UNION_SWAPPED};\n"
    f"CREATE TABLE {ORIGINAL} AS SELECT first_id FROM tmp.ids;",
], ids=["whole", "in_a_cte", "in_a_staging_table"])
def test_convert_prints_where_a_unions_later_branch_put_its_values(
        project: Path, capsys: pytest.CaptureFixture[str], script: str) -> None:
    onboarding.convert("minutes", script, query=ByPlaceHive().query)

    [line] = [line for line in capsys.readouterr().out.splitlines()
              if "by position, not by name" in line]
    assert "in branch 2 of its UNION" in line and "second_id went to first_id" in line


def test_convert_says_so_when_an_insert_doesnt_fit_the_described_table(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The warehouse's table has another column by now, so the script's own names are used."""
    code = _converted(project, Case(NOTED, f"{OVER} {D24} SELECT job_id, mins {RAW_24};"),
                      "describe")

    # The script's columns alone, the partition column last, and no Decision on another.
    assert _columns_of(code) == ["job_id", "mins", "dt"] and "note" not in code
    assert "REVIEWED" not in code
    [line] = [line for line in capsys.readouterr().out.splitlines() if "DESCRIBE" in line]
    assert "line 1" in line and "job_id, mins, note and dt" in line
    assert "gives 2 values, and Hive needs 3, for job_id, mins and note" in line
    assert "convert the copy" in line


def _columns_of(code: str) -> list[str]:
    return re.findall(r'^        "(\w+)": "', code, re.MULTILINE)


def test_convert_names_a_listed_column_the_described_table_doesnt_have(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = _converted(project, Case(MINUTES, (
        f"{NONSTRICT}{OVER} PARTITION (dt) (dt, cost, job_id) SELECT dt, cost, job_id "
        f"{RAW_24};")), "describe")

    assert _columns_of(code) == ["cost", "job_id", "dt"]
    assert "fills cost, which the table doesn't have" in capsys.readouterr().out


def test_convert_names_the_union_branch_whose_values_went_elsewhere(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _converted(project, ONE_INSERT["a_union_whose_second_branch_swaps_its_names"], "create")

    [line] = [line for line in capsys.readouterr().out.splitlines() if "by position" in line]
    assert ("in branch 2 of its UNION, its mins went to job_id and its job_id went to mins"
            in line)
    assert "branch 1" not in line


@pytest.mark.parametrize("insert", [
    f"{D24} SELECT job_id, mins {RAW_24}",
    f"{D24} SELECT run_id, cost {RAW_24}",
    f"{D24} (mins, job_id) SELECT cost, run_id {RAW_24}",
    f"PARTITION (dt) SELECT job_id, mins, dt AS day {RAW_24}",
], ids=["agree", "a_sources_own", "a_sources_own_in_a_list", "an_alias"])
def test_convert_prints_nothing_of_positions_where_no_table_column_went_to_another(
        project: Path, capsys: pytest.CaptureFixture[str], insert: str) -> None:
    _converted(project, Case(MINUTES, f"{NONSTRICT}{OVER} {insert};"), "create")

    assert "by position" not in capsys.readouterr().out


def test_convert_names_only_the_table_column_that_went_to_another(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _converted(project, Case(MINUTES, (
        f"{OVER} {D24} (mins, job_id) SELECT job_id, cost {RAW_24};")), "create")

    printed = capsys.readouterr().out
    assert "its job_id went to mins" in printed and "cost went" not in printed


# --- What a refusal says to do, done ---------------------------------------------------------

DAY_23 = f"SELECT job_id, duration_mins {OF_23}"
DAY_24 = f"SELECT job_id, duration_mins {OF_24}"
TWO_DYNAMIC = (f"SELECT job_id, duration_mins, dt {OF_23}",
               f"SELECT job_id, duration_mins, dt {OF_24}")


def _refusal_of(project: Path, script: str) -> str:
    with pytest.raises(ValueError) as refusal:
        _converted(project, Case(MINUTES, script), "create")
    return str(refusal.value)


def test_a_replacing_and_an_adding_insert_are_named_and_either_choice_converts(
        project: Path) -> None:
    message = _refusal_of(project, f"{OVER} {D23} {DAY_23};\n{INTO} {D24} {DAY_24};")

    assert "given.hql line 2 replaces" in message and "given.hql line 3 adds" in message
    assert "make both INSERT OVERWRITE" in message and "make both INSERT INTO" in message
    assert "UNION ALL" not in message
    # The Hive was read: the refusal is of the two together, not of one statement.
    assert "couldn't read" not in message and "that statement" not in message
    for verb in (OVER, INTO):
        case = Case(MINUTES, f"{verb} {D23} {DAY_23};\n{verb} {D24} {DAY_24};")
        _converted(project, case, "create")
        _check_the_rows(project, case, "create")
        _remove_the_files(project)


@pytest.mark.parametrize("later", [OVER, INTO])
def test_the_union_all_a_refusal_shows_converts(project: Path, later: str) -> None:
    first, second = TWO_DYNAMIC
    message = _refusal_of(project, (
        f"{NONSTRICT}{OVER} PARTITION (dt) {first};\n{later} PARTITION (dt) {second};"))

    assert (f"{OVER} PARTITION (dt) SELECT ..., dt FROM ... UNION ALL SELECT ..., dt FROM ..., "
            "with dt last in each SELECT") in message
    case = Case(MINUTES, f"{NONSTRICT}{OVER} PARTITION (dt) {first} UNION ALL {second};")
    _converted(project, case, "create")
    _check_the_rows(project, case, "create")


def test_a_union_all_a_refusal_shows_gives_each_fixed_value_as_a_column(project: Path) -> None:
    message = _refusal_of(project, (
        f"{NONSTRICT}{OVER} PARTITION (dt) {TWO_DYNAMIC[0]};\n{OVER} {D24} {DAY_24};"))

    assert "UNION ALL SELECT ..., '2026-09-24' AS dt FROM ..." in message


def test_a_read_of_the_earlier_rows_put_in_brackets_as_its_refusal_says_converts(
        project: Path) -> None:
    script = (f"{OVER} {D23} {DAY_23};\n{OVER} {D24} SELECT job_id, mins FROM {ORIGINAL} "
              "WHERE dt = '2026-09-23';")
    message = _refusal_of(project, script)

    assert "FROM (SELECT ..., '2026-09-23' AS dt FROM ...) m" in message
    query = f"(SELECT job_id, duration_mins AS mins, '2026-09-23' AS dt {OF_23}) m"
    case = Case(MINUTES, script.replace(f"FROM {ORIGINAL} ", f"FROM {query} "))
    _converted(project, case, "create")
    _check_the_rows(project, case, "create")
    ran = ByPlaceHive()
    ran.execute(MINUTES)
    ran.execute(script)
    ours = ByPlaceHive()
    ours.execute(MINUTES)
    ours.execute(case.script)
    assert _in_words(ran.tables[ORIGINAL].rows) == _in_words(ours.tables[ORIGINAL].rows)


@pytest.mark.parametrize(("first", "second", "choice"), [
    (INTO, INTO, ""), (OVER, INTO, "make both INSERT OVERWRITE"),
    (INTO, OVER, "make both INSERT OVERWRITE")], ids=["add", "replace_add", "add_replace"])
def test_a_read_of_the_earlier_rows_says_what_is_left_to_choose(
        project: Path, first: str, second: str, choice: str) -> None:
    message = _refusal_of(project, (
        f"{first} {D23} {DAY_23};\n{second} {D24} SELECT job_id, mins FROM {ORIGINAL} "
        "WHERE dt = '2026-09-23';"))

    left = message.split("no other rows of the table.")[1]
    assert (choice in left) if choice else left.split("Opt-out")[0].strip() == (
        "Then convert the copy.")


def test_a_truncated_partition_beside_an_append_names_its_own_choice(project: Path) -> None:
    message = _refusal_of(project, (
        f"TRUNCATE TABLE {ORIGINAL} {D23};\n{INTO} {D23} {DAY_23};\n{INTO} {D24} {DAY_24};"))

    assert "given.hql line 3 fills a Partition a TRUNCATE empties first" in message
    assert "take out the TRUNCATE" in message and "given.hql line 4 adds" in message


def test_inserts_of_one_from_are_named_by_their_own_lines(project: Path) -> None:
    message = _refusal_of(project, (
        f"FROM ops.job_runs\n{OVER} {D23} SELECT job_id, duration_mins\n"
        f"{INTO} {D24} SELECT job_id, duration_mins;"))

    assert "given.hql line 3 replaces" in message and "given.hql line 4 adds" in message


# --- Scripts made from a fixed seed ----------------------------------------------------------

DATA = ("job_id", "mins", "cost")


def _made_select(rng: random.Random, places: list[str]) -> str:
    """A SELECT giving a value for each place, its names agreeing, missing or shuffled."""
    values = rng.sample(["run_id", "job_id", "mins", "cost", "run_id + 500"], len(DATA))
    given = [place if place in ("dt", "team") else values.pop() for place in places]
    names = rng.choice([places, [""] * len(places), rng.sample(places, len(places))])
    items = [f"{value} AS {name}" if name else value
             for value, name in zip(given, names, strict=True)]
    return f"SELECT {', '.join(items)} FROM raw.runs WHERE dt = '{_made_day(rng)}'"


def _made_day(rng: random.Random) -> str:
    return rng.choice(["2026-09-23", "2026-09-24"])


def _made_insert(rng: random.Random, partitions: list[str]) -> str:
    fixed = rng.randint(0, len(partitions))
    values = {"team": rng.choice("ab"), "dt": _made_day(rng)}
    clause = [f"{column} = '{values[column]}'" for column in partitions[:fixed]]
    if fixed == len(partitions):
        rng.shuffle(clause)
    dynamic = partitions[fixed:]
    written = f"PARTITION ({', '.join([*clause, *dynamic])})"
    if not partitions or (not fixed and rng.random() < 0.3):
        written = ""
    places, listed = [*DATA, *dynamic], ""
    if rng.random() < 0.5:
        data = rng.sample(DATA, rng.choice([2, 3, 3]))
        places = rng.sample([*data, *dynamic], len(data) + len(dynamic))
        listed = f"({', '.join(places)})"
    query = _made_select(rng, places)
    if rng.random() < 0.3:
        query += f" UNION ALL {_made_select(rng, places)}"
    return f"{rng.choice([OVER, INTO])} {written} {listed} {query};"


def _made_case(seed: int) -> tuple[Case, int]:
    rng = random.Random(seed)
    partitions = rng.choice([[], ["dt"], ["dt"], ["team", "dt"]])
    create = f"CREATE TABLE {ORIGINAL} (job_id BIGINT, mins BIGINT, cost BIGINT)"
    if partitions:
        create += f" PARTITIONED BY ({', '.join(f'{name} STRING' for name in partitions)})"
    inserts = [_made_insert(rng, partitions) for _ in range(rng.choice([1, 1, 2]))]
    return Case(create, NONSTRICT + "\n".join(inserts)), len(inserts)


@pytest.mark.parametrize("seed", range(80))
def test_a_made_script_gives_its_own_rows_or_is_refused(project: Path, seed: int) -> None:
    case, inserts = _made_case(seed)
    way = KNOWN[seed % 2]
    try:
        _converted(project, case, way)
    except ValueError as refusal:
        assert inserts > 1, f"{case}\n{refusal}"
        _check_the_refusal(refusal, case, way)
        return

    _check_the_rows(project, case, way)
