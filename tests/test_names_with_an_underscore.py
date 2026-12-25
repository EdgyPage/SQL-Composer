"""A name that starts with an underscore, such as `_c0`, Hive's own name for a column with none,
is in backticks wherever the Toolbox writes it (toolbox-9-build ticket 59): Hive's lexer has an
Identifier start with a letter or a digit, and refuses `SELECT _c0`.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import project_on_the_path
from sqlglot_composer import (
    AS, FROM, SELECT, WHERE, Project, Table, equals, onboarding, python_step, statement,
    to_hive,
)
from sqlglot_composer.admin import create_table
from sqlglot_composer.core.describe import StandIn, show_partitions
from sqlglot_composer.sql_builder.core.writing import read_hive, sql_text
from sqlglot_composer.python_steps import saving_hive
from sqlglot_composer.sql_builder.drawing import Drawing, Shape
from sqlglot_composer.sql_builder.hive_reader import read_drawing
from sqlglot_composer.sql_builder.hive_taken import drawing_of
from sqlglot_composer.sql_builder.saved_words import without_own_words
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook

odd = Table("ops._raw_runs", columns={"_c0": "bigint", "status": "string", "_dt": "string"},
            partitioned_by=["_dt"], location="/data/your_team/_raw_runs")
# A name that starts with an underscore outside backticks, and outside a text in quotes.
BARE = re.compile(r"(?<![\w`])_\w+")
TEXT = re.compile(r"'(?:[^'\\]|\\.)*'")


def check_quoted(hive: str, *names: str) -> None:
    """Each of `names` is there in backticks, and no name that starts so is without them."""
    assert [name for name in names if f"`{name}`" not in hive] == [], hive
    assert BARE.findall(TEXT.sub("''", hive)) == [], hive


def test_a_statement_quotes_it_as_a_column_an_alias_and_a_table() -> None:
    hive = to_hive(statement(SELECT(AS(odd._column("_c0"), "_first"), odd.status), FROM(odd),
                             WHERE(equals(odd._column("_dt"), "_a day"))))
    check_quoted(hive, "_c0", "_first", "_raw_runs", "_dt")
    assert "'_a day'" in hive


def test_create_table_and_show_partitions_quote_it() -> None:
    check_quoted(to_hive(create_table(odd)), "_c0", "_raw_runs", "_dt")
    assert show_partitions("ops._raw_runs") == "SHOW PARTITIONS ops.`_raw_runs`"


def test_hive_read_without_backticks_is_written_with_them() -> None:
    [tree] = read_hive("WITH _w AS (SELECT _c0 AS _n FROM ops.runs LATERAL VIEW EXPLODE(tags) "
                       "_t AS _tag) SELECT _w._n FROM _w WHERE _n > 1")
    check_quoted(sql_text(tree), "_w", "_c0", "_n", "_t", "_tag")


@pytest.mark.parametrize("columns", [" AS `date`", " AS `date`, tag", ""])
def test_a_lateral_view_keeps_the_backticks_of_its_alias(columns: str) -> None:
    """sqlglot writes that alias alone as it is, `order` too."""
    for alias, quoted in (("`order`", "`order`"), ("_t", "`_t`"), ("t", "t")):
        [tree] = read_hive(f"SELECT 1 FROM ops.runs LATERAL VIEW OUTER EXPLODE(tags) {alias}"
                           f"{columns}")
        written = sql_text(tree)
        assert written.endswith(f"EXPLODE(tags) {quoted}{columns}")
        assert sql_text(read_hive(written)[0]) == written


def test_the_rows_a_python_step_saves_are_saved_under_such_names() -> None:
    """And under Hive's own words, which this INSERT alone wrote as they are."""
    saved_to = Table("mart._marks", columns={"_c0": "bigint", "order": "string"},
                     location="/data/your_team/_marks")

    def mark(rows: pd.DataFrame) -> pd.DataFrame:
        return rows

    step = python_step(mark, reads=[odd], writes=saved_to)
    hive = saving_hive(step, pd.DataFrame({"_c0": [1], "order": ["a"]}), "run")
    check_quoted(hive, "_marks", "_c0", "order")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.chdir(tmp_path)
    with project_on_the_path(tmp_path, ("tables",)):
        Project.start()
        monkeypatch.chdir(tmp_path / "admin")
        Path("databases.py").write_text(
            'DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}\n'
            'PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}\n',
            encoding="utf-8")
        yield tmp_path


def test_convert_quotes_it(project: Path) -> None:
    onboarding.convert("slow", "SELECT r.`_c0`, MAX(r.status) AS `_top` FROM ops.`_raw_runs` r "
                       "WHERE r.`_dt` = '2026-09-24' GROUP BY r.`_c0`", query=StandIn(odd))
    exported = (project / "tables/mart_dev/slow.hql").read_text(encoding="utf-8")
    code = "\n".join(line for line in exported.splitlines() if not line.startswith("--"))
    check_quoted(code, "_c0", "_top", "_raw_runs", "_dt")


def test_n1_a_workbooks_hive_quotes_it() -> None:
    drawing = Drawing()
    drawing.add_table("runs", "_c0,mins\n1,2\n3,4")
    drawing.shapes = [Shape("new_column", {"name": "_twice", "formula": "[@mins]*2+[@[_c0]]"})]
    book = read_workbook(drawing.workbook())
    [hive] = hive_texts(workbook_hive(book, database="ops")).values()
    check_quoted(hive, "_c0", "_twice")


def test_sql_builder_quotes_it_in_what_it_shows_and_saves() -> None:
    read = read_drawing("WITH _w AS (SELECT status, COUNT(*) AS n FROM ops._raw_runs GROUP BY "
                        "status) SELECT x.status, x.n, UPPER(y.status) FROM _w x JOIN _w y "
                        "ON x.n = y.n")
    assert read.is_proven
    check_quoted(read.sql, "_w", "_raw_runs", "_c2")
    drawing = drawing_of(read, Drawing())
    assert drawing.lines[0].name == "_w"
    text = drawing.sql_to_save()
    check_quoted(without_own_words(text).text, "_w", "_raw_runs", "_c2")
    assert drawing_of(read_drawing(text), drawing).sql_to_save() == text
