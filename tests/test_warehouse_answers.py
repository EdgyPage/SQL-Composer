"""What the tools that ask the warehouse do with an answer they can't use, and their reports."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest

from sqlglot_composer import (
    Table,
    all_columns,
    check_key,
    check_table_reference,
    first_look,
)
from sqlglot_composer.core.describe import DESCRIBE_COLUMNS, StandIn

# onboarding.add_table, giving the file it writes: conftest's add_source.
AddSource = Callable[[str, Callable[[str], pd.DataFrame]], Path]


def runs(**more: object) -> Table:
    return Table("ops.runs", columns={"run_id": "bigint", "status": "string", "dt": "string"},
                 partitioned_by=["dt"], key=["run_id"], **more)


def holding(t: Table) -> StandIn:
    """A stand-in for `query` holding t, where any query but DESCRIBE finds no repeated key."""
    return StandIn(t, rows=pd.DataFrame({"run_id": [], "copies": []}))


def nothing_listed(hive: str) -> pd.DataFrame:
    """A stand-in for `query` whose DESCRIBE lists no column, on purpose: no warehouse holding a
    table answers so, so the StandIn never does."""
    return pd.DataFrame(columns=DESCRIBE_COLUMNS)


# --- An answer the tools can't use ---------------------------------------------------------


NO_FRAMES = [
    pytest.param(lambda hive: None, id="none"),
    pytest.param(lambda hive: pd.DataFrame(), id="no_columns"),
    pytest.param(lambda hive: [("dt=2026-09-24",)], id="a_list"),
]


@pytest.mark.parametrize("answer", NO_FRAMES)
def test_check_key_refuses_an_answer_that_isnt_a_frame(answer: Callable[[str], object]) -> None:
    with pytest.raises((TypeError, ValueError), match="What happened:.*query gave back"):
        check_key(runs(), query=answer, reads_all_partitions=True)


@pytest.mark.parametrize("answer", NO_FRAMES)
def test_add_table_refuses_an_answer_that_isnt_a_frame(
        add_source: AddSource, answer: Callable[[str], object]) -> None:
    with pytest.raises((TypeError, ValueError), match="What happened:.*query gave back"):
        add_source("ops.runs", answer)
    assert not Path("tables/ops/runs.py").exists()


def test_a_query_that_isnt_a_function_is_refused(add_source: AddSource) -> None:
    with pytest.raises(TypeError, match="query= is an int, not a function"):
        add_source("ops.runs", 5)
    with pytest.raises(TypeError, match=r"needs query=, and wasn't given it\."):
        check_key(runs(), query=None)


@pytest.mark.parametrize("tool", [
    pytest.param(lambda **given: check_table_reference(runs(), **given),
                 id="check_table_reference"),
    pytest.param(lambda **given: check_key(runs(), **given), id="check_key"),
])
def test_send_is_refused_naming_query(tool: Callable[..., object]) -> None:
    """Toolbox 7.0 replaced send with query and execute: the Toolbox's own refusal says so,
    not Python's TypeError, and nothing is sent."""
    sent = []
    with pytest.raises(TypeError) as refused:
        tool(send=sent.append)
    message = str(refused.value)
    assert "was given send=, which Toolbox 7.0 replaced." in message
    assert "Pass query= instead, imported with from warehouse import query, execute." in message
    assert "What happened:" in message and "Usual fix:" in message
    assert sent == []


def test_a_keyword_a_tool_doesnt_take_is_refused() -> None:
    with pytest.raises(TypeError) as refused:
        check_key(runs(), query=holding(runs()), quiery=holding(runs()))
    message = str(refused.value)
    assert "check_key was given quiery=, which it doesn't take." in message
    assert ("It takes t, query=, where= and reads_all_partitions=, and nothing else."
            in message)


def test_a_describe_with_no_columns_is_refused_by_add_table(add_source: AddSource) -> None:
    with pytest.raises(ValueError, match="DESCRIBE ops.runs listed no columns"):
        add_source("ops.runs", nothing_listed)


def test_check_table_reference_reports_a_describe_with_no_columns() -> None:
    verdict = check_table_reference(runs(), query=nothing_listed)
    assert not verdict.ok
    assert "DESCRIBE listed no columns, so nothing was compared" in repr(verdict)
    assert "remove its line" not in repr(verdict)


def test_check_table_reference_reports_an_answer_it_cant_read() -> None:
    verdict = check_table_reference(runs(), query=lambda hive: None)
    assert not verdict.ok
    assert "DESCRIBE failed, so nothing was compared" in repr(verdict)


# --- The reports --------------------------------------------------------------------------


def test_a_partitioned_table_matches_from_describe_alone() -> None:
    query = holding(runs())
    assert repr(check_table_reference(runs(), query=query)) == (
        "ops.runs matches its Table reference.")
    assert query.sent == ["DESCRIBE ops.runs"]


def test_check_table_reference_gives_the_line_for_a_changed_type() -> None:
    old = Table("ops.runs", columns={"run_id": "int", "status": "string", "dt": "string"},
                partitioned_by=["dt"])
    assert 'run_id is bigint in the table: change its line to "run_id": "bigint",' in repr(
        check_table_reference(old, query=holding(runs())))


def test_check_table_reference_notes_columns_in_another_order() -> None:
    shuffled = Table("ops.runs", columns={"status": "string", "run_id": "bigint",
                                          "dt": "string"}, partitioned_by=["dt"])
    verdict = check_table_reference(shuffled, query=holding(runs()))
    assert verdict.ok
    assert "The table's order is: run_id, status, dt." in repr(verdict)


def test_a_partition_an_unpartitioned_reference_leaves_out_is_a_problem() -> None:
    flat = Table("ops.runs", columns={"run_id": "bigint", "status": "string", "dt": "string"})
    verdict = check_table_reference(flat, query=holding(runs()))
    assert not verdict.ok
    assert 'the table is partitioned by dt: change the line to partitioned_by=["dt"],' in repr(
        verdict)


# --- Arguments the tools can't use -----------------------------------------------------------


@pytest.mark.parametrize("call", [
    pytest.param(lambda: first_look("ops.jobs"), id="first_look"),
    pytest.param(lambda: all_columns("ops.jobs"), id="all_columns"),
])
def test_a_table_name_as_text_is_refused(call: Callable[[], object]) -> None:
    with pytest.raises(TypeError, match="not its name as text"):
        call()


@pytest.mark.parametrize(("arguments", "error", "said"), [
    pytest.param({"columns": {"run_id": int}}, TypeError, "run_id's type is <class 'int'>",
                 id="a_python_type"),
    pytest.param({"columns": {"dt": "string"}, "partitioned_by": 5}, ValueError,
                 "partitioned_by=5 isn't a list of column names", id="a_number_partition"),
    pytest.param({"columns": {"dt": "string"}, "partitioned_by": [5]}, ValueError,
                 "partitioned_by names 5, which isn't one of its columns",
                 id="a_number_in_the_list"),
])
def test_table_refuses_arguments_that_arent_text(
        arguments: dict[str, object], error: type[Exception], said: str) -> None:
    with pytest.raises(error, match=said):
        Table("ops.runs", **arguments)


@pytest.mark.parametrize("name", ["calendar", "pandas", "customers"])
def test_a_source_named_like_a_module_shadows_none(add_source: AddSource, name: str) -> None:
    path = add_source(f"dim.{name}", StandIn(Table(f"dim.{name}", columns={"id": "bigint"})))
    assert path == Path.cwd() / "tables" / "dim" / f"{name}.py"
    assert f"\n{name} = Table(\n" in path.read_text(encoding="utf-8")
