"""What the Toolbox answers SQL Builder (toolbox-9-build tickets 58 and 64, ADR 0019).

SQL Builder works out neither the Hive nor the rows itself. It hands
`sql_builder/workbooks/builder_answers.py` the workbook it would save, and shows what comes
back. `answer(workbook, asked)` takes the workbook's bytes and JSON, {"database": the one
database every table starts with, "names": {a pasted table: {"database", "table"}}}, and gives
JSON:

- `problem`: why the workbook couldn't be read, or "";
- `refused`: what the converter refused, in plain words;
- `shapes`: a list, each shape of the drawing in order, as things stand after it;
- `finals`: each table the workbook makes, by its name in the workbook.

Each shape and final holds `columns`, a [name, Hive type] each; `rows`, its own Hive run on the
pasted rows by the executor the Workbook check uses; `unknown`, why a value shows as ?, or "";
`refused`; `hive`; and `copy` and `limited`, that Hive ready to run, the second with LIMIT 100.
A shape holds `tied` too: what to do where rows of a group it numbers tie, or "".
The tests hand it workbooks SQL Builder saved, and changed copies of them.
"""

from __future__ import annotations

import json
import re
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest
from builder_notebook import EDITS, Work, grouped, hive, keeping, run_work, with_value
from conftest import toolbox_module

EXAMPLES = Path(__file__).resolve().parent.parent / "copilot" / "examples"
RUNS = "run_id,job_id,status,mins,dt\n1,10,SUCCESS,12,2026-09-24\n2,10,FAILED,3,2026-09-25\n" \
       "3,11,,40,2026-09-23"
TEAMS = "job_id,team\n10,data\n11,finance"
RULE_CODES = re.compile(r"\bfiles? \d+|\([A-Z]\d+\)|\brule [A-Z]?\d+")


def answer(workbook: bytes, database: str = "ops",
           names: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
    asked = json.dumps({"database": database, "names": names or {}})
    return json.loads(toolbox_module("builder_answers").answer(workbook, asked))


def drawn(*shapes: tuple[str, dict[str, object]]) -> bytes:
    """The workbook SQL Builder saves for `shapes` over the tables runs and teams."""
    return run_work(Work({"runs": RUNS, "teams": TEAMS}, list(shapes))).workbook


def changed(workbook: bytes, old: str, new: str) -> bytes:
    """`workbook` with `old` written as `new` in each of its parts."""
    copy = BytesIO()
    with ZipFile(BytesIO(workbook)) as before, ZipFile(copy, "w") as after:
        for part in before.namelist():
            after.writestr(part, before.read(part).replace(old.encode(), new.encode()))
    return copy.getvalue()


LONG = keeping("all", with_value("mins", ">", "10"))
HOURS = ("new_column", {"name": "hours", "formula": "[@mins]/60"})
KEPT = ("pick", {"columns": ["job_id", "mins"], "renames": {"mins": "minutes"}})
PER_JOB = grouped(["job_id"], ("total", "List.Sum", "minutes"))
WITH_TEAM = ("join", {"other": "teams", "keys": ["job_id"], "other_keys": ["job_id"],
                      "kind": "LeftOuter", "columns": ["team"]})


# --- The columns, the rows and the Hive ------------------------------------------------------


@pytest.mark.parametrize("name", list(EDITS))
def test_a_workbooks_hive_is_the_conversions(name: str) -> None:
    example = (EXAMPLES / name).read_bytes()
    finals = answer(example)["finals"]
    assert {final: each["hive_text"] for final, each in finals.items()} == hive(example)


@pytest.mark.parametrize(("name", "final", "columns", "rows"), [
    ("02_summary_and_total_row.xlsx", "by_job",
     ["job_id", "total_mins", "runs", "failed", "longest"],
     [[1, 67, 4, 0, 40], [2, 53, 3, 1, 20], [3, 60, 2, 1, 30]]),
    ("02_summary_and_total_row.xlsx", "by_job (Total Row)",
     ["total_mins", "runs", "failed", "longest"], [[180, 9, 2, 40]]),
    ("03_power_query.xlsx", "ok_by_job", ["job_id", "total_mins"], [[1, 62], [2, 18], [3, 30]]),
])
def test_a_copilot_examples_rows_are_worked_out_from_its_own_tables(
        name: str, final: str, columns: list[str], rows: list[list[object]]) -> None:
    given = answer((EXAMPLES / name).read_bytes())["finals"][final]
    assert [column for column, _ in given["columns"]] == columns
    assert sorted(given["rows"]) == rows


def test_each_column_has_its_hive_type() -> None:
    runs = answer(drawn(HOURS))["finals"]["result"]
    assert runs["columns"] == [["run_id", "bigint"], ["job_id", "bigint"], ["status", "string"],
                               ["mins", "bigint"], ["dt", "string"], ["hours", "double"]]


def test_a_blank_in_the_rows_is_null() -> None:
    [_, _, last] = answer(drawn(HOURS))["finals"]["result"]["rows"]
    assert last[:5] == [3, 11, None, 40, "2026-09-23"]


def test_after_each_shape_come_its_own_columns_rows_and_hive() -> None:
    shapes = [LONG, KEPT, PER_JOB]
    after = answer(drawn(*shapes))["shapes"]
    assert [[name for name, _ in each["columns"]] for each in after] == [
        ["run_id", "job_id", "status", "mins", "dt"], ["job_id", "minutes"],
        ["job_id", "total"]]
    assert after[0]["rows"] == [[1, 10, "SUCCESS", 12, "2026-09-24"],
                                [3, 11, None, 40, "2026-09-23"]]
    assert after[1]["rows"] == [[10, 12], [11, 40]]
    assert sorted(after[2]["rows"]) == [[10, 12], [11, 40]]
    assert [each["hive_text"] for each in after] == [
        hive(drawn(*shapes[:count]))["result"] for count in (1, 2, 3)]


def test_formula_columns_on_one_table_are_shapes_of_their_own() -> None:
    minutes = ("new_column", {"name": "again", "formula": "[@hours]*60"})
    after = answer(drawn(HOURS, minutes))["shapes"]
    assert [each["columns"][-1][0] for each in after] == ["hours", "again"]
    assert "again" not in after[0]["hive_text"] and "again" in after[1]["hive_text"]


def test_a_join_and_a_formula_after_it_are_worked_out() -> None:
    label = ("new_column", {"name": "label", "formula": '[@team]&"!"'})
    after = answer(drawn(WITH_TEAM, label))["shapes"]
    assert sorted(row[-1] for row in after[0]["rows"]) == ["data", "data", "finance"]
    assert sorted(row[-1] for row in after[1]["rows"]) == ["data!", "data!", "finance!"]


def test_the_rows_the_page_saved_for_a_step_are_not_what_is_shown() -> None:
    # The sheet of the page's own Table, which alone has the column hours, holds other numbers.
    workbook, copy = drawn(LONG, HOURS), BytesIO()
    with ZipFile(BytesIO(workbook)) as before, ZipFile(copy, "w") as after:
        for part in before.namelist():
            data = before.read(part)
            if part.startswith("xl/worksheets/") and b"hours" in data:
                data = re.sub(rb"<v>[\d.]+</v>", b"<v>999</v>", data)
            after.writestr(part, data)
    assert answer(copy.getvalue()) == answer(workbook)


# --- What can't be worked out, and what is refused -------------------------------------------


def test_a_value_the_executor_cannot_work_out_is_a_question_mark_with_why() -> None:
    proper = ("new_column", {"name": "x", "formula": "PROPER([@status])"})
    runs = answer(drawn(proper))["finals"]["result"]
    assert [row[-1] for row in runs["rows"]] == ["?", "?", "?"]
    assert "INITCAP" in runs["unknown"]
    assert "INITCAP" in runs["hive_text"]  # the Hive is right, and only the rows are unknown


def test_rows_worked_out_have_no_reason_beside_them() -> None:
    runs = answer(drawn(HOURS))["finals"]["result"]
    assert (runs["unknown"], runs["refused"]) == ("", [])


def test_a_refused_formula_is_named_in_plain_words_and_on_top_of_the_copy() -> None:
    absolute = ("new_column", {"name": "x", "formula": "ABS([@mins])"})
    given = answer(changed(drawn(absolute), "ABS(", "INDIRECT("))
    runs = given["finals"]["result"]
    [said] = runs["refused"]
    assert "x" in said and "INDIRECT" in said
    assert not RULE_CODES.search(said)
    assert "NULL AS x" in runs["hive_text"]
    for text in (runs["copy"], runs["limited"]):
        comment, rest = text.split("SELECT", 1)
        assert all(line.startswith("--") for line in comment.splitlines())
        assert "INDIRECT" in comment and "NULL AS x" in rest


def test_a_number_json_has_none_for_is_shown_as_hive_writes_it() -> None:
    root = ("new_column", {"name": "x", "formula": "([@mins]-12)^(0-1)"})
    assert [row[-1] for row in answer(drawn(root))["finals"]["result"]["rows"]][0] == "Infinity"


def test_a_refused_step_leaves_no_final_and_is_named_in_plain_words() -> None:
    given = answer(changed(drawn(LONG), "Table.SelectRows", "Table.Pivot"))
    assert given["finals"] == {}
    assert any("Table.Pivot" in said for said in given["refused"])
    assert not [said for said in given["refused"] if RULE_CODES.search(said)]


def test_a_file_that_is_no_workbook_is_answered_with_the_problem() -> None:
    given = answer(b"not a workbook")
    assert given["problem"] and given["finals"] == {} and given["shapes"] == []


# --- Ready to run ----------------------------------------------------------------------------


def test_the_copy_is_the_hive_and_the_other_ends_in_limit_100() -> None:
    result = answer(drawn(LONG))["finals"]["result"]
    assert result["copy"] == result["hive_text"]
    assert result["limited"] == result["hive_text"] + "\nLIMIT 100"


def test_the_copy_to_explore_runs_where_the_hive_starts_with_a_cte() -> None:
    more = ("new_column", {"name": "more", "formula": "[@mins]+1"})
    result = answer(drawn(LONG, more, WITH_TEAM))["finals"]["result"]
    assert result["hive_text"].startswith("WITH ")
    assert result["limited"] == result["hive_text"] + "\nLIMIT 100"


def test_a_table_takes_its_real_database_and_name_everywhere_it_is_read() -> None:
    given = answer(drawn(LONG, WITH_TEAM), names={
        "runs": {"database": "raw", "table": "job_runs"}, "teams": {"table": "team_list"}})
    result = given["finals"]["result"]
    assert result["copy"] == hive(drawn(LONG, WITH_TEAM))["result"].replace(
        "ops.runs", "raw.job_runs").replace("ops.teams", "ops.team_list")
    assert "raw.job_runs" in given["shapes"][0]["hive_text"]


def test_real_names_change_no_row() -> None:
    renamed = answer(drawn(WITH_TEAM), names={"runs": {"database": "raw", "table": "teams"}})
    assert renamed["finals"]["result"]["rows"] == answer(
        drawn(WITH_TEAM))["finals"]["result"]["rows"]


def test_a_column_named_as_its_table_keeps_its_name() -> None:
    workbook = run_work(Work({"runs": "runs,mins\n1,12"}, [LONG])).workbook
    given = answer(workbook, names={"runs": {"database": "raw", "table": "job_runs"}})
    assert given["finals"]["result"]["copy"] == (
        "SELECT\n  runs,\n  mins\nFROM raw.job_runs\nWHERE\n  mins > 10")


def test_with_no_database_each_table_is_named_alone_and_listed() -> None:
    result = answer(drawn(LONG, WITH_TEAM), database="")["finals"]["result"]
    with_one = answer(drawn(LONG, WITH_TEAM))["finals"]["result"]
    assert result["copy"] == with_one["copy"].replace("ops.", "")
    assert result["without_database"] == ["runs", "teams"] and result["to_put_right"] == []
    assert with_one["without_database"] == []


def test_a_table_given_its_own_database_keeps_it_while_the_others_have_none() -> None:
    result = answer(drawn(LONG, WITH_TEAM), database="",
                    names={"teams": {"database": "raw"}})["finals"]["result"]
    assert "FROM runs AS " in result["copy"] and "JOIN raw.teams AS " in result["copy"]
    assert result["without_database"] == ["runs"]


def test_a_step_named_as_a_table_with_no_database_is_numbered() -> None:
    """Hive would read `FROM runs`, in the CTE runs, as the CTE itself."""
    more = ("new_column", {"name": "more", "formula": "[@mins]+1"})
    workbook = drawn(more, LONG)
    [cte, *_] = answer(workbook)["finals"]["result"]["queries"]
    given = answer(workbook, database="", names={"runs": {"table": cte}})
    result = given["finals"]["result"]
    assert result["queries"][0] == f"{cte}_2"
    assert f"WITH {cte}_2 AS (" in result["copy"] and f"FROM {cte}\n" in result["copy"]
    assert f"FROM {cte}_2 AS " in result["copy"]


@pytest.mark.parametrize("typed", [
    "my db", "1st", "raw; DROP TABLE runs", "raw\nDROP TABLE runs", "raw`x", "raw -- x",
])
@pytest.mark.parametrize("part", ["database", "table"])
def test_a_name_hive_would_not_read_as_one_is_said_and_never_written(
        part: str, typed: str) -> None:
    given = answer(drawn(LONG), names={"runs": {part: typed}})
    result = given["finals"]["result"]
    for text in (result["hive_text"], result["copy"], result["limited"]):
        assert typed not in re.sub(r"(?m)^--.*$", "", text)
        assert "DROP" not in re.sub(r"(?m)^--.*$", "", text)
    first = result["copy"].splitlines()[0]
    assert first.startswith("--") and "runs" in first


def test_the_one_database_is_checked_as_a_name_too() -> None:
    result = answer(drawn(LONG), database="raw; DROP TABLE x")["finals"]["result"]
    assert "DROP" not in re.sub(r"(?m)^--.*$", "", result["copy"])
    assert result["copy"].startswith("--")
