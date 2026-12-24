"""Hivevars: a Script tag's place left for whatever runs the Hive to fill in, from a value
given at that moment. Toolbox 8.7, ticket 09.

"I want the script tag behavior to remain the same and be able to be written over by some
mechanism with the capability to replace hivevars at runtime." hivevar(NAME, default=...) is
one more answer to a tag, beside text and a Run value's function: the Hive holds
${hivevar:NAME} where the tag stood, quoted as the tag's value stood. The Toolbox sends
SET hivevar:NAME=<value> before each Statement holding it, the value its default, or what a
Scheduled run's hivevars= gives; a table's export() writes no SET line, but a .hivevars
file beside the .hql, since Hive lets a SET in the script beat a value given on the
command line.
"""

from __future__ import annotations

import datetime
from collections.abc import Callable, Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import project_on_the_path, toolbox_module

import example_database
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Project, Statement, Table, at_most,
    compare_with_original, equals, hivevar, latest_partition, run_execute, run_query,
    script_tag, show_hive, statement, tag_text, to_hive, unchecked_hive,
)

runs = example_database.job_runs
recent = Table("mart.recent_runs", columns={"run_id": "bigint"},
               location="/data/your_team/mart.db/recent_runs")


def period_end() -> datetime.date:
    """The Example database's last day."""
    return datetime.date(2026, 9, 24)


def read_up_to(value: object) -> str:
    """The Hive of a read whose WHERE holds dt to a bare Script tag's answer."""
    return to_hive(statement(SELECT(runs.run_id), FROM(runs),
                             WHERE(at_most(runs.dt, script_tag(value)))))


# --- In the Hive ----------------------------------------------------------------------------


@pytest.mark.parametrize(("default", "written"), [
    ("'2026-10-31'", "'${hivevar:PERIOD_END}'"),
    ("5", "${hivevar:PERIOD_END}"),
    (period_end, "'${hivevar:PERIOD_END}'"),
])
def test_a_bare_tags_hivevar_stands_quoted_as_its_default_stood(default: object,
                                                                 written: str) -> None:
    hive = read_up_to(hivevar("PERIOD_END", default=default))
    assert hive.endswith(f"job_runs.dt <= {written}")


def test_a_quoted_tags_hivevar_stands_inside_the_originals_quotes() -> None:
    assert "month " + tag_text(hivevar("RUN_MONTH", default="2026-09")) == (
        "month ${hivevar:RUN_MONTH}")
    assert tag_text(hivevar("DAY", default=period_end)) == "${hivevar:DAY}"


def test_a_bare_tag_in_text_kept_whole_stands_quoted_as_its_default_stood() -> None:
    assert tag_text(hivevar("PERIOD_END", default="'2026-09-24'"), quoted=False) == (
        "'${hivevar:PERIOD_END}'")
    assert tag_text(hivevar("DAYS", default="7"), quoted=False) == "${hivevar:DAYS}"


@pytest.mark.parametrize("name", ["PERIOD END", "1ST", "", 5])
def test_a_name_hive_cant_read_is_refused(name: object) -> None:
    with pytest.raises(ValueError, match="can't be a Hivevar's NAME"):
        hivevar(name, default="'2026-09-24'")


@pytest.mark.parametrize("default", [None, "", 5, datetime.date(2026, 9, 24)])
def test_a_default_neither_text_nor_a_function_is_refused(default: object) -> None:
    with pytest.raises(TypeError, match="for its default"):
        hivevar("PERIOD_END", default=default)


def test_a_bare_default_is_held_to_what_a_text_answer_is() -> None:
    with pytest.raises(ValueError, match="a date needs its own quotes"):
        read_up_to(hivevar("PERIOD_END", default="2026-09-24"))


def test_a_value_a_set_line_cant_hold_is_refused() -> None:
    with pytest.raises(ValueError, match="holds a ; or a line break"):
        tag_text(hivevar("NOTE", default="a;b"))


# --- Sent ------------------------------------------------------------------------------------


def a_write(answer: object) -> Statement:
    """A write whose WHERE holds dt to a bare Script tag's answer."""
    return statement(INSERT_OVERWRITE(recent), SELECT(runs.run_id), FROM(runs),
                     WHERE(at_most(runs.dt, script_tag(answer))))


def test_show_hive_prints_each_set_line_above_the_statement(
        capsys: pytest.CaptureFixture[str]) -> None:
    show_hive(a_write(hivevar("PERIOD_END", default="'2026-09-24'")))
    assert capsys.readouterr().out.splitlines()[:3] == [
        "-- Hivevars PERIOD_END: run_execute sends each SET line first, in a call of its own",
        "SET hivevar:PERIOD_END=2026-09-24;",
        "INSERT OVERWRITE TABLE mart.recent_runs"]


def test_show_hive_says_a_read_has_its_values_written_in_place(
        capsys: pytest.CaptureFixture[str]) -> None:
    show_hive(statement(SELECT(runs.run_id), FROM(runs), WHERE(equals(
        runs.dt, script_tag(hivevar("PERIOD_END", default="'2026-09-24'"))))))
    assert capsys.readouterr().out.splitlines()[:2] == [
        "-- Hivevars PERIOD_END: run_query writes each value in its place; elsewhere, send "
        "these SET lines first",
        "SET hivevar:PERIOD_END=2026-09-24;"]


def test_each_statement_sends_the_values_tag_text_worked_out_for_it() -> None:
    """Two tables' Hive text, each with a Hivevar PERIOD_END of its own default, both built
    before either is sent: each is sent with its own value."""
    text = ("INSERT OVERWRITE TABLE mart.recent_runs SELECT run_id FROM ops.job_runs "
            "WHERE dt <= ")
    first = unchecked_hive(text + tag_text(hivevar("PERIOD_END", default="'2026-09-24'"),
                                           quoted=False))
    second = unchecked_hive(text + tag_text(hivevar("PERIOD_END", default="'2026-10-31'"),
                                            quoted=False))
    sent: list[str] = []
    run_execute(first, sent.append)
    run_execute(second, sent.append)
    assert [line for line in sent if line.startswith("SET")] == [
        "SET hivevar:PERIOD_END=2026-09-24", "SET hivevar:PERIOD_END=2026-10-31"]


def test_run_execute_sends_each_set_line_first() -> None:
    sent: list[str] = []
    run_execute(a_write(hivevar("PERIOD_END", default=period_end)), sent.append)
    assert sent[0] == "SET hivevar:PERIOD_END=2026-09-24"
    assert sent[1].endswith("job_runs.dt <= '${hivevar:PERIOD_END}'")
    assert len(sent) == 2


def test_run_execute_sends_an_unchecked_statements_hivevar_first() -> None:
    sent: list[str] = []
    text = ("INSERT OVERWRITE TABLE mart.recent_runs SELECT run_id FROM ops.job_runs "
            "WHERE dt <= ")
    run_execute(unchecked_hive(text + tag_text(hivevar("DAY", default="'2026-09-23'"),
                                               quoted=False)), sent.append)
    assert sent == ["SET hivevar:DAY=2026-09-23", text + "'${hivevar:DAY}'"]


def test_a_statement_with_no_hivevar_is_sent_alone() -> None:
    sent: list[str] = []
    run_execute(a_write("'2026-09-24'"), sent.append)
    assert len(sent) == 1


def test_run_query_fills_in_the_same_hivevar_written_with_no_namespace() -> None:
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame()

    day = tag_text(hivevar("DAY", default="2026-09-24"))
    run_query(unchecked_hive(f"SELECT '{day}' AS day, '${{DAY}}' AS again, '${{hiveconf:DAY}}' "
                             "AS other"), query)

    assert sent == ["SELECT '2026-09-24' AS day, '2026-09-24' AS again, '${hiveconf:DAY}' "
                    "AS other"]


def test_run_query_writes_each_value_in_its_place() -> None:
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return example_database.query(hive)

    rows = run_query(statement(SELECT(runs.run_id), FROM(runs),
                               WHERE(equals(runs.dt, script_tag(
                                   hivevar("PERIOD_END", default="'2026-09-24'"))))), query)
    assert sent[0].endswith("job_runs.dt = '2026-09-24'")
    assert len(rows) == len(run_query(statement(SELECT(runs.run_id), FROM(runs),
                                                WHERE(equals(runs.dt, "2026-09-24"))),
                                      example_database.query))


def test_compare_with_original_writes_each_value_in_its_place() -> None:
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return example_database.query(hive)

    ours = statement(SELECT(runs.run_id), FROM(runs), WHERE(equals(
        runs.dt, script_tag(hivevar("PERIOD_END", default="'2026-09-24'")))))
    verdict = compare_with_original(
        ours, "SELECT run_id FROM ops.job_runs WHERE dt = '2026-09-24'", query=query,
        partition={"dt": "2026-09-24"})
    assert "${hivevar" not in sent[0]
    assert verdict.ok


def test_a_function_default_that_fails_is_never_sent() -> None:
    def no_connection() -> datetime.date:
        raise ConnectionError("the warehouse can't be reached")

    sent: list[str] = []
    with pytest.warns(UserWarning):
        write = a_write(hivevar("PERIOD_END", default=no_connection))
    with pytest.raises(ValueError, match="holds a Run value that failed"):
        run_execute(write, sent.append)
    assert sent == []


# --- In the lineage --------------------------------------------------------------------------

lineage = toolbox_module("graph")


def latest_day() -> datetime.date:
    """The latest day ops.job_runs holds, as a Run value's function in a Project reads it."""
    return latest_partition(runs.dt, example_database.query)


@pytest.mark.parametrize(("default", "name"), [
    ("'2026-09-24'", "hivevar PERIOD_END, default \"'2026-09-24'\""),
    (latest_day, "hivevar PERIOD_END, default test_hivevars.latest_day()"),
])
def test_a_hivevar_is_drawn_as_a_value_with_its_name_its_default_and_its_set_line(
        default: object, name: str) -> None:
    built = a_write(hivevar("PERIOD_END", default=default))
    graph = lineage.build_graph([(built, "recent")])
    (box,) = [box for box in graph.boxes.values() if box["group"] == lineage.RUN_VALUES]
    assert box["name"] == name
    assert box["type"] == "SET hivevar:PERIOD_END=2026-09-24"
    key = next(key for key, each in graph.boxes.items() if each is box)
    assert any(source == key and graph.boxes[target]["kind"] == "condition"
               for source, target, _ in graph.arrows)


def test_a_hivevars_run_value_default_draws_what_it_read() -> None:
    graph = lineage.build_graph([(a_write(hivevar("PERIOD_END", default=latest_day)),
                                  "recent")])
    key = next(key for key, box in graph.boxes.items() if box["group"] == lineage.RUN_VALUES)
    assert ("table:ops.job_runs.dt", key, "value") in graph.arrows


def test_a_statements_section_lists_its_hivevars_set_line_as_sent_before_it() -> None:
    built = a_write(hivevar("PERIOD_END", default="'2026-09-24'"))
    assert ("Hivevars PERIOD_END, sent before it: SET hivevar:PERIOD_END=2026-09-24"
            in lineage.settings_lines(built, []))


# --- Exported --------------------------------------------------------------------------------

# A Saved table whose write() reads a Script tag answered <ANSWER>.
RECENT_RUNS_FILE = '''"""mart.recent_runs - the runs of a period."""
import datetime

from example_database import job_runs
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement, create_table, equals,
    hivevar, script_tag, statement,
)

recent_runs = SavedTable("mart.recent_runs", columns={"run_id": "bigint"},
                         location="/data/your_team/mart.db/recent_runs")


def period_end() -> datetime.date:
    return datetime.date(2026, 9, 24)


def create() -> Statement:
    return create_table(recent_runs, may_exist=True)


def write() -> Statement:
    return statement(INSERT_OVERWRITE(recent_runs), SELECT(job_runs.run_id), FROM(job_runs),
                     WHERE(equals(job_runs.dt, script_tag(<ANSWER>))))
'''


@pytest.fixture
def export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
           ) -> Iterator[Callable[[str], str]]:
    """A call that writes the Saved table's file with a tag's answer, as Python, exports it,
    and gives what export() printed; its files are in tables/mart/."""
    monkeypatch.chdir(tmp_path)

    def exported(answer: str) -> str:
        path = Path("tables/mart/recent_runs.py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(RECENT_RUNS_FILE.replace("<ANSWER>", answer), encoding="utf-8")
        capsys.readouterr()
        Project(tmp_path).table("mart.recent_runs").export()
        return capsys.readouterr().out

    with project_on_the_path(tmp_path, ("tables",)):
        yield exported


def lines_passed(path: Path) -> list[str]:
    """The lines of a .hivevars file a scheduler passes: each but its header's."""
    return [line for line in path.read_text(encoding="utf-8").splitlines()
            if not line.startswith("#")]


def header_of(path: Path) -> str:
    """The header of a .hivevars file, its lines starting # joined into one text."""
    return " ".join(line.removeprefix("# ") for line in
                    path.read_text(encoding="utf-8").splitlines() if line.startswith("#"))


def test_the_export_holds_no_set_line_but_a_hivevars_file_beside_it(
        export: Callable[[str], str]) -> None:
    printed = export('hivevar("PERIOD_END", default=period_end)')
    hql = Path("tables/mart/recent_runs.hql").read_text(encoding="utf-8")
    assert "SET hivevar" not in hql
    assert "job_runs.dt = '${hivevar:PERIOD_END}'" in hql
    hivevars = Path("tables/mart/recent_runs.hivevars")
    assert lines_passed(hivevars) == ["--hivevar PERIOD_END=2026-09-24"]
    assert ("Hive lets a SET in the script beat a value given on its command line"
            in header_of(hivevars))
    assert ("Wrote recent_runs.hivevars beside it, the value of each Hivevar its Hive holds, "
            "PERIOD_END, as worked out now, for your scheduler to pass to Hive.") in printed
    assert b"\r\n" not in hivevars.read_bytes()


def test_a_value_the_shell_would_split_is_quoted(export: Callable[[str], str]) -> None:
    export("""hivevar("REGION", default="'EMEA West'")""")
    assert lines_passed(Path("tables/mart/recent_runs.hivevars")) == [
        "--hivevar REGION='EMEA West'"]


def test_with_no_hivevar_the_file_from_before_is_deleted(export: Callable[[str], str]) -> None:
    export("""hivevar("PERIOD_END", default="'2026-09-24'")""")
    printed = export('''"'2026-09-24'"''')
    assert not Path("tables/mart/recent_runs.hivevars").exists()
    assert ("Deleted recent_runs.hivevars, which an export before this one wrote: the Hive "
            "holds no Hivevar now.") in printed


# --- Written back as Python -----------------------------------------------------------------


def test_hivevar_is_written_back_as_python() -> None:
    assert repr(hivevar("PERIOD_END", default="'2026-09-24'")) == (
        "hivevar(\"PERIOD_END\", default=\"'2026-09-24'\")")
    assert repr(hivevar("PERIOD_END", default=period_end)) == (
        'hivevar("PERIOD_END", default=period_end)')
