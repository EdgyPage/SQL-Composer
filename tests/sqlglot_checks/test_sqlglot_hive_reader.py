"""SQL in, shapes out (toolbox-9-build tickets 59 and 69): `hive_reader.py`'s `read_drawing`
gives the drawing of someone's SQL, and SQL Builder's Read SQL part puts it in yours.

Every query of the repo's own collections is read: those of the evaluations, the convert
tests, `fixtures/work_style_queries.hql` and the Hive corpus. Each gives a drawing seen to
give its rows, its parts no shape says named, or says what to give or change; none is unproven,
and the counts are held here. Of the corpus a run on this computer reads every fourth, and CI
all of it.
"""

from __future__ import annotations

import ast
import contextlib
import os
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import snapshot_recorder
from builder_notebook import (
    control, controls, give_file, new_builder, note_of, press, set_to, words_of,
)
from sqlglot import exp
from sqlglot.errors import SqlglotError
from test_sql_builder import DRAWN
from test_sql_builder_lines import (
    DRAWN as LINES_DRAWN, WITH_FORMULAS, FAILED as FAILED_RUNS, draw, grouped, join, lines_of,
    new_column, pick,
)

from excel_eval_tasks import TASKS
from formula_workbook import saved

from sqlglot_composer import SQLBuilder
from sqlglot_composer.sql_builder.core.writing import read_hive, sql_text
from sqlglot_composer.sql_builder.hive_executor import run_on_executor
from sqlglot_composer.onboarding.workbook_conversion import workbook_finals
from sqlglot_composer.sql_builder.drawing import CannotDraw, Drawing, Shape
from sqlglot_composer.sql_builder.hive_check import CannotTell, gives_the_same_rows
from sqlglot_composer.sql_builder.hive_reader import ReadDrawing, read_drawing
from sqlglot_composer.sql_builder.hive_taken import (
    drawing_of, lines_about_sql_read, tables_known, workbook_results,
)
from sqlglot_composer.sql_builder.pasted import PastedTable, pasted_text
from sqlglot_composer.sql_builder.saved_words import without_own_words
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook

TESTS = Path(__file__).resolve().parents[1]
RUNS = "run_id,job_id,status,mins,dt"
ALL_OF_IT = bool(os.environ.get("CI"))


def kinds(read: ReadDrawing) -> dict[str, tuple[str, list[str]]]:
    """Each line: what it starts from, and its shapes' kinds."""
    return {line.name: (line.start, [shape.kind for shape in line.shapes])
            for line in read.lines}


def written(read: ReadDrawing) -> list[str]:
    """The SQL of each shape kept as written."""
    found = []
    for line in read.lines:
        found += [shape.answers["written"] for shape in line.shapes
                  if shape.kind == "as_written"]
    return found


# --- SQL Builder's own SQL --------------------------------------------------------------------

# Drawings whose SQL is written the same by other answers: digits, or true, as text, which the
# column's own rows say at first and quotes say for good, and a column named in other letters.
SAID_ANOTHER_WAY = ("true among other text", "digits in quotes", "digits beside a leading zero",
                    "a column named in other letters")


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_a_drawing_saved_as_sql_opens_as_the_same_shapes_and_saves_the_same(
        drawn: str) -> None:
    work, _ = DRAWN[drawn]
    drawing = Drawing()
    drawing.sources, drawing.start = dict(work.sources), list(work.sources)[0]
    drawing.database = "ops"
    drawing.shapes = [Shape(kind, answers) for kind, answers in work.shapes]
    sql = drawing.sql_to_save()
    read = read_drawing(sql, {name: drawing.table(name) for name in drawing.sources})
    again = drawing_of(read, drawing)
    assert read.is_proven and read.left_out == []
    assert again.sql_to_save() == sql
    shapes = [(shape.kind, shape.answers) for shape in again.shapes]
    if drawn in SAID_ANOTHER_WAY:
        assert [kind for kind, _ in shapes] == [shape.kind for shape in drawing.shapes]
    else:
        assert shapes == [(shape.kind, shape.answers) for shape in drawing.shapes]


def opened_from_its_sql(drawing: Drawing) -> Drawing:
    """A drawing saved as a .hql and opened from it, with its tables' CSVs still in."""
    read = read_drawing(drawing.sql_to_save(), tables_known(drawing))
    assert read.is_proven and read.left_out == []
    return drawing_of(read, drawing)


SEVERAL = {name: lines for name, (lines, *_) in {**LINES_DRAWN, **WITH_FORMULAS}.items()}
# The one drawing here whose SQL another order gives too: a Pick before a Join, or after it.
IN_ANOTHER_ORDER = "on a table another line starts from"


@pytest.mark.parametrize("drawn", list(SEVERAL))
def test_a_drawing_of_several_lines_saved_as_sql_opens_as_the_same_lines(drawn: str) -> None:
    builder = draw(SEVERAL[drawn])
    drawing = builder.drawing
    first, second, *_ = drawing.sql_to_save().splitlines()
    names = ", ".join(line.name for line in drawing.lines)
    assert re.fullmatch(r"-- Made with SQL Builder \d+\.\d+\.", first)
    assert second == f"-- Lines drawn in SQL Builder, in order (keep this line): {names}"
    again = opened_from_its_sql(drawing)
    assert again.sql_to_save() == drawing.sql_to_save()
    assert (again.result, again.shown) == (drawing.result, drawing.result)
    before = lines_of(builder)
    builder.drawing = again
    after = lines_of(builder)
    for lines in (before, after):
        for _, _, shapes in lines:
            for _, answers in shapes:
                if "formula" in answers:  # a space after a comma says nothing
                    answers["formula"] = answers["formula"].replace(", ", ",")
    if drawn == IN_ANOTHER_ORDER:
        assert [line[:2] for line in after] == [line[:2] for line in before]
    else:
        assert after == before


@pytest.mark.parametrize("formula", [
    'SUMIFS(runs[mins], runs[job_id], [@job_id], runs[status], "FAILED")',
    "COUNTIFS(runs[job_id], [@job_id])/60", "AVERAGEIFS(runs[mins], runs[job_id], [@job_id])",
    "SUM(runs[mins])", "COUNTA(runs[run_id])",
    "XLOOKUP([@job_id], runs[job_id], runs[mins], 0)"])
def test_a_formula_that_reads_another_table_opens_as_that_formula(formula: str) -> None:
    drawing = draw([("result", "jobs", [new_column("found", formula)])]).drawing
    again = opened_from_its_sql(drawing)
    assert [shape.answers for shape in again.shapes] == [{"name": "found", "formula": formula}]
    assert again.sql_to_save() == drawing.sql_to_save()


@pytest.mark.parametrize("kind", ["Inner", "LeftOuter", "RightOuter", "FullOuter", "LeftAnti"])
def test_a_join_of_each_kind_opens_as_that_kind(kind: str) -> None:
    columns = [] if kind == "LeftAnti" else ["team"]
    kept = [] if kind in ("Inner", "LeftOuter") else [FAILED_RUNS]
    joined = join("jobs", *columns)[1] | {"kind": kind}
    drawing = draw([("result", "runs", [*kept, ("join", joined)])]).drawing
    again = opened_from_its_sql(drawing)
    assert [shape.kind for shape in again.shapes] == [shape.kind for shape in drawing.shapes]
    assert again.shapes[-1].answers == joined
    assert again.sql_to_save() == drawing.sql_to_save()


def test_a_pick_after_a_new_column_opens_after_it() -> None:
    drawing = draw([("result", "runs", [new_column("twice", "[@mins]*2"),
                                        pick("run_id", "twice")])]).drawing
    again = opened_from_its_sql(drawing)
    assert again.lines == drawing.lines and again.sql_to_save() == drawing.sql_to_save()


def test_a_pick_before_a_new_column_saves_no_query_around_it() -> None:
    drawing = draw([("result", "runs", [pick("run_id", "mins"),
                                        new_column("twice", "[@mins]*2")])]).drawing
    assert "WITH" not in drawing.sql_to_save()
    again = opened_from_its_sql(drawing)
    assert [shape.kind for shape in again.shapes] == ["pick", "new_column"]
    assert again.sql_to_save() == drawing.sql_to_save()


def test_a_line_the_saved_one_does_not_read_changes_nothing_of_its_sql() -> None:
    of_runs = [new_column("twice", "[@mins]*2"), pick("run_id", "twice")]
    alone = draw([("doubled", "runs", of_runs)]).drawing
    beside = draw([("other", "runs", [grouped([], ("n", "Count rows", ""))]),
                   ("doubled", "runs", of_runs)]).drawing
    assert beside.sql_to_save() == alone.sql_to_save()
    assert [line.name for line in opened_from_its_sql(beside).lines] == ["result"]


# --- The queries of the repo ------------------------------------------------------------------


def queries_in(texts: list[str]) -> list[str]:
    """Each different query that reads a table in texts of SQL, a Hive variable or a Script tag
    in one a plain x."""
    found: dict[str, None] = {}
    for text in texts:
        text = re.sub(r"\$\{[^}]*\}|<PARM[^>]*/>", "x", text)
        try:
            trees = read_hive(text)
        except SqlglotError:
            continue
        for tree in trees:
            query = tree
            if isinstance(tree, (exp.Insert, exp.Create)):
                query = tree.args.get("expression")
            if isinstance(query, exp.Query) and query.find(exp.From):
                try:
                    found[sql_text(query)] = None
                except SqlglotError:
                    continue  # a STRUCT, which the Toolbox reads and can't write
    return list(found)


def texts_in(*paths: Path) -> list[str]:
    """Each text of these Python files that holds a query."""
    texts = []
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            is_text = isinstance(node, ast.Constant) and isinstance(node.value, str)
            if is_text and re.search(r"\bSELECT\b", node.value) and (
                    re.search(r"\bFROM\b", node.value)):
                texts.append(node.value)
    return texts


def corpus_queries() -> list[str]:
    text = (TESTS / "hive_corpus" / "sqlglot_composer.txt").read_text(encoding="utf-8")
    statements = re.split(r"^-- Statement \d+: to_hive$", text, flags=re.MULTILINE)[1:]
    return queries_in([re.split(r"^(?:-- |== )", each, maxsplit=1, flags=re.MULTILINE)[0]
                       for each in statements])


def outcomes(queries: list[str]) -> Counter[str]:
    """How many queries are drawn whole, how many with parts as written, and how many are asked
    about or refused. Fails on one unproven, which would be a drawing that may be wrong."""
    counts: Counter[str] = Counter()
    for query in queries:
        try:
            with snapshot_recorder.nothing_shown():
                read = read_drawing(query)
        except CannotDraw as why:
            counts["asks" if "inputs/" in str(why) else "refused"] += 1
            continue
        assert read.is_proven, f"{read.why_unproven}: {query}"
        assert drawing_of(read, Drawing()).lines == read.lines  # whatever they are
        counts["in several lines"] += len(read.lines) > 1
        assert all(why_and_sql.count(": ") >= 2 for why_and_sql in read.as_written())
        counts["with parts as written" if read.as_written() else "drawn whole"] += 1
    return counts


def test_the_queries_of_the_evaluations_are_drawn() -> None:
    tools = TESTS.parent / "tools"
    paths = [tools / name for name in ("copilot_eval_tasks.py", "usability_scenarios.py")]
    counts = outcomes(queries_in(texts_in(*[path for path in paths if path.exists()])))
    assert counts == {"drawn whole": 16, "with parts as written": 2, "in several lines": 0}


def test_queries_written_as_people_write_them_are_drawn() -> None:
    text = (TESTS / "fixtures" / "work_style_queries.hql").read_text(encoding="utf-8")
    counts = outcomes(queries_in([text]))
    assert counts == {"drawn whole": 87, "with parts as written": 9, "asks": 7,
                      "in several lines": 4}


def test_the_queries_the_convert_tests_convert_are_drawn() -> None:
    """More tests may bring more queries, so the counts are the fewest drawn and the most
    turned away."""
    counts = outcomes(queries_in(texts_in(*sorted(TESTS.glob("test_convert*.py")))))
    assert counts["drawn whole"] >= 110 and counts["with parts as written"] >= 35
    assert counts["in several lines"] >= 10
    assert counts["asks"] + counts["refused"] <= 20


@pytest.mark.parametrize("part", range(4 if ALL_OF_IT else 1))
def test_the_queries_of_the_hive_corpus_are_drawn(part: int) -> None:
    """The corpus grows with the tests, so the count is the fewest drawn whole: 160 of the 390
    on 2026-12-24, 34 to 45 a part."""
    queries = corpus_queries()[part::4]
    counts = outcomes(queries)
    assert counts["refused"] + counts["asks"] <= 1 and len(queries) > 90
    assert counts["drawn whole"] >= 30


# --- What is drawn, and what is kept as written -----------------------------------------------


def test_one_select_is_one_line_of_shapes_in_the_order_hive_works_it_out() -> None:
    read = read_drawing(
        "SELECT j.team, COUNT(*) AS runs FROM ops.job_runs r JOIN ops.jobs j ON r.job_id = "
        "j.job_id WHERE r.status = 'FAILED' GROUP BY j.team HAVING COUNT(*) > 2")
    assert kinds(read) == {"result": ("job_runs", ["pick", "join", "filter", "group",
                                                   "filter"])}
    assert read.tables == {"job_runs": ["job_id", "status"], "jobs": ["team", "job_id"]}
    assert read.names["jobs"] == {"database": "ops", "table": "jobs"}


def test_a_query_of_the_with_read_once_goes_on_in_the_line_that_reads_it() -> None:
    read = read_drawing("WITH ok AS (SELECT job_id, mins FROM ops.runs WHERE status = 'OK') "
                        "SELECT job_id, SUM(mins) AS total FROM ok GROUP BY job_id")
    assert kinds(read) == {"result": ("runs", ["filter", "group"])}


def test_a_query_read_twice_or_joined_is_a_line_of_its_name() -> None:
    read = read_drawing("WITH totals AS (SELECT id, SUM(n) AS n FROM ops.a GROUP BY id) "
                        "SELECT x.id, y.n AS before FROM totals x JOIN totals y ON x.id = y.id")
    assert list(kinds(read)) == ["totals", "result"]
    [join] = [shape for shape in read.lines[1].shapes if shape.kind == "join"]
    assert read.lines[1].start == join.answers["other"] == "totals"
    assert read.is_proven


def test_the_first_row_of_each_group_is_a_keep() -> None:
    read = read_drawing(
        "SELECT id, dt FROM (SELECT id, dt, ROW_NUMBER() OVER (PARTITION BY id ORDER BY dt "
        "DESC) AS n FROM ops.a) t WHERE n = 1")
    [shape, *_] = read.lines[0].shapes
    assert (shape.kind, shape.answers["count"], shape.answers["number"]["keeps"]) == (
        "keep", "1", False)


@pytest.mark.parametrize("sql, kept", [
    ("SELECT id, tag FROM ops.a LATERAL VIEW EXPLODE(tags) t AS tag", "LATERAL VIEW"),
    ("SELECT id FROM ops.a WHERE status RLIKE '^F'", "RLIKE"),
    ("SELECT id FROM ops.a WHERE n > (SELECT AVG(n) FROM ops.b)", "(SELECT AVG(n) FROM b)"),
    ("SELECT id, LAG(n) OVER (PARTITION BY id ORDER BY dt) AS p FROM ops.a", "LAG(n)"),
    ("SELECT a.id FROM ops.a a JOIN ops.b b ON a.n < b.n", "rows_before.n < b.n"),
    ("SELECT id FROM ops.a ORDER BY id LIMIT 5", "ORDER BY id LIMIT 5"),
    ("SELECT id, COUNT(status) AS c FROM ops.a GROUP BY id", "COUNT(status)"),
    ("SELECT id FROM ops.a EXCEPT SELECT id FROM ops.b", "EXCEPT")])
def test_a_part_no_shape_says_is_kept_as_written_with_why(sql: str, kept: str) -> None:
    read = read_drawing(sql)
    assert read.is_proven
    [code] = written(read)
    assert kept in code
    [said] = read.as_written()
    assert said.startswith("result, step ") and code in said
    assert re.search(r"\bno step|\bno New column|\balone\b|\bno such\b", said)


def test_a_drawing_with_parts_as_written_opens_again_from_its_workbook() -> None:
    read = read_drawing(
        "SELECT id, LAG(n) OVER (PARTITION BY id ORDER BY dt) AS p FROM ops.a WHERE status "
        "RLIKE '^\"F' AND id IN (SELECT id FROM ops.b) ORDER BY id")
    drawing, again = drawing_of(read, Drawing()), Drawing()
    again.open_workbook(drawing.workbook())
    assert [(shape.kind, shape.answers) for shape in again.shapes] == [
        (shape.kind, shape.answers) for shape in drawing.shapes]


def test_a_table_renamed_is_renamed_in_what_is_kept_as_written() -> None:
    read = read_drawing("SELECT id FROM ops.a WHERE id IN (SELECT id FROM ops.b)")
    drawing = drawing_of(read, Drawing())
    drawing.rename_table("b", "others")
    assert drawing.why_not_saved() == "" and "FROM ops.others" in drawing.sql_to_save()
    with pytest.raises(CannotDraw, match="uses others"):
        drawing.take_table_off("others")


def test_a_not_equal_of_sql_leaves_the_blanks_out_and_a_blank_kept_is_sql_builders() -> None:
    plain, kept = [read_drawing(f"SELECT id FROM ops.a WHERE {condition}").lines[0].shapes[0]
                   for condition in ("s <> 'x'", "s <> 'x' OR s IS NULL")]
    assert [item["comparison"] for item in plain.answers["conditions"]["items"]] == [
        "<>", "is not blank"]
    assert [item["comparison"] for item in kept.answers["conditions"]["items"]] == ["<>"]


def test_a_query_inside_with_the_alias_of_the_one_around_it_keeps_its_own_columns() -> None:
    """Each table's columns are its own: the inner dt was once read as the outer one's."""
    read = read_drawing("SELECT id FROM ops.a WHERE dt = (SELECT MAX(dt) FROM ops.a)")
    assert written(read) == ["dt = (SELECT MAX(dt) FROM a)"]
    assert read.is_proven


SEVERAL_LINES = {
    "a WITH's queries joined": (
        "WITH a AS (SELECT job_id, COUNT(*) AS n FROM ops.runs GROUP BY job_id), b AS (SELECT "
        "job_id, MAX(cost) AS top FROM ops.jobs GROUP BY job_id) SELECT a.job_id, a.n, b.top "
        "FROM a LEFT JOIN b ON a.job_id = b.job_id", ["b", "result"]),
    "two queries in brackets joined": (
        "SELECT a.job_id, a.n, b.top FROM (SELECT job_id, COUNT(*) AS n FROM ops.runs GROUP BY "
        "job_id) a JOIN (SELECT job_id, MAX(cost) AS top FROM ops.jobs GROUP BY job_id) b ON "
        "a.job_id = b.job_id", ["b", "result"]),
    "a query of the WITH read twice": (
        "WITH t AS (SELECT job_id, COUNT(*) AS n FROM ops.runs GROUP BY job_id) SELECT "
        "x.job_id, y.n AS most FROM t x JOIN t y ON x.job_id = y.job_id WHERE x.n > 1",
        ["t", "result"]),
    "two queries stacked": (
        "WITH a AS (SELECT job_id, status FROM ops.runs WHERE mins > 1), b AS (SELECT job_id, "
        "status FROM ops.jobs WHERE cost > 1) SELECT job_id, status FROM a UNION ALL SELECT "
        "job_id, status FROM b", ["b", "result"])}


@pytest.mark.parametrize("sql, names", SEVERAL_LINES.values(), ids=SEVERAL_LINES)
def test_sql_of_several_queries_is_a_drawing_of_several_lines(sql: str, names: list[str]
                                                              ) -> None:
    known = {f"ops.{name}": table for name, table in TABLES.items()}
    read = read_drawing(sql, known)
    drawing = filled(drawing_of(read, Drawing()))
    assert [line.name for line in drawing.lines] == names and drawing.result == "result"
    assert read.is_proven and read.as_written() == []
    shown = drawing.answered()["shapes"][-1]["rows"]
    assert Counter(map(tuple, shown)) == rows_on_sqlite(sql)
    assert rows_on_sqlite(drawing.sql_to_save()) == rows_on_sqlite(sql)
    again = opened_from_its_sql(drawing)
    assert again.lines == drawing.lines and again.sql_to_save() == drawing.sql_to_save()


def test_a_table_beside_the_sql_gives_way_to_a_line_of_its_name() -> None:
    """Your drawing's own table stays, under another name, where the SQL's WITH has it."""
    drawing = Drawing()
    drawing.add_table("totals", "a,b\n1,2")
    drawing.database = "ops"
    taken = drawing_of(read_drawing(SEVERAL_LINES["a query of the WITH read twice"][0].replace(
        "WITH t ", "WITH totals ").replace("FROM t ", "FROM totals ").replace(
        "JOIN t ", "JOIN totals ")), drawing)
    assert [line.name for line in taken.lines] == ["totals", "result"]
    assert taken.names["totals_2"] == {"table": "totals"} and "totals" not in taken.sources
    assert taken.why_not_saved() == ""


# --- The SQL it shows and saves, and the rows shown -------------------------------------------

JOB_RUNS = PastedTable(["run_id", "job_id", "status", "mins", "cost", "owner"], [
    dict(zip(("run_id", "job_id", "status", "mins", "cost", "owner"), row)) for row in (
        (1, 1, "OK", 3, 9.5, "ann"), (2, 1, None, 5, 7.5, "ann"),
        (3, 2, "OK", None, 8.5, "bob"), (4, 2, "LATE", 8, 5.75, "bob"),
        (5, 3, "OK", 2, 31.0, "Cy"), (6, None, "LATE", 1, None, None),
        (7, 4, None, 4, 14.0, None))])
JOBS = PastedTable(["job_id", "status", "cost", "owner"], [
    dict(zip(("job_id", "status", "cost", "owner"), row)) for row in (
        (1, "OK", 9.5, "bob"), (2, "OFF", 1.0, "ann"), (3, "OK", None, None),
        (9, "OK", 5.75, "Cy"))])
TABLES = {"runs": JOB_RUNS, "jobs": JOBS}


def rows_on_sqlite(sql: str) -> Counter[tuple[object, ...]]:
    """The rows a query over ops.runs and ops.jobs gives on sqlite, which shares no code with
    the executor SQL Builder runs."""
    with contextlib.closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("ATTACH ':memory:' AS ops")
        for name, table in TABLES.items():
            connection.execute(f"CREATE TABLE ops.{name} ({', '.join(table.columns)})")
            connection.executemany(
                f"INSERT INTO ops.{name} VALUES ({', '.join('?' * len(table.columns))})",
                [tuple(row.values()) for row in table.rows])
        query = read_hive(sql)[0].sql(dialect="sqlite")
        return Counter(connection.execute(query).fetchall())


def filled(drawing: Drawing) -> Drawing:
    """The drawing, each of its tables with the rows of its CSV."""
    for name in list(drawing.sources):
        drawing.change_rows(name, pasted_text(TABLES[name]))
    return drawing


WORKED_OUT = [
    "SELECT UPPER(status) AS status, COUNT(*) AS n FROM ops.runs GROUP BY UPPER(status)",
    "SELECT run_id, mins + cost AS t FROM ops.runs",
    "SELECT run_id, IF(status <> 'OK', 'a', 'b') AS k FROM ops.runs",
    "SELECT run_id, status, status AS again FROM ops.runs",
    "SELECT run_id, 1 AS one FROM ops.runs",
    "SELECT run_id, ROUND(cost, 1) AS k, LENGTH(status) AS mins FROM ops.runs",
    "SELECT run_id, SUM(mins) OVER (PARTITION BY owner) AS total FROM ops.runs",
    "SELECT owner, SUM(cost) / SUM(mins) AS per FROM ops.runs GROUP BY owner HAVING per < 2",
    "SELECT a.run_id, b.job_id FROM ops.runs a, ops.jobs b WHERE a.job_id = b.job_id "
    "AND b.status = 'OK'",
    "SELECT a.run_id, b.job_id FROM ops.runs a CROSS JOIN ops.jobs b WHERE a.cost = b.cost",
    "SELECT a.run_id, b.owner FROM ops.runs a JOIN ops.jobs b ON a.job_id = b.job_id "
    "OR a.owner = b.owner",
    "SELECT run_id FROM ops.runs CLUSTER BY run_id",
    "SELECT run_id, mins FROM ops.runs DISTRIBUTE BY mins",
    "SELECT COUNT(*) FROM ops.runs", "SELECT COUNT(*) AS n FROM ops.runs HAVING COUNT(*) > 1",
    "SELECT run_id FROM ops.runs WHERE EXISTS (SELECT 1 FROM ops.jobs)",
    "SELECT run_id, (SELECT MAX(cost) FROM ops.jobs) AS mx FROM ops.runs",
    "SELECT run_id, (SELECT MAX(j.cost) FROM ops.jobs j WHERE j.job_id = r.job_id) AS mx "
    "FROM ops.runs r",
    "SELECT job_id, SUM(mins) AS mins FROM ops.runs GROUP BY job_id HAVING SUM(mins) > 2",
    "SELECT status, COLLECTED FROM (SELECT status, MAX(owner) AS collected FROM ops.runs "
    "WHERE mins > 1 GROUP BY status) t"]


@pytest.mark.parametrize("sql", WORKED_OUT)
def test_the_sql_shown_runs_and_the_sql_saved_stays_once_the_csvs_are_in(sql: str) -> None:
    """The SQL the tab shows was run nowhere, and read a WITH's table as the real one; and a
    CSV's blanks, or its columns the SQL doesn't name, then changed what was saved."""
    read = read_drawing(sql)
    assert read.is_proven
    assert rows_on_sqlite(read.sql) == rows_on_sqlite(sql)
    drawing = drawing_of(read, Drawing())
    saved_first = drawing.sql_to_save()
    # What is on top says which rows it was tried on.
    assert without_own_words(filled(drawing).sql_to_save()) == without_own_words(saved_first)
    shown = drawing.answered()["shapes"][-1]
    assert Counter(map(tuple, shown["rows"])) == rows_on_sqlite(sql)
    again = drawing_of(read_drawing(saved_first), Drawing())
    assert again.sql_to_save() == saved_first


def test_each_line_of_a_script_reads_the_real_table_and_its_own_with() -> None:
    sql = ("SELECT run_id, 1 AS k FROM ops.runs WHERE mins > 1 UNION ALL "
           "SELECT run_id, 2 AS k FROM ops.runs WHERE mins > 2")
    read = read_drawing(sql)
    assert len(read.lines) == 2 and read.is_proven
    assert rows_on_sqlite(read.sql) == rows_on_sqlite(sql)


def test_a_name_that_is_one_of_hives_own_words_is_in_backticks() -> None:
    read = read_drawing("SELECT o.id FROM ops.`order` o LEFT JOIN ops.b ON o.`date` < b.`end` "
                        "WHERE o.id IN (SELECT `user` FROM ops.`table`)")
    for sql in (read.sql, drawing_of(read, Drawing()).sql_to_save()):
        assert "ops.`order`" in sql and "`date` < b.`end`" in sql and "`user`" in sql
        assert "ops.`table` AS `table`" in sql


def test_a_table_whose_columns_the_sql_never_names_takes_its_csv() -> None:
    read = read_drawing("SELECT COUNT(*) AS n FROM ops.runs")
    assert kinds(read) == {"result": ("runs", ["group"])} and read.tables == {"runs": []}
    assert "any_column" not in read.sql + drawing_of(read, Drawing()).sql_to_save()


def test_a_new_column_a_blank_would_change_is_kept_as_written_with_why() -> None:
    sql = "SELECT run_id, UPPER(status) AS k FROM ops.runs"
    [said] = read_drawing(sql).as_written()
    assert "once a row has a blank" in said and "UPPER(status)" in said


def test_a_new_column_over_rows_with_no_blank_says_what_one_would_change() -> None:
    known = {"ops.runs": PastedTable(["run_id", "status"], [{"run_id": 1, "status": "OK"}])}
    read = read_drawing("SELECT run_id, UPPER(status) AS k, 'x' AS q FROM ops.runs", known)
    assert kinds(read)["result"][1] == ["new_column", "new_column", "pick"]
    assert read.changed_by_blanks == ["k"]
    assert "the SQL of k changes: it says COALESCE" in " ".join(lines_about_sql_read(read))
    quiet = read_drawing("SELECT run_id, 'x' AS q FROM ops.runs", known)
    assert "COALESCE" not in " ".join(lines_about_sql_read(quiet))


@pytest.mark.parametrize("value", [" OK", "OK ", " ", "", "=A1", "12", 'a "b" '])
def test_a_text_is_the_same_once_saved_as_excel_and_opened(value: str) -> None:
    read = read_drawing(f"SELECT run_id, '{value}' AS e FROM ops.runs WHERE status = '{value}'",
                        {"ops.runs": JOB_RUNS})
    drawing, again = drawing_of(read, Drawing()), Drawing()
    again.open_workbook(drawing.workbook())
    again.database = "ops"
    assert again.sql_to_save() == drawing.sql_to_save()
    assert f"'{value}'" in again.sql_to_save()


def test_a_new_column_whose_text_starts_with_an_equals_sign_opens_again() -> None:
    read = read_drawing("SELECT run_id, 'x' AS q, '=A1' AS e FROM ops.runs",
                        {"ops.runs": JOB_RUNS})
    drawing, again = filled(drawing_of(read, Drawing())), Drawing()
    again.open_workbook(drawing.workbook())
    assert [(shape.kind, shape.answers) for shape in again.shapes] == [
        (shape.kind, shape.answers) for shape in drawing.shapes]


def test_a_pasted_text_that_starts_with_an_equals_sign_is_no_formula_once_opened() -> None:
    drawing, again = Drawing(), Drawing()
    drawing.add_table("runs", "run_id,note\n1,=A1\n2,ok")
    drawing.shapes = [Shape("pick", {"columns": ["note"], "renames": {}})]
    again.open_workbook(drawing.workbook())
    assert [row["note"] for row in again.table("runs").rows] == ["=A1", "ok"]


@pytest.mark.parametrize("known", [None, {"ops.runs": JOB_RUNS}])
def test_hives_own_columns_are_no_tables(known: dict[str, PastedTable] | None) -> None:
    grouped = read_drawing(
        "SELECT owner, status, COUNT(*) AS n, GROUPING__ID AS g FROM ops.runs GROUP BY owner, "
        "status GROUPING SETS ((owner), (owner, status))", known)
    file = read_drawing("SELECT r.run_id, r.INPUT__FILE__NAME AS f FROM ops.runs r", known)
    for read in (grouped, file):
        assert read.is_proven and read.lines[0].shapes[-1].kind == "as_written"
        assert not any("__" in column for column in read.tables["runs"])


def test_an_insert_of_several_tables_is_refused_for_what_it_is() -> None:
    with pytest.raises(CannotDraw, match="starts with its FROM"):
        read_drawing("FROM ops.runs INSERT OVERWRITE TABLE mart.a SELECT run_id INSERT "
                     "OVERWRITE TABLE mart.b SELECT job_id")


def test_a_total_in_a_having_is_of_the_tables_column() -> None:
    read = read_drawing(
        "SELECT job_id, SUM(mins) AS mins FROM ops.runs GROUP BY job_id HAVING SUM(mins) > 2")
    assert kinds(read) == {"result": ("runs", ["group", "filter"])}


@pytest.mark.parametrize("sql", [
    "SELECT run_id FROM ops.runs WHERE job_id IN (SELECT job_id FROM ops.jobs)",
    "SELECT owner FROM ops.runs WHERE EXISTS (SELECT 1 FROM ops.jobs WHERE cost = job_id)"])
def test_a_column_taken_for_the_inner_tables_is_said(sql: str) -> None:
    said = " ".join(lines_about_sql_read(read_drawing(sql)))
    assert "job_id, in the query inside this SQL, is taken for a column of ops.jobs" in said
    known = {f"ops.{name}": table for name, table in TABLES.items()}
    assert "taken for" not in " ".join(lines_about_sql_read(read_drawing(sql, known)))


def test_an_error_no_one_foresaw_is_said_in_the_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    def stop(*given: object) -> None:
        raise IndexError("list index out of range")
    monkeypatch.setattr("sqlglot_composer.sql_builder.hive_reader._drawing_read", stop)
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    assert "can't draw this SQL" in note_of(builder) and "index" not in note_of(builder)


# --- The executor, on what the reader's check and the rows shown rest on ----------------------


@pytest.mark.parametrize("sql", [
    "SELECT owner, SUM(cost) AS cost FROM ops.runs GROUP BY owner HAVING SUM(cost) > 12 "
    "AND owner <> 'ann'",
    "SELECT owner, COUNT(*) AS n FROM ops.runs GROUP BY owner HAVING COUNT(*) > 0 "
    "AND (owner = 'bob' OR owner = 'Cy')",
    "SELECT owner, SUM(cost) AS t FROM ops.runs GROUP BY owner HAVING t > 30 OR owner = 'ann'",
    "SELECT SUM(cost) AS job_id, job_id AS cost FROM ops.runs GROUP BY job_id "
    "HAVING SUM(cost) > 12",
    "SELECT DISTINCT COUNT(*) AS n FROM ops.runs GROUP BY owner HAVING owner <> 'Cy'",
    "SELECT r.owner, j.status, COUNT(*) AS n FROM ops.runs r JOIN ops.jobs j ON r.job_id = "
    "j.job_id GROUP BY r.owner, j.status HAVING COUNT(*) > 1 AND j.status = 'OK'",
    "SELECT owner, SUM(cost) AS t FROM ops.runs GROUP BY owner HAVING SUM(cost) > 1 AND owner "
    "<> 'Cy' ORDER BY COUNT(*) DESC, owner LIMIT 1",
    "WITH g AS (SELECT owner, SUM(cost) AS t FROM ops.runs GROUP BY owner HAVING SUM(cost) > 5 "
    "AND owner <> 'ann') SELECT owner FROM g WHERE t < 20",
    "SELECT owner, SUM(cost) AS t FROM ops.runs GROUP BY owner HAVING SUM(cost) > 1 AND owner "
    "<> 'ann' UNION ALL SELECT status, SUM(cost) FROM ops.jobs GROUP BY status HAVING "
    "SUM(cost) > 1 AND status <> 'OFF'",
    "SELECT owner, RANK() OVER (ORDER BY SUM(cost)) AS k FROM ops.runs GROUP BY owner "
    "HAVING SUM(cost) > 1 AND owner <> 'ann'"])
def test_a_having_keeps_the_groups_sqlite_keeps(sql: str) -> None:
    assert rows_on_the_executor(sql) == rows_on_sqlite(sql)


@pytest.mark.parametrize("condition", [
    "r.job_id = j.job_id", "r.job_id = j.job_id AND j.status = 'OK'",
    "r.job_id = j.job_id AND r.cost < j.cost", "r.cost < j.cost"])
def test_a_left_anti_join_keeps_the_rows_with_no_match(condition: str) -> None:
    assert rows_on_the_executor(
        f"SELECT r.run_id FROM ops.runs r LEFT ANTI JOIN ops.jobs j ON {condition}"
    ) == rows_on_sqlite("SELECT r.run_id FROM ops.runs r WHERE NOT EXISTS "
                        f"(SELECT 1 FROM ops.jobs j WHERE {condition})")


def rows_on_the_executor(sql: str) -> Counter[tuple[object, ...]]:
    number = {"run_id": "bigint", "job_id": "bigint", "mins": "bigint", "cost": "double"}
    schema = {name: {column: number.get(column, "string") for column in table.columns}
              for name, table in TABLES.items()}
    rows = {name: [dict(row) for row in table.rows] for name, table in TABLES.items()}
    _, found = run_on_executor(read_hive(sql)[0], {"ops": schema}, {"ops": rows}, {})
    return Counter(found)


# --- What it asks for, refuses, and leaves out ------------------------------------------------


def test_a_star_or_a_column_of_two_tables_asks_for_the_csv() -> None:
    with pytest.raises(CannotDraw, match=r"SELECT \* .* ops\.a\.csv in inputs/"):
        read_drawing("SELECT * FROM ops.a")
    with pytest.raises(CannotDraw, match=r"ops\.a\.csv and ops\.b\.csv"):
        read_drawing("SELECT team FROM ops.a JOIN ops.b ON a.id = b.id")


def test_the_csvs_columns_answer_both() -> None:
    known = {"ops.a": PastedTable(["id", "n"], []), "ops.b": PastedTable(["id", "team"], [])}
    read = read_drawing("SELECT *, team AS t FROM ops.a JOIN ops.b USING (id)", known)
    assert kinds(read)["result"][0] == "a"
    columns = read_hive(read.sql)[0].named_selects
    assert columns == ["id", "n", "team", "t"]


@pytest.mark.parametrize("sql, said", [
    ("", "no SQL here yet"), ("SELECT 1", "no SELECT ... FROM"),
    ("DROP TABLE ops.a", "no SELECT ... FROM"), ("SELEC id FRM x", "."),
    ("SELECT id FROM ops.a TABLESAMPLE (10 ROWS)", "can't draw what follows a"),
    ("SELECT `two words` FROM ops.a", "letters, digits and _"),
    ("SELECT id FROM (SELECT id FROM ops.a) t WHERE t.nope = 1", "no column nope")])
def test_what_cannot_be_drawn_is_refused_in_words(sql: str, said: str) -> None:
    with pytest.raises(CannotDraw) as why:
        read_drawing(sql)
    assert said in str(why.value) and "Traceback" not in str(why.value)


def test_what_a_script_holds_beside_its_select_is_said() -> None:
    read = read_drawing(
        "SET hive.exec.parallel=true;\n-- the daily load\nINSERT OVERWRITE TABLE mart.x "
        "PARTITION (dt='2026-09-24') SELECT /*+ MAPJOIN(b) */ a.id FROM ops.a a JOIN ops.b b "
        "ON a.id = b.id;")
    said = "\n".join(read.left_out)
    for part in ("SET hive.exec.parallel", "the daily load", "mart.x", "MAPJOIN"):
        assert part in said
    assert read.result == "x"


@pytest.mark.parametrize("sql, variable", [
    ("SELECT job_id FROM ${hivevar:src}.runs", "${hivevar:src}"),
    ("SELECT r.job_id, j.team FROM ${hivevar:src}.runs r JOIN ops.jobs j "
     "ON r.job_id = j.job_id", "${hivevar:src}"),
    ("SELECT job_id FROM ops.runs WHERE job_id IN (SELECT j.job_id FROM ${src}.jobs j)",
     "${src}"),
    ("WITH a AS (SELECT job_id FROM ${src}.runs) SELECT job_id FROM a", "${src}"),
    ("SELECT job_id FROM ops.${hivevar:t}", "${hivevar:t}"),
    ("SELECT job_id FROM ops.${hivevar:t}_runs", "${hivevar:t}"),
    ("SELECT job_id FROM ops.runs_${day} WHERE mins > 5", "${day}"),
    ("SELECT job_id FROM (SELECT job_id FROM ops.runs) ${rest}", "${rest}")])
def test_a_table_a_variable_names_is_asked_for_by_its_real_name(sql: str, variable: str
                                                                ) -> None:
    """The drawing would say the SQL reads another table, runs for ${hivevar:src}.runs."""
    with pytest.raises(CannotDraw) as why:
        read_drawing(sql)
    assert variable in str(why.value) and "real name" in str(why.value)


@pytest.mark.parametrize("sql", [
    "SELECT job_${kind} FROM ops.runs", "SELECT ${kind}_id FROM ops.runs",
    "SELECT SUM(mins) ${kind} FROM ops.runs", "SELECT r.${kind}_id FROM ops.runs r"])
def test_a_column_a_variable_names_is_asked_for_by_its_real_name(sql: str) -> None:
    """The drawing would read another column, job_ for job_${kind}."""
    with pytest.raises(CannotDraw) as why:
        read_drawing(sql)
    assert "${kind}" in str(why.value) and "real name" in str(why.value)


@pytest.mark.parametrize("sql, variable", [
    ("SELECT a.${kind} FROM ops.runs a", "${kind}"),
    ("SELECT a.job_id, a.${kind} FROM ops.runs a", "${kind}"),
    ("SELECT r.job_id FROM ops.runs_${day} r", "${day}"),
    ("SELECT r.job_id FROM ops.runs_${day}_all AS r", "${day}"),
    ("SELECT r.job_id FROM ops_${env}.runs r", "${env}"),
    ("SELECT r.job_${kind} AS k FROM ops.runs r", "${kind}")])
def test_a_variable_beside_an_alias_is_asked_for_by_its_real_name(sql: str, variable: str
                                                                  ) -> None:
    """It was refused for a name of no letters, or as SQL that can't be read."""
    with pytest.raises(CannotDraw) as why:
        read_drawing(sql)
    assert variable in str(why.value) and "real name" in str(why.value)


@pytest.mark.parametrize("sql", [
    "SELECT A.mins FROM ops.runs A WHERE A.${kind} > 3",
    "SELECT A.mins, A.${kind} AS k FROM ops.runs A"])
def test_an_alias_in_capitals_that_a_variable_needs_stays_in_the_sql(sql: str) -> None:
    """The SQL shown as checked read A.${kind} with no A in its FROM, so Hive refused it."""
    read = read_drawing(sql)

    [query] = read_hive(read.sql)
    given = {source.alias_or_name.lower() for source in query.find_all(exp.Table)}
    [variable] = query.find_all(exp.Parameter)
    assert variable.parent.table.lower() in given, read.sql


def test_a_variable_the_drawing_keeps_is_drawn() -> None:
    """One that is a value, or a whole column after its table's alias."""
    read = read_drawing("SELECT r.job_id, ${hivevar:day} AS run_day, j.${kind} AS k "
                        "FROM ops.runs r JOIN ops.jobs j ON r.job_id = j.job_id "
                        "WHERE r.dt = '${hivevar:day}' AND r.mins > ${least}")
    assert read.is_proven and read.left_out == []
    for part in ("${hivevar:day} AS run_day", "'${hivevar:day}'", "> ${least}",
                 "j.${kind} AS k"):
        assert part in read.sql


@pytest.mark.parametrize("sql", ["SELECT job_id FROM hive.ops.runs",
                                 "SELECT job_id FROM ops.f(1).runs"])
def test_a_table_named_with_more_than_its_database_is_refused(sql: str) -> None:
    with pytest.raises(CannotDraw, match=r"can't draw (hive\.ops|ops\.F\(1\))\.runs"):
        read_drawing(sql)


@pytest.mark.parametrize("sql", [
    "(SELECT job_id FROM ops.runs)", "((SELECT job_id FROM ops.runs))",
    "(WITH a AS (SELECT job_id FROM ops.runs) SELECT job_id FROM a)"])
def test_a_query_in_brackets_is_said_to_write_no_table(sql: str) -> None:
    read = read_drawing(sql)
    assert read.left_out == [] and read.result == "result"
    assert [*read.names.values()] == [{"database": "ops", "table": "runs"}]


@pytest.mark.parametrize("sql, writes, line", [
    ("INSERT OVERWRITE TABLE mart.x (SELECT job_id FROM ops.runs)", "the table mart.x", "x"),
    ("INSERT INTO mart.x (job_id) SELECT job_id FROM ops.runs", "the table mart.x", "x"),
    ("CREATE TABLE mart.x AS (SELECT job_id FROM ops.runs)", "the table mart.x", "x"),
    ("CREATE TABLE ${hivevar:out}.x AS SELECT job_id FROM ops.runs",
     "the table ${hivevar:out}.x", "x"),
    ("INSERT OVERWRITE TABLE mart.${day} SELECT job_id FROM ops.runs",
     "the table mart.${day}", "result"),
    ("INSERT OVERWRITE DIRECTORY '/data/x' SELECT job_id FROM ops.runs",
     "files in the folder '/data/x'", "result")])
def test_what_a_statement_writes_is_said_and_names_its_line(sql: str, writes: str, line: str
                                                            ) -> None:
    read = read_drawing(sql)
    [said] = read.left_out
    assert said.startswith(f"that it writes {writes}: ") and read.result == line


@pytest.mark.parametrize("sql", [
    "(SELECT job_id FROM ops.runs) LIMIT 5", "((SELECT job_id FROM ops.runs) LIMIT 5)",
    "INSERT OVERWRITE TABLE mart.x (SELECT job_id FROM ops.runs) ORDER BY job_id LIMIT 5"])
def test_what_follows_a_query_in_brackets_is_not_lost(sql: str) -> None:
    with pytest.raises(CannotDraw, match="can't draw what follows"):
        read_drawing(sql)


# --- The check --------------------------------------------------------------------------------


@pytest.mark.parametrize("given, other", [
    ("SELECT id FROM a WHERE n > 5", "SELECT id FROM a WHERE n >= 5"),
    ("SELECT id FROM a WHERE s <> 'x'", "SELECT id FROM a WHERE s <> 'x' OR s IS NULL"),
    ("SELECT a.id, b.n FROM a LEFT JOIN b ON a.id = b.id",
     "SELECT a.id, b.n FROM a JOIN b ON a.id = b.id"),
    ("SELECT id, SUM(n) AS t FROM a GROUP BY id", "SELECT id, MAX(n) AS t FROM a GROUP BY id"),
    ("SELECT id FROM a UNION ALL SELECT id FROM b", "SELECT id FROM a UNION SELECT id FROM b"),
    ("SELECT id FROM a WHERE s RLIKE 'x'", "SELECT id FROM a WHERE s RLIKE 'y'")])
def test_the_check_tells_two_queries_apart(given: str, other: str) -> None:
    tables = {"a": ["id", "n", "s"], "b": ["id", "n", "s"]}
    [one], [two] = read_hive(given), read_hive(other)
    assert gives_the_same_rows(one, one.copy(), tables)
    assert not gives_the_same_rows(one, two, tables)


def test_the_check_says_when_it_cannot_tell() -> None:
    [never] = read_hive("SELECT id FROM a WHERE 1 = 0")
    with pytest.raises(CannotTell, match="neither gives a row"):
        gives_the_same_rows(never, never.copy(), {"a": ["id"]})


# --- In SQL Builder ---------------------------------------------------------------------------

FAILED = "SELECT run_id, mins FROM ops.runs WHERE status = 'FAILED'"


def builder_with_a_drawing() -> Any:
    builder = new_builder({"runs": RUNS + "\n1,10,FAILED,3,2026-09-24\n2,10,OK,5,2026-09-25"})
    set_to(builder, "The database they are in", "ops")
    press(builder, "Pick and rename")
    return builder


def drawn_kinds(builder: Any) -> list[str]:
    return [shape.kind for shape in builder.drawing.shapes]


def test_sql_pasted_is_shown_beside_your_drawing_until_you_put_it_in() -> None:
    builder = builder_with_a_drawing()
    assert controls(builder, "Put it in my drawing") == []
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    assert "Checked:" in words_of(builder.whole) and drawn_kinds(builder) == ["pick"]
    assert "It isn't in your drawing yet." in words_of(builder.whole)
    press(builder, "Put it in my drawing")
    assert drawn_kinds(builder) == ["filter", "pick"]
    assert builder.drawing.table("runs").rows != []  # the rows given stay
    assert "Undo" in note_of(builder)
    press(builder, "Undo")
    assert drawn_kinds(builder) == ["pick"]


def test_a_drawing_put_in_opens_at_steps_with_its_last_step_chosen() -> None:
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    press(builder, "Put it in my drawing")
    tabs = builder.whole.children[-1]
    assert tabs.get_title(tabs.selected_index) == "Steps"
    assert control(builder, "Step").value == 1
    assert "choose another at Step" in note_of(builder)


def test_what_was_kept_as_written_says_what_rows_before_is() -> None:
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", f"{FAILED} ORDER BY mins DESC")
    press(builder, "Draw this SQL")
    said = "In it, rows_before is the rows of the step before it."
    assert said in words_of(builder.whole)
    press(builder, "Put it in my drawing")
    assert words_of(builder.panel).count(said) == 1
    assert "rows_before" not in builder.drawing.sql_to_save()


def test_a_query_of_the_with_is_named_as_a_csv_is() -> None:
    read = read_drawing("WITH `été 1` AS (SELECT id, SUM(n) AS n FROM ops.a GROUP BY id) "
                        "SELECT x.id, y.n AS m FROM `été 1` x JOIN `été 1` y ON x.id = y.id")
    assert list(kinds(read)) == ["ete_1", "result"] and read.is_proven


def test_sql_that_cant_be_read_says_where_in_plain_words() -> None:
    with pytest.raises(CannotDraw) as refused:
        read_drawing("SELECT FROM WHERE")
    assert str(refused.value).endswith("but got WHERE, at line 1, column 17.")
    assert "Token" not in str(refused.value)


def test_sql_of_two_lines_is_put_in_with_a_name_for_each() -> None:
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", SEVERAL_LINES["a query of the WITH read twice"][0])
    press(builder, "Draw this SQL")
    assert "It takes 2 lines of steps, t and result" in words_of(builder.whole)
    press(builder, "Put it in my drawing")
    assert [value for _, value in control(builder, "Line").options] == ["t", "result"]
    assert control(builder, "Save the line").value == "result"
    press(builder, "Undo")
    assert [line.name for line in builder.drawing.lines] == ["result"]


def test_a_file_of_sql_names_the_line_it_is_drawn_as() -> None:
    builder = builder_with_a_drawing()
    give_file(builder, "Open SQL or a workbook", "failed_runs.hql", FAILED.encode())
    press(builder, "Put it in my drawing")
    assert builder.drawing.result == "failed_runs"


def test_one_filter_changed_changes_the_sql_there_alone() -> None:
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    press(builder, "Put it in my drawing")
    before = builder.drawing.sql_to_save()
    set_to(builder, "Step", 0)
    set_to(builder, "Condition 1: value", "OK")
    assert "status = FAILED." in before  # the line on top of it says the value too
    assert builder.drawing.sql_to_save() == before.replace("FAILED", "OK") != before


def test_a_table_with_no_rows_here_names_the_csv_that_fills_it() -> None:
    builder = SQLBuilder()
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    press(builder, "Put it in my drawing")
    assert list(builder.drawing.sources) == ["runs"]  # the samples went
    assert "ops.runs.csv" in words_of(builder.whole)


@pytest.mark.parametrize("file", ["runs.hql", "runs.txt"])
def test_a_file_of_sql_is_drawn(file: str) -> None:
    builder = builder_with_a_drawing()
    give_file(builder, "Open SQL or a workbook", file, b"\xef\xbb\xbf" + FAILED.encode())
    assert control(builder, "SQL to draw").value == FAILED
    press(builder, "Put it in my drawing")
    assert drawn_kinds(builder) == ["filter", "pick"]


def test_what_is_refused_is_said_and_your_drawing_stays() -> None:
    builder = builder_with_a_drawing()
    give_file(builder, "Open SQL or a workbook", "runs.hql", b"\xff\xfe\x00\x81")
    assert "isn't text" in note_of(builder)
    set_to(builder, "SQL to draw", "SELECT * FROM ops.other")
    press(builder, "Draw this SQL")
    assert "ops.other.csv" in note_of(builder)
    assert controls(builder, "Put it in my drawing") == [] and drawn_kinds(builder) == ["pick"]


def test_a_drawing_saved_as_excel_opens_here_as_its_steps() -> None:
    builder = builder_with_a_drawing()
    workbook = builder.drawing.workbook()
    press(builder, "Filter")
    give_file(builder, "Open SQL or a workbook", "saved.xlsx", workbook)
    assert drawn_kinds(builder) == ["pick", "filter"]
    press(builder, "Put it in my drawing")
    assert drawn_kinds(builder) == ["pick"]


# --- Any workbook, its SQL, and a drawing where one fits (ticket 69) --------------------------

PIVOT_TASKS = [task for task in TASKS if task.workbook.pivots]


def test_each_workbook_with_a_pivottable_gives_its_sql_and_a_drawing_or_why_not() -> None:
    counts: Counter[str] = Counter()
    for task in PIVOT_TASKS:
        content = saved(task.workbook)
        book = read_workbook(content)
        pivots = [pivot.name for pivot in book.pivot_tables]
        converted = workbook_finals("a test", Path("book.xlsx"), "ops", {}, book)
        with snapshot_recorder.nothing_shown():
            results = workbook_results(content, "ops")
        assert {each.name: each.sql for each in results} == {
            each.final: each.hive for each in converted.finals}
        for result in results:
            if result.name not in pivots:
                counts["not a pivot's"] += 1
            elif result.drawing is None:
                assert "no step" in result.why_not_drawn
                counts["SQL alone"] += 1
            else:
                assert result.drawing.is_proven
                counts["parts as written" if result.drawing.as_written() else "whole"] += 1
    assert counts == {"whole": 17, "parts as written": 16, "SQL alone": 12, "not a pivot's": 4}


def test_each_result_of_a_workbook_is_saved_as_the_save_tab_saves(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """One shown as SQL alone too, in outputs/, over a file only at a second press."""
    monkeypatch.chdir(tmp_path)
    alone, content = next(
        (each, saved(task.workbook)) for task in PIVOT_TASKS
        for each in workbook_results(saved(task.workbook), "")
        if each.drawing is None and not each.to_put_right)
    builder = SQLBuilder()
    give_file(builder, "Open SQL or a workbook", "book.xlsx", content)
    if controls(builder, "Result"):
        set_to(builder, "Result", [each.name for each in workbook_results(content, "")]
               .index(alone.name))
    assert controls(builder, "Put it in my drawing") == []
    [save] = controls(builder, "Save this result's SQL")
    save.click()
    [path] = (tmp_path / "outputs").iterdir()
    assert path.suffix == ".hql"
    assert "Done." in note_of(builder) and f"outputs/{path.name}" in note_of(builder)
    assert "with no database" in note_of(builder)
    text = path.read_text(encoding="utf-8")
    on_top, _, sql = text.partition("\nSELECT") if "\nWITH" not in text else (
        text.partition("\nWITH"))
    assert text.endswith(f"\n{alone.sql}\n;\n") and "book.xlsx" in on_top and sql
    assert all(line.startswith("-- ") for line in on_top.splitlines())
    again = read_drawing(text)
    assert again.left_out == []
    path.write_text("mine", encoding="utf-8")
    save.click()
    assert path.read_text(encoding="utf-8") == "mine" and "is there already" in note_of(builder)
    press(builder, f"Replace {path.name}")
    assert path.read_text(encoding="utf-8") == text


def test_sql_you_pasted_has_no_save_beside_it() -> None:
    builder = builder_with_a_drawing()
    set_to(builder, "SQL to draw", FAILED)
    press(builder, "Draw this SQL")
    assert controls(builder, "Save this result's SQL") == []


def test_a_workbook_of_several_results_lets_you_choose_one() -> None:
    several = [task for task in PIVOT_TASKS
               if len(read_workbook(saved(task.workbook)).pivot_tables) > 1][0]
    builder = builder_with_a_drawing()
    give_file(builder, "Open SQL or a workbook", "book.xlsx", saved(several.workbook))
    choice = control(builder, "Result")
    shown = set()
    for _, number in choice.options:
        choice.value = number
        shown.add(words_of(builder.whole))
    assert len(shown) == len(choice.options) > 1
    assert drawn_kinds(builder) == ["pick"]
