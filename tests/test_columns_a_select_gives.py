"""The name Hive gives each column of a SELECT, and the columns its * stands for
(toolbox-9-build ticket 79).

Hive names a column by its alias, or by the column or the struct field it is, brackets aside,
and any other by its place, `_c0` for the first. A * gives the columns of its FROM and of each
JOIN, but not those a LEFT SEMI or LEFT ANTI JOIN only looks for a match in.
compare_with_original, unchecked_derived, SQL Builder's Read SQL and convert all read it so.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest
import test_convert as hive_conversion
from conftest import tree_state

from sqlglot_composer import (
    ANTI_JOIN, AS, FROM, SELECT, SEMI_JOIN, Clause, Project, Table, all_columns,
    compare_hive, compare_with_original, equals, onboarding, statement, to_hive,
    unchecked_derived,
)
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.sql_builder.drawing import CannotDraw
from sqlglot_composer.sql_builder.hive_reader import read_drawing
from sqlglot_composer.sql_builder.pasted import PastedTable

project = hive_conversion.project

RUNS = Table("ops.runs", columns={"job_id": "bigint", "mins": "int", "note": "string",
                                  "tags": "array<struct<owner:string>>"})
TEAMS = Table("ops.teams", columns={"job_id": "bigint", "team": "string"})
KNOWN = {"ops.runs": PastedTable([*RUNS._columns], []),
         "ops.teams": PastedTable([*TEAMS._columns], [])}

# What convert keeps whole, as no Clause function writes it.
KEPT_WHOLE = "WHERE r.job_id IN (SELECT t.job_id FROM ops.teams t)"
SEMI = "ops.runs r LEFT SEMI JOIN ops.teams t ON r.job_id = t.job_id"
ANTI = SEMI.replace("SEMI", "ANTI")

# Each value a SELECT gives first, and Hive's name for its column.
HIVES_NAMES = {
    "mins": "mins",
    "mins AS m": "m",
    "(mins)": "mins",
    "((mins))": "mins",
    "tags[0].owner": "owner",
    "(tags[0].owner)": "owner",
    "CAST(mins AS INT)": "_c0",
    "(CAST(mins AS INT))": "_c0",
    "tags[0]": "_c0",
    "mins + 1": "_c0",
    "SUM(mins)": "_c0",
    "'x'": "_c0",
}


# --- One name, whoever reads it --------------------------------------------------------------


def _sends_nothing(hive: str) -> NoReturn:
    raise AssertionError(f"sent {hive}")


def _name_said(refusal: object, before: str) -> str:
    """The one name a refusal says after `before`, "" for none."""
    found = re.search(re.escape(before) + r" (\S+)\.", str(refusal))
    return found[1] if found else ""


def by_compare_with_original(item: str) -> str:
    asked = statement(SELECT(AS(RUNS.note, "asked")), FROM(RUNS))
    with pytest.raises(ValueError) as refused:
        compare_with_original(asked, f"SELECT {item} FROM ops.runs", query=_sends_nothing)
    return _name_said(refused.value, "and the original")


def by_unchecked_derived(item: str) -> str:
    with pytest.raises(ValueError) as refused:
        unchecked_derived("d", f"SELECT {item} FROM ops.runs", columns={"asked": None})
    return _name_said(refused.value, "its SELECT gives")


def by_read_sql(item: str) -> str:
    with pytest.raises(CannotDraw) as refused:
        read_drawing(f"SELECT d.asked FROM (SELECT {item} FROM ops.runs) d", KNOWN)
    return _name_said(refused.value, "its columns are")


@pytest.mark.parametrize("name_given", [by_compare_with_original, by_unchecked_derived,
                                        by_read_sql])
def test_each_reader_names_a_column_as_hive_does(name_given: Callable[[str], str]) -> None:
    assert {item: name_given(item) for item in HIVES_NAMES} == HIVES_NAMES


def _converted(project: Path, hive: str, name: str = "slow") -> tuple[dict[str, str], str]:
    """The columns of the table convert makes of `hive`, with their types, and its file."""
    onboarding.convert(name, hive, query=StandIn(RUNS, TEAMS))
    [file] = (project / "tables/mart_dev").glob(f"{name}*.py")
    return (Project(project).table(f"mart_dev.{file.stem}")._columns,
            file.read_text(encoding="utf-8"))


@pytest.mark.parametrize("where", ["", KEPT_WHOLE], ids=["a Statement", "kept whole"])
def test_convert_asks_for_a_name_only_where_hive_has_none(project: Path, where: str) -> None:
    named = {}
    for number, item in enumerate(HIVES_NAMES):
        columns, code = _converted(project, f"SELECT {item} FROM ops.runs r {where}",
                                   f"given_{number}_of")
        [name] = columns
        named[item] = "_c0" if "COLUMN_1_NAME" in code else name

    assert named == HIVES_NAMES


# --- Values with no name of their own --------------------------------------------------------


def test_two_casts_of_one_column_are_never_given_each_others_type(project: Path) -> None:
    """The text got an INT column with nothing said, so what is no number was saved as NULL."""
    columns, code = _converted(
        project, "SELECT r.job_id, CAST(r.note AS STRING), CAST(r.note AS INT) "
        f"FROM ops.runs r {KEPT_WHOLE}")

    told = {name: "asked" if f'Hive type for "{name}"' in code else kind
            for name, kind in columns.items()}
    [_, text, number] = told.values()
    assert text in ("string", "asked") and number in ("int", "asked"), told


def test_a_unions_column_with_no_name_has_the_one_hive_gives_it(project: Path) -> None:
    columns, _ = _converted(project, (
        "SELECT job_id, SUM(mins) FROM ops.runs GROUP BY job_id "
        "UNION ALL SELECT job_id, job_id FROM ops.teams"))

    assert columns == {"job_id": "bigint", "_c1": "bigint"}


@pytest.mark.parametrize("hive", [
    "WITH c AS (SELECT r.job_id, r.tags[0].owner FROM ops.runs r) SELECT c.job_id, c.owner "
    "FROM c",
    "SELECT c.job_id, c.owner FROM (SELECT r.job_id, r.tags[0].owner FROM ops.runs r) c",
    "SELECT r.job_id, r.tags[0].owner FROM ops.runs r ORDER BY owner"],
    ids=["with", "sub-query", "order by"])
def test_a_struct_field_is_read_by_its_own_name(project: Path, hive: str) -> None:
    columns, code = _converted(project, hive)

    assert list(columns) == ["job_id", "owner"]
    assert "UncheckedStatement" not in code


def test_two_fields_of_one_name_each_keep_a_column(project: Path) -> None:
    """Hive calls both owner, which a table can hold once."""
    columns, _ = _converted(project, (
        "SELECT r.job_id, r.tags[0].owner, r.tags[1].owner FROM ops.runs r"))

    assert len(columns) == 3


def test_an_original_with_a_cast_unnamed_is_refused_before_it_is_sent() -> None:
    lengths = statement(SELECT(RUNS.job_id, RUNS.mins), FROM(RUNS))

    with pytest.raises(ValueError, match="the original job_id and _c1"):
        compare_with_original(lengths, "SELECT job_id, CAST(mins AS INT) FROM ops.runs",
                              query=_sends_nothing)


# --- What an Unchecked derived table declares ------------------------------------------------


def test_a_calculation_with_no_name_is_declared_by_hives_name() -> None:
    totals = unchecked_derived(
        "totals", "SELECT job_id, SUM(mins) FROM ops.runs GROUP BY job_id",
        columns={"job_id": "bigint", "_c1": "bigint"})
    read = to_hive(statement(SELECT(totals.job_id, AS(totals._c1, "mins")),
                             FROM(totals, reads_all_partitions=True)))

    assert "totals.`_c1` AS mins" in read


def test_a_cast_isnt_read_by_the_name_of_its_column() -> None:
    """Hive has no such column there, and refuses the SQL sent."""
    with pytest.raises((ValueError, AttributeError), match="_c1"):
        lengths = unchecked_derived("lengths", "SELECT job_id, CAST(mins AS INT) FROM ops.runs",
                                    columns={"job_id": "bigint", "mins": "int"})
        statement(SELECT(lengths.mins), FROM(lengths, reads_all_partitions=True))


@pytest.mark.parametrize("text, declared", [
    ("SELECT job_id, SUM(mins) FROM ops.runs GROUP BY job_id", ["job_id"]),
    ("SELECT job_id, (mins) FROM ops.runs", ["job_id"]),
    ("SELECT job_id, CAST(mins AS INT) FROM ops.runs", ["job_id", "mins"])])
def test_a_table_file_hive_runs_today_still_runs(text: str, declared: list[str]) -> None:
    """Each was taken before, and its Statement reads job_id alone, which Hive gives."""
    kept = unchecked_derived("kept", text, columns=dict.fromkeys(declared))
    read = to_hive(statement(SELECT(kept.job_id), FROM(kept, reads_all_partitions=True)))

    assert read.endswith("SELECT\n  kept.job_id\nFROM kept")


# --- What a * stands for ---------------------------------------------------------------------


@pytest.mark.parametrize("hive", [
    f"SELECT * FROM {SEMI}", f"SELECT * FROM {ANTI}",
    f"WITH c AS (SELECT * FROM {SEMI}) SELECT * FROM c",
    f"SELECT c.* FROM (SELECT * FROM {ANTI}) c",
    f"INSERT OVERWRITE TABLE mart.slow SELECT * FROM {SEMI}",
    f"CREATE TABLE mart.slow AS SELECT * FROM {SEMI}"],
    ids=["semi", "anti", "with", "sub-query", "insert", "create as"])
def test_a_star_leaves_out_the_table_only_matched(project: Path, hive: str) -> None:
    columns, code = _converted(project, hive)

    assert columns == RUNS._columns
    assert "UncheckedStatement" not in code


def test_a_star_of_a_query_kept_whole_is_written_as_its_columns(project: Path) -> None:
    columns, code = _converted(project, f"SELECT r.* FROM ops.runs r {KEPT_WHOLE}")

    assert columns == RUNS._columns
    assert "_TYPE = None" not in code


@pytest.mark.parametrize("star", ["*", "r.*, t.*"])
def test_a_star_that_gives_one_name_twice_is_refused_with_what_to_do(
        project: Path, star: str) -> None:
    """A table holds job_id once, so no table can be made of it."""
    before = tree_state(project / "tables")

    with pytest.raises(ValueError, match=r"in place of the \*") as refused:
        _converted(project, f"SELECT {star} FROM ops.runs r JOIN ops.teams t "
                   "ON r.job_id = t.job_id")

    assert "job_id" in str(refused.value)
    assert tree_state(project / "tables") == before


@pytest.mark.parametrize("joined, more", [
    ("JOIN ops.teams t USING (job_id)", "team"),
    ("LATERAL VIEW EXPLODE(r.tags) x AS tag", "tag")], ids=["using", "lateral view"])
def test_a_star_is_refused_or_gives_hives_columns_never_one_called_star(
        project: Path, joined: str, more: str) -> None:
    try:
        columns, _ = _converted(project, f"SELECT * FROM ops.runs r {joined}")
    except ValueError as refused:
        assert "in place of the *" in str(refused)
    else:
        assert list(columns) == [*RUNS._columns, more]


def test_a_star_over_a_semi_join_is_the_same_query_as_its_first_tables_columns() -> None:
    ours = statement(SELECT(*all_columns(RUNS)), FROM(RUNS),
                     SEMI_JOIN(TEAMS, ON=equals(RUNS.job_id, TEAMS.job_id)))

    verdict = compare_hive(ours, "SELECT * FROM ops.runs LEFT SEMI JOIN ops.teams "
                                 "ON runs.job_id = teams.job_id")

    assert verdict.ok, verdict


@pytest.mark.parametrize("join, source", [(SEMI_JOIN, SEMI), (ANTI_JOIN, ANTI)],
                         ids=["semi", "anti"])
def test_an_originals_star_over_a_match_is_compared_by_its_first_tables_columns(
        join: Callable[..., Clause], source: str) -> None:
    """It was refused as the * of a table the Statement doesn't read."""
    ours = statement(SELECT(*all_columns(RUNS)), FROM(RUNS),
                     join(TEAMS, ON=equals(RUNS.job_id, TEAMS.job_id)))
    warehouse = StandIn()

    with pytest.raises(ValueError, match="your query gave back 0 columns"):
        compare_with_original(ours, f"SELECT * FROM {source}", query=warehouse)

    [sent] = warehouse.sent
    assert re.findall(r"from_original\.(\w+)", sent) == list(RUNS._columns)


@pytest.mark.parametrize("known", [["ops.runs", "ops.teams"], ["ops.runs"]],
                         ids=["both known", "the first alone known"])
@pytest.mark.parametrize("source", [SEMI, ANTI], ids=["semi", "anti"])
def test_sql_read_with_a_star_over_a_match_gives_the_first_tables_columns(
        source: str, known: list[str]) -> None:
    """The match's own columns were in the SQL shown as checked, and Hive refuses them there."""
    read = read_drawing(f"SELECT * FROM {source}", {name: KNOWN[name] for name in known})

    assert read.is_proven
    selected = read.sql.split("FROM")[0]
    assert re.findall(r"job_id_2|team", selected) == []
    assert re.findall(r"job_id|mins|note|tags", selected) == list(RUNS._columns)
